// Air Strings · electric voice reference (design-phase spike, rev 2)
// Defines ~asCommon (shared constants), ~asPresets (A/B/C), ~asAmp, ~asCab,
// ~asBuildVoiceDef.(name), ~asBuildFxDef.(name, variant). Loaded by render_jobs.scd.
// Sound = electric_audition.scd (what COBRA approved) with three structural changes:
//   1. whammy bend comes from a control bus (global, new plucks start bent),
//   2. the wobble LFO is beat-locked (rate changes land on the next beat, phase continuous),
//   3. manual vowel <-> LFO handover is a 30 ms crossfade instead of a hard switch.
(
~asCommon = (
	exc: (a: 0.0002, b: 0.0005, c: 0.0008, noise: 0.85, cutBase: 10000, cutLo: 0.4, cutForce: 0.9, cutMin: 800, cutMax: 18000, forceLo: 0.15),
	str: (tRef: 5.5, tExp: 0.4, c3: 8, mistune: 1.0003, mp: 0.6, gc: 0.003, posHome: 0.12, posPull: 0.4, tmDepth: 0.004, tmTime: 0.08, bendLag: 0.04),
	pickup: (lpf: 3200, rq: 0.6, hpf: 60),
	amp: (tight: 110, midHz: 800, midRq: 1.0, midDb: 6, preLpf: 6500, bias: 0.12, presHz: 1500, presRq: 1.0, presDb: 3, stage2: 3.5, outGain: 0.45),
	cab: (hpf: 75, peaks: [[110, 0.9, 4], [420, 1.2, -5], [2600, 1.0, 3]], lp1: 5200, lp2: 7500),
	growl: (f1: [300, 500, 730, 530, 270], f2: [870, 1000, 1090, 1840, 2290], f3: [2240, 2400, 2440, 2480, 3010],
		rq: [0.25, 0.2, 0.18], gains: [1.0, 0.8, 0.5], wahBase: 350, wahOct: 2.6, wahMin: 200, wahMax: 4000, wahRq: 0.45,
		wahGain: 2.0, mix: 0.6, makeup: 1.78, depthLag: 0.05, wLag: 0.03, onLag: 0.03, lfoPow: 1.5, combMinHz: 90, combRangeHz: 260, combDecay: 0.06),
	room: [0.5, 0.5, 0.7, 0.707, 0.1, 2.0, 1.0, 1.0, 0.5, 500, 2000],   // JPverb t60 damp size early modDepth modFreq low mid high lowcut highcut
	dyn: (floor: 0.15, ref: 0.85, exp: 2.5),   // pluck force -> amp drive; at force >= 0.85 the drive is the preset's (the approved tone), softer plucks clean up
	voiceOut: 0.5, sub: (lpf: 400, atk: 0.005, rel: 0.35, maxHz: 220, gain: 6),
	limit: 0.84, limitLook: 0.002,   // Limiter delays its output by 2 x lookahead: 2 ms -> 4 ms (10 ms would cost 20 ms)
	 bendBus: 100, voiceBus: 16,
	silence: (amp: 1e-5, time: 0.25)   // string signal below -100 dBFS for 0.25 s -> the voice frees itself
);

~asPresets = (
	electric_B_per_string: (perString: true,  drive: 30, sub: 0.0, comb: 0.0,  formantGain: 3.0, roomMix: 0.10, master: 0.39),
	electric_A_one_amp:    (perString: false, drive: 18, sub: 0.0, comb: 0.0,  formantGain: 3.0, roomMix: 0.10, master: 0.22),
	electric_C_brostep:    (perString: true,  drive: 45, sub: 0.6, comb: 0.35, formantGain: 4.5, roomMix: 0.08, master: 0.34)
);

~asAmp = { |sig, drive|
	var a = ~asCommon[\amp], x;
	x = BHiPass4.ar(sig, a[\tight], 0.7);
	x = BPeakEQ.ar(x, a[\midHz], a[\midRq], a[\midDb]);
	x = LPF.ar(x, a[\preLpf]);
	x = (x * drive + a[\bias]).tanh - a[\bias].tanh;
	x = LeakDC.ar(x);
	x = BPeakEQ.ar(x, a[\presHz], a[\presRq], a[\presDb]);
	x = (x * a[\stage2]).tanh;
	LeakDC.ar(x) * a[\outGain]
};

~asCab = { |x|
	var c = ~asCommon[\cab];
	x = BHiPass4.ar(x, c[\hpf], 0.7);
	c[\peaks].do { |pk| x = BPeakEQ.ar(x, pk[0], pk[1], pk[2]) };
	x = BLowPass4.ar(x, c[\lp1], 0.7);
	BLowPass4.ar(x, c[\lp2], 0.7)
};

~asBuildVoiceDef = { |name|
	var p = ~asPresets[name.asSymbol], c = ~asCommon;
	SynthDef(("as_voice_" ++ name).asSymbol, { |out=16, freq=110, pan=0, force=0.7, pos=0.15, gate=1, release=0.035, glide=0.025, bendBus=100|
		var e = c[\exc], s = c[\str], seed = \seed.ir(-1), rid = \rid.ir(0);
		var f0, f, env, noise, inp, c1, posE, sig, pick, follow, subSig, driveEff, d = c[\dyn];
		RandID.ir(rid);
		RandSeed.ir(seed >= 0, seed.max(0));
		// control-rate only: DWGPlucked2's freq must never be audio-rate
		f0 = Lag.kr(freq, glide) * Lag.kr(In.kr(bendBus), s[\bendLag]).midiratio;
		f = f0 * (1 + (s[\tmDepth] * force * EnvGen.kr(Env.perc(0.001, s[\tmTime], 1, -4))));
		env = EnvGen.ar(Env([0, 1, 0.5, 0], [e[\a], e[\b], e[\c]], [2, -2, -4]));
		noise = LPF.ar(WhiteNoise.ar, (e[\cutBase] * (e[\cutLo] + (e[\cutForce] * force))).clip(e[\cutMin], e[\cutMax]));
		inp = ((noise * e[\noise]) + (1 - e[\noise])) * env * force.linlin(0, 1, e[\forceLo], 1.0);
		c1 = 6.91 / (s[\tRef] * ((261.63 / f0) ** s[\tExp]));
		posE = (((1 - s[\posPull]) * pos) + (s[\posPull] * s[\posHome])).clip(0.03, 0.97);
		sig = DWGPlucked2.ar(f, 1, gate, posE, c1, s[\c3], inp, release, s[\mistune], s[\mp], s[\gc]);
		sig = LeakDC.ar(sig);
		DetectSilence.ar(sig, c[\silence][\amp], c[\silence][\time], doneAction: 2);   // excited voices never end on their own while gate = 1
		pick = BHiPass4.ar(RLPF.ar(sig, c[\pickup][\lpf], c[\pickup][\rq]), c[\pickup][\hpf], 0.7);
		driveEff = p[\drive] * (((d[\floor] + ((1 - d[\floor]) * force)) / (d[\floor] + ((1 - d[\floor]) * d[\ref]))) ** d[\exp]).min(1);
		if(p[\perString]) { pick = ~asAmp.(pick, driveEff) };
		if(p[\sub] > 0) {
			follow = Amplitude.kr(LPF.ar(sig, c[\sub][\lpf]), c[\sub][\atk], c[\sub][\rel]);
			subSig = SinOsc.ar(f) * follow * p[\sub] * c[\sub][\gain] * (f < c[\sub][\maxHz]);
			pick = pick + subSig;
		};
		// mute / choke gate AFTER the amp: the amp's gain would otherwise stretch the string's damping (8 dB drop in 60 ms instead of 40)
		pick = pick * EnvGen.ar(Env([1, 1, 0], [0, 1], -4, releaseNode: 1), gate, timeScale: release);
		Out.ar(out, Pan2.ar(pick * c[\voiceOut], pan));
	});
};

// variant: \full | \dry (no room) | \raw (no room, no limiter) | \nolim (room, no limiter) | \debug (full + [w_eff, beat] on channels 2-3)
~asBuildFxDef = { |name, variant=\full|
	var p = ~asPresets[name.asSymbol], c = ~asCommon, g = ~asCommon[\growl];
	SynthDef(("as_fx_" ++ name ++ "_" ++ variant).asSymbol, { |in=16, out=0, depth=0, w=0, lfoOn=0, div=1, bpm=150, lfoDepth=1, master=1, roomMix=0.1, dbgOut=2|
		var x = In.ar(in, 2), beat, wrap, divL, ph, lfo, onL, wMan, ww, f1, f2, f3, form, wah, growl, combd, dep;
		if(p[\perString].not) { x = ~asAmp.(x, p[\drive]) };
		x = ~asCab.(x);
		// beat clock: fraction of the current beat; wraps once per beat
		beat = Phasor.kr(0, bpm.clip(40, 300) / 60 * ControlDur.ir, 0, 1);
		wrap = beat < Delay1.kr(beat);
		divL = Latch.kr(div.clip(1, 4).round, wrap + Impulse.kr(0));       // rate changes land on the next beat
		ph = (beat * divL) % 1;
		lfo = (1 - ((2 * ph) - 1).abs).pow(g[\lfoPow]) * lfoDepth;          // 0 at every beat/sub-beat boundary
		onL = Lag.kr(lfoOn, g[\onLag]);
		wMan = Lag.kr(w, g[\wLag]);
		ww = (wMan * (1 - onL)) + (lfo * onL);
		f1 = IEnvGen.kr(Env(g[\f1], [1, 1, 1, 1]), ww * 4);
		f2 = IEnvGen.kr(Env(g[\f2], [1, 1, 1, 1]), ww * 4);
		f3 = IEnvGen.kr(Env(g[\f3], [1, 1, 1, 1]), ww * 4);
		form = (BBandPass.ar(x, f1, g[\rq][0]) * g[\gains][0]) + (BBandPass.ar(x, f2, g[\rq][1]) * g[\gains][1]) + (BBandPass.ar(x, f3, g[\rq][2]) * g[\gains][2]);
		wah = BBandPass.ar(x, (g[\wahBase] * (2 ** (ww * g[\wahOct]))).clip(g[\wahMin], g[\wahMax]), g[\wahRq]);
		growl = ((form * p[\formantGain]) + (wah * g[\wahGain])) * g[\mix];
		if(p[\comb] > 0) {
			combd = CombC.ar(growl, 0.02, (1 / (g[\combMinHz] + (ww * g[\combRangeHz]))).clip(0.0005, 0.02), g[\combDecay]);
			growl = growl + (combd * p[\comb]);
		};
		dep = Lag.kr(depth, g[\depthLag]);
		x = (x * (1 - dep)) + (growl.tanh * g[\makeup] * dep);   // makeup +5 dB: engaging the growl keeps the level (was -5 LU)
		if((variant != \dry) and: { variant != \raw }) {
			x = (x * (1 - roomMix)) + (JPverb.ar(x, *c[\room]) * roomMix);
		};
		x = LeakDC.ar(x) * master;
		if((variant != \raw) and: { variant != \nolim }) { x = Limiter.ar(x, c[\limit], c[\limitLook]) };
		Out.ar(out, x);
		if(variant == \debug) { Out.ar(dbgOut, K2A.ar([ww, beat])) };
	});
};
"AS_ELECTRIC_LOADED".postln;
)
