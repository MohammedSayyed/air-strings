// =====================================================================================
// Air Strings — ELECTRIC audition (spike, throwaway): "a guitar that growls"
// Steel string (DWGPlucked2, pick) -> pickup -> high-gain amp -> cab -> growl filter -> room -> limiter
//   A_one_amp     : all strings summed into ONE amp (authentic single guitar; strums can smear)
//   B_per_string  : every string has its OWN amp (clear strums; slightly more "synth")
//   C_brostep     : per-string amp + clean sub under low notes + metallic comb + stronger vowel growl
// Growl controls (on the FX synth): depth 0..1 (how much growl), w 0..1 (vowel: u-o-a-e-i, i.e. wah -> "yoi"),
// lfoOn/lfoRate (tempo-synced wobble), bend (semitones, per voice) = whammy.
// RULE (from the acoustic spike): DWGPlucked2 freq stays CONTROL-RATE.
// Phrase @150 BPM (1/8 = 0.2 s):
//   0.2 low E♭2 ring | 1.5 chug riff E♭2 x4, G2, A♭2, E♭2 x2 | 3.5 power chord C3+G3
//   4.8 lead G4 A♭4 C5, 6.2 whammy dive on C5 (-12 st and back) | 7.6 strum C3 D3 E♭3 G3 A♭3, muted 9.4
//   9.8 G2 + manual growl sweep (slow wah-yoi, then quick yoi flicks)
//   13.0 E♭2 + LFO wobble 1/4 -> 1/8 -> 1/8 triplet | 17.8 A♭2+E♭3+A♭3 with light growl, ring out
// =====================================================================================
(
var outDir = "/home/claude/voice/renders_electric/";
var variants, buildVoice, buildFx, makeScore, queue, next, amp, cab;

// ---- shared building blocks (called at SynthDef build time) ----
amp = { |sig, drive=30, tight=110, midHz=800, midDb=6|
	var x = BHiPass4.ar(sig, tight, 0.7);                  // tighten lows before the gain (keeps chugs tight)
	x = BPeakEQ.ar(x, midHz, 1.0, midDb);                  // mid hump into the clipper
	x = LPF.ar(x, 6500);                                   // limit fizz/aliasing into the shaper
	x = (x * drive + 0.12).tanh - 0.12.tanh;               // stage 1, asymmetric (even harmonics)
	x = LeakDC.ar(x);
	x = BPeakEQ.ar(x, 1500, 1.0, 3);
	x = (x * 3.5).tanh;                                    // stage 2
	LeakDC.ar(x) * 0.45
};
cab = { |x|                                                // 4x12-ish speaker curve
	x = BHiPass4.ar(x, 75, 0.7);
	x = BPeakEQ.ar(x, 110, 0.9, 4);
	x = BPeakEQ.ar(x, 420, 1.2, -5);                       // metal mid scoop
	x = BPeakEQ.ar(x, 2600, 1.0, 3);                       // presence
	x = BLowPass4.ar(x, 5200, 0.7);
	BLowPass4.ar(x, 7500, 0.7)
};

variants = [
	(name: "electric_A_one_amp",    perString: false, drive: 18, sub: 0.0, comb: 0.0, formantGain: 3.0, room: 0.10, master: 1.0),
	(name: "electric_B_per_string", perString: true,  drive: 30, sub: 0.0, comb: 0.0, formantGain: 3.0, room: 0.10, master: 1.0),
	(name: "electric_C_brostep",    perString: true,  drive: 45, sub: 0.6, comb: 0.35, formantGain: 4.5, room: 0.08, master: 1.0)
];

// ---- voice: one pluck on one steel string ----
buildVoice = { |v|
	SynthDef(("ev_" ++ v[\name]).asSymbol, { |out=16, freq=110, pan=0, force=0.7, pos=0.15, gate=1, release=0.035, glide=0.025, bend=0|
		var f0, f, env, noise, inp, c1, posE, sig, pick, subSig, follow;
		f0 = Lag.kr(freq, glide) * Lag.kr(bend, 0.04).midiratio;      // whammy = bend in semitones (control-rate)
		f = f0 * (1 + (0.004 * force * EnvGen.kr(Env.perc(0.001, 0.08, 1, -4))));
		env = EnvGen.ar(Env([0, 1, 0.5, 0], [0.0002, 0.0005, 0.0008], [2, -2, -4]));   // short pick
		noise = LPF.ar(WhiteNoise.ar, (10000 * (0.4 + (0.9 * force))).clip(800, 18000));
		inp = ((noise * 0.85) + 0.15) * env * force.linlin(0, 1, 0.15, 1.0);
		c1 = 6.91 / (5.5 * ((261.63 / f0) ** 0.4));                    // long steel sustain
		posE = ((0.6 * pos) + (0.4 * 0.12)).clip(0.03, 0.97);          // picked near the bridge
		sig = DWGPlucked2.ar(f, 1, gate, posE, c1, 8, inp, release, 1.0003, 0.6, 0.003);
		sig = LeakDC.ar(sig);
		pick = BHiPass4.ar(RLPF.ar(sig, 3200, 0.6), 60, 0.7);           // humbucker-ish pickup
		if(v[\perString]) { pick = amp.(pick, v[\drive]) };
		if(v[\sub] > 0) {                                               // clean sub under low notes (brostep weight)
			follow = Amplitude.kr(LPF.ar(sig, 400), 0.005, 0.35);
			subSig = SinOsc.ar(f) * follow * v[\sub] * 6 * (f < 220);
			pick = pick + subSig;
		};
		Out.ar(out, Pan2.ar(pick * 0.5, pan));
	});
};

// ---- shared FX: (amp) -> cab -> growl filter / wobble -> comb -> room -> limiter ----
buildFx = { |v|
	SynthDef(("efx_" ++ v[\name]).asSymbol, { |in=16, out=0, depth=0, w=0, lfoOn=0, lfoRate=2.5, lfoDepth=1|
		var x = In.ar(in, 2), ww, f1, f2, f3, form, wah, growl, combd;
		if(v[\perString].not) { x = amp.(x, v[\drive]) };
		x = cab.(x);
		// vowel position: manual w, or tempo-synced LFO (rounded triangle) when lfoOn
		ww = Select.kr(lfoOn, [Lag.kr(w, 0.03), (LFTri.kr(lfoRate, 3) * 0.5 + 0.5).pow(1.5) * lfoDepth]);
		f1 = IEnvGen.kr(Env([300, 500, 730, 530, 270], [1, 1, 1, 1]), ww * 4);   // u o a e i
		f2 = IEnvGen.kr(Env([870, 1000, 1090, 1840, 2290], [1, 1, 1, 1]), ww * 4);
		f3 = IEnvGen.kr(Env([2240, 2400, 2440, 2480, 3010], [1, 1, 1, 1]), ww * 4);
		form = (BBandPass.ar(x, f1, 0.25) * 1.0) + (BBandPass.ar(x, f2, 0.2) * 0.8) + (BBandPass.ar(x, f3, 0.18) * 0.5);
		wah = BBandPass.ar(x, (350 * (2 ** (ww * 2.6))).clip(200, 4000), 0.45);
		growl = ((form * v[\formantGain]) + (wah * 2.0)) * 0.6;
		if(v[\comb] > 0) {                                     // metallic comb that moves with the vowel
			combd = CombC.ar(growl, 0.02, (1 / (90 + (ww * 260))).clip(0.0005, 0.02), 0.06);
			growl = growl + (combd * v[\comb]);
		};
		x = (x * (1 - Lag.kr(depth, 0.05))) + (growl.tanh * Lag.kr(depth, 0.05));
		x = (x * (1 - v[\room])) + (JPverb.ar(x, 0.5, 0.5, 0.7, 0.707, 0.1, 2.0, 1.0, 1.0, 0.5, 500, 2000) * v[\room]);
		x = Limiter.ar(LeakDC.ar(x) * v[\master], 0.84, 0.01);
		Out.ar(out, x);
	});
};

// ---- the phrase ----
makeScore = { |v|
	var ev = List.new, id = 1000, active = Dictionary.new;
	var vdef = ("ev_" ++ v[\name]).asSymbol, fdef = ("efx_" ++ v[\name]).asSymbol;
	var pluck, mute, chug, fx, bendCurve;
	thisThread.randSeed = 909;
	pluck = { |t, str, midi, force=0.75, pos=0.15, pan=0|
		var nid;
		t = t + 0.003.rand2;
		if(active[str].notNil) { ev.add([t, ['/n_set', active[str], \release, 0.008, \gate, 0]]) };
		nid = id; id = id + 1; active[str] = nid;
		ev.add([t, ['/s_new', vdef, nid, 0, 1, \freq, midi.midicps, \force, (force * (1 + 0.06.rand2)).clip(0.05, 1),
			\pos, (pos + 0.02.rand2).clip(0.02, 0.98), \pan, pan]]);
		nid
	};
	mute = { |t, str, rel=0.035| if(active[str].notNil) { ev.add([t, ['/n_set', active[str], \release, rel, \gate, 0]]); active[str] = nil } };
	chug = { |t, str, midi| pluck.(t, str, midi, 0.85, 0.08, -0.1); mute.(t + 0.11, str, 0.03) };
	fx = { |t ... pairs| ev.add([t, ['/n_set', 900] ++ pairs]) };
	bendCurve = { |t0, nid, from, to, dur, steps=30|
		steps.do { |i| var k = i / (steps - 1); ev.add([t0 + (k * dur), ['/n_set', nid, \bend, from + ((to - from) * k.pow(1.6))]]) } };

	pluck.(0.2, 0, 39, 0.9, 0.12, 0.0);                                  // low E♭2
	mute.(1.35, 0);
	[1.5, 1.7, 1.9, 2.1].do { |t| chug.(t, 1, 39) };                     // chugs
	pluck.(2.3, 2, 43, 0.85, 0.12, -0.15); mute.(2.68, 2);               // G2
	pluck.(2.7, 3, 44, 0.85, 0.12, 0.15); mute.(3.08, 3);                // A♭2
	[3.1, 3.3].do { |t| chug.(t, 1, 39) };
	pluck.(3.5, 4, 48, 0.9, 0.12, -0.2); pluck.(3.51, 5, 55, 0.9, 0.12, 0.2);   // power chord C3 + G3
	mute.(4.6, 4); mute.(4.6, 5);
	pluck.(4.8, 6, 67, 0.8, 0.2, 0.25);                                  // lead
	pluck.(5.2, 6, 68, 0.8, 0.2, 0.25);
	{ var nid = pluck.(5.6, 6, 72, 0.95, 0.2, 0.25);
	  bendCurve.(6.2, nid, 0, -12, 0.6); bendCurve.(6.85, nid, -12, 0, 0.3, 15) }.value;   // dive bomb and back
	mute.(7.4, 6);
	[48, 50, 51, 55, 56].do { |m, i| pluck.(7.6 + (i * 0.035), 10 + i, m, 0.8, 0.18, -0.5 + (i * 0.25)) };   // strum
	(10..14).do { |s| mute.(9.4, s) };
	pluck.(9.8, 20, 43, 0.95, 0.12, 0.0);                                // G2 + manual growl
	fx.(9.85, \depth, 1, \w, 0);
	30.do { |i| var k = i / 29; fx.(9.9 + (k * 0.8), \w, k) };           // slow wah -> yoi
	15.do { |i| var k = i / 14; fx.(10.75 + (k * 0.4), \w, 1 - k) };
	2.do { |j| var t0 = 11.4 + (j * 0.5);                               // quick yoi flicks
		8.do { |i| var k = i / 7; fx.(t0 + (k * 0.12), \w, k) }; 8.do { |i| var k = i / 7; fx.(t0 + 0.13 + (k * 0.12), \w, 1 - k) } };
	mute.(12.75, 20); fx.(12.8, \depth, 0);
	pluck.(13.0, 21, 39, 0.95, 0.12, 0.0);                               // E♭2 + LFO wobble @150 BPM
	fx.(13.02, \depth, 1, \lfoOn, 1, \lfoRate, 2.5);                     // 1/4
	fx.(14.6, \lfoRate, 5.0);                                            // 1/8
	fx.(16.2, \lfoRate, 7.5);                                            // 1/8 triplet
	mute.(17.4, 21); fx.(17.45, \depth, 0, \lfoOn, 0, \w, 0.6);
	pluck.(17.8, 22, 44, 0.9, 0.12, -0.3); pluck.(17.815, 23, 51, 0.9, 0.12, 0.0); pluck.(17.83, 24, 56, 0.9, 0.12, 0.3);
	fx.(17.85, \depth, 0.3);

	ev.add([0.0, ['/d_recv', buildVoice.(v).asBytes]]);
	ev.add([0.0, ['/d_recv', buildFx.(v).asBytes]]);
	ev.add([0.0001, ['/g_new', 1, 0, 0]]);
	ev.add([0.0001, ['/g_new', 2, 3, 1]]);
	ev.add([0.0002, ['/s_new', fdef, 900, 0, 2, \in, 16, \out, 0]]);
	ev.add([22.0, ['/c_set', 0, 0]]);
	Score(ev.asArray.sort { |a, b| a[0] < b[0] })
};

queue = variants.copy;
next = {
	var v;
	if(queue.isEmpty) { "ALL DONE".postln; 0.exit } {
		v = queue.removeAt(0);
		makeScore.(v).recordNRT(nil, outDir ++ v[\name] ++ ".wav", headerFormat: "WAV", sampleFormat: "float",
			options: ServerOptions.new.numOutputBusChannels_(2).sampleRate_(48000).memSize_(65536),
			duration: 22.0, action: { ("done " ++ v[\name]).postln; next.() });
	}
};
next.();
)
