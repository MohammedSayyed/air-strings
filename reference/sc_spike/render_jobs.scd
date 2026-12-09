// Render a list of NRT jobs: sclang render_jobs.scd <jobs.json>
// jobs.json = [{"preset": str, "variant": "full|dry|raw|debug", "phrase": path, "out": path, "seed": int (-1 = unseeded), "master": float?}, ...]
// Same pluck / choke / mute / tune semantics as the live voice manager (Phase 1 P1-R04/R05).
(
var here = thisProcess.nowExecutingPath.dirname;
var jobs, renderJob, queue, next;
(here +/+ "electric_reference.scd").load;
jobs = File.readAllString(thisProcess.argv[0]).parseJSON;

renderJob = { |job, done|
	var preset = job["preset"].asString, variant = job["variant"].asString.asSymbol;
	var phr = File.readAllString(job["phrase"].asString).parseJSON;
	var p = ~asPresets[preset.asSymbol], c = ~asCommon;
	var dynSet = (job["dynExp"] !? { |v| ~asCommon[\dyn][\exp] = v.asFloat });
	var vdef = ~asBuildVoiceDef.(preset), fdef = ~asBuildFxDef.(preset, variant);
	var seedBase = job["seed"].asInteger, dur = phr["duration"].asFloat;
	var master = (job["master"] ? p[\master]).asFloat;
	var ev = List.new, nextId = 1000, live = Dictionary.new, midi = Dictionary.new, pan = Dictionary.new, count = Dictionary.new;
	var nch = if(variant == \debug) { 4 } { 2 }, t0;
	ev.add([0.0, ['/d_recv', vdef.asBytes]]);
	ev.add([0.0, ['/d_recv', fdef.asBytes]]);
	ev.add([0.0001, ['/g_new', 1, 0, 0]]);
	ev.add([0.0001, ['/g_new', 2, 3, 1]]);
	ev.add([0.0002, ['/c_set', c[\bendBus], 0]]);
	ev.add([0.0002, ['/s_new', fdef.name, 900, 0, 2, \in, c[\voiceBus], \out, 0, \master, master, \roomMix, p[\roomMix], \dbgOut, 2]]);
	phr["events"].do { |e|
		var t = e["t"].asFloat + 0.001, op = e["op"].asString, s = e["string"] !? { |v| v.asInteger };
		switch(op,
			"new", { midi[s] = e["midi"].asFloat; pan[s] = e["pan"].asFloat },
			"tune", { midi[s] = e["midi"].asFloat; if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \freq, midi[s].midicps]]) } },
			"pan", { pan[s] = e["pan"].asFloat; if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \pan, pan[s]]]) } },
			"pluck", {
				var n = count[s] ? 0, force, pos, seed, nid;
				count[s] = n + 1;
				if(seedBase >= 0) { thisThread.randSeed = seedBase + (1000 * s) + n };
				force = (e["force"].asFloat * (1 + 0.06.rand2)).clip(0.05, 1);
				pos = (e["pos"].asFloat + 0.02.rand2).clip(0.02, 0.98);
				seed = if(seedBase >= 0) { seedBase + (1000 * s) + n } { -1 };
				if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, 0.008, \gate, 0]]) };
				nid = nextId; nextId = nextId + 1; live[s] = nid;
				ev.add([t, ['/s_new', vdef.name, nid, 0, 1, \out, c[\voiceBus], \freq, midi[s].midicps, \pan, pan[s],
					\force, force, \pos, pos, \bendBus, c[\bendBus], \seed, seed, \rid, s % 64]]);
			},
			"mute", { if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, e["release"].asFloat, \gate, 0]]); live[s] = nil } },
			"free", { if(live[s].notNil) { ev.add([t, ['/n_set', live[s], \release, 0.008, \gate, 0]]); live[s] = nil } },
			"bend", { ev.add([t, ['/c_set', c[\bendBus], e["st"].asFloat]]) },
			"growl", { ev.add([t, ['/n_set', 900, \depth, e["depth"].asFloat, \w, e["w"].asFloat]]) },
			"wobble", { ev.add([t, ['/n_set', 900, \lfoOn, e["on"].asInteger, \div, e["div"].asInteger]]) },
			"tempo", { ev.add([t, ['/n_set', 900, \bpm, e["bpm"].asFloat]]) }
		);
	};
	ev.add([dur, ['/c_set', 0, 0]]);
	t0 = Main.elapsedTime;
	Score(ev.asArray.sort { |a, b| a[0] <= b[0] }).recordNRT(nil, job["out"].asString, headerFormat: "WAV", sampleFormat: "float",
		options: ServerOptions.new.numOutputBusChannels_(nch).numInputBusChannels_(2).sampleRate_(48000).memSize_(65536),
		duration: dur, action: { "JOB_DONE % % %".format(job["out"], Main.elapsedTime - t0, dur).postln; done.() });
};

queue = jobs.asArray.copy;
next = { if(queue.isEmpty) { "ALL_JOBS_DONE".postln; 0.exit } { renderJob.(queue.removeAt(0), next) } };
next.();
)
