"""One-clip layout: bins FLOW / Clips, Done, Hooks, Temp; status maps to them; clip names carry the length; source label renamed."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None


def ok(c, m):
    if not c:
        print("FAIL: " + m); sys.exit(1)


class F:
    def __init__(self, n): self.n, self.subs = n, []
    def GetName(self): return self.n
    def GetSubFolderList(self): return list(self.subs)


class MP:
    def __init__(self): self.root = F("Master")
    def GetRootFolder(self): return self.root
    def AddSubFolder(self, parent, name):
        f = F(name); parent.subs.append(f); return f


mp = MP()
names = {s: E._clips_bin(mp, s).GetName() for s in ["To review", "Fix", "Skip", "Keep", "Temp"]}
ok(names == {"To review": "Clips", "Fix": "Clips", "Skip": "Clips", "Keep": "Done", "Temp": "Temp"}, "status -> bin: %s" % names)
E._clips_bin(mp, E.HOOK_BIN)
tree = [(f.n, sorted(s.n for s in f.subs)) for f in mp.root.subs]
ok(tree == [("FLOW", ["Clips", "Done", "Hooks", "Temp"])], "exactly one FLOW bin with 4 sub-bins: %s" % tree)
ok(E._hook_bin(mp).n == "Hooks" and len(mp.root.subs) == 1, "hook bin lives under FLOW")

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
ok(u.n == "used" and u in hb.subs and len(mp.root.subs) == 1, "used hook copies bin is FLOW / Hooks / used")
print("hook bin ok")
