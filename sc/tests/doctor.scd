// Doctor check: sclang doctor.scd <out.wav>
// Prints DOCTOR_SC_VERSION, then DOCTOR_CLASSES_OK or DOCTOR_CLASS_MISSING <name> lines, then renders 1 s of
// one DWGPlucked2 pluck in NRT and prints DOCTOR_RENDER_DONE. Exits 1 without rendering if DWGPlucked2 is missing.
(
var names = [\DWGPlucked2, \JPverb, \BHiPass4, \BLowPass4, \BPeakEQ, \BBandPass, \DetectSilence, \RandID];
var missing = names.reject { |n| n.asClass.notNil }, def;
"DOCTOR_SC_VERSION %".format(Main.version).postln;
if(missing.isEmpty) { "DOCTOR_CLASSES_OK".postln } { missing.do { |n| "DOCTOR_CLASS_MISSING %".format(n).postln } };
if(\DWGPlucked2.asClass.isNil) { 1.exit } {
	// the UGen is looked up at runtime: a compile-time reference would be a parse error without sc3-plugins,
	// and sclang would then sit idle until the caller's timeout
	def = SynthDef(\doctorPluck, { |out = 0|
		var inp = WhiteNoise.ar * EnvGen.ar(Env.perc(0.0002, 0.0013));  // 1.5 ms excitation burst
		Out.ar(out, \DWGPlucked2.asClass.ar(\freq.kr(261.63), 1, 1, 0.15, 1, 8, inp) ! 2)  // control-rate freq
	});
	Score([[0, ['/d_recv', def.asBytes]], [0, ['/s_new', \doctorPluck, 1000, 0, 0]], [1, ['/c_set', 0, 0]]])
		.recordNRT(nil, thisProcess.argv[0], headerFormat: "WAV", sampleFormat: "float",
			options: ServerOptions.new.numOutputBusChannels_(2).sampleRate_(48000), duration: 1,
			action: { "DOCTOR_RENDER_DONE".postln; 0.exit });
};
)
