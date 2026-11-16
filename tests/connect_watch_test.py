"""A connect to Resolve that never returns is caught like any other hung call (2026-11-16: a poll stuck connecting
when Resolve crashed held the Resolve lock and the panel's job queue until it was killed by hand)."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, "engine")
tools, fake = tempfile.mkdtemp(), tempfile.mkdtemp()
open(os.path.join(fake, "DaVinciResolveScript.py"), "w").write("import time\ndef scriptapp(n):\n    time.sleep(120)\n")
env = dict(os.environ, FLOW_TOOLS=tools, FLOW_CONNECT_TIMEOUT="1", FLOW_FREEZE_SAMPLE="0")
code = "import sys;sys.path.insert(0,%r);sys.path.insert(0,%r);import flow_engine as E;E.call_watch('status');E.R();print('connected')" % (fake, ENG)
t0 = time.time()
p = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
evs = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
froze = [e for e in evs if e.get("froze")]


def ok(c, m):
    if not c:
        print("FAIL: " + m + " | " + p.stdout[-400:] + p.stderr[-300:])
        sys.exit(1)


ok(froze and froze[0].get("stuck_call") == "scriptapp", "the hung connect is caught by name")
ok(p.returncode != 0 and "connected" not in p.stdout, "the stuck job is stopped")
ok(time.time() - t0 < 20, "within seconds, not minutes (%.1f s)" % (time.time() - t0))
print("connect watch ok")
