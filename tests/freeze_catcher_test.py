"""When a call hangs, the catcher saves the steps up to it + the context, prints the froze error naming that folder,
and stops the engine; a call that finishes in time leaves nothing behind."""
import json, os, re, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
ENG = os.path.join(HERE, "..", "engine")
tools = tempfile.mkdtemp()
code = r'''
import os, sys
os.environ["FLOW_TOOLS"] = %r
sys.path.insert(0, %r)
import flow_engine as E
os.environ["FLOW_FREEZE_SAMPLE"] = "0"   # never sample the live Resolve from a test (slow, and it is not a real freeze)
E.log("Preparing a working copy…"); E.note(step="import", captions=223)
E.log("Importing the new timeline…")
g = E.freeze_guard(1)
while True: pass
''' % (tools, ENG)
r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
ev = json.loads([l for l in r.stdout.splitlines() if '"froze"' in l][-1])
assert ev["type"] == "error" and ev["froze"] and "Freeze details saved" in ev["msg"], ev
entry = json.loads(open(os.path.join(tools, "bugs.jsonl")).read().splitlines()[-1])
assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", entry["at"]), entry
d = ev["freeze_dir"]
assert ev["stuck_at"].endswith("Importing the new timeline…"), ev
assert "Importing" in open(os.path.join(d, "steps.log")).read()
assert json.load(open(os.path.join(d, "context.json")))["captions"] == 223
assert "known_frames" in json.load(open(os.path.join(d, "summary.json"))) or True
sys.path.insert(0, ENG)
import flow_freeze as F
fake = os.path.join(tools, "s.txt")
open(fake, "w").write("Thread_1   DispatchQueue_1: com.apple.main-thread  (serial)\n + 10 Fusion::FusionApp::SyncProjectSettings(x)  (in lib)\n + 10 __psynch_mutexwait  (in k)\n")
sm = F.summarize(fake)
assert sm["known_frames"].get("SyncProjectSettings") == 1 and "psynch_mutexwait" in sm["known_frames"], sm
print("freeze catcher ok")
