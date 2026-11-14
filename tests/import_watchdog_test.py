# A Resolve import that never returns must end the engine with a clear "Resolve froze" error, not hang.
import os, sys, subprocess, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
code = r'''
import sys, time, os
sys.path.insert(0, %r)
os.environ["FLOW_IMPORT_TIMEOUT"] = "1"
import flow_engine as E
class MP:
    def ImportTimelineFromFile(self, path, opts):
        if "fast" in path: return "TL"
        while True: pass   # busy, like a native call that never returns
class P:
    def GetMediaPool(self): return MP()
print("fast:" + str(E.import_or_freeze(P(), "/x/fast.drt")), flush=True)
E.import_or_freeze(P(), "/x/slow.drt")
print("SHOULD NOT GET HERE", flush=True)
''' % os.path.join(HERE, "..", "engine")
t0 = time.time()
r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20)
lines = r.stdout.strip().splitlines()
assert lines[0] == "fast:TL", r.stdout + r.stderr
ev = json.loads(lines[1])
assert ev["type"] == "error" and ev.get("froze") and "froze" in ev["msg"], lines
assert "SHOULD NOT" not in r.stdout and r.returncode == -9, (r.returncode, r.stdout)
assert time.time() - t0 < 10, "watchdog too slow"
print("import watchdog ok")
