"""E2E 2026-11-19: Analyze on a clip timeline ran whisper.cpp without the VAD, so the first sentence ("As a president?",
0.5-0.9 s into the clip) was dropped and the next words got a wrong time. The clip call now uses the silero VAD when
the model is there (the whole-video transcribe already did)."""
import os, sys, tempfile

tools = tempfile.mkdtemp()
os.environ["FLOW_TOOLS"] = tools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


os.makedirs(os.path.dirname(E.VADMODEL), exist_ok=True)
E.VADMODEL = os.path.join(tools, "vad.bin")
ok("--vad" not in E.whisper_clip_cmd("a.wav", "p", "o"), "no VAD flag when the model file is missing")
open(E.VADMODEL, "w").write("x")
c = E.whisper_clip_cmd("a.wav", "p", "o")
ok(c[c.index("--vad") + 1] == "-vm" and c[c.index("-vm") + 1] == E.VADMODEL, "VAD flags: %r" % c)
ok(c[c.index("-vt") + 1] == "0.3" and c[c.index("-mc") + 1] == "64", "threshold + context: %r" % c)
ok(c[c.index("-f") + 1] == "a.wav" and c[c.index("--prompt") + 1] == "p" and c[-1] == "o" or "-of" in c, "rest of the call kept")
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine", "flow_engine.py")).read()
ok("whisper_clip_cmd(wav, prompt" in src, "cmd_analyze uses it")
print("analyze_vad_test OK")
