// =====================================================================================
// Air Strings — voice audition (spike, throwaway)
// Four candidate voices, same physical string engine, identical phrase, offline render.
//   1_clip_reference : plain, dry Karplus-Strong-style pluck, like the reel
//   2_koto           : pick attack, bright twang, boxy wooden body, small room
//   3_nylon_guitar   : finger + nail, warm, classical-guitar body, small room
//   4_harp           : soft finger pad, pure and long, light soundboard, hall
// Engine shape (carried into the real build):
//   * one synth per pluck (DWGPlucked2 frees itself when muted, so voices are per pluck)
//   * a "string" owns at most one live voice: re-pluck chokes the old voice in 8 ms
//   * mute = gate 0 with ~35 ms release (the reel chokes in ~40 ms)
//   * re-tune = n_set freq on the live voice, 25 ms glide
//   * all voices -> stereo strings bus -> body (resonator bank) -> room -> limiter
// Phrase (seconds):
//   0.3 D4 mid pluck | 1.4 G3 soft, mid-string | 2.4 C5 hard, near the end
//   3.6 strum G3 C4 D4 Eb4 G4 | 5.2 finger mutes two strings | 5.45 everything muted
//   6.1 C4 pluck then dragged: steps up to D5 and back while it rings
//   9.4 melody Ab3 C4 Eb4 D4 C4 G3 with varied strength and position
//   12.8 rolled chord Ab2 Eb3 C4 G4 D5, left to ring
// =====================================================================================
(
var outDir = "/home/claude/voice/renders/";
var presets, buildVoice, buildBody, makeScore, queue, next, variant, phraseName;

variant = (thisProcess.argv.size > 0).if({ thisProcess.argv[0] }, { "full" });   // full | dry (string only) | body (no room)
	phraseName = (thisProcess.argv.size > 1).if({ thisProcess.argv[1] }, { "audition" });   // audition | probe

presets = [
	(
		name: "1_clip_reference",   // plain and dry, like the reel: one string, fixed pluck point, no body, no room
		exc: (len: 0.006, cut: 7000, noise: 1.0, bright: 0.0, clip: true),
		str: (tRef: 4.0, tExp: 0.0, c3: 25, mistune: 1.0, gc: 0.0, mp: 1.0, posFixed: 0.14, tm: 0.0, tmTime: 0.1),
		body: nil, room: nil, humanize: false, panScale: 0.8, voiceGain: 0.25, master: 0.7
	),
	(
		name: "2_koto",             // pick (tsume) attack near the bridge, bright zing, wooden box, small room
		exc: (len: 0.0018, cut: 9000, noise: 0.75, bright: 0.7, clip: false),
		str: (tRef: 2.2, tExp: 0.5, c3: 12, mistune: 1.0005, gc: 0.005, mp: 0.6, posHome: 0.08, posPull: 0.45, tm: 0.007, tmTime: 0.12),
		body: (
			freqs: [110, 165, 230, 300, 420, 1100, 1500, 2100, 2700, 3400, 4300],
			amps:  [0.25, 0.55, 0.70, 0.55, 0.25, 0.15, 0.30, 0.70, 0.90, 0.75, 0.30],
			rings: [0.10, 0.09, 0.08, 0.07, 0.06, 0.035, 0.03, 0.028, 0.025, 0.02, 0.016],
			wet: 1.0, dry: 0.85),
		room: (t60: 0.6, size: 0.8, damp: 0.6, high: 0.5, mix: 0.24),
		humanize: true, panScale: 1.0, voiceGain: 0.5, master: 2.55
	),
	(
		name: "3_nylon_guitar",     // finger + a little nail, warm string, guitar air/top resonances, small room
		exc: (len: 0.0045, cut: 3200, noise: 0.35, bright: 0.9, clip: false),
		str: (tRef: 3.3, tExp: 0.5, c3: 70, mistune: 1.0003, gc: 0.004, mp: 0.55, posHome: 0.2, posPull: 0.3, tm: 0.0025, tmTime: 0.08),
		body: (
			freqs: [100, 205, 250, 400, 470, 600, 1000, 2900],
			amps:  [0.85, 0.95, 0.40, 0.45, 0.35, 0.18, 0.08, 0.25],
			rings: [0.16, 0.12, 0.09, 0.07, 0.065, 0.055, 0.04, 0.02],
			wet: 1.0, dry: 0.85),
		room: (t60: 0.7, size: 0.9, damp: 0.55, high: 0.5, mix: 0.24),
		humanize: true, panScale: 1.0, voiceGain: 0.5, master: 1.02
	),
	(
		name: "4_harp",             // soft finger pad mid-string, pure and long, light soundboard, small hall
		exc: (len: 0.007, cut: 2400, noise: 0.2, bright: 0.9, clip: false),
		str: (tRef: 3.6, tExp: 0.6, c3: 45, mistune: 1.0003, gc: 0.004, mp: 0.5, posHome: 0.45, posPull: 0.3, tm: 0.0015, tmTime: 0.1),
		body: (
			freqs: [140, 210, 290, 380, 2300, 3000],
			amps:  [0.35, 0.55, 0.50, 0.25, 0.20, 0.20],
			rings: [0.09, 0.08, 0.07, 0.06, 0.025, 0.02],
			wet: 1.0, dry: 0.9),
		room: (t60: 1.5, size: 1.4, damp: 0.5, high: 0.55, mix: 0.33),
		humanize: true, panScale: 1.0, voiceGain: 0.5, master: 0.94
	)
];

// ---------- one voice = one pluck on one string ----------
buildVoice = { |p|
	var e = p[\exc], s = p[\str];
	SynthDef(("v_" ++ p[\name]).asSymbol, { |out=16, freq=261.63, pan=0, force=0.6, pos=0.3, gate=1, release=0.035, glide=0.025|
		var f0, f, env, noise, inp, c1, posE, sig, cut;
		f0 = Lag.kr(freq, glide);
		// tension modulation: a hard pluck starts slightly sharp and settles (strongest on koto).
		// NOTE: DWGPlucked2's freq input MUST stay control-rate. An audio-rate freq corrupts the
		// signal downstream of the UGen (measured ~65x level blow-up after LeakDC).
		f = f0 * (1 + (s[\tm] * force * EnvGen.kr(Env.perc(0.001, s[\tmTime], 1, -4))));
		// excitation: a short burst; harder plucks are louder and brighter
		env = EnvGen.ar(Env([0, 1, 0.55, 0], [e[\len] * 0.15, e[\len] * 0.35, e[\len] * 0.5], [2, -2, -4]));
		cut = (e[\cut] * ((1 - e[\bright]) + (e[\bright] * 1.6 * force))).clip(400, 18000);
		noise = if(e[\clip]) { LFClipNoise.ar(2000) } { LPF.ar(WhiteNoise.ar, cut) };
		inp = ((noise * e[\noise]) + (1 - e[\noise])) * env * force.linlin(0, 1, 0.12, 1.0);
		// low notes ring longer than high notes (tExp > 0)
		c1 = 6.91 / (s[\tRef] * ((261.63 / f0) ** s[\tExp]));
		posE = if(s[\posFixed].notNil) { s[\posFixed] } {
			((1 - s[\posPull]) * pos + (s[\posPull] * s[\posHome])).clip(0.03, 0.97)
		};
		sig = DWGPlucked2.ar(f, 1, gate, posE, c1, s[\c3], inp, release, s[\mistune], s[\mp], s[\gc]);
		Out.ar(out, Pan2.ar(LeakDC.ar(sig) * p[\voiceGain], pan));
	});
};

// ---------- body + room + limiter (one per instrument) ----------
buildBody = { |p|
	var b = p[\body], r = p[\room];
	if(variant == "dry") { b = nil; r = nil };
	if(variant == "body") { r = nil };
	SynthDef(("b_" ++ p[\name]).asSymbol, { |in=16, out=0|
		var sig = In.ar(in, 2);
		if(b.notNil) {
			var res = Mix.fill(b[\freqs].size, { |i|
				Resonz.ar(sig, b[\freqs][i], 6.91 / (pi * b[\freqs][i] * b[\rings][i])) * b[\amps][i]
			});
			sig = (sig * b[\dry]) + (res * b[\wet]);
		};
		if(r.notNil) {
			var wet = JPverb.ar(sig, r[\t60], r[\damp], r[\size], 0.707, 0.1, 2.0, 1.0, 1.0, r[\high], 500, 2000);
			if(variant == "roomdebug") { Out.ar(2, sig); Out.ar(4, wet) };   // debug: pre-room on 3-4, raw wet on 5-6
			sig = (sig * (1 - r[\mix])) + (wet * r[\mix]);
		};
		sig = Limiter.ar(LeakDC.ar(sig) * p[\master], 0.84, 0.01);   // -1.5 dBFS sample ceiling -> true peak <= -1 dBTP
		Out.ar(out, sig);
	});
};

// ---------- the phrase ----------
makeScore = { |p|
	var ev = List.new, id = 1000, active = Dictionary.new, hum = p[\humanize];
	var vdef = ("v_" ++ p[\name]).asSymbol, bdef = ("b_" ++ p[\name]).asSymbol;
	var pluck, mute, retune, strum;
	thisThread.randSeed = 20261209;   // identical "human" variation for every voice
	pluck = { |t, str, midi, pos, force, pan|
		var dt = 0.004.rand2, df = 0.08.rand2, dp = 0.03.rand2, dc = 2.0.rand2, nid;
		if(hum.not) { dt = 0; df = 0; dp = 0; dc = 0 };
		t = t + dt;
		if(active[str].notNil) { ev.add([t, ['/n_set', active[str], \release, 0.008, \gate, 0]]) };
		nid = id; id = id + 1; active[str] = nid;
		ev.add([t, ['/s_new', vdef, nid, 0, 1,
			\freq, (midi + (dc / 100)).midicps, \pos, (pos + dp).clip(0.02, 0.98),
			\force, (force * (1 + df)).clip(0.05, 1.0), \pan, pan * p[\panScale]]]);
	};
	mute = { |t, str|
		if(active[str].notNil) { ev.add([t, ['/n_set', active[str], \release, 0.035, \gate, 0]]); active[str] = nil };
	};
	retune = { |t, str, midi| if(active[str].notNil) { ev.add([t, ['/n_set', active[str], \freq, midi.midicps]]) } };
	strum = { |t, strs, midis, pans, pos, force, gap| strs.do { |s, i| pluck.(t + (i * gap), s, midis[i], pos, force, pans[i]) } };

	if(phraseName == "probe") {
		pluck.(0.2, 0, 48, 0.30, 0.70, 0.0); pluck.(4.2, 1, 60, 0.30, 0.70, 0.0); pluck.(8.2, 2, 72, 0.30, 0.70, 0.0);
	} {
	pluck.(0.30, 0, 62, 0.30, 0.60, 0.0);                 // D4, mid
	pluck.(1.40, 1, 55, 0.50, 0.45, -0.45);               // G3, soft, middle of the string (warm)
	pluck.(2.40, 2, 72, 0.07, 0.85, 0.40);                // C5, hard, near the end (thin, twangy)
	strum.(3.60, (3..7), [55, 60, 62, 63, 67], [-0.5, -0.25, 0.0, 0.25, 0.5], 0.25, 0.70, 0.045);
	mute.(5.20, 5); mute.(5.20, 6);                       // a finger rests on two strings
	[0, 1, 2, 3, 4, 7].do { |s| mute.(5.45, s) };         // ...then on all of them: silence
	pluck.(6.10, 8, 60, 0.30, 0.75, 0.1);                 // C4, then dragged while it rings:
	[[6.45, 62], [6.65, 63], [6.85, 67], [7.05, 68], [7.25, 72], [7.45, 74],
	 [7.85, 72], [8.05, 68], [8.25, 67], [8.45, 63], [8.65, 62], [8.85, 60]].do { |x| retune.(x[0], 8, x[1]) };
	pluck.(9.40, 9, 56, 0.40, 0.45, -0.3);                // melody
	pluck.(9.85, 10, 60, 0.30, 0.60, -0.1);
	pluck.(10.30, 11, 63, 0.18, 0.75, 0.15);
	pluck.(10.95, 12, 62, 0.35, 0.40, 0.05);
	pluck.(11.35, 10, 60, 0.28, 0.55, -0.1);              // same string again: old voice is choked
	pluck.(11.90, 13, 55, 0.45, 0.50, -0.4);
	strum.(12.80, (14..18), [44, 51, 60, 67, 74], [-0.55, -0.25, 0.0, 0.25, 0.5], 0.25, 0.65, 0.06);
	};

	ev.add([0.0, ['/d_recv', buildVoice.(p).asBytes]]);
	ev.add([0.0, ['/d_recv', buildBody.(p).asBytes]]);
	ev.add([0.0001, ['/g_new', 1, 0, 0]]);
	ev.add([0.0001, ['/g_new', 2, 3, 1]]);
	ev.add([0.0002, ['/s_new', bdef, 900, 0, 2, \in, 16, \out, 0]]);
	ev.add([18.5, ['/c_set', 0, 0]]);
	Score(ev.asArray.sort { |a, b| a[0] < b[0] })
};

queue = presets.copy;
next = {
	var p;
	if(queue.isEmpty) { "ALL DONE".postln; 0.exit } {
		p = queue.removeAt(0);
		makeScore.(p).recordNRT(nil, outDir ++ p[\name] ++ (phraseName == "probe").if("_probe", "") ++ (variant != "full").if("_" ++ variant, "") ++ ".wav",
			headerFormat: "WAV", sampleFormat: "float",
			options: ServerOptions.new.numOutputBusChannels_((variant == "roomdebug").if(6, 2)).sampleRate_(48000).memSize_(65536),
			duration: 18.5, action: { ("done " ++ p[\name]).postln; next.() });
	}
};
next.();
)
