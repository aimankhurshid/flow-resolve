"""Bin layout (Aiman 2026-11-18, "confusing"): FLOW / 1 Sources, 2 Review, 3 Editing, Extras (Hooks, Temp); status maps to them; clip names carry the length; source label renamed."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None


def ok(c, m):
    if not c:
        print("FAIL: " + m); sys.exit(1)


class F:
    def __init__(self, n): self.n, self.subs, self.clips = n, [], []
    def GetName(self): return self.n
    def GetSubFolderList(self): return list(self.subs)
    def GetClipList(self): return list(self.clips)


class MP:
    def __init__(self): self.root = F("Master")
    def GetRootFolder(self): return self.root
    def AddSubFolder(self, parent, name):
        f = F(name); parent.subs.append(f); return f
    def _parent(self, x, f=None):
        f = f or self.root
        for s in f.subs:
            if s is x:
                return f
            r = self._parent(x, s)
            if r:
                return r
    def _clip_home(self, c, f=None):
        f = f or self.root
        if c in f.clips:
            return f
        for s in f.subs:
            r = self._clip_home(c, s)
            if r:
                return r
    def MoveClips(self, clips, dest):
        for c in clips:
            h = self._clip_home(c)
            if h:
                h.clips.remove(c)
            dest.clips.append(c)
        return True
    def MoveFolders(self, fs, dest):
        for x in fs:
            self._parent(x).subs.remove(x); dest.subs.append(x)
        return True
    def DeleteFolders(self, fs):
        for x in fs:
            self._parent(x).subs.remove(x)
        return True


mp = MP()
names = {s: E._clips_bin(mp, s).GetName() for s in ["To review", "Fix", "Skip", "Keep", "Temp", "Sources"]}
ok(names == {"To review": "2 Review", "Fix": "2 Review", "Skip": "2 Review", "Keep": "3 Editing", "Temp": "Temp", "Sources": "1 Sources"},
   "status -> bin: %s" % names)
E._clips_bin(mp, E.HOOK_BIN)


def tree(f):
    return {s.n: tree(s) for s in f.subs}


ok(tree(mp.root) == {"FLOW": {"1 Sources": {}, "2 Review": {}, "3 Editing": {}, "Extras": {"Temp": {}, "Hooks": {}}}},
   "one FLOW bin: sources, review, editing, extras: %s" % tree(mp.root))
ok(E._hook_bin(mp).n == "Hooks" and len(mp.root.subs) == 1, "hook bin lives under FLOW / Extras")

# his project has the old layout: contents move, old bins go, nothing is lost
old = MP()
fl = old.AddSubFolder(old.root, "FLOW")
for n, items in (("Clips", ["GW-02 Spoken 56s"]), ("Done", ["GW-01 Spoken 27s", "GW-01 Spoken 27s v1"]), ("Temp", ["old v1"])):
    old.AddSubFolder(fl, n).clips += items
hk = old.AddSubFolder(fl, "Hooks"); hk.clips += ["FLOW hook 2"]; old.AddSubFolder(hk, "used").clips += ["GW hook 2"]
E._bins_migrated.clear()
E._clips_bin(old, "To review")
t = tree(old.root)
ok(t == {"FLOW": {"2 Review": {}, "3 Editing": {}, "Extras": {"Temp": {}, "Hooks": {"used": {}}}}}, "old bins migrated: %s" % t)
fl2 = old.root.subs[0]
get = lambda *path: (lambda f: [f := E.find_folder(f, n) for n in path][-1])(fl2)
ok(get("2 Review").clips == ["GW-02 Spoken 56s"] and get("3 Editing").clips == ["GW-01 Spoken 27s", "GW-01 Spoken 27s v1"],
   "clips moved with their bins")
ok(get("Extras", "Temp").clips == ["old v1"] and get("Extras", "Hooks").clips == ["FLOW hook 2"] and get("Extras", "Hooks", "used").clips == ["GW hook 2"],
   "hooks + temp under Extras, hook copies kept")

# Make clips puts the source video in 1 Sources
srcmp = MP(); vid = "George washington.mp4"; srcmp.root.clips.append(vid)
E._bins_migrated.clear()
E.move_to_sources(srcmp, vid)
ok(E._clips_bin(srcmp, "Sources").clips == [vid] and vid not in srcmp.root.clips, "source video moved to FLOW / 1 Sources")

# archive pattern: same clip made again with another length still replaces the older one
import re
pat = re.compile(r"^%s( \d+s)?( \d+)?$" % re.escape("GW-01 Spoken"))
ok(pat.match("GW-01 Spoken 55s") and pat.match("GW-01 Spoken") and pat.match("GW-01 Spoken 55s 2"), "archive matches old/new names")
ok(not pat.match("GW-01 Spoken 55s v2") and not pat.match("GW-01 Spoken v4"), "archive leaves builds alone")


class Src:
    def __init__(self, n): self.n = n
    def GetName(self): return self.n
    def SetClipProperty(self, k, v): self.n = v; return True


s = Src("George washington.mp4"); E.rename_source_clip(s, "GW")
ok(s.n == "GW source", "source label: %s" % s.n)
E.rename_source_clip(None, "GW")
print("bin layout ok")
# numbers follow pick order for new clips
d = E._tags_load(); d["clips"] = {}; d["counts"] = {}; E._tags_save(d)
for cid in sorted(["S02", "S01", "S03"]):
    E.clip_number("/x/a.mp4", "ZZ", cid)
ok([E.clip_number("/x/a.mp4", "ZZ", c) for c in ("S01", "S02", "S03")] == [1, 2, 3], "numbers in pick order")
print("numbering ok")
u = E._hook_bin(mp, "used")
hb = E._hook_bin(mp)
ok(u.n == "used" and u in hb.subs and len(mp.root.subs) == 1, "used hook copies bin is FLOW / Extras / Hooks / used")
print("hook bin ok")
