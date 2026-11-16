"""Hook and captions share one height (Aiman 2026-11-17: dragging in the preview swapped them, and library hooks in
Resolve ignored the dragged height). move_hook_tools centres the block of hook lines at y, keeps their spacing, skips
when already there, and Apply / Live move placed hooks when y changes."""
import os, sys, tempfile, json
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


class Tool:
    def __init__(self, y, x=0.5, stuck=False):
        self.c = {1.0: x, 2.0: y, 3.0: 0.0}
        self.sets = 0
        self.stuck = stuck

    def GetInput(self, k):
        return dict(self.c) if k == "Center" else ("x" if k == "StyledText" else None)

    def SetInput(self, k, v):
        self.sets += 1
        if k == "Center" and not self.stuck:
            self.c = {1.0: v[1], 2.0: v[2], 3.0: 0.0}


fails = []
def t(name, ok):
    if not ok:
        fails.append(name)

# two lines at .334 / .254 (block centre .294) dragged to .6: both shift by the same amount
a, b = Tool(0.334), Tool(0.254)
n = E.move_hook_tools([a, b], 0.6)
t("both lines moved", n == 2)
t("block centred at y", abs((a.c[2.0] + b.c[2.0]) / 2 - 0.6) < 1e-3)
t("line spacing kept", abs((a.c[2.0] - b.c[2.0]) - 0.08) < 1e-3)
t("x kept", a.c[1.0] == 0.5)
t("y None leaves the template", E.move_hook_tools([Tool(0.3)], None) == 0)
s = Tool(0.6)
t("already there = no Fusion edit", E.move_hook_tools([s], 0.6) == 0 and s.sets == 0)
t("missing tools ignored", E.move_hook_tools([None, Tool(0.3)], 0.5) == 1)
t("readback failure reported", E.move_hook_tools([Tool(0.3, stuck=True)], 0.6) is None)
t("list Center works", E._center_xy([0.5, 0.2]) == (0.5, 0.2) and E._center_xy({1: 0.5, 2: 0.2}) == (0.5, 0.2))


# Apply path: built-in hook lines (direct clips) and hook_apply copies both follow y
class Item:
    def __init__(self, start, tool):
        self.s, self.tool = start, tool

    def GetStart(self):
        return self.s


class TL:
    def __init__(self, name, tracks):
        self.name, self.tracks = name, tracks

    def GetName(self):
        return self.name

    def GetItemListInTrack(self, kind, tr):
        return self.tracks.get(tr, [])


E.text_tool = lambda it: it.tool
built_a, built_b = Tool(0.70), Tool(0.62)
copy_a = Tool(0.334)
main = TL("GW-01 Spoken v2", {3: [Item(100, built_a)], 4: [Item(110, built_b)]})
copy = TL("GW hook 15", {1: [Item(0, copy_a)]})
E.timeline_by_name = lambda p, n: {"GW hook 15": copy}.get(n)
plan = {"y": 0.3, "hook_lines": [{"track": 3, "start": 100}, {"track": 4, "start": 110}],
        "hooks": [{"id": "GW hook 15", "timeline": "GW-01 Spoken v2", "lines": [{"track": 6, "start": 5}]},
                  {"id": "GW hook 15", "timeline": "other v1", "lines": [{"track": 6, "start": 5}]}]}
moved = E.move_placed_hooks(None, main, plan)
t("built + copy hooks moved", moved == 3)
t("built hook centred at caption y", abs((built_a.c[2.0] + built_b.c[2.0]) / 2 - 0.3) < 1e-3)
t("copy hook at caption y", abs(copy_a.c[2.0] - 0.3) < 1e-3)

# hook_y: panel y wins, else the saved plan's
key = "k1"
os.makedirs(os.path.join(E.CACHE, key), exist_ok=True)
json.dump({"key": key, "y": 0.25}, open(os.path.join(E.CACHE, key, "plan.json"), "w"))
t("hook_y from saved plan", E.hook_y({"key": key}) == 0.25)
t("hook_y from args", E.hook_y({"key": key, "y": 0.5}) == 0.5)
t("hook_y Auto", E.hook_y({"key": key, "y": None}) is None)

print("hook height ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
