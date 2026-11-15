"""The engine leaves through hard_exit (os._exit) so Resolve's fusionscript thread can't segfault during Python's
teardown (crash report 2026-11-16 04:55). hard_exit must still flush buffered output, run atexit cleanup (it stops
the call watcher, which holds the engine's stdout) and pass the exit code on; the main dispatch must use it."""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, "engine")
tools = tempfile.mkdtemp()
mark = os.path.join(tools, "atexit_ran")
code = r'''
import atexit, os, sys
os.environ["FLOW_TOOLS"] = %r
sys.path.insert(0, %r)
import flow_engine as E
atexit.register(lambda: open(%r, "w").write("y"))
sys.stdout.write("buffered-no-newline")     # piped stdout is block-buffered: lost without a flush
E.hard_exit(3)
''' % (tools, ENG, mark)
r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


ok(r.returncode == 3, "exit code passed on, got %r %s" % (r.returncode, r.stderr[-300:]))
ok(r.stdout == "buffered-no-newline", "buffered output flushed, got %r" % r.stdout)
ok(os.path.exists(mark), "atexit cleanup must run")

src = open(os.path.join(ENG, "flow_engine.py")).read()
main = src[src.index('if __name__ == "__main__":'):]
ok("hard_exit(0)" in main and "hard_exit(1)" in main and "except SystemExit as e:" in main
   and "sys.exit(" not in main, "the main dispatch must leave through hard_exit on every path")
env = dict(os.environ, FLOW_TOOLS=tools)       # a real engine run: fail() -> SystemExit -> hard_exit(1)
r = subprocess.run([sys.executable, os.path.join(ENG, "flow_engine.py"), "nope"], env=env, capture_output=True,
                   text=True, timeout=30)
ok(r.returncode == 1 and '"type": "error"' in r.stdout and "Unknown command" in r.stdout, "fail path: %r %r" % (r.returncode, r.stdout))
print("hard exit ok")
