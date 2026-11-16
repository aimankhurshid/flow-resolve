"""Find clips: timelines per clip, review bins, proxy check, smart picks. A fake Resolve, no Resolve needed."""
import sys, os, json, io, contextlib, tempfile
TOOLS = tempfile.mkdtemp()
os.environ["FLOW_TOOLS"] = TOOLS
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as fe

KEY = "m_test"
FILE = "/x/ep.mp4"
words = [["so", 10.0, 10.2], ["what", 10.3, 10.6], ["happened?", 10.7, 11.2], ["well", 14.0, 14.3], ["it", 14.4, 14.6], ["was", 14.7, 15.0], ["wild.", 15.1, 15.6],
         ["hello", 30.0, 30.4], ["there.", 30.5, 31.0], ["friend", 36.0, 36.5], ["bye.", 36.6, 37.0]]
segs = [["So what happened?", 10.0, 11.2], ["Well it was wild.", 14.0, 15.6], ["Hello there", 30.0, 31.0], ["friend bye", 36.0, 37.0]]
os.makedirs(TOOLS + "/cache/" + KEY); os.makedirs(TOOLS + "/episodes/" + KEY)
json.dump({"file": FILE, "duration": 60, "words": words, "segments": segs}, open(TOOLS + "/cache/%s/transcript.json" % KEY, "w"))
clips = [{"id": "C01", "start": 10.0, "end": 15.6, "dur": 5.6, "score": 7, "adj": 7, "hook": "so what happened", "why": ["hot take"], "tags": ["Q&A"],
          "setup": {"start": 2.0, "end": 4.0}, "order": [[14.0, 15.6], [10.0, 11.2]]},
         {"id": "C02", "start": 30.0, "end": 37.0, "dur": 7, "score": 5, "adj": 5, "hook": "hello", "why": [], "tags": ["moment"]}]
json.dump({"key": KEY, "file": FILE, "duration": 60, "info": {}, "pack": "x", "clips": clips, "stats": {}, "laughs": []}, open(TOOLS + "/episodes/%s/episode.json" % KEY, "w"))

class Media:
    def __init__(s, props): s.props = props
    def GetClipProperty(s, k=None):
        return dict(s.props) if k is None else s.props.get(k)
class Folder:
    def __init__(s, n): s.n, s.subs, s.clips = n, [], []
    def GetName(s): return s.n
    def GetSubFolderList(s): return s.subs
    def GetClipList(s): return s.clips
class Item:
    def __init__(s): s.props, s.fades = {}, None
    def SetProperty(s, k, v): s.props[k] = v; return True
    def SetFades(s, f): s.fades = dict(f); return True
class TL:
    def __init__(s, n): s.n, s.items, s.mp = n, 0, None
    def GetName(s): return s.n
    def GetMediaPoolItem(s): return Media({"Clip Name": s.n})
    def GetStartFrame(s): return 90000
    def GetEndFrame(s): return 90000 + s.items
    def GetSetting(s, k): return "25"
    def SetSetting(s, k, v): s.set = getattr(s, 'set', {}); s.set[k] = v; return True
    def GetTrackCount(s, k): return 1
    def AddMarker(s, f, c, n, note, d, cd): s.markers = getattr(s, "markers", []) + [(f, c, n, d, cd)]; return True
    def GetItemListInTrack(s, k, i): return list(getattr(s, "aitems", [])) if k == "audio" else []
class MP:
    def __init__(s, src): s.root = Folder("Master"); s.root.clips = [src] if src else []; s.cur = s.root; s.appended = []; s.deleted = []; s.moves = []; s.refuse = False; s.p = None
    def GetRootFolder(s): return s.root
    def GetCurrentFolder(s): return s.cur
    def SetCurrentFolder(s, f): s.cur = f; return True
    def AddSubFolder(s, parent, name): f = Folder(name); parent.subs.append(f); return f
    def CreateEmptyTimeline(s, name):
        if name in [t.n for t in s.p.tls]: return None
        t = TL(name); s.p.tls.append(t); s.p.created_in = getattr(s.p, "created_in", []) + [(name, s.cur.n)]; return t
    def AppendToTimeline(s, infos):
        if s.refuse: return []
        s.appended.append(infos); s.p.cur.items += sum(i["endFrame"] - i["startFrame"] for i in infos); v = [Item() for _ in infos]; s.p.cur.vitems = v; s.p.cur.aitems = [Item() for _ in infos]; return v
    def DeleteTimelines(s, tl): s.deleted += [t.n for t in tl]; s.p.tls = [t for t in s.p.tls if t not in tl]; return True
    def MoveClips(s, items, folder): s.moves.append(([i.props["Clip Name"] for i in items], folder.n)); return True
class Proj:
    def __init__(s, src):
        s.tls = [TL("My edit")]; s.cur = s.tls[0]; s.mp = MP(src); s.mp.p = s
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, k): return s.tls[k - 1]
    def GetCurrentTimeline(s): return s.cur
    def SetCurrentTimeline(s, t): s.cur = t; return True
    def GetMediaPool(s): return s.mp
    def GetSetting(s, k): return "1"

def run(fn, args):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): fn(args)
    except SystemExit: pass
    return json.loads(buf.getvalue().strip().splitlines()[-1])

fails = []
def t(n, c):
    if not c: fails.append(n)
fe.save = lambda: None
fe._R = type("R", (), {"SCALE_USE_PROJECT": 0, "SCALE_FIT": 2, "SCALE_FILL": 3})()
src = Media({"File Path": FILE, "FPS": "25"})
P = Proj(src); fe.project = lambda: P
r = run(fe.cmd_clips_make, {"key": KEY, "clips": clips, "variants": ["spoken", "context", "reorder"]})
names = [m["timeline"] for m in r["made"]]
t("clip 1 gets spoken, context and reorder; clip 2 only spoken", [(m["id"], m["variant"]) for m in r["made"]] == [("C01", "spoken"), ("C01", "context"), ("C01", "reorder"), ("C02", "spoken")])
t("names carry video, time and which version", names[0].startswith("ep 0m10") and names[0].endswith("Spoken") and names[1].endswith("With context"))
t("timelines made inside FLOW clips / To review", all(f == "To review" for _, f in P.created_in))
top = [f for f in P.mp.root.subs if f.n == "FLOW clips"]
t("the bin tree exists", top and [f.n for f in top[0].subs] == ["To review"])
t("current folder is put back", P.mp.cur is P.mp.root)
t("the user's own timeline is open again", P.cur.n == "My edit")
sp = P.mp.appended[0]
t("dead air is cut in the spoken version", len(sp) == 2 and sp[0]["endFrame"] <= sp[1]["startFrame"])
t("frames are ints in the clip's own fps", all(isinstance(i["startFrame"], int) and i["endFrame"] > i["startFrame"] for g in P.mp.appended for i in g))
t("context version starts with the setup, with room before and after it", 38 <= P.mp.appended[1][0]["startFrame"] <= 50 and P.mp.appended[1][0]["endFrame"] >= 100)
t("reorder plays the later line first, with room before it", 335 <= P.mp.appended[2][0]["startFrame"] <= 350)
t("made.json written", len(json.load(open(TOOLS + "/episodes/%s/made.json" % KEY))) == 4)
same = run(fe.cmd_clips_make, {"key": KEY, "clips": clips[1:], "variants": ["spoken"]})
t("same clip, same settings, still there: not made again", same["made"] == [] and [m["timeline"] for m in same["same"]] == [names[3]])
r2 = run(fe.cmd_clips_make, {"key": KEY, "clips": clips[1:], "variants": ["spoken"], "remake": True})
sh = run(fe.cmd_clips_make, {"key": KEY, "clips": clips[1:], "variants": ["spoken"], "shape": "4x5"})
t("shape sets the timeline size", any(getattr(x, "set", {}).get("timelineResolutionHeight") == "1350" for x in P.tls) and sh["warn"] == [])
t("a second run never reuses a name", r2["made"][0]["timeline"] != names[3] and r2["made"][0]["timeline"].startswith(names[3]))
P.mp.refuse = True
r3 = run(fe.cmd_clips_make, {"key": KEY, "clips": clips[1:], "variants": ["spoken"]})
t("a failed append is reported and cleaned up", len(r3["failed"]) == 1 and P.mp.deleted)
t("the open timeline survives a failure", P.cur.n == "My edit")
# review
P.mp.refuse = False
rv = run(fe.cmd_clip_review, {"key": KEY, "items": [{"timeline": names[0], "id": "C01", "status": "keep", "reason": "great hook"}, {"timeline": names[3], "id": "C02", "status": "skip"}, {"timeline": "nope", "id": "C09", "status": "keep"}]})
t("keep and skip move to their bins", [m[1] for m in P.mp.moves if m[1] in ("Keep", "Skip")] == ["Keep", "Skip"])
t("the earlier re-made copy went to Old (delete me), not deleted", any(m[1] == "Old (delete me)" for m in P.mp.moves[:-0 or None]) and not [d for d in P.mp.deleted if "Spoken" in d and d == names[0]])
t("a missing timeline is reported, not guessed", rv["failed"] == ["nope"])
lines = [json.loads(l) for l in open(TOOLS + "/data/reference/notes/clip_reviews.jsonl")]
t("choices are logged with tags", len(lines) == 2 and lines[0]["tags"] == ["Q&A"] and lines[0]["reason"] == "great hook")
t("made.json status updated", [m["status"] for m in json.load(open(TOOLS + "/episodes/%s/made.json" % KEY)) if m["timeline"] == names[0]] == ["keep"])
t("log is read back", len(fe._read_reviews()) == 2)
# the same button pressed again: still moves, but is not counted twice
for _ in range(3):
    run(fe.cmd_clip_review, {"key": KEY, "items": [{"timeline": names[0], "id": "C01", "status": "keep", "reason": "great hook"}]})
t("pressing Keep again does not log it again", len([l for l in open(TOOLS + "/data/reference/notes/clip_reviews.jsonl")]) == 2)
# changing your mind: the newest verdict is the one that counts, and an old log with repeats is read as one verdict
run(fe.cmd_clip_review, {"key": KEY, "items": [{"timeline": names[0], "id": "C01", "status": "skip", "reason": "boring"}]})
dup = {"key": KEY, "timeline": names[3], "status": "skip", "reason": "boring"}
with open(TOOLS + "/data/reference/notes/clip_reviews.jsonl", "a") as _f:
    _f.write((json.dumps(dup) + "\n") * 5)
rr = fe._read_reviews()
t("newest verdict wins per timeline", [r["status"] for r in rr if r["timeline"] == names[0]] == ["skip"] and len(rr) == 2)
t("repeated lines count once", len([r for r in rr if r["timeline"] == names[3]]) == 1)
# un-selecting: back to To review, and it no longer counts as a verdict
run(fe.cmd_clip_review, {"key": KEY, "items": [{"timeline": names[0], "id": "C01", "status": "review", "reason": "boring"}]})
t("un-select moves it back to To review", P.mp.moves[-1][1] == "To review")
t("un-selected clip is not a skip/fix/keep any more", [r["status"] for r in fe._read_reviews() if r["timeline"] == names[0]] == ["review"]
  and __import__("flow_learn").threshold_from_reviews([r for r in fe._read_reviews() if r["timeline"] == names[0]], base=0.6) == 0.6)
# proxy
src.props["Proxy"] = "None"
t("no proxy reported", run(fe.cmd_proxy_check, {"file": FILE})["ok"] is False)
src.props["Proxy Media Path"] = "/p/ep_proxy.mov"
t("proxy path means proxy", run(fe.cmd_proxy_check, {"file": FILE})["ok"] is True)
t("clip not in the pool is unknown, not a guess", run(fe.cmd_proxy_check, {"file": "/other.mp4"})["ok"] is None)
# smart picks
json.dump({"clips": [{"start": 30, "end": 37, "title": "Big reveal", "why": "payoff", "tags": ["story"], "setup": {"start": 10, "end": 11.2}}, {"start": "x"}]}, open(TOOLS + "/episodes/%s/smart.json" % KEY, "w"))
ep = run(fe.cmd_episode_load, {"key": KEY})
t("smart picks come first and are marked", ep["clips"][0].get("smart") and ep["clips"][0]["title"] == "Big reveal" and ep["smart"] == 1)
t("a broken smart entry is skipped", len(ep["clips"]) == 3)
sp = run(fe.cmd_clips_shape, {"items": [{"timeline": names[1]}, {"timeline": "nope"}], "shape": "1x1"})
pu = run(fe.cmd_clips_make, {"key": KEY, "clips": clips, "variants": ["reorder"], "fade": True, "punch": True})
vt = [x for x in P.tls if x.n == pu["made"][0]["timeline"]][0] if pu.get("made") else None
t("punch-in zooms every other piece only", vt is not None and len(vt.vitems) > 1 and "ZoomX" not in vt.vitems[0].props and vt.vitems[1].props.get("ZoomX") == 1.1)
t("audio fades: first fades out only, last fades in only", vt is not None and vt.aitems[0].fades == {"FadeIn": 0, "FadeOut": 1} and vt.aitems[-1].fades == {"FadeIn": 1, "FadeOut": 0})
hc = [dict(clips[0], cuts=[[14.0, 14.6]])]
hr = run(fe.cmd_clips_make, {"key": KEY, "clips": hc, "variants": ["spoken"], "cut_mode": "cut"})
t("hand-chosen cuts are kept and reported", hr["learn"]["cuts"] == {"C01": [[14.0, 14.6]]} and hr["made"][0]["cuts"] == [[14.0, 14.6]] and hr["made"][0]["auto"] is False and "type" in hr["learn"])
sg = run(fe.cmd_clips_make, {"key": KEY, "clips": hc, "variants": ["spoken"]})
sg_tl = [x for x in P.tls if x.n == sg["made"][0]["timeline"]][0]
nocut = run(fe.cmd_clips_make, {"key": KEY, "clips": [dict(clips[0])], "variants": ["spoken"], "cut_mode": "off"})
t("suggest is the default: cuts are not applied, they become Red 'Cut?' markers", sg["made"][0]["mode"] == "suggest" and sg["made"][0]["applied"] is False and any(m[2] == "Cut?" and m[1] == "Red" for m in getattr(sg_tl, "markers", [])))
t("suggest keeps the footage whole (same pieces as with no cuts)", [(i["startFrame"], i["endFrame"]) for i in P.mp.appended[-2]] == [(i["startFrame"], i["endFrame"]) for i in P.mp.appended[-1]])
t("off adds no markers", nocut["made"][0]["mode"] == "off" and not getattr([x for x in P.tls if x.n == nocut["made"][0]["timeline"]][0], "markers", []))
t("pace, fades and punch-in are off unless asked for", all(not x.props and x.fades is None for x in sg_tl.vitems + sg_tl.aitems))
_camp = tempfile.mkdtemp()
_old = (fe._campaign_rules, fe._campaign_dir)
fe._campaign_rules = lambda p: ("Acme", "hashtags: #acme\ndescription: Acme does it.\nduration: 3-60\n- be fun")
fe._campaign_dir = lambda p: (_camp, "Acme")
po = run(fe.cmd_clips_post, {"items": [{"key": KEY, "id": "C01", "timeline": "ep 0m10 - x - Spoken", "dur": 30}, {"key": KEY, "id": "C02", "timeline": "ep 0m30 - y - Spoken", "dur": 1.5}]})
t("post text is written to the campaign's Posts folder", po["wrote"] == 2 and os.path.exists(os.path.join(_camp, "Posts", "ep 0m10 - x - Spoken.txt")) and "#acme" in open(po["results"][0]["file"]).read())
t("a too-short clip is flagged as blocking", not [i for i in po["results"][0]["issues"] if i["tier"] == "block"] and any("Too short" in i["msg"] for i in po["results"][1]["issues"]))
fe._campaign_rules = lambda p: ("Acme", "- be fun")
po2 = run(fe.cmd_clips_post, {"items": [{"key": KEY, "id": "C01", "timeline": "z", "dur": 30}]})
t("prose-only rules write nothing and say what to add", po2["wrote"] == 0 and "hashtags:" in po2["results"][0]["note"])
fe._campaign_rules, fe._campaign_dir = _old
t("existing timelines can be re-shaped in place", sp["done"] == [names[1]] and sp["failed"] == ["nope"] and [x for x in P.tls if x.n == names[1]][0].set["timelineResolutionWidth"] == "1080" and [x for x in P.tls if x.n == names[1]][0].set["timelineResolutionHeight"] == "1080")
dl = run(fe.cmd_clip_delete, {"items": [{"timeline": names[0]}, {"timeline": "nope"}]})
t("delete removes the timeline and the made.json entry", dl["deleted"] == [names[0]] and dl["failed"] == ["nope"] and names[0] not in [x.n for x in P.tls] and names[0] not in [m["timeline"] for m in json.load(open(TOOLS + "/episodes/%s/made.json" % KEY))])
t("deleting never touches the user's own timeline", "My edit" in [x.n for x in P.tls])
# a FLOW build is never analysed or built from (it carries FLOW's own captions); a rebuild moves the older builds to the Old bin
P2 = Proj(None)
P2.tls = [TL("Clip A"), TL("Clip A FLOW v1"), TL("Clip A FLOW v2"), TL("Clip B FLOW v1"), TL("Clip A FLOW v10x"), TL("Orphan FLOW v1")]
byn = {x.n: x for x in P2.tls}
t("a FLOW build points back to its clean timeline", fe.flow_base(P2, byn["Clip A FLOW v2"]) is byn["Clip A"])
t("a clean timeline is not a build", fe.flow_base(P2, byn["Clip A"]) is None)
t("a build whose clean timeline is gone has no base", fe.flow_base(P2, byn["Orphan FLOW v1"]) is None)
mv = fe.archive_old_builds(P2, "Clip A FLOW v3")
t("rebuilding moves the older builds of the same timeline", mv == ["Clip A FLOW v1", "Clip A FLOW v2"], )
t("they go to Old (delete me), moved not deleted", P2.mp.moves[-1] == (["Clip A FLOW v1", "Clip A FLOW v2"], "Old (delete me)") and not P2.mp.deleted)
t("other timelines are left alone", len(P2.tls) == 6 and fe.archive_old_builds(P2, "Clip B FLOW v1") == [])
# making the same clip again replaces it: '<base>', '<base> 2' go to the Old bin, other clips stay
P3 = Proj(None)
P3.tls = [TL("ep 0m10 - x - Spoken"), TL("ep 0m10 - x - Spoken 2"), TL("ep 0m10 - x - Spoken 3"), TL("ep 0m10 - x - Context"), TL("ep 0m30 - y - Spoken")]
mv = fe.archive_old_makes(P3, "ep 0m10 - x - Spoken", "ep 0m10 - x - Spoken 3")
t("a re-made clip moves its older copies to Old", mv == ["ep 0m10 - x - Spoken", "ep 0m10 - x - Spoken 2"] and P3.mp.moves[-1][1] == "Old (delete me)" and not P3.mp.deleted)
t("a re-made clip leaves other clips and other versions alone", fe.archive_old_makes(P3, "ep 0m30 - y - Spoken", "ep 0m30 - y - Spoken") == [])
print("clips engine ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
