// Air Strings SynthDef builders, ported from reference/sc_spike/electric_reference.scd.
// Needs config.scd and presets.scd loaded first. Used by the live engine and the NRT renderer alike.
//   ~asAmp.(sig, drive), ~asCab.(sig)
//   ~asBuildVoiceDef.(name) -> SynthDef \as_voice_<name>
//   ~asBuildFxDef.(name, variant) -> SynthDef \as_fx_<name>_<variant>
(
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

// One synth per pluck: string -> pickup -> its own amp (B, C) -> gate -> pan.
~asBuildVoiceDef = { |name|
	var p = ~asPresets[name.asSymbol], c = ~asCommon;
	SynthDef(("as_voice_" ++ name).asSymbol, { |freq=110, pan=0, force=0.7, pos=0.15, gate=1|
		var out = \out.kr(~asNrtVoiceBus), release = \release.kr(~asMuteRelease), glide = \glide.kr(~asRetuneGlide);
		var bendBus = \bendBus.kr(~asNrtBendBus);
		var e = c[\exc], s = c[\str], seed = \seed.ir(-1), rid = \rid.ir(0);
		var f0, f, env, noise, inp, c1, posE, sig, pick, follow, subSig, driveEff, d = c[\dyn];
		RandID.ir(rid);
		RandSeed.ir(seed >= 0, seed.max(0));
		// control-rate only: DWGPlucked2's freq must never be audio-rate
		f0 = Lag.kr(freq, glide) * Lag.kr(In.kr(bendBus), ~asBendLag).midiratio;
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
		// mute / choke gate AFTER the amp: the amp's gain would otherwise stretch the string's damping (DEC-18)
		pick = pick * EnvGen.ar(Env([1, 1, 0], [0, 1], -4, releaseNode: 1), gate, timeScale: release);
		Out.ar(out, Pan2.ar(pick * c[\voiceOut], pan));
	});
};

// One FX synth: (amp for A) -> cab -> growl/wobble -> room -> limiter.
// variant: \full | \dry (no room) | \raw (no room, no limiter) | \nolim (room, no limiter) | \debug (full + [w_eff, beat] on dbgOut)
~asBuildFxDef = { |name, variant=\full|
	var p = ~asPresets[name.asSymbol], c = ~asCommon, g = ~asCommon[\growl];
	var rmsWindow = (~asServer[\sampleRate] / ~asLevelReplyHz).asInteger;   // one /as/level period of samples
	variant = variant.asSymbol;
	SynthDef(("as_fx_" ++ name ++ "_" ++ variant).asSymbol, { |out=0, depth=0, w=0, lfoOn=0, div=1, lfoDepth=1, master=1, dbgOut=2, gate=1|
		var in = \in.kr(~asNrtVoiceBus), bpm = \bpm.kr(~asTempoBpm), roomMix = \roomMix.kr(p[\roomMix]);
		var bendBus = \bendBus.kr(~asNrtBendBus), replyRate = \replyRate.kr(0), levelRate = \levelRate.kr(0);
		var x = In.ar(in, 2), beat, wrap, divL, ph, lfo, onL, wMan, ww, f1, f2, f3, form, wah, growl, combd, dep;
		if(p[\perString].not) { x = ~asAmp.(x, p[\drive]) };
		x = ~asCab.(x);
		// beat clock: fraction of the current beat; wraps once per beat (DEC-14)
		beat = Phasor.kr(0, bpm.clip(~asTempoRange[0], ~asTempoRange[1]) / 60 * ControlDur.ir, 0, 1);
		wrap = beat < Delay1.kr(beat);
		divL = Latch.kr(div.clip(~asDivRange[0], ~asDivRange[1]).round, wrap + Impulse.kr(0));   // rate changes land on the next beat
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
		x = (x * (1 - dep)) + (growl.tanh * g[\makeup] * dep);   // makeup +5 dB: engaging the growl keeps the level (DEC-17)
		if((variant != \dry) and: { variant != \raw }) {
			x = (x * (1 - roomMix)) + (JPverb.ar(x, *c[\room]) * roomMix);
		};
		x = LeakDC.ar(x) * master;
		if((variant != \raw) and: { variant != \nolim }) { x = Limiter.ar(x, c[\limit], c[\limitLook]) };
		// preset swap: fades in at start, fades out and frees itself when gate drops
		x = x * EnvGen.ar(Env.asr(~asFxFade, 1, ~asFxFade), gate, doneAction: 2);
		Out.ar(out, x);
		if(variant == \debug) { Out.ar(dbgOut, K2A.ar([ww, beat])) };
		// rate 0 = off (Impulse.kr(0) still fires once at start, hence the guard)
		SendReply.kr(Impulse.kr(replyRate) * (replyRate > 0), '/as_fx', [ww, dep, In.kr(bendBus), beat]);
		SendReply.kr(Impulse.kr(levelRate) * (levelRate > 0), '/as_level', A2K.kr(RunningSum.rms(x, rmsWindow)));
	});
};
)
