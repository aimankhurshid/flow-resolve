"""After a heavy Resolve job, background polls don't connect to Resolve for a while (Resolve crashed in its own
script-connect code when a poll connected during its post-build encode, 2026-11-16 07:31). Light jobs don't start
the quiet window; it ends by itself."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, "engine")
tools = tempfile.mkdtemp()
env = dict(os.environ, FLOW_TOOLS=tools, FLOW_QUIET_S="3")


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


def job(cmd):      # a job that takes the lock and ends normally (hard_exit runs the atexit cleanup)
    code = "import sys,os;sys.path.insert(0,%r);import flow_engine as E;E.resolve_lock(%r);E.hard_exit(0)" % (ENG, cmd)
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30).returncode


ok(job("plan") == 0 and not os.path.exists(os.path.join(tools, "quiet_until")), "a light job must not start the quiet window")
ok(job("build") == 0 and os.path.exists(os.path.join(tools, "quiet_until")), "a build starts the quiet window")
t0 = time.time()
p = subprocess.run([sys.executable, os.path.join(ENG, "flow_engine.py"), "tl_video", "{}"], env=env, capture_output=True, text=True, timeout=30)
ev = json.loads([l for l in p.stdout.splitlines() if l.startswith("{")][-1])
ok(p.returncode == 0 and ev["type"] == "busy" and "settling" in ev["holder"], "a poll right after a build answers busy: %r" % ev)
ok(time.time() - t0 < 10, "and it doesn't wait")
os.environ["FLOW_TOOLS"] = tools
os.environ["FLOW_QUIET_S"] = "3"
sys.path.insert(0, ENG)
import flow_engine as E
ok(0 < E.quiet_left() <= 3, "quiet window is short: %r" % E.quiet_left())
time.sleep(3.2)
ok(E.quiet_left() == 0, "the quiet window ends by itself")
print("quiet window ok")
