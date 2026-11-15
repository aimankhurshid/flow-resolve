"""Every Resolve call is watched: a single call that hangs in ANY command gets caught at that call (named in the
error and summary.json) and the engine is stopped; normal calls pass through the wrapper unchanged."""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ENG = os.path.join(HERE, "..", "engine")
tools = tempfile.mkdtemp()
os.environ["FLOW_TOOLS"] = tools
sys.path.insert(0, ENG)
import flow_engine as E
os.environ["FLOW_FREEZE_SAMPLE"] = "0"   # never sample the live Resolve from a test (slow, and it is not a real freeze)


class Remote(object):            # stands in for Resolve's PyRemoteObject
    def __init__(self, n): self.n = n
    def GetName(self): return "tl%d" % self.n
    def GetTimelineByIndex(self, k): return Remote(k)
    def Items(self): return [Remote(1), Remote(2)], {"a": Remote(3)}
    def Same(self, other): return isinstance(other, Remote) and other.n == self.n   # must get the raw object back
    def __eq__(self, o): return isinstance(o, Remote) and o.n == self.n
    def __hash__(self): return self.n


r = E.watched(Remote(0))
t = r.GetTimelineByIndex(5)
assert isinstance(t, E.Watched) and t.GetName() == "tl5"
lst, d = t.Items()
assert all(isinstance(x, E.Watched) for x in lst) and isinstance(d["a"], E.Watched)
assert t.Same(r.GetTimelineByIndex(5)), "wrapped args must reach Resolve unwrapped"
assert t == r.GetTimelineByIndex(5) and t != lst[0] and hash(t) == 5 and bool(t)
assert open(E.BEAT).read().strip() == "", "idle after a call"

# a call that never returns, inside some command other than build
code = r'''
import os, sys, time
os.environ["FLOW_TOOLS"] = %r
os.environ["FLOW_CALL_TIMEOUT"] = "1"
sys.path.insert(0, %r)
import flow_engine as E
class Remote(object):
    def GetSetting(self, k):
        while True: time.sleep(0.05)
r = E.watched(Remote())
E.log("Reading the timeline settings…")
E.call_watch("hook_apply")
r.GetSetting("timelineFrameRate")
''' % (tools, ENG)
pr = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
ev = json.loads([l for l in pr.stdout.splitlines() if '"froze"' in l][-1])
assert ev["froze"] and ev["stuck_call"] == "GetSetting" and ev["cmd"] == "hook_apply", ev
assert "hook apply" in ev["msg"] and "Freeze details saved" in ev["msg"], ev
sm = json.load(open(os.path.join(ev["freeze_dir"], "summary.json")))
assert sm["stuck_call"] == "GetSetting" and sm["stuck_at"].endswith("Reading the timeline settings…"), sm
assert pr.returncode != 0, "engine must be stopped"

# a job with slow-but-finishing calls: watcher stays quiet and the job ends quickly (watcher released our stdout)
code2 = code.replace("while True: time.sleep(0.05)", "time.sleep(0.3); return 25").replace(
    'r.GetSetting("timelineFrameRate")', 'print(r.GetSetting("x")); print(r.GetSetting("x"))')
import time
t0 = time.time()
pr = subprocess.run([sys.executable, "-c", code2], capture_output=True, text=True, timeout=30)
assert pr.returncode == 0 and "froze" not in pr.stdout and pr.stdout.split()[-2:] == ["25", "25"], pr.stdout + pr.stderr
assert time.time() - t0 < 5
print("call watcher ok")
