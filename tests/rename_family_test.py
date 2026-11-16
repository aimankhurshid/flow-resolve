"""Short names step 3: one rename renames a clip and all its builds (old 'FLOW vN' and short 'vN' endings), carries the
cache folder + made.json with it, never clashes, never touches other families. Keep leaves short names alone."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None
E.bug = lambda *a, **k: None
E.save = lambda: None
EV = []
E.emit = lambda t, **k: EV.append((t, k))


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


class TL:
    def __init__(self, name): self.name = name
    def GetName(self): return self.name
    def SetName(self, n): self.name = n; return True
    def GetUniqueId(self): return "id-" + self.name
    def GetStartFrame(self): return 0
    def GetEndFrame(self): return 100
    def GetItemListInTrack(self, *a): return []


A, A1, A2 = TL("GW-01 Reordered"), TL("GW-01 Reordered v1"), TL("GW-01 Reordered v2")
OTHER, EXTRA, B = TL("GW-02 Reordered"), TL("GW-01 Reordered Extra v1"), TL("GW-03 Spoken")
TLS = [A, A1, A2, OTHER, EXTRA, B]


class P:
    def GetName(self): return "proj"
    def GetTimelineCount(self): return len(TLS)
    def GetTimelineByIndex(self, k): return TLS[k - 1]


p = P()
E.timeline_by_name = lambda pp, n: next((t for t in TLS if t.name == n), None)
E.flow_base = lambda pp, t: E.timeline_by_name(pp, E.FLOW_SUFFIX.sub("", t.GetName()))

old_key = E.tl_key(p, A)
d = os.path.join(E.CACHE, old_key); os.makedirs(d)
json.dump({"key": old_key, "built": A2.name, "captions": [1]}, open(os.path.join(d, "plan.json"), "w"))
open(os.path.join(d, "words.json"), "w").write("{}")
os.makedirs(os.path.join(E.EPI, "ep1"))
json.dump([{"timeline": "GW-01 Reordered", "long": "George 0m49 - x - Reordered"}, {"timeline": "GW-02 Reordered"}], open(os.path.join(E.EPI, "ep1", "made.json"), "w"))
E.project = lambda: type("PP", (P,), {"GetMediaPool": lambda s: None})()


def run(args):
    EV.clear()
    try:
        E.cmd_rename_family(args)
    except SystemExit:
        pass
    return EV[-1]


# bad names are refused, nothing renamed
for bad in ["", "   ", "GW-09 Pace v2", "GW hook 6"]:
    t, k = run({"timeline": "GW-01 Reordered", "name": bad})
    ok(t == "error" and A.name == "GW-01 Reordered", "refused %r" % bad)
# a taken name is refused (another family already uses it)
t, k = run({"timeline": "GW-01 Reordered", "name": "GW-02 Reordered"})
ok(t == "error" and A.name == "GW-01 Reordered" and OTHER.name == "GW-02 Reordered", "clash refused")

# rename from a BUILD: the whole family (clip + v1 + v2) follows, others untouched
t, k = run({"timeline": "GW-01 Reordered v2", "name": "  GW-05   Pace "})
ok(t == "renamed", "renamed event: %r" % (EV[-1],))
ok([A.name, A1.name, A2.name] == ["GW-05 Pace", "GW-05 Pace v1", "GW-05 Pace v2"], "family: %s" % [A.name, A1.name, A2.name])
ok(OTHER.name == "GW-02 Reordered" and EXTRA.name == "GW-01 Reordered Extra v1" and B.name == "GW-03 Spoken", "others untouched")
ok(k["renamed"]["GW-01 Reordered v2"] == "GW-05 Pace v2", "old->new map")
nk = E.tl_key(p, A)
ok(k["old_key"] == old_key and k["new_key"] == nk and nk != old_key, "keys reported")
ok(os.path.exists(os.path.join(E.CACHE, nk, "words.json")), "cache moved: no re-analyse")
pl = json.load(open(os.path.join(E.CACHE, nk, "plan.json")))
ok(pl["key"] == nk and pl["built"] == "GW-05 Pace v2", "plan follows: %r" % pl)
mk = json.load(open(os.path.join(E.EPI, "ep1", "made.json")))
ok(mk[0]["timeline"] == "GW-05 Pace" and mk[0]["long"] == "George 0m49 - x - Reordered" and mk[1]["timeline"] == "GW-02 Reordered", "made.json: %r" % mk)

# old-style family still works ('X FLOW vN')
C, C1 = TL("Old clip"), TL("Old clip FLOW v1")
TLS += [C, C1]
t, k = run({"timeline": "Old clip", "name": "GW-07 New"})
ok(t == "renamed" and C.name == "GW-07 New" and C1.name == "GW-07 New FLOW v1", "old ending kept: %s | %s" % (C.name, C1.name))

# Keep must not turn a short name into 'Current edit - ...'
names, o, n = E.rename_kept(p, [A, A1])
ok(names == {} and A.name == "GW-05 Pace", "keep leaves short names alone")
print("rename family ok")
