"""The Review list only shows made timelines that still exist in Resolve (bug 2026-11-16: 3 timelines the user had
deleted kept showing). made.json is not rewritten, and an unreachable Resolve filters nothing."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


class TL:
    def __init__(self, n): self.n = n
    def GetName(self): return self.n


class Proj:
    def __init__(self, names): self.t = [TL(n) for n in names]
    def GetTimelineCount(self): return len(self.t)
    def GetTimelineByIndex(self, i): return self.t[i - 1]


class App:
    def __init__(self, names): self.p = Proj(names)
    def GetProjectManager(self): return self
    def GetCurrentProject(self): return self.p


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


key = "k1"
os.makedirs(os.path.join(E.EPI, key), exist_ok=True)
json.dump({"clips": [], "file": "/x/George washington.mp4"}, open(os.path.join(E.EPI, key, "episode.json"), "w"))
made = [{"timeline": "GW 0m22 - Spoken", "id": "S01"}, {"timeline": "GW 0m49 - Spoken (deleted)", "id": "S02"},
        {"timeline": "GW 0m49 - With context", "id": "S02"}]
json.dump(made, open(os.path.join(E.EPI, key, "made.json"), "w"))

E._R = App(["George washington", "GW 0m22 - Spoken", "GW 0m49 - With context"])
shown = [m["timeline"] for m in E._episode_payload(key)["made"]]
ok(shown == ["GW 0m22 - Spoken", "GW 0m49 - With context"], "deleted timeline must not be listed: %r" % shown)
ok(len(json.load(open(os.path.join(E.EPI, key, "made.json")))) == 3, "made.json must keep every record")

E._R = None
E.resolve_alive = lambda: False          # Resolve not running: show everything, don't fail
ok(len(E._episode_payload(key)["made"]) == 3, "unreachable Resolve filters nothing")
print("review alive ok")
