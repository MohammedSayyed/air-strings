// Air Strings live engine: sclang sc/engine/main.scd
// Env: AS_REPLY_PORT (default 7401, TD's osc_in) and AS_TEST=1 (enables /as/test/*).
// Boots the server (48 kHz; the device's rate if 48 kHz fails), builds every preset's SynthDefs, starts the default
// preset's FX, opens the OSC API on 57120, prints AS_ENGINE_READY and sends /as/ready (PRD P1-R01).
// If 57120 is taken (SC IDE or another sclang), TD could never reach us: prints AS_ENGINE_WRONG_PORT <port>, exits 1.
(
var here = thisProcess.nowExecutingPath.dirname;
var s = Server.default, start, booted = false;
["config.scd", "presets.scd", "synthdefs.scd"].do { |f| (here +/+ f).load };

if(NetAddr.langPort != ~asLangPort) {
	"AS_ENGINE_WRONG_PORT %".format(NetAddr.langPort).postln;
	1.exit;
} {
	~asTest = "AS_TEST".getenv == "1";
	~asReply = NetAddr("127.0.0.1", ("AS_REPLY_PORT".getenv ? ~asReplyPort).asInteger);
	~asSendReady = { ~asReply.sendMsg('/as/ready', ~asProtocolVersion, ~asPreset.asString, s.sampleRate.asInteger) };

	s.options.sampleRate = ~asServer[\sampleRate];
	s.options.hardwareBufferSize = ~asServer[\hardwareBufferSize];
	s.options.blockSize = ~asServer[\blockSize];
	s.options.memSize = ~asServer[\memSize];
	s.options.numRGens = ~asServer[\numRGens];
	s.options.numOutputBusChannels = ~asServer[\numOutputs];
	s.options.numInputBusChannels = ~asServer[\numInputs];
	s.latency = nil;   // play every message at once: no 200 ms scheduling delay

	start = {
		fork {
			booted = true;
			~asPresetNames.do { |name|
				~asBuildVoiceDef.(name).add;
				~asBuildFxDef.(name, \full).add;
			};
			s.sync;
			~asVoiceBus = Bus.audio(s, 2);
			~asBendBus = Bus.control(s, 1);
			~asBendBus.set(0);
			~asVoiceGroup = Group.head(s);
			~asFxGroup = Group.after(~asVoiceGroup);
			(here +/+ "voices.scd").load;
			~asStartFx.();
			s.sync;
			(here +/+ "osc_api.scd").load;
			"AS_ENGINE_READY".postln;
			~asSendReady.();
		};
	};
	// some outputs (Bluetooth) refuse 48 kHz: retry at the device's own rate; /as/ready reports the real rate
	s.waitForBoot(start, onFailure: {
		if(booted.not) {
			"AS_ENGINE_BOOT_RETRY at the device's sample rate".postln;
			s.options.sampleRate = nil;
			s.waitForBoot(start);
		};
	});
};
)
