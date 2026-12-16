"""G2 live sessions: a timed script of instructions shown under the camera view while input records.

Runs in TD as /project1/debug/g2_guide (Execute DAT, Frame Start, its file synced to this path).
Start a session with op('/project1/debug/g2_guide').store('run', 'session_01') (or 'session_02_postures').
Like the Eldritch Shield QA driver, each block first waits until you are in front of the camera (the hands it
needs are tracked, live, for HOLD_S), then counts down 3-2-1, then runs its timed steps.
It records raw hands to tests/fixtures/live/<run>.jsonl and writes the steps with their start and end t
(the same clock as the recording) to docs/gates/G2/<run>.steps.json, which g2_report.py reads.
The durations are the test protocol, not instrument tunables."""
import json
import os

POSES = {'OPEN': 'OPEN PALM, fingers spread', 'FIST': 'FIST', 'HORNS': 'HORNS (index and pinky up)'}
HANDS = ('LEFT', 'RIGHT')
HOLD_S = 0.5  # the hands must stay in view this long before a countdown starts


def _ready(what, hands):
	"""Presence gate, then a 3-2-1 countdown."""
	who = 'both hands' if hands == 2 else 'your hand'
	return [('wait', HOLD_S, f'{what}\n(waiting for {who} in view)', {'hands': hands})] + \
		[('countdown', 1.0, f'{what}\nstarting in {n}', {}) for n in (3, 2, 1)]


def _session_01():
	steps = []
	for hand in HANDS:
		steps += _ready(f'SESSION 1: {hand} hand pinches x10. Both hands up, relaxed', 2)
		for i in range(1, 11):
			steps.append(('pinch', 1.5, f'{hand} hand: PINCH thumb and index  ({i}/10)', {'hand': hand}))
			steps.append(('release', 1.0, f'{hand} hand: release, fingers apart', {'hand': hand}))
	steps += _ready('Next: 30 s with NO pinching', 1)
	steps.append(('no_pinch', 30.0, 'Do NOT pinch: point, wave, pluck the air, make FISTS.', {}))
	steps += _ready('Next: cross your hands 5 times', 2)
	for i in range(1, 6):
		steps.append(('cross', 3.0, f'Cross your hands over each other  ({i}/5)', {}))
		steps.append(('uncross', 2.0, 'Uncross', {}))
	return steps


def _session_02(blocks=None):
	"""All hand x pose blocks and the no-pose minute, or a retest of only the blocks given (no_pose: 'NO_POSE')."""
	steps = []
	for hand in HANDS:
		for pose, how in POSES.items():
			if blocks is not None and (hand, pose) not in blocks:
				continue
			steps += _ready(f'SESSION 2: {hand} hand {pose} x10. Show your {hand.lower()} hand, other hand down', 1)
			for i in range(1, 11):
				steps.append(('pose', 2.0, f'{hand} hand: {how}  ({i}/10)   other hand down', {'hand': hand, 'pose': pose}))
				# out of view, so the pose exits (a relaxed hand in view can stay in the lenient pose) and each cue is a fresh enter
				steps.append(('relax', 1.5, f'{hand} hand: LOWER it out of view', {'hand': hand}))
	if blocks is not None and 'NO_POSE' not in blocks:
		return steps
	steps += _ready('Next: 60 s with NO poses', 1)
	for what in ('PLUCK the air with your index fingers', 'DRAW shapes in the air', 'HOVER, relaxed'):
		steps.append(('no_pose', 20.0, f'No poses. {what}.', {}))
	return steps


# session_02_retest: what failed in session_02_postures (RIGHT HORNS passed 10/10 there)
RETEST = [('LEFT', 'OPEN'), ('LEFT', 'FIST'), ('LEFT', 'HORNS'), ('RIGHT', 'OPEN'), ('RIGHT', 'FIST'), 'NO_POSE']
SESSIONS = {'session_01': _session_01, 'session_02_postures': _session_02,
			'session_02_retest': lambda: _session_02(RETEST)}


def _paths(run):
	root = project.folder + '/..'
	os.makedirs(root + '/tests/fixtures/live', exist_ok=True)
	return root + f'/tests/fixtures/live/{run}.jsonl', root + f'/docs/gates/G2/{run}.steps.json'


def _live_hands():
	h = op('/project1/input/hands')
	return sum(h[i, 'stale'].val == '0' for i in range(1, h.numRows))


def onFrameStart(frame):
	run = me.fetch('run', None, search=False)
	if not run:
		return
	inp, ins, t = op('/project1/input'), op('/project1/debug/instructions'), absTime.seconds
	st = me.fetch('state', None, search=False)
	if st is None or st['run'] != run:
		rec, _ = _paths(run)
		inp.par.Source, inp.par.Recordfile, inp.par.Record = 'live', rec, True
		st = {'run': run, 'steps': SESSIONS[run](), 'k': 0, 't0': t, 'done': []}
	kind, dur, text, meta = st['steps'][st['k']]
	if kind == 'wait' and _live_hands() < meta['hands']:
		st['t0'] = t  # not in front of the camera yet: the hold starts over
	if t - st['t0'] >= dur:
		st['done'].append({'kind': kind, 'text': text, 't0': st['t0'], 't1': t, **meta})
		st['k'], st['t0'] = st['k'] + 1, t
		if st['k'] == len(st['steps']):
			inp.par.Record = False
			_, steps_path = _paths(run)
			with open(steps_path, 'w') as f:
				json.dump(st['done'], f, indent=1)
			ins.par.text = f'{run}: done. Thank you.'
			me.unstore('state')
			me.unstore('run')
			return
		kind, dur, text, meta = st['steps'][st['k']]
	clock = '' if kind == 'wait' else f'   {max(0.0, dur - (t - st["t0"])):.1f} s'
	ins.par.text = f'{text}\n\nstep {st["k"] + 1}/{len(st["steps"])}{clock}'
	me.store('state', st)
