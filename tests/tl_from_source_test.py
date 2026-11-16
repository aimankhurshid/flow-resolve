"""tl_from_source: make a timeline from the source video selected in the media pool (edge cases)."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
E.log = lambda *a, **k: None
E.save = lambda: None
d = tempfile.mkdtemp()
def mk(n): f = os.path.join(d, n); open(f, "w").write("x"); return f
class Clip:
    def __init__(s, path, typ="Video", fps="30"): s.path, s.typ, s.fps = path, typ, fps
    def GetClipProperty(s, k): return {"File Path": s.path, "Type": s.typ, "FPS": s.fps}.get(k, "")
class Item:
    def __init__(s, c): s.c = c
    def GetMediaPoolItem(s): return s.c
class TL:
    n = 0
    def __init__(s, name, clip): TL.n += 1; s.name, s.clip, s.id = name, clip, "t%d" % TL.n
    def GetName(s): return s.name
    def GetUniqueId(s): return s.id
    def GetItemListInTrack(s, k, i): return [Item(s.clip)] if s.clip and k == "video" and i == 1 else []
class Folder:
    def __init__(s, clips): s.clips = clips
    def GetClipList(s): return s.clips
class MP:
    sel, folder, bad = [], Folder([]), False
    def GetSelectedClips(s): return MP.sel
    def GetCurrentFolder(s): return MP.folder
    def CreateTimelineFromClips(s, name, clips):
        if MP.bad: return None
        t = TL(name, clips[0]); P.tls.append(t); return t
class Proj:
    def __init__(s): s.tls, s.cur = [], None; s.mp = MP()
    def GetMediaPool(s): return s.mp
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, k): return s.tls[k - 1]
    def GetCurrentTimeline(s): return s.cur
    def SetCurrentTimeline(s, t): s.cur = t; return True
    def GetSetting(s, k): return "30"
P = Proj()
P.tls = []
E.project = lambda: P
ev = []
E.emit = lambda t, **k: ev.append((t, k))
def fails(msg):
    try: E.cmd_tl_from_source({})
    except BaseException as e:
        assert msg in str(e), (msg, str(e)); return
    raise AssertionError("no failure: " + msg)
E.fail = lambda m: (_ for _ in ()).throw(RuntimeError(m))
v = Clip(mk("George washington.mp4"))
# 1 selected video -> new timeline, open, V1 has it
MP.sel = [v]; E.cmd_tl_from_source({})
assert ev[-1][0] == "tl_from_source" and ev[-1][1]["timeline"] == "George washington" and not ev[-1][1]["reused"]
assert P.cur.name == "George washington" and len(P.tls) == 1
# 2 again -> reuses it, no duplicate
E.cmd_tl_from_source({}); assert ev[-1][1]["reused"] and len(P.tls) == 1
# 3 name taken by an unrelated timeline -> numbered name
P.tls = [TL("George washington", None)]
E.cmd_tl_from_source({}); assert ev[-1][1]["timeline"] == "George washington 2" and len(P.tls) == 2
# 4 two videos selected -> refuse, nothing made
n = len(P.tls); MP.sel = [v, Clip(mk("b.mp4"))]; fails("Select just one"); assert len(P.tls) == n
# 5 selected thing is not a video
for bad in (Clip(mk("a.wav"), "Audio"), Clip("", "Timeline"), Clip(mk("p.png"), "Still"), Clip("/gone/x.mp4")):
    MP.sel = [bad]; fails("isn't a video")
# 6 nothing selected: bin with one video -> use it; none -> message; many -> message
MP.sel = []; MP.folder = Folder([Clip(mk("solo.mov"))]); E.cmd_tl_from_source({}); assert ev[-1][1]["timeline"] == "solo"
MP.folder = Folder([]); fails("none in this bin")
MP.folder = Folder([Clip(mk("c.mp4")), Clip(mk("d.mp4"))]); fails("has 2 videos")
# 7 Resolve refuses to make the timeline
MP.sel = [Clip(mk("e.mp4"))]; MP.bad = True; fails("couldn't make a timeline")
# 8 selection API missing -> falls back to the bin
MP.bad = False
MP.GetSelectedClips = lambda s: (_ for _ in ()).throw(AttributeError("x"))
MP.folder = Folder([Clip(mk("f.mp4"))]); E.cmd_tl_from_source({}); assert ev[-1][1]["timeline"] == "f"
# 9 frame rate differs -> note, still made
MP.GetSelectedClips = lambda s: [Clip(mk("g.mp4"), fps="25")]
E.cmd_tl_from_source({}); assert "25 fps" in ev[-1][1]["note"]
assert "tl_from_source" in E.COMMANDS and "tl_from_source" not in E.QUIET_AFTER  # no quiet window: the panel re-reads the timeline right after
print("tl_from_source ok")
