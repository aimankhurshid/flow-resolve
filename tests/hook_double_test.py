"""Hook drawn 2-3 times (bug 2026-11-17, GW-01 Spoken v3/v4): a stray 'GW hook 15' on the clean clip came along into
every build, and the old-style plan.hook was built in next to the placed hook record that Rebuild puts back.
Builds now delete stray hook copies (tidy timeline) and skip plan.hook when a placed hook covers it."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E

fails = []
def t(name, ok):
    if not ok:
        fails.append(name)

old = {"preset": 15, "mode": "adapt", "range": [108171, 108198], "picked": True}
rec = {"id": "GW hook 15 #2", "preset": 15, "range": [108171, 108198], "words": [["the", 108171, 108175]]}
t("placed hook covers plan.hook: not built in", E.built_in_hook(old, [rec]) is None)
t("no placed hooks: plan.hook built", E.built_in_hook(old, []) is old)
t("placed hook elsewhere: plan.hook built", E.built_in_hook(old, [dict(rec, range=[108300, 108330])]) is old)
t("no plan.hook", E.built_in_hook(None, [rec]) is None)


class Item:
    def __init__(self, name):
        self.name, self.on = name, True

    def GetName(self):
        return self.name

    def GetClipEnabled(self):
        return self.on

    def SetClipEnabled(self, v):
        self.on = v


class TL:
    def __init__(self, tracks):
        self.tracks = tracks

    def GetItemListInTrack(self, kind, tr):
        return self.tracks.get(tr, [])

    def DeleteClips(self, items):
        for k in self.tracks:
            self.tracks[k] = [i for i in self.tracks[k] if i not in items]
        return True


h1, h2, h3, cap, other = Item("GW hook 15"), Item("GW hook 15"), Item("FLOW hook 6 - pays"), Item("Fusion Title"), Item("B-roll.mp4")
nt = TL({2: [h1], 3: [h2], 4: [cap, h3], 5: [other]})
n = E.delete_stray_hooks(nt, range(2, 6))
t("stray hook copies deleted", n == 3 and nt.tracks[2] == [] and nt.tracks[3] == [] and nt.tracks[4] == [cap])
t("captions and footage left alone", cap.on and other.on and nt.tracks[5] == [other])

print("hook double ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
