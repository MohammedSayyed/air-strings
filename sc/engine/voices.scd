// Air Strings voice manager and expression state (PRD P1-R04..R08). Needs config, presets, synthdefs, a booted
// server, and ~asVoiceBus, ~asBendBus, ~asVoiceGroup, ~asFxGroup from main.scd. Arguments arrive validated and
// clamped by osc_api.scd; the id passed to pluck/tune/pan/mute/free is known to exist.
// Every string owns at most one ringing voice. A voice ends by choke, mute, voice-cap steal or DetectSilence; when
// it ends its string forgets it (onFree), so nothing ever n_sets a dead node.
(
~asStrings = IdentityDictionary.new;   // id -> (midi, pan, node, count); access with [\key] (Event has .count)
~asLive = List.new;                    // ringing voices, oldest first: the voice cap counts these
~asPreset = ~asDefaultPreset;
~asFx = nil;
~asSeedBase = -1;                      // >= 0: plucks seeded like the NRT renderer (test API)

~asExprDefaults = { (bend: 0, depth: 0, w: 0, lfoOn: 0, div: 1, bpm: ~asTempoBpm) };
~asParamDefaults = { (master: 1, room_mix: nil, pan_width: 1, level_reply: 0, fx_reply: 1) };
~asExpr = ~asExprDefaults.();
~asParams = ~asParamDefaults.();

~asVoicePan = { |pan| pan * ~asParams[\pan_width] };

// n_set a voice that may have just ended: the server's "ended" notice (n_end -> onFree) can lag by over a second on a
// loaded machine, so the bundle starts with /error -1 (no FAILURE post for this bundle). A dead voice is silent
// already, so dropping the set loses nothing; the bookkeeping still clears it when the notice arrives.
// Sent on its own, stamped like the command it serves (~asLat, osc_api.scd), so /error -1 never covers other messages.
~asAddr = Server.default.addr;   // the real address: inside a stamped command Server.default.addr collects a bundle
~asVoiceSet = { |node ...args| ~asAddr.sendBundle(~asLat, ['/error', -1], ['/n_set', node.nodeID] ++ args) };

// a voice stops ringing: gate 0 over `release`, and it no longer counts as live
~asRelease = { |node, release|
	~asVoiceSet.(node, \release, release, \gate, 0);
	~asLive.remove(node);
	~asStrings.do { |st| if(st[\node] === node) { st[\node] = nil } };
};

~asNew = { |id, midi, pan|
	var st = ~asStrings[id];
	if(st.isNil) {
		~asStrings[id] = (midi: midi, pan: pan, node: nil, count: 0);
	} {
		st[\midi] = midi; st[\pan] = pan;   // "new for an existing id updates it" (Appendix B)
		st[\node] !? { |n| ~asVoiceSet.(n, \freq, midi.midicps, \pan, ~asVoicePan.(pan)) };
	};
};

~asTune = { |id, midi|
	var st = ~asStrings[id];
	st[\midi] = midi;
	st[\node] !? { |n| ~asVoiceSet.(n, \freq, midi.midicps) };   // glides over RETUNE_GLIDE, no re-attack
};

~asPan = { |id, pan|
	var st = ~asStrings[id];
	st[\pan] = pan;
	st[\node] !? { |n| ~asVoiceSet.(n, \pan, ~asVoicePan.(pan)) };
};

~asPluck = { |id, pos, force|
	var st = ~asStrings[id], n = st[\count], seed, syn;
	st[\count] = n + 1;
	seed = if(~asSeedBase >= 0) { ~asSeedBase + (~asSeedStride * id) + n } { -1 };
	if(seed >= 0) { thisThread.randSeed = seed };
	force = (force * (1 + ~asHumanForce.rand2)).clip(~asForceClip[0], ~asForceClip[1]);
	pos = (pos + ~asHumanPos.rand2).clip(~asPosClip[0], ~asPosClip[1]);
	st[\node] !? { |old| ~asRelease.(old, ~asChokeRelease) };
	while { ~asLive.size >= ~asVoiceCap } { ~asRelease.(~asLive.first, ~asChokeRelease) };   // steal the oldest
	syn = Synth(("as_voice_" ++ ~asPreset).asSymbol, [
		\out, ~asVoiceBus.index, \freq, st[\midi].midicps, \pan, ~asVoicePan.(st[\pan]), \force, force, \pos, pos,
		\bendBus, ~asBendBus.index, \release, ~asMuteRelease, \glide, ~asRetuneGlide, \seed, seed, \rid, id % ~asRidCount
	], ~asVoiceGroup);
	NodeWatcher.register(syn, true);
	syn.onFree {
		~asLive.remove(syn);
		~asStrings.do { |s| if(s[\node] === syn) { s[\node] = nil } };
	};
	~asLive.add(syn);
	st[\node] = syn;
};

~asMute = { |id, release| ~asStrings[id][\node] !? { |n| ~asRelease.(n, release) } };   // silent string: no-op

~asFree = { |id|
	~asMute.(id, ~asChokeRelease);
	~asStrings.removeAt(id);
};

~asAllMute = { ~asStrings.keys.do { |id| ~asMute.(id, ~asMuteRelease) } };
~asAllFree = { ~asStrings.keys.copy.do { |id| ~asFree.(id) } };

// ---- expression (absolute states; they persist across preset switches) -----------------------------------------
~asBend = { |st| ~asExpr[\bend] = st; ~asBendBus.set(st) };
~asGrowl = { |depth, w| ~asExpr[\depth] = depth; ~asExpr[\w] = w; ~asFx.set(\depth, depth, \w, w) };
~asWobble = { |on, div| ~asExpr[\lfoOn] = on; ~asExpr[\div] = div; ~asFx.set(\lfoOn, on, \div, div) };
~asTempo = { |bpm| ~asExpr[\bpm] = bpm; ~asFx.set(\bpm, bpm) };

// ---- FX synth and presets -------------------------------------------------------------------------------------
~asFxArgs = {
	var p = ~asPresets[~asPreset];
	[\in, ~asVoiceBus.index, \out, 0, \bendBus, ~asBendBus.index,
		\master, p[\master] * ~asParams[\master], \roomMix, ~asParams[\room_mix] ? p[\roomMix],
		\replyRate, if(~asParams[\fx_reply] > 0) { ~asFxReplyHz } { 0 },
		\levelRate, if(~asParams[\level_reply] > 0) { ~asLevelReplyHz } { 0 }]
	++ [\depth, \w, \lfoOn, \div, \bpm].collect { |k| [k, ~asExpr[k]] }.flatten;
};

~asStartFx = { ~asFx = Synth(("as_fx_" ++ ~asPreset ++ "_full").asSymbol, ~asFxArgs.(), ~asFxGroup, \addToTail) };

// mute the ringing voices (35 ms), fade the old FX out and the new one in (50 ms each); expression carries over
~asSetPreset = { |name|
	~asAllMute.();
	~asFx !? { |old| old.set(\gate, 0, \replyRate, 0, \levelRate, 0) };
	~asPreset = name.asSymbol;
	~asParams[\room_mix] = nil;   // room_mix overrides the preset's room until the next preset switch
	~asStartFx.();
};

~asParam = { |key, value|
	var p = ~asPresets[~asPreset];
	~asParams[key] = value;
	switch(key,
		\master, { ~asFx.set(\master, p[\master] * value) },
		\room_mix, { ~asFx.set(\roomMix, value) },
		\pan_width, { ~asStrings.do { |st| st[\node] !? { |n| ~asVoiceSet.(n, \pan, ~asVoicePan.(st[\pan])) } } },
		\fx_reply, { ~asFx.set(\replyRate, if(value > 0) { ~asFxReplyHz } { 0 }) },
		\level_reply, { ~asFx.set(\levelRate, if(value > 0) { ~asLevelReplyHz } { 0 }) }
	);
};

~asStats = { [Server.default.avgCPU, Server.default.peakCPU, ~asLive.size, ~asStrings.size] };

// test API: back to the state of a fresh engine. Call inside a Routine: it waits for the chokes to finish before the
// new FX starts, so the new reverb gets no input and the next test starts in silence.
~asReset = {
	~asAllFree.();
	(~asChokeRelease + ~asFxFade).wait;
	~asSeedBase = -1;
	~asExpr = ~asExprDefaults.();
	~asParams = ~asParamDefaults.();
	~asBendBus.set(0);
	~asSetPreset.(~asDefaultPreset);
	~asFxFade.wait;   // the old FX has faded out and freed itself
};
)
