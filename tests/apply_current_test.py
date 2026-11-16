"""Apply must open the FLOW timeline before editing it: Resolve ignores SetClipEnabled on a timeline that isn't current
(seen live 2026-11-16: Apply failed "couldn't switch off the hidden captions" while the source clip was open)."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


class TL:
    def __init__(self, name): self.name = name
    def GetName(self): return self.name
    def GetUniqueId(self): return "u-" + self.name


class Proj:
    def __init__(self, cur): self.cur = cur
    def GetCurrentTimeline(self): return self.cur
    def SetCurrentTimeline(self, t): self.cur = t; return True


class App:
    def GetCurrentPage(self): return "edit"
    def OpenPage(self, p): return True


src, built = TL("GW Reordered"), TL("GW Reordered FLOW v2")
pr = Proj(src)                                   # the source clip is open, like after the panel's Analyze
seen = {}
E.project = lambda: pr
E.timeline_by_name = lambda p, n: built if n == built.name else None
E.flow_base = lambda p, t: None
E.R = lambda strict=True: App()
E.freeze_guard = lambda s: None
E.stop_guard = lambda g: None
E.save_plan = lambda pl: None
E.save = lambda: None
E.emit = lambda *a, **k: seen.setdefault("emit", (a, k))
E.apply_changes = lambda t, plan, old: (seen.__setitem__("current", pr.GetCurrentTimeline()), (0, [], 0))[1]
E.cmd_apply({"timeline": built.name, "plan": {"key": "k1", "captions": []}})
if seen.get("current") is not built:
    print("FAIL: apply edited %s while %s was open" % (built.name, seen.get("current") and seen["current"].name))
    sys.exit(1)

stuck = Proj(src)                                # Resolve refuses to switch: fail clearly instead of editing blind
stuck.SetCurrentTimeline = lambda t: False
E.project = lambda: stuck
out = []
E.emit = lambda *a, **k: out.append((a, k))
try:
    E.cmd_apply({"timeline": built.name, "plan": {"key": "k1", "captions": []}})
    print("FAIL: apply must stop when the timeline can't be opened")
    sys.exit(1)
except SystemExit:
    pass
print("apply current ok")
