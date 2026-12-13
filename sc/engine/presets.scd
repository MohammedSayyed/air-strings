// Air Strings sound values (Appendix C.5), ported unchanged from reference/sc_spike/electric_reference.scd.
// ~asCommon: constants shared by every preset. ~asPresets: B (default), A, C.
// Bus numbers and the bend lag moved to config.scd.
(
~asCommon = (
	exc: (a: 0.0002, b: 0.0005, c: 0.0008, noise: 0.85, cutBase: 10000, cutLo: 0.4, cutForce: 0.9, cutMin: 800, cutMax: 18000, forceLo: 0.15),
	str: (tRef: 5.5, tExp: 0.4, c3: 8, mistune: 1.0003, mp: 0.6, gc: 0.003, posHome: 0.12, posPull: 0.4, tmDepth: 0.004, tmTime: 0.08),
	pickup: (lpf: 3200, rq: 0.6, hpf: 60),
	amp: (tight: 110, midHz: 800, midRq: 1.0, midDb: 6, preLpf: 6500, bias: 0.12, presHz: 1500, presRq: 1.0, presDb: 3, stage2: 3.5, outGain: 0.45),
	cab: (hpf: 75, peaks: [[110, 0.9, 4], [420, 1.2, -5], [2600, 1.0, 3]], lp1: 5200, lp2: 7500),
	growl: (f1: [300, 500, 730, 530, 270], f2: [870, 1000, 1090, 1840, 2290], f3: [2240, 2400, 2440, 2480, 3010],
		rq: [0.25, 0.2, 0.18], gains: [1.0, 0.8, 0.5], wahBase: 350, wahOct: 2.6, wahMin: 200, wahMax: 4000, wahRq: 0.45,
		wahGain: 2.0, mix: 0.6, makeup: 1.78, depthLag: 0.05, wLag: 0.03, onLag: 0.03, lfoPow: 1.5, combMinHz: 90, combRangeHz: 260, combDecay: 0.06),
	room: [0.5, 0.5, 0.7, 0.707, 0.1, 2.0, 1.0, 1.0, 0.5, 500, 2000],   // JPverb t60 damp size early modDepth modFreq low mid high lowcut highcut
	dyn: (floor: 0.15, ref: 0.85, exp: 2.5),   // pluck force -> amp drive (DEC-16); at force >= 0.85 the drive is the preset's
	voiceOut: 0.5, sub: (lpf: 400, atk: 0.005, rel: 0.35, maxHz: 220, gain: 6),
	limit: 0.84, limitLook: 0.002,   // Limiter delays its output by 2 x lookahead: 2 ms -> 4 ms (DEC-19)
	silence: (amp: 1e-5, time: 0.25)   // string below -100 dBFS for 0.25 s -> the voice frees itself (DEC-20)
);

~asPresets = (
	electric_B_per_string: (perString: true,  drive: 30, sub: 0.0, comb: 0.0,  formantGain: 3.0, roomMix: 0.10, master: 0.39),
	electric_A_one_amp:    (perString: false, drive: 18, sub: 0.0, comb: 0.0,  formantGain: 3.0, roomMix: 0.10, master: 0.22),
	electric_C_brostep:    (perString: true,  drive: 45, sub: 0.6, comb: 0.35, formantGain: 4.5, roomMix: 0.08, master: 0.34)
);
)
