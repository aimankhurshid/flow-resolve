"""Keep renames to 'Current edit - 0m22 <title>' (2026-11-16, he picked the format). FLOW finds a clip by a key that
includes its name, so the rename must carry the clip's cache folder (transcript, plan, draft) and made.json along, or
the clip would need analysing again. Two kept versions of one clip get the version on the end, never a clash."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


N = E.current_edit_name
ok(N("George washington 0m22 - Mike Majlak meets George - Spoken") == "Current edit - 0m22 Mike Majlak meets George", N("George washington 0m22 - Mike Majlak meets George - Spoken"))
ok(N("Current edit - 0m22 X") == "Current edit - 0m22 X", "already renamed: unchanged")
ok(N("Current edit - 0m22 A - Spoken") == "Current edit - 0m22 A - Spoken", "already renamed, with a dash in it: unchanged")
ok(N("GW 0m49 - People being - Reordered", {"Current edit - 0m49 People being"}) == "Current edit - 0m49 People being (Reordered)", "clash: version goes on the end")
ok(N("my own edit") == "Current edit - my own edit", "no pattern: whole name kept")


class TL:
    def __init__(self, name): self.name = name
    def GetName(self): return self.name
    def SetName(self, n): self.name = n; return True
    def GetStartFrame(self): return 0
    def GetEndFrame(self): return 100
    def GetItemListInTrack(self, *a): return []


A = TL("GW 0m22 - Mike meets George - Spoken"); A1 = TL("GW 0m22 - Mike meets George - Spoken FLOW v2")
TLS = [A, A1, TL("GW 0m49 - Other - Spoken")]


class P:
    def GetName(self): return "proj"
    def GetTimelineCount(self): return len(TLS)
    def GetTimelineByIndex(self, k): return TLS[k - 1]


p = P()
old_key = E.tl_key(p, A)
d = os.path.join(E.CACHE, old_key); os.makedirs(d)
json.dump({"key": old_key, "built": A1.name, "captions": [1]}, open(os.path.join(d, "plan.json"), "w"))
json.dump({"key": old_key, "n": 1, "captions": [{"text": "MY EDIT"}]}, open(os.path.join(d, "draft.json"), "w"))
open(os.path.join(d, "words.json"), "w").write("{}")
os.makedirs(os.path.join(E.EPI, "ep1"))
json.dump([{"timeline": A.name, "status": "keep"}, {"timeline": "GW 0m49 - Other - Spoken"}], open(os.path.join(E.EPI, "ep1", "made.json"), "w"))

names, ok_, new_key = E.rename_kept(p, [A, A1])
ok(A.name == "Current edit - 0m22 Mike meets George" and A1.name == "Current edit - 0m22 Mike meets George FLOW v2", "renamed: %s | %s" % (A.name, A1.name))
ok(ok_ == old_key and new_key == E.tl_key(p, A) and new_key != old_key, "keys reported")
nd = os.path.join(E.CACHE, new_key)
ok(os.path.exists(os.path.join(nd, "words.json")), "the transcript moved with it: no re-analyse")
pl = json.load(open(os.path.join(nd, "plan.json")))
ok(pl["key"] == new_key and pl["built"] == A1.name, "plan points at the new key and new build name: %r" % pl)
ok(json.load(open(os.path.join(nd, "draft.json")))["key"] == new_key, "unapplied edits (draft) follow too")
md = json.load(open(os.path.join(E.EPI, "ep1", "made.json")))
ok(md[0]["timeline"] == A.name and md[1]["timeline"] == "GW 0m49 - Other - Spoken", "made.json: renamed one updated, other untouched")
ok(E.rename_kept(p, [A, A1])[0] == {}, "Keep again: no second rename")
print("keep rename ok")
