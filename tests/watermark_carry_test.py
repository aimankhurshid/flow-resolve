"""E2E P2-5 (live 2026-11-19): Rebuild made a fresh build and the watermark added to the old one was gone, no message.
Now the watermark keeps its settings in a flow:watermark marker, Rebuild reads them off the old build and re-places it."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_engine as E


class It:
    def __init__(self, name, marks=None): self.name, self.marks = name, marks or {}
    def GetName(self): return self.name
    def GetMarkers(self): return self.marks
    def GetMediaPoolItem(self): return None


class TL:
    def __init__(self, name, tracks): self.name, self.tracks = name, tracks
    def GetName(self): return self.name
    def SetName(self, n): self.name = n; return True
    def GetTrackCount(self, kind): return len(self.tracks)
    def GetItemListInTrack(self, kind, n): return self.tracks[n - 1]
    def GetUniqueId(self): return id(self)


class MP:
    def __init__(self, p): self.p = p
    def DeleteTimelines(self, tls):
        self.p.tls = [x for x in self.p.tls if x not in tls]
        return True


class P:
    def __init__(self, tls): self.tls, self.mp = tls, MP(self)
    def GetTimelineCount(self): return len(self.tls)
    def GetTimelineByIndex(self, k): return self.tls[k - 1]
    def GetMediaPool(self): return self.mp


wm = {"file": "/x/RebelAudio_AILogo.png", "pos": "tl", "size": 20}
mark = {0: {"customData": "flow:watermark", "note": json.dumps(wm)}}
old = TL("SLP-01 Dream guest v1", [[It("clip.mp4")], [It("Glow Pop Up")], [It("RebelAudio_AILogo.png", mark)]])
new = TL("SLP-01 Dream guest v2", [[It("clip.mp4")], [It("Glow Pop Up")]])
p = P([TL("SLP-01 Dream guest", []), old, new])
E.timeline_by_name = lambda pp, n: next((x for x in pp.tls if x.GetName() == n), None)
E.drop_unused_hook_copies = lambda pp, names: 0

assert E.watermark_args(old) == wm
assert E.watermark_args(new) is None
name, gone = E.replace_old_builds(p, new, "SLP-01 Dream guest v2", "SLP-01 Dream guest v1")
assert gone == ["SLP-01 Dream guest v1"], gone
assert E.replace_old_builds.watermark == wm, "Rebuild must read the old build's watermark before deleting it"

calls, logs = [], []
E.place_watermark = lambda pp, t, a: calls.append((t.GetName(), a)) or {}
E.log = logs.append
assert E.carry_watermark(p, new, wm) is True and calls == [("SLP-01 Dream guest v1", wm)]
def boom(pp, t, a): raise E.WatermarkError("Watermark file not found: /x")
E.place_watermark = boom
assert E.carry_watermark(p, new, wm) is False and "Add it again" in logs[-1]
assert E.carry_watermark(p, new, None) is None

src = open(os.path.join(os.path.dirname(__file__), "..", "engine", "flow_engine.py")).read()
assert '"flow:watermark")' in src, "the watermark must save its settings on the timeline"
# E2E P2-7: clips_post looks at the timeline for the watermark
class Item2(It):
    def GetClipEnabled(self): return True
class R_:
    def __init__(self, p): self.p = p
    def GetProjectManager(self): return self
    def GetCurrentProject(self): return self.p
wt = TL("W", [[It("clip.mp4")], [Item2("logo.png", mark)]])
nt_ = TL("N", [[It("clip.mp4")], [Item2("Glow Pop Up")]])
E.R = lambda strict=True: R_(P([wt, nt_]))
assert E.timeline_has_logo("W") is True and E.timeline_has_logo("N") is False and E.timeline_has_logo("gone") is None
print("watermark carried on Rebuild ok")
