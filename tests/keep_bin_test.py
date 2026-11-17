"""'Keep this one' (2026-11-16: too many timelines, he wants what he works on in one place): the clean clip and its live
FLOW builds move to 'FLOW clips / Keep'; versions in Old stay there; other clips are untouched; a rebuild after that
lands in Keep too; a hook style copy is refused. Moved, never deleted."""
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
    def __init__(self, name, where): self.item = Item(name); where.clips.append(self.item)
    def GetMediaPoolItem(self): return self.item
    def GetName(self): return self.item.name


review, old, hooks = Folder(E.REVIEW_BIN), Folder(E.OLD_BIN), Folder("Hooks")
extras = Folder("Extras", [old])
clips = Folder(E.CLIPS_BIN, [review, extras])
root = Folder("Master", [clips, hooks])
ALL = lambda: [root, hooks, clips, extras, old] + [s for s in clips.subs if s is not extras]


class MP:
    def GetRootFolder(self): return root
    def AddSubFolder(self, parent, name): f = Folder(name); parent.subs.append(f); return f
    def MoveClips(self, items, dest):
        for f in ALL():
            f.clips = [c for c in f.clips if c not in items]
        dest.clips.extend(items)
        return True


A = TL("GW 0m22 - Spoken", review); A1 = TL("GW 0m22 - Spoken FLOW v1", old); A2 = TL("GW 0m22 - Spoken FLOW v2", review)
B = TL("GW 0m49 - Spoken", review); B1 = TL("GW 0m49 - Spoken FLOW v1", review)
H = TL("FLOW hook 6 - People being mad", hooks)
TLS = [A, A1, A2, B, B1, H]


class P:
    def GetTimelineCount(self): return len(TLS)
    def GetTimelineByIndex(self, k):          # Resolve hands out a new proxy object on every call (live bug: listed twice)
        c = TL.__new__(TL); c.item = TLS[k - 1].item; return c


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


mp, p = MP(), P()
kept, failed, _ = E.keep_together(p, mp, A2)                 # pressed on the FLOW build he is editing
keep = E.find_folder(clips, E.KEEP_BIN)
ok(keep and kept == [A.GetName(), A2.GetName()] and not failed, "build + its clean clip go to Keep: %r %r" % (kept, failed))
ok(A.item in keep.clips and A2.item in keep.clips, "both are in Keep")
ok(A1.item in old.clips, "an older version in Old stays in Old")
ok(B.item in review.clips and B1.item in review.clips, "another clip is untouched")
A3 = TL("GW 0m22 - Spoken FLOW v3", hooks); TLS.append(A3)
ok(E.place_next_to(mp, A3, A) == E.KEEP_BIN, "a rebuild after Keep lands in Keep too")
kept, _, _ = E.keep_together(p, mp, B)                       # pressed on the clean clip
ok(sorted(kept) == sorted([B.GetName(), B1.GetName()]), "from the clean clip its builds come along: %r" % kept)
try:
    E.keep_together(p, mp, H); ok(False, "a hook style copy must be refused")
except SystemExit:
    pass
ok(H.item in hooks.clips, "the hook copy did not move")
print("keep bin ok")
