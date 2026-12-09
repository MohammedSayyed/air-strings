(
var here = thisProcess.nowExecutingPath.dirname;
(here +/+ "electric_reference.scd").load;
s = Server.default;
s.options.sampleRate = 48000; s.options.blockSize = 64; s.options.memSize = 65536; s.options.numOutputBusChannels = 2; s.options.numInputBusChannels = 0;
s.waitForBoot {
	var c = ~asCommon, scale = (39..92).select { |m| [0, 2, 3, 7, 8].includes(m % 12) };
	fork {
		["electric_B_per_string", "electric_A_one_amp", "electric_C_brostep"].do { |name|
			var vdef = ~asBuildVoiceDef.(name).add, fdef = ~asBuildFxDef.(name, \full).add, p = ~asPresets[name.asSymbol], fx, born = Dictionary.new, a = List.new, pk = List.new;
			s.sync; s.sendMsg('/c_set', c[\bendBus], 0);
			fx = Synth.tail(s, fdef.name, [\in, c[\voiceBus], \out, 0, \master, p[\master], \roomMix, p[\roomMix]]);
			1.wait;
			[39, 48, 60, 72, 84, 92].do { |m|
				var syn = Synth.head(s, vdef.name, [\out, c[\voiceBus], \freq, m.midicps, \force, 0.95, \pos, 0.12, \bendBus, c[\bendBus]]);
				var t0 = Main.elapsedTime;
				syn.onFree { "LIFETIME % midi % %s".format(name, m, (Main.elapsedTime - t0).round(0.1)).postln };
			};
			24.do { |i| Synth.head(s, vdef.name, [\out, c[\voiceBus], \freq, scale[i % scale.size].midicps, \force, 0.8, \pos, 0.15, \bendBus, c[\bendBus]]); 0.02.wait };
			1.wait; 16.do { 0.25.wait; a.add(s.avgCPU); pk.add(s.peakCPU) };
			"CPU % 30_voices avg % peak %".format(name, a.mean.round(0.01), pk.maxItem.round(0.01)).postln;
			24.do { |k| 1.wait; if(s.numSynths <= 1) { "ALL_FREE % after ~%s".format(name, k + 6).postln } };
			"REMAINING % %".format(name, s.numSynths - 1).postln;
			s.freeAll; 1.wait;
		};
		"LIVE_DONE".postln; s.quit; 1.wait; 0.exit;
	};
};
)
