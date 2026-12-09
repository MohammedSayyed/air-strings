// OSC echo for the round-trip check: sclang echo.scd [reply_port]
// Answers /as/ping seq with /as/pong seq on reply_port (default 7401, TD's osc_in per Appendix B).
(
var reply = (thisProcess.argv[0] ? "7401").asInteger;
if(NetAddr.langPort != 57120) {
	// 57120 is taken (SC IDE or another sclang open?): pings sent to 57120 would never reach this echo
	"ECHO_WRONG_PORT %".format(NetAddr.langPort).postln;
	1.exit;
} {
	OSCdef(\asPing, { |msg, time, addr| NetAddr(addr.ip, reply).sendMsg('/as/pong', msg[1]) }, '/as/ping');
	"ECHO_READY".postln;
};
)
