"""G2 replay check: replays each recorded session PASSES times through the TD adapter (input Source = replay) and,
after each pass, writes the adapter's edges table to docs/gates/G2/td_replay/<run>_pass<N>.tsv and the adapter's
time per frame to <run>_pass<N>_adapter_ms.csv. Identical .tsv files across passes = deterministic replay.

Runs in TD as /project1/debug/g2_replay (Execute DAT, Frame Start, its file synced to this path).
Start with op('/project1/debug/g2_replay').store('runs', ['session_01', 'session_02_retest']).
TD runs unthrottled (realTime off) while it replays; the adapter takes one recorded frame per TD frame anyway."""
import os

PASSES = 2
TAIL_FRAMES = 30  # TD frames after the file ends, so the last hands go stale and drop


def _root():
	return project.folder + '/..'


def _lines(path):
	with open(path) as f:
		return sum(1 for _ in f)


def onFrameStart(frame):
	runs = me.fetch('runs', None, search=False)
	if not runs:
		return
	inp = op('/project1/input')
	st = me.fetch('rstate', None, search=False)
	if st is None:
		st = {'jobs': [(r, p) for r in runs for p in range(1, PASSES + 1)], 'n': None, 'ms': []}
		project.realTime = False
		inp.par.Record = False
		inp.par.Source = 'replay'
	if st['n'] is None:  # a blank file between passes resets the adapter (new replay key)
		inp.par.Replayfile = ''
		run, _ = st['jobs'][0]
		path = _root() + f'/tests/fixtures/live/{run}.jsonl'
		st.update(n=0, total=_lines(path) + TAIL_FRAMES, path=path, ms=[])
	elif st['n'] == 0:
		inp.par.Replayfile = st['path']
		st['n'] = 1
	else:
		st['ms'].append(op('/project1/input/perf')[0][0])
		st['n'] += 1
		if st['n'] > st['total']:
			run, p = st['jobs'].pop(0)
			out = _root() + '/docs/gates/G2/td_replay'
			os.makedirs(out, exist_ok=True)
			e = op('/project1/input/edges')
			with open(f'{out}/{run}_pass{p}.tsv', 'w') as f:
				f.writelines('\t'.join(c.val for c in e.row(i)) + '\n' for i in range(e.numRows))
			with open(f'{out}/{run}_pass{p}_adapter_ms.csv', 'w') as f:
				f.write('frame,adapter_ms\n' + ''.join(f'{i},{v:.4f}\n' for i, v in enumerate(st['ms'])))
			op('/project1/debug/instructions').par.text = f'replayed {run} pass {p}'
			st['n'] = None
			if not st['jobs']:
				project.realTime = True
				inp.par.Replayfile = ''
				inp.par.Source = 'live'
				me.unstore('rstate')
				me.unstore('runs')
				return
	me.store('rstate', st)
