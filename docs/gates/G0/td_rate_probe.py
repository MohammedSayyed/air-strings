# G0 evidence: the Step 6 tracking-rate probe, as it ran in run 2.
# It ran as an Execute DAT (/project1/debug/rate_probe, "Frame Start" on) and was deleted afterwards,
# as the plan says. Run 1 differed in one place: it saved td_mediapipe_preview.png and td_perform.png
# 5 s into the window (inside the measurement), which caused its 43 fps dip.
# Only the aggregates were written (OUT, a session scratch file); they are in td_tracking_runs.csv.
# Per-frame samples were not kept: a re-run should write them to a CSV here.
"""Temporary G0 probe (deleted after Step 6): tracking rate and fps over 10 s with both hands in view."""
import json
import time

OUT = '/private/tmp/claude-502/s/942354955308/scratchpad/logs/rate_probe.json'
G0 = project.folder + '/../docs/gates/G0'


def onFrameStart(frame):
	s = me.fetch('s', None)
	if s is not None and s.get('done'):
		return
	ht = op('/project1/input/hand_tracking')
	hp, nd = ht.op('helpers'), ht.op('normalized_data')
	mp = op('/project1/input/MediaPipe')
	pf, rt = op('/project1/debug/perform'), mp.op('realTime')
	both = hp['h1:hand_active'].eval() > 0.5 and hp['h2:hand_active'].eval() > 0.5
	if s is None:
		if not both:
			return
		s = dict(t0=time.perf_counter(), frames=0, both=0, h1=0, h2=0, raw=0, p1=None, p2=None, pt=None, fps=[], msec=[], drop=[], src=[], det=[], shot=False)
	x1, x2, txt = nd['h1:wrist:x'].eval(), nd['h2:wrist:x'].eval(), mp.op('hands').text
	s['frames'] += 1
	s['both'] += both
	s['h1'] += s['p1'] is not None and x1 != s['p1']
	s['h2'] += s['p2'] is not None and x2 != s['p2']
	s['raw'] += s['pt'] is not None and txt != s['pt']
	s['p1'], s['p2'], s['pt'] = x1, x2, txt
	s['fps'].append(pf['fps'].eval())
	s['msec'].append(pf['msec'].eval())
	s['drop'].append(pf['dropped_frames'].eval())
	s['src'].append(rt['sourceFrameRate'].eval())
	s['det'].append(rt['detectTime'].eval())
	el = time.perf_counter() - s['t0']
	if el >= 10:
		ps = op('/project1/debug/perform_shot')
		ps.par.text = 'fps {:.1f}\nmsec {:.2f}\ndropped {:g}'.format(pf['fps'].eval(), pf['msec'].eval(), pf['dropped_frames'].eval())
		ps.save(G0 + '/td_perform.png')
		n = len(s['fps'])
		res = dict(secs=round(el, 3), frames=s['frames'], both_frames=s['both'], h1_changes=s['h1'], h2_changes=s['h2'], raw_changes=s['raw'],
			h1_hz=round(s['h1'] / el, 2), h2_hz=round(s['h2'] / el, 2), raw_hz=round(s['raw'] / el, 2),
			fps_mean=round(sum(s['fps']) / n, 2), fps_min=round(min(s['fps']), 2), msec_mean=round(sum(s['msec']) / n, 3),
			dropped_sum=sum(s['drop']), dropped_first_last=[s['drop'][0], s['drop'][-1]],
			src_fps_mean=round(sum(s['src']) / n, 2), detect_ms_mean=round(sum(s['det']) / n, 2))
		s = dict(done=True, res=res)
		with open(OUT, 'w') as f:
			json.dump(res, f)
	me.store('s', s)
