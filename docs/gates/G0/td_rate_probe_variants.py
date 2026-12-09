# G0 evidence: the tracking variants probe (question 2), as it ran (Execute DAT /project1/debug/rate_probe, deleted afterwards).
"""G0 tracking variants probe: tracking rate for baseline / overlays off / 960x540, 10 s each, starting once both
hands are active. One row per TD frame goes to docs/gates/G0/td_tracking_variants.csv; the saved settings
(overlays on, 1280x720) are restored at the end."""
import csv
import json
import time

G0 = project.folder + '/../docs/gates/G0'
OUT = '/private/tmp/claude-502/s/942354955308/scratchpad/logs/variants.json'
BASE = {'Showoverlays': True, 'Resolutionw': 1280, 'Resolutionh': 720}
VARIANTS = [('baseline', {}), ('overlays_off', {'Showoverlays': False}), ('res_960x540', {'Resolutionw': 960, 'Resolutionh': 540})]
SETTLE_S = 3.0
WINDOW_S = 10.0
COLS = ['variant', 't', 'both', 'h1_active', 'h2_active', 'raw_new', 'h1_wrist_x', 'fps', 'msec', 'src_fps', 'detect_ms', 'video_w', 'video_h']


def _apply(mp, changes):
	for k, v in {**BASE, **changes}.items():
		setattr(mp.par, k, v)


def _summary(name, rows, secs):
	n = len(rows)
	return dict(variant=name, secs=round(secs, 3), frames=n, both_frames=sum(r[2] for r in rows),
		raw_changes=sum(r[5] for r in rows), raw_hz=round(sum(r[5] for r in rows) / secs, 2),
		fps_mean=round(sum(r[7] for r in rows) / n, 2), fps_min=round(min(r[7] for r in rows), 2),
		src_fps_mean=round(sum(r[9] for r in rows) / n, 2), detect_ms_mean=round(sum(r[10] for r in rows) / n, 2),
		video=[rows[-1][11], rows[-1][12]])


def onFrameStart(frame):
	s = me.fetch('s', None)
	if s is None:
		s = dict(i=0, phase='apply', t=0.0, rows=[], cur=[], prev=None, summary=[])
	if s['phase'] == 'done':
		return
	mp = op('/project1/input/MediaPipe')
	hp = op('/project1/input/hand_tracking/helpers')
	nd = op('/project1/input/hand_tracking/normalized_data')
	pf, rt, v = op('/project1/debug/perform'), mp.op('realTime'), mp.op('video')
	now = time.perf_counter()
	name, changes = VARIANTS[s['i']]
	h1a, h2a = int(hp['h1:hand_active'].eval() > 0.5), int(hp['h2:hand_active'].eval() > 0.5)
	if s['phase'] == 'apply':
		_apply(mp, changes)
		s.update(phase='settle', t=now)
	elif s['phase'] == 'settle' and now - s['t'] >= SETTLE_S:
		s['phase'] = 'wait'
	elif s['phase'] == 'wait' and h1a and h2a:
		s.update(phase='measure', t=now, cur=[], prev=None)
	elif s['phase'] == 'measure':
		txt = mp.op('hands').text
		row = [name, round(now - s['t'], 4), h1a * h2a, h1a, h2a, int(s['prev'] is not None and txt != s['prev']),
			nd['h1:wrist:x'].eval(), pf['fps'].eval(), pf['msec'].eval(), rt['sourceFrameRate'].eval(),
			rt['detectTime'].eval(), v.width, v.height]
		s['prev'] = txt
		s['cur'].append(row)
		if now - s['t'] >= WINDOW_S:
			s['summary'].append(_summary(name, s['cur'], now - s['t']))
			s['rows'] += s['cur']
			s['i'] += 1
			s['phase'] = 'apply'
			if s['i'] == len(VARIANTS):
				_apply(mp, {})
				with open(G0 + '/td_tracking_variants.csv', 'w', newline='') as f:
					w = csv.writer(f)
					w.writerow(COLS)
					w.writerows(s['rows'])
				with open(OUT, 'w') as f:
					json.dump(s['summary'], f)
				s = dict(phase='done', summary=s['summary'])
	me.store('s', s)
