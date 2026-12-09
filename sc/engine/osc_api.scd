// Air Strings OSC API, protocol v1 (Appendix B, normative). Needs voices.scd and main.scd's ~asReply (NetAddr).
// Every argument is checked: numbers may arrive as int or float; a missing, non-numeric, NaN or Inf argument is
// rejected with /as/error "<address>: <reason>" and never reaches the server. Floats are clamped to Appendix B's ranges.
// The test API (/as/test/*) exists only when ~asTest is true (env AS_TEST=1).
(
~asError = { |address, why| ~asReply.sendMsg('/as/error', "% %".format(address, why)) };

~asIsNum = { |v| v.isKindOf(SimpleNumber) and: { v.isNaN.not } and: { v.abs < inf } };

// spec: array of \i (integer), \f (float), \s (string); a trailing nil-able spec entry is written as [\f, default]
~asParse = { |address, args, spec|
	var out = Array.new(spec.size), bad;
	spec.do { |kind, i|
		var v = args[i], dflt = nil;
		if(kind.isArray) { dflt = kind[1]; kind = kind[0] };
		if(v.isNil and: { dflt.notNil }) { v = dflt };
		if(bad.isNil) {
			case
			{ v.isNil } { bad = "missing argument %".format(i + 1) }
			{ kind == \s } { if(v.isString or: { v.isKindOf(Symbol) }) { out.add(v.asString) } { bad = "argument % must be a string".format(i + 1) } }
			{ ~asIsNum.(v).not } { bad = "argument % is not a finite number: %".format(i + 1, v) }
			{ kind == \i } { out.add(v.asInteger) }
			{ true } { out.add(v.asFloat) };
		};
	};
	if(bad.notNil) { ~asError.(address, bad); nil } { out };
};

~asClip = { |v, range| v.clip(range[0], range[1]) };

// DEC-23: TD sends every message in a bundle stamped with its send time + OSC_LATENCY_MS. Whatever fn sends the
// server goes out in one bundle with that same stamp, so the server plays it at that time, to the sample, however
// long the command took to get there (up to the latency). Plain messages, and bundles that arrive past their stamp,
// play at once. ~asLat (s from now) and ~asAtTime (the stamp) are set while fn runs, for code that sends on its own.
~asAt = { |time, fn|
	var lat = time - thisThread.seconds;   // thisThread.seconds: when this message arrived
	if(lat <= 0) { fn.value } {
		~asLat = lat;
		~asAtTime = time;
		protect { Server.default.makeBundle(lat, fn) } { ~asLat = nil; ~asAtTime = nil };
	};
};

// one OSCdef per address; fn gets the parsed args. Appendix B is localhost only, but sclang listens on every
// interface: only 127.0.0.1 (any port) may drive the engine, so nothing on the LAN can play it or use /as/test/*.
~asLocal = NetAddr("127.0.0.1", nil);
~asOn = { |address, spec, fn|
	OSCdef(("as" ++ address).asSymbol, { |msg, time|
		~asParse.(address, msg[1..], spec) !? { |a| ~asAt.(time, { fn.valueArray(a) }) };
	}, address, srcID: ~asLocal);
};

// fn only for a string id TD has registered with /as/string/new
~asOnString = { |address, spec, fn|
	~asOn.(address, spec, { |id ...rest|
		if(~asStrings[id].isNil) { ~asError.(address, "unknown id %".format(id)) } { fn.valueArray([id] ++ rest) };
	});
};

~asOn.('/as/hello', [\i], { |proto|
	if(proto != ~asProtocolVersion) { ~asError.('/as/hello', "protocol mismatch: TD %, engine %".format(proto, ~asProtocolVersion)) };
	~asSendReady.();
});
~asOn.('/as/preset', [\s], { |name|
	if(~asPresetNames.includes(name.asSymbol)) { ~asSetPreset.(name) } { ~asError.('/as/preset', "unknown preset %".format(name)) };
});
~asOn.('/as/string/new', [\i, \f, \f, \f], { |id, midi, pan, length|
	if(id < 1) { ~asError.('/as/string/new', "id must be positive: %".format(id)) } {
		~asNew.(id, ~asClip.(midi, ~asMidiRange), ~asClip.(pan, ~asPanRange));
	};
});
~asOnString.('/as/string/tune', [\i, \f], { |id, midi| ~asTune.(id, ~asClip.(midi, ~asMidiRange)) });
~asOnString.('/as/string/pan', [\i, \f], { |id, pan| ~asPan.(id, ~asClip.(pan, ~asPanRange)) });
~asOnString.('/as/string/pluck', [\i, \f, \f], { |id, pos, force|
	~asPluck.(id, ~asClip.(pos, ~asPosRange), ~asClip.(force, ~asForceRange));
});
~asOnString.('/as/string/mute', [\i, [\f, ~asMuteRelease]], { |id, release|
	~asMute.(id, ~asClip.(release, ~asMuteReleaseRange));
});
~asOnString.('/as/string/free', [\i], { |id| ~asFree.(id) });
~asOn.('/as/all/mute', [], { ~asAllMute.() });
~asOn.('/as/all/free', [], { ~asAllFree.() });
~asOn.('/as/bend', [\f], { |st| ~asBend.(~asClip.(st, ~asBendRange)) });
~asOn.('/as/growl', [\f, \f], { |depth, w| ~asGrowl.(~asClip.(depth, ~asDepthRange), ~asClip.(w, ~asWRange)) });
~asOn.('/as/wobble', [\i, \i], { |on, div| ~asWobble.(on.clip(0, 1), ~asClip.(div, ~asDivRange)) });
~asOn.('/as/tempo', [\f], { |bpm| ~asTempo.(~asClip.(bpm, ~asTempoRange)) });
~asOn.('/as/param', [\s, \f], { |key, value|
	var range = ~asParamRanges[key.asSymbol];
	if(range.isNil) { ~asError.('/as/param', "unknown key %".format(key)) } { ~asParam.(key.asSymbol, ~asClip.(value, range)) };
});
~asOn.('/as/ping', [\i], { |seq| ~asReply.sendMsg('/as/pong', seq) });
~asOn.('/as/stats?', [], { ~asReply.sendMsg('/as/stats', *~asStats.()) });

// server -> TD forwarders; only the current FX synth reports (a fading old one is ignored)
OSCdef(\asFxState, { |msg|
	if(~asFx.notNil and: { msg[1] == ~asFx.nodeID }) { ~asReply.sendMsg('/as/fx_state', *msg[3..6]) };
}, '/as_fx', Server.default.addr);
OSCdef(\asLevel, { |msg|
	if(~asFx.notNil and: { msg[1] == ~asFx.nodeID }) { ~asReply.sendMsg('/as/level', *msg[3..4]) };
}, '/as_level', Server.default.addr);

if(~asTest) {
	// tells a test that a non-local message reached sclang at all (some Macs filter them before sclang sees them)
	// and, while /as/test/timing is on, when each command reached sclang: ms after its bundle's timetag (negative =
	// early; a plain message has no timetag and logs ~0)
	~asTimingLog = false;
	thisProcess.addOSCRecvFunc({ |msg, time, addr|
		if(msg[0].asString.beginsWith("/as/")) {
			if(addr.ip != "127.0.0.1") { "AS_REMOTE_MSG % %".format(addr.ip, msg[0]).postln };
			if(~asTimingLog) { "AS_RX % %".format(msg[0], ((Main.elapsedTime - time) * 1000).round(0.01)).postln };
		};
	});
	~asOn.('/as/test/timing', [\i], { |on| ~asTimingLog = on > 0 });
	// stamped: starts at the stamp, so sample 0 is that time (AS_REC_LATE if the file was not ready by then)
	~asOn.('/as/test/record', [\s], { |path|
		var at = ~asAtTime;
		fork {
			var s = Server.default;
			s.recHeaderFormat = "wav"; s.recSampleFormat = "float"; s.recChannels = 2;
			~asRecPath = path;
			s.prepareForRecord(path);
			s.sync;
			if(at.isNil) { s.record } {
				if(at < thisThread.seconds) { "AS_REC_LATE % ms".format(((thisThread.seconds - at) * 1000).round(0.1)).postln };
				s.makeBundle(at - thisThread.seconds, { s.record });
			};
			s.sync;
			~asReply.sendMsg('/as/test/recording', path);
		};
	});
	~asOn.('/as/test/stop', [], {
		fork {
			Server.default.stopRecording;
			Server.default.sync;
			~asReply.sendMsg('/as/test/stopped', ~asRecPath ? "");
		};
	});
	// replies once the server has processed every command sent before it (s.sync): tests measure after this,
	// never after a fixed sleep, because a loaded machine can delay scsynth's command thread by hundreds of ms
	~asOn.('/as/test/sync', [], {
		fork { Server.default.sync; ~asReply.sendMsg('/as/test/synced') };
	});
	// frees every live voice on the server without telling the voice manager: the state between a voice ending
	// and its delayed n_end notice (Review Focus 1)
	~asOn.('/as/test/kill_voices', [], {
		~asLive.do { |n| Server.default.sendMsg('/n_free', n.nodeID) };
	});
	~asOn.('/as/test/seed', [\i, \i], { |base, n|
		~asSeedBase = base;
		~asStrings.do { |st| st[\count] = n };
	});
	~asOn.('/as/test/reset', [], {
		fork {
			~asReset.();
			Server.default.sync;
			~asReply.sendMsg('/as/test/reset_done');
		};
	});
	~asOn.('/as/test/quit', [], {
		fork {
			~asAllFree.();
			Server.default.quit;
			1.wait;
			0.exit;
		};
	});
};
)
