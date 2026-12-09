// Render one phrase in NRT with the live engine's builders:
//   sclang render_phrase.scd <preset> <variant> <phrase.json> <out.wav> [seed]
// seed >= 0: deterministic (seed = base + 1000 * id + n per pluck, humanise seeded the same way); -1 (default) = unseeded.
// Semantics as reference/sc_spike/render_jobs.scd and the live voice manager (PRD P1-R04/R05).
// Prints RENDER_DONE <out> and exits 0, or RENDER_FAILED <reason> and exits 1.
(
var engine = thisProcess.nowExecutingPath.dirname +/+ "../engine";
var argv = thisProcess.argv, fail;
fail = { |why| "RENDER_FAILED %".format(why).postln; 1.exit };
if(argv.size < 4) { fail.("usage: preset variant phrase.json out.wav [seed]") } {
	["config.scd", "presets.scd", "synthdefs.scd"].do { |f| (engine +/+ f).load };
	try {
		var preset = argv[0], variant = argv[1].asSymbol, phrasePath = argv[2], outPath = argv[3];
		var seedBase = (argv[4] ? "-1").asInteger;
		var p = ~asPresets[preset.asSymbol] ?? { Error("unknown preset " ++ preset).throw };
		var phr = File.readAllString(phrasePath).parseJSON;
		var vdef = ~asBuildVoiceDef.(preset), fdef = ~asBuildFxDef.(preset, variant);
		var dur = phr["duration"].asFloat, fx = ~asNrtFxNode;
		var ev = List.new, nextId = 1000, live = Dictionary.new, midi = Dictionary.new, pan = Dictionary.new, count = Dictionary.new;
		var nch = if(variant == \debug) { 4 } { 2 };
		ev.add([0.0, ['/d_recv', vdef.asBytes]]);
		ev.add([0.0, ['/d_recv', fdef.asBytes]]);
		ev.add([0.0001, ['/g_new', 1, 0, 0]]);
		ev.add([0.0001, ['/g_new', 2, 3, 1]]);
		ev.add([0.0002, ['/c_set', ~asNrtBendBus, 0]]);
		ev.add([0.0002, ['/s_new', fdef.name, fx, 0, 2, \in, ~asNrtVoiceBus, \out, 0, \master, p[\master], \roomMix, p[\roomMix],
			\bpm, ~asTempoBpm, \bendBus, ~asNrtBendBus, \dbgOut, 2]]);
		phr["events"].do { |e|
			var t = e["t"].asFloat + 0.001, op = e["op"].asString, s = e["string"] !? { |v| v.asInteger };
			switch(op,
				"new", { midi[s] = e["midi"].asFloat; pan[s] = e["pan"].asFloat },
				"tune", { midi[s] = e["midi"].asFloat; if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \freq, midi[s].midicps]]) } },
				"pan", { pan[s] = e["pan"].asFloat; if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \pan, pan[s]]]) } },
				"pluck", {
					var n = count[s] ? 0, force, pos, seed, nid;
					count[s] = n + 1;
					seed = if(seedBase >= 0) { seedBase + (~asSeedStride * s) + n } { -1 };
					if(seed >= 0) { thisThread.randSeed = seed };
					force = (e["force"].asFloat * (1 + ~asHumanForce.rand2)).clip(~asForceClip[0], ~asForceClip[1]);
					pos = (e["pos"].asFloat + ~asHumanPos.rand2).clip(~asPosClip[0], ~asPosClip[1]);
					if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, ~asChokeRelease, \gate, 0]]) };
					nid = nextId; nextId = nextId + 1; live[s] = nid;
					ev.add([t, ['/s_new', vdef.name, nid, 0, 1, \out, ~asNrtVoiceBus, \freq, midi[s].midicps, \pan, pan[s],
						\force, force, \pos, pos, \bendBus, ~asNrtBendBus, \seed, seed, \rid, s % ~asRidCount]]);
				},
				"mute", { if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, e["release"].asFloat, \gate, 0]]); live[s] = nil } },
				"free", { if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, ~asChokeRelease, \gate, 0]]); live[s] = nil } },
				"bend", { ev.add([t, ['/c_set', ~asNrtBendBus, e["st"].asFloat]]) },
				"growl", { ev.add([t, ['/n_set', fx, \depth, e["depth"].asFloat, \w, e["w"].asFloat]]) },
				"wobble", { ev.add([t, ['/n_set', fx, \lfoOn, e["on"].asInteger, \div, e["div"].asInteger]]) },
				"tempo", { ev.add([t, ['/n_set', fx, \bpm, e["bpm"].asFloat]]) },
				{ Error("unknown op " ++ op).throw }
			);
		};
		ev.add([dur, ['/c_set', 0, 0]]);
		Score(ev.asArray.sort { |a, b| a[0] <= b[0] }).recordNRT(nil, outPath, headerFormat: "WAV", sampleFormat: "float",
			options: ServerOptions.new.numOutputBusChannels_(nch).numInputBusChannels_(2)
				.sampleRate_(~asServer[\sampleRate]).memSize_(~asServer[\memSize]),
			duration: dur, action: { "RENDER_DONE %".format(outPath).postln; 0.exit });
	} { |err| fail.(err.errorString) };
};
)
