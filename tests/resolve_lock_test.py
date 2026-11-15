"""One engine talks to Resolve at a time (bug 2026-11-16: a panel tl_video poll ran during a terminal build's import
and Resolve deadlocked). While one engine holds the lock: polls answer {"type":"busy"} and exit 0, real jobs fail
naming the holder; once the holder dies, even by SIGKILL, the lock is free again."""
import json, os, signal, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, "engine")
env = dict(os.environ, FLOW_TOOLS=tempfile.mkdtemp(), FLOW_LOCK_WAIT="0.5")

holder = subprocess.Popen([sys.executable, "-c", r'''
import sys, time
sys.path.insert(0, %r)
import flow_engine as E
E.resolve_lock("build")
print("held", flush=True)
time.sleep(60)
''' % ENG], env=env, stdout=subprocess.PIPE, text=True)
assert holder.stdout.readline().strip() == "held"


def run(cmd):
    p = subprocess.run([sys.executable, os.path.join(ENG, "flow_engine.py"), cmd, "{}"], env=env,
                       capture_output=True, text=True, timeout=30)
    lines = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    return p.returncode, lines[-1] if lines else {}


def ok(c, m):
    if not c:
        holder.kill()
        print("FAIL: " + m)
        sys.exit(1)


t0 = time.time()
code, ev = run("tl_video")
ok(code == 0 and ev.get("type") == "busy", "a poll must answer busy while a build holds Resolve, got %r %r" % (code, ev))
ok("build pid %d" % holder.pid in ev.get("holder", ""), "busy names the holder: %r" % ev)
ok(time.time() - t0 < 10, "a poll must not wait for the lock")
code, ev = run("status")
ok(ev.get("type") == "busy", "status is a poll too: %r" % ev)
code, ev = run("hook_apply")
ok(code != 0 and ev.get("type") == "error" and "Another FLOW job" in ev.get("msg", "")
   and "build pid" in ev.get("msg", ""), "a job must refuse with the holder's name: %r" % ev)

holder.send_signal(signal.SIGKILL)       # the OS drops a flock when its holder dies: no stale lock
holder.wait()
sys.path.insert(0, ENG)
os.environ.update(env)
import flow_engine as E
E.resolve_lock("build", wait=0)
ok(E._lock_fd is not None, "the lock must be free after the holder is killed")
print("resolve lock ok")
