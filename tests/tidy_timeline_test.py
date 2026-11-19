"""Tidy timeline (Aiman 2026-11-17): hooks share fixed tracks, captions under a hook are deleted (the record keeps
them), empty tracks only drop at the top, Rebuild takes the old build's name and deletes the old build."""
import json, os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E

fails = []
def t(name, ok):
    if not ok:
        fails.append(name)


class It:
    def __init__(self, name, a, b, on=True):
        self.n, self.a, self.b, self.on = name, a, b, on
    def GetName(self): return self.n
    def GetStart(self): return self.a
    def GetEnd(self): return self.b
    def GetClipEnabled(self): return self.on
    def SetClipEnabled(self, v): self.on = v
    def GetMarkers(self): return getattr(self, "marks", {})


class TL:
    def __init__(self, name, tracks):
        self.name, self.tracks = name, tracks
    def GetName(self): return self.name
    def SetName(self, n):
        self.name = n
        return True
    def GetTrackCount(self, kind): return len(self.tracks)
    def GetItemListInTrack(self, kind, k): return self.tracks[k - 1] if 0 < k <= len(self.tracks) else []
    def DeleteTrack(self, kind, k):
        del self.tracks[k - 1]
        return True
    def DeleteClips(self, items):
        self.tracks = [[i for i in tr if i not in items] for tr in self.tracks]
        return True
    def GetUniqueId(self): return "id-" + str(id(self))


# 1. hooks share tracks: first free tracks above the captions, new tracks only past the top
cap = [It("Fusion Title", 0, 50), It("Fusion Title", 50, 100)]
tl = TL("GW-01 Spoken v1", [[It("clip.mp4", 0, 100)], cap, [], []])
t("empty tracks above captions are reused", E.hook_tracks_for(tl, 2, 10, 40) == [3, 4])
tl.tracks[2] = [It("GW hook 15", 10, 40)]
tl.tracks[3] = [It("GW hook 15", 12, 40)]
t("a second hook at another time shares the same tracks", E.hook_tracks_for(tl, 2, 60, 90) == [3, 4])
t("an overlapping hook goes above (past the top)", E.hook_tracks_for(tl, 2, 20, 30) == [5, 6])

# E2E P2-6 (live 2026-11-19): watermark on V5, Remove hook then Apply hook put the lines on V6/V7, V3/V4 left empty
wmk = It("RebelAudio_AILogo.png", 0, 100)
wmk.marks = {0: {"customData": "flow:watermark"}}
tlw = TL("SLP-01 Dream guest v1", [[It("clip.mp4", 0, 100)], cap, [], [], [wmk]])
t("hook reuses the empty hook tracks under a watermark", E.hook_tracks_for(tlw, 2, 10, 40) == [3, 4])

# empty tracks drop only at the top
tl2 = TL("x", [[It("clip.mp4", 0, 1)], [], [It("Fusion Title", 0, 1)], [], []])
t("top empty tracks dropped, lower empty kept", E.drop_top_empty_tracks(tl2) == 2 and len(tl2.tracks) == 3 and tl2.tracks[1] == [])

# 2. remove hook: clips deleted, deleted captions come back in the plan as needing Rebuild
key = "k1"
os.makedirs(os.path.join(E.CACHE, key), exist_ok=True)
pf = os.path.join(E.CACHE, key, "plan.json")
rec = {"id": "GW hook 15", "timeline": "GW-01 Spoken v1", "preset": 15, "range": [10, 40],
       "lines": [{"track": 3, "start": 10}, {"track": 4, "start": 12}], "off": [0], "texts": [],
       "caps": [{"start": 0, "end": 50, "text": "Hey there", "style": "S"}]}
json.dump({"key": key, "captions": [{"start": 50, "end": 100, "text": "rest", "style": "S"}], "hooks": [rec]}, open(pf, "w"))
tl.tracks[1] = [cap[1]]     # the hook deleted the caption under it
missing = E.take_off_hook(None, tl, rec, pf)
sp = json.load(open(pf))
t("hook clips deleted and its top tracks dropped", len(tl.tracks) == 2)
t("deleted caption reported for Rebuild", [c["start"] for c in missing] == [0])
t("saved plan has the caption back and no hook", [c["start"] for c in sp["captions"]] == [0, 50] and sp["hooks"] == [])

# old record (switched-off caption): switched back on, nothing missing
off = It("Fusion Title", 0, 50, on=False)
tl3 = TL("v", [[It("clip.mp4", 0, 100)], [off, cap[1]], [It("GW hook 6", 10, 40)]])
rec3 = dict(rec, lines=[{"track": 3, "start": 10}])
json.dump({"key": key, "captions": [], "hooks": [rec3]}, open(pf, "w"))
t("old switched-off caption comes back on", E.take_off_hook(None, tl3, rec3, pf) == [] and off.on)

# 5. rebuild replaces in place
class MP:
    def __init__(self, p): self.p = p
    def DeleteTimelines(self, tls):
        self.p.tls = [x for x in self.p.tls if x not in tls]
        return True

class P:
    def __init__(self, tls):
        self.tls = tls
        self.mp = MP(self)
    def GetTimelineCount(self): return len(self.tls)
    def GetTimelineByIndex(self, k): return self.tls[k - 1]
    def GetMediaPool(self): return self.mp

clean, v3, v4, other = TL("GW-01 Spoken", []), TL("GW-01 Spoken v3", []), TL("GW-01 Spoken v4", []), TL("GW-02 Spoken v1", [])
new = TL("GW-01 Spoken v5", [])
p = P([clean, v3, v4, other, new])
E.timeline_by_name = lambda pp, n: next((x for x in pp.tls if x.GetName() == n), None)
name, gone = E.replace_old_builds(p, new, "GW-01 Spoken v5", "GW-01 Spoken v3")
t("new build takes the last build's name", name == "GW-01 Spoken v3" and new.GetName() == "GW-01 Spoken v3")
t("old builds deleted, clean clip and other clips kept", sorted(gone) == ["GW-01 Spoken v3", "GW-01 Spoken v4"] and p.tls == [clean, other, new])
p2 = P([clean, new2 := TL("GW-01 Spoken v1", [])])
t("first build keeps its own name", E.replace_old_builds(p2, new2, "GW-01 Spoken v1") == ("GW-01 Spoken v1", []))

print("tidy timeline ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
