"""Short names: rename a tag everywhere (clips, builds, hook copies, tags.json) and hook copies never get a bare 'GW hook 6 2'."""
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


A, A1 = TL("GW-01 Reordered"), TL("GW-01 Reordered v1")
A2, H, H2 = TL("GW-02 Spoken"), TL("GW hook 6"), TL("GW hook 6 #2")
OTHER, ORPH = TL("AB-01 Spoken"), TL("GW-09 Gone v1")
TLS = [A, A1, A2, H, H2, OTHER, ORPH]


class P:
    def GetName(self): return "proj"
    def GetTimelineCount(self): return len(TLS)
    def GetTimelineByIndex(self, k): return TLS[k - 1]


p = P()
E.project = lambda: p
E.timeline_by_name = lambda pp, n: next((t for t in TLS if t.name == n), None)
E.flow_base = lambda pp, t: E.timeline_by_name(pp, E.FLOW_SUFFIX.sub("", t.GetName()))
E.set_tag("/v/george.mp4", "gw"); E.set_tag("/v/ab.mp4", "ab"); E.clip_number("/v/george.mp4", "GW", "C1")
ok(E.get_tag("/v/george.mp4") == "GW", "tag saved")


def run(a):
    EV.clear()
    try:
        E.cmd_rename_tag(a)
    except SystemExit:
        pass
    return EV[-1]


for bad in [{"old": "GW", "new": "X"}, {"old": "GW", "new": "AB"}, {"old": "ZZ", "new": "QQ"}]:
    t, k = run(bad)
    ok(t == "error" and A.name == "GW-01 Reordered", "refused %r" % bad)
TLS.append(TL("XY-02 Spoken"))
t, k = run({"old": "GW", "new": "XY"})
ok(t == "error" and A2.name == "GW-02 Spoken", "clash refused, nothing renamed")
TLS.pop()

os.makedirs(os.path.join(E.CACHE, "k1"), exist_ok=True)
PF = os.path.join(E.CACHE, "k1", "plan.json")
json.dump({"key": "k1", "captions": [{"text": "GW hook 6"}], "hooks": [{"id": "GW hook 6", "preset": 6}, {"id": "GW hook 6 #2"}]}, open(PF, "w"))
t, k = run({"old": "gw", "new": "xy"})
sp = json.load(open(PF))
ok([h["id"] for h in sp["hooks"]] == ["XY hook 6", "XY hook 6 #2"] and sp["hooks"][0]["preset"] == 6,
   "saved hook records follow the renamed copies: %r" % sp["hooks"])
ok(sp["captions"][0]["text"] == "GW hook 6", "caption text untouched")
ok(t == "tag_renamed", "event %r" % (EV[-1],))
ok([A.name, A1.name, A2.name, H.name, H2.name, ORPH.name] == ["XY-01 Reordered", "XY-01 Reordered v1", "XY-02 Spoken", "XY hook 6", "XY hook 6 #2", "XY-09 Gone v1"], "renamed: %s" % [x.name for x in TLS])
ok(OTHER.name == "AB-01 Spoken", "other tag untouched")
ok(E.get_tag("/v/george.mp4") == "XY" and E.get_tag("/v/ab.mp4") == "AB", "tags.json follows")
d = E._tags_load()
ok("GW" not in d["counts"] and d["counts"]["XY"] == 1, "counts moved: %r" % d["counts"])
ok(E.clip_number("/v/george.mp4", "XY", "C1") == 1, "same clip keeps its number")

# hook copy names: second copy of a hook gets '#2', not a bare ' 2'
ok(E.hook_copy_name(p, "XY", 6) == "XY hook 6 #3", "next free hook name: %s" % E.hook_copy_name(p, "XY", 6))
ok(E.hook_copy_name(p, "XY", 7) == "XY hook 7", "free hook name")
# E2E P2-8: the source clip label and the campaign's Posts/<timeline>.txt follow the tag
class Clip:
    def __init__(self, n, fp): self.n, self.fp = n, fp
    def GetName(self): return self.n
    def GetClipProperty(self, k): return self.fp if k == "File Path" else ""
    def SetClipProperty(self, k, v): self.n = v; return True
camp = os.path.join(tempfile.mkdtemp(), "Campaigns", "Rebel")
os.makedirs(os.path.join(camp, "Posts"))
src = os.path.join(camp, "Clips", "sleep.mp4")
os.makedirs(os.path.dirname(src)); open(src, "w").close()
open(os.path.join(camp, "Posts", "SL-01 Dream guest.txt"), "w").write("post")
srcclip = Clip("SL source", src)
class Folder:
    def GetClipList(self): return [srcclip]
    def GetSubFolderList(self): return []
class MPool:
    def GetRootFolder(self): return Folder()
class P2:
    def GetMediaPool(self): return MPool()
E.follow_tag_files(P2(), [src], "SL", "SLP", {"SL-01 Dream guest": "SLP-01 Dream guest"})
ok(srcclip.n == "SLP source", "source clip label follows: %s" % srcclip.n)
ok(sorted(os.listdir(os.path.join(camp, "Posts"))) == ["SLP-01 Dream guest.txt"], "post file follows")
print("rename tag ok")
