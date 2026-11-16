"""status tells the panel which clip the open timeline belongs to (follow the open timeline, docs/FOLLOW_TIMELINE.md):
a FLOW build follows its clean source, an orphan build and a hook-style copy are never followed (analysing them would
stack captions / treat a hook as a clip)."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


class Item:
    def __init__(self, n): self.n = n
    def GetName(self): return self.n
    def GetStart(self): return 0
    def GetEnd(self): return 10


class TL:
    def __init__(self, n): self.n = n
    def GetName(self): return self.n
    def GetStartFrame(self): return 0
    def GetEndFrame(self): return 100
    def GetItemListInTrack(self, k, i): return [Item("src.mp4")] if i == 1 else []


class Proj:
    def __init__(self, names, cur): self.t = [TL(n) for n in names]; self.cur = cur
    def GetName(self): return "P"
    def GetTimelineCount(self): return len(self.t)
    def GetTimelineByIndex(self, i): return self.t[i - 1]
    def GetCurrentTimeline(self): return next((t for t in self.t if t.n == self.cur), None)


names = ["GW Reordered", "GW Reordered FLOW v9", "Gone clip FLOW v2", "FLOW hook 6 - People being mad"]


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


def st(cur):
    p = Proj(names, cur)
    return E.open_timeline(p, p.GetCurrentTimeline()), p


clip, p = st("GW Reordered")
build, _ = st("GW Reordered FLOW v9")
ok(clip["open_kind"] == "clip" and clip["open_key"], "a clean timeline is a clip: %r" % clip)
ok(build["open_kind"] == "build" and build["open_key"] == clip["open_key"], "a FLOW build follows its clean source: %r" % build)
ok(st("Gone clip FLOW v2")[0] == {"open_kind": "orphan", "open_key": None}, "an orphan build is never followed")
ok(st("FLOW hook 6 - People being mad")[0] == {"open_kind": "hook_lib", "open_key": None}, "a hook style copy is not a clip")
ok(st(None)[0] == {"open_kind": "none", "open_key": None}, "no timeline open")
# cmd_status carries them (and keeps its old fields)
out = []
E.emit = lambda kind, **k: out.append(k)
E.project = lambda: Proj(names, "GW Reordered FLOW v9")
E.cmd_status({})
ok(out and out[0]["open_kind"] == "build" and out[0]["base"] == "GW Reordered" and out[0]["key"] == out[0]["open_key"], "status: %r" % out)
print("status kinds ok")
