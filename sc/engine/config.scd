// Air Strings engine-wide constants (Appendix C.5 "engine-wide", PRD Phase 1 global constraints).
// Sound values live in presets.scd. Loaded first by main.scd and sc/tests/render_phrase.scd.
(
~asProtocolVersion = 2;            // Appendix B: bump with osc_protocol.py and the appendix (v2: stamped bundles, DEC-23)
~asLangPort = 57120;               // TD -> SC
~asReplyPort = 7401;               // SC -> TD (env AS_REPLY_PORT overrides, for tests)
~asDefaultPreset = \electric_B_per_string;   // DEC-03
~asPresetNames = [\electric_B_per_string, \electric_A_one_amp, \electric_C_brostep];

// releases, lags
~asMuteRelease = 0.035;
~asChokeRelease = 0.008;
~asRetuneGlide = 0.025;
~asBendLag = 0.04;
~asFxFade = 0.05;                  // preset swap: old FX fades out, new fades in

// ranges the OSC API clamps to (Appendix B)
~asMidiRange = [39, 92];
~asPanRange = [-1, 1];
~asPosRange = [0, 1];
~asForceRange = [0, 1];
~asMuteReleaseRange = [0.005, 0.5];
~asBendRange = [-12, 2];
~asTempoRange = [60, 200];
~asDepthRange = [0, 1];
~asWRange = [0, 1];
~asDivRange = [1, 4];
~asParamRanges = (master: [0, 2], room_mix: [0, 0.4], pan_width: [0, 1], level_reply: [0, 1], fx_reply: [0, 1]);

// expression defaults
~asTempoBpm = 150;
~asFxReplyHz = 60;
~asLevelReplyHz = 30;              // Appendix B: "about 30 Hz"
~asVoiceCap = 48;

// humanise (live and seeded NRT) and the clips applied after it
~asHumanForce = 0.06;              // force x (1 +- 0.06)
~asHumanPos = 0.02;                // pos +- 0.02
~asForceClip = [0.05, 1];
~asPosClip = [0.02, 0.98];

// server
// numInputs 0: the engine never records the mic. An open input can stop the boot when it runs at another rate than
// the output (a Bluetooth headset's mic), and it asks for microphone permission.
~asServer = (sampleRate: 48000, hardwareBufferSize: 256, blockSize: 64, memSize: 65536, numRGens: 64, numOutputs: 2, numInputs: 0);

// NRT layout (as in the reference renderer) and test seeding
~asNrtVoiceBus = 16;
~asNrtBendBus = 100;
~asNrtFxNode = 900;
~asTestSeedBase = 20261209;
~asSeedStride = 1000;              // seed = base + 1000 * id + n
~asRidCount = 64;                  // rid = id % 64
)
