"""A new FLOW timeline goes into its source's bin, not whatever media pool folder is current (bug 2026-11-16: S01
FLOW v1 landed in 'Old (delete me)', S02 in 'FLOW hooks'). A source in the Old bin sends it to 'To review'."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None


class Item:
    n = 0
    def __init__(self, name): Item.n += 1; self.id = "id%d" % Item.n; self.name = name
    def GetUniqueId(self): return self.id
    def GetName(self): return self.name


class Folder:
    def __init__(self, name, subs=()): self.name, self.clips, self.subs = name, [], list(subs)
    def GetName(self): return self.name
    def GetClipList(self): return list(self.clips)
    def GetSubFolderList(self): return list(self.subs)


class TL:
    def __init__(self, item): self.item = item
    def GetMediaPoolItem(self): return self.item
    def GetName(self): return self.item.name


review, old, hooks = Folder(E.REVIEW_BIN), Folder(E.OLD_BIN), Folder("Hooks")
extras = Folder("Extras", [old])
clips = Folder(E.CLIPS_BIN, [review, extras])
root = Folder("Master", [clips, hooks])


class MP:
    def GetRootFolder(self): return root
    def AddSubFolder(self, parent, name): f = Folder(name); parent.subs.append(f); return f
    def MoveClips(self, items, dest):
        for f in [root, clips, review, old, hooks, extras]:
            f.clips = [c for c in f.clips if c not in items]
        dest.clips.extend(items)
        return True


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


mp = MP()
src = TL(Item("GW 0m22 - Spoken")); review.clips.append(src.item)
nt = TL(Item("GW 0m22 - Spoken FLOW v1")); hooks.clips.append(nt.item)      # landed in the current folder
ok(E.place_next_to(mp, nt, src) == E.REVIEW_BIN and nt.item in review.clips and nt.item not in hooks.clips,
   "new timeline must go next to its source")

src2 = TL(Item("GW old")); old.clips.append(src2.item)
nt2 = TL(Item("GW old FLOW v1")); old.clips.append(nt2.item)
ok(E.place_next_to(mp, nt2, src2) == E.REVIEW_BIN and nt2.item in review.clips, "never leave a new build in the Old bin")

src3 = TL(Item("my own edit")); root.clips.append(src3.item)
nt3 = TL(Item("my own edit FLOW v1")); hooks.clips.append(nt3.item)
ok(E.place_next_to(mp, nt3, src3) == "Master" and nt3.item in root.clips, "a timeline in Master gets its build in Master")
print("build bin ok")
