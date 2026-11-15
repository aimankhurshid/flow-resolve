# A build where Resolve never answers must end with a clear "Resolve froze" error, not hang.
# Also: saved caption styles are read back from styles.drt by name.
import os, sys, subprocess, json, time, zipfile, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ENG = os.path.join(HERE, "..", "engine")
TMP_TOOLS = tempfile.mkdtemp()   # never the real FlowTools: a test must not sample the live Resolve or log fake bugs
os.environ["FLOW_TOOLS"] = TMP_TOOLS
code = r'''
import sys, os
os.environ["FLOW_TOOLS"] = %r
sys.path.insert(0, %r)
import flow_engine as E
print("fast", flush=True)
g = E.freeze_guard(0.5); E.stop_guard(g)        # a quick build: the guard is stopped, nothing happens
import time; time.sleep(1.0); print("still alive", flush=True)
os.environ["FLOW_FREEZE_SAMPLE"] = "0"   # never sample the live Resolve from a test (slow, and it is not a real freeze)
g = E.freeze_guard(1)
while True: pass    # busy, like a Resolve call that never returns
''' % (TMP_TOOLS, ENG)
t0 = time.time()
r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20)
lines = r.stdout.strip().splitlines()
assert lines[:2] == ["fast", "still alive"], r.stdout + r.stderr
ev = json.loads(lines[2])
assert ev["type"] == "error" and ev.get("froze") and "Force-quit" in ev["msg"], lines
assert r.returncode == -9, r.returncode
assert time.time() - t0 < 10
sys.path.insert(0, ENG)
import flow_engine as E
d = tempfile.mkdtemp(); E.CACHE = d; os.makedirs(os.path.join(d, "k1"))
seq = ("<x><Element><Sm2TiVideoClip DbId=\"a\"><Name>FLOW Viral White</Name><Start>86400</Start><Duration>125</Duration></Sm2TiVideoClip></Element>"
       "<Element><Sm2TiVideoClip DbId=\"b\"><Name>FLOW Viral Red</Name><Start>86525</Start><Duration>125</Duration></Sm2TiVideoClip></Element></x>")
with zipfile.ZipFile(os.path.join(d, "k1", "styles.drt"), "w") as z:
    z.writestr("SeqContainer/1.xml", seq); z.writestr("project.xml", "<p/>")
got = E.cached_styles("k1", ["FLOW Viral White", "FLOW Viral Red", "FLOW Viral Yellow"])
assert set(got) == {"FLOW Viral White", "FLOW Viral Red"} and got["FLOW Viral Red"][0] == 86525, got
assert E.cached_styles("nope", ["FLOW Viral White"])["FLOW Viral White"][0] == 86400   # borrowed from another clip's styles.drt
assert E.cached_styles("nope", ["FLOW Viral Yellow"]) == {}
print("import watchdog ok")
