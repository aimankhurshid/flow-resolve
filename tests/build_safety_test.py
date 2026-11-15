"""cmd_build must never touch or delete the user's timeline, even when Resolve refuses to make copies.
Checked live on Resolve 21.1: DuplicateTimeline / CreateEmptyTimeline return None when the name is taken,
and SetCurrentTimeline(None) leaves the user's timeline as the current one. No Resolve needed here."""
import sys, os, json, io, contextlib, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as fe


class Item:
    def __init__(s, name, start, dur): s.n, s.s, s.d = name, start, dur
    def GetName(s): return s.n
    def GetStart(s): return s.s
    def GetEnd(s): return s.s + s.d
    def GetDuration(s): return s.d


class TL:
    def __init__(s, proj, n, refuse_dup=False):
        s.p, s.n, s.tracks, s.log, s.refuse = proj, n, 1, [], refuse_dup
        s.items = [Item("clip.mp4", 108000, 900)]
    def GetName(s): return s.n
    def GetUniqueId(s): return "id-%d" % id(s)
    def DuplicateTimeline(s, name):
        s.log.append("dup:" + name)
        if s.refuse or name in [t.n for t in s.p.tls]:
            return None                                   # what Resolve does when the name is taken
        t = TL(s.p, name); s.p.tls.append(t); s.p.cur = t
        return t
    def GetTrackCount(s, kind): return s.tracks
    def AddTrack(s, kind): s.tracks += 1; s.log.append("AddTrack"); return True
    def GetItemListInTrack(s, kind, i): return s.items if i == 1 else []
    def Export(s, path, fmt): s.log.append("Export"); return False        # stop the build right after the copy step
    def GetStartFrame(s): return 108000
    def GetEndFrame(s): return 108900
    def GetSetting(s, k): return "30"


class MP:
    def __init__(s, p): s.p, s.deleted = p, []
    def DeleteTimelines(s, tls):
        for t in tls:
            s.deleted.append(t.GetName())
            if t in s.p.tls: s.p.tls.remove(t)
        return True
    def CreateEmptyTimeline(s, n): return None


class Proj:
    def __init__(s, refuse=False):
        s.tls = []; s.src = TL(s, "My Edit", refuse); s.tls.append(s.src); s.cur = s.src; s.mp = MP(s)
    def GetName(s): return "P"
    def GetCurrentTimeline(s): return s.cur
    def SetCurrentTimeline(s, t):
        if t is None: return False
        s.cur = t; return True
    def GetMediaPool(s): return s.mp
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, k): return s.tls[k - 1]


class Res:
    EXPORT_DRT = 1
    pages = []
    def GetCurrentPage(s): return "edit"
    def OpenPage(s, p): Res.pages.append(p); return True


def build(P, key=None):
    fe.project = lambda: P; fe.R = lambda: Res(); fe.save = lambda: None
    key = key or fe.tl_key(P, P.src)
    plan = {"key": key, "fps": 30.0, "start": 108000, "size": "medium", "hook": None,
            "captions": [{"text": "hello there", "start": 108010, "end": 108040, "style": "Minimal Word Slide Up", "role": "Normal", "words": []}]}
    buf = io.StringIO(); how = "finished"
    try:
        with contextlib.redirect_stdout(buf): fe.cmd_build(plan)
    except SystemExit: how = "stopped"
    except Exception as e: how = "crashed %s" % type(e).__name__
    ev = [json.loads(l) for l in buf.getvalue().splitlines() if l.strip()]
    return how, (ev[-1] if ev else {})


# 1. Resolve refuses to duplicate: stop, nothing touched
P = Proj(refuse=True)
how, last = build(P)
assert how == "stopped" and last["type"] == "error", (how, last)
assert "AddTrack" not in P.src.log and P.mp.deleted == [], (P.src.log, P.mp.deleted)

# 2. a leftover "My Edit FLOW tmp" from a crashed build: a free name is used, the user's timeline survives
P = Proj()
P.tls.append(TL(P, "My Edit FLOW tmp"))
how, last = build(P)
assert how == "stopped" and last["type"] == "error", (how, last)          # stops at the (fake) failed export
assert "AddTrack" not in P.src.log, P.src.log
assert "My Edit" not in P.mp.deleted and P.mp.deleted == ["My Edit FLOW tmp 2"], P.mp.deleted
assert P.cur is P.src, "the user's timeline must be open again after a failed build"
assert sorted(t.n for t in P.tls) == ["My Edit", "My Edit FLOW tmp"], [t.n for t in P.tls]   # FLOW's own temp copy is gone

# 3. the plan was made for a timeline that no longer exists / was edited: stop before copying anything
P = Proj()
how, last = build(P, key="not-this-timeline")
assert how == "stopped" and "caption plan" in last["msg"], (how, last)
assert P.src.log == [] and P.mp.deleted == [], (P.src.log, P.mp.deleted)

# 4. another timeline is open: build still uses the timeline the plan was made for
P = Proj()
other = TL(P, "Other"); other.items = [Item("x.mp4", 108000, 50)]; P.tls.append(other); P.cur = other
how, last = build(P, key=fe.tl_key(P, P.src))
assert "AddTrack" not in other.log and not [x for x in other.log if x.startswith("dup")], other.log
assert [x for x in P.src.log if x.startswith("dup")], "the copy must be made from the plan's timeline"
assert "Other" not in P.mp.deleted and "My Edit" not in P.mp.deleted, P.mp.deleted

# 5. drop_temp never deletes the timeline it is told to keep
P = Proj()
fe.drop_temp(P, [P.src, None], P.src)
assert P.mp.deleted == [], P.mp.deleted
print("build safety ok")


# 6. a render that sits on 'Ready' gets its start sent again instead of failing after 10 s
class RP:
    def __init__(s, start_on): s.calls, s.start_on = 0, start_on
    def StartRendering(s, jobs, inter): s.calls += 1; return True
    def GetRenderJobStatus(s, j): return {"JobStatus": "Rendering" if s.calls >= s.start_on else "Ready"}
    def IsRenderingInProgress(s): return s.calls >= s.start_on
_t = [0.0]
fe.time.time = lambda: _t[0]
fe.time.sleep = lambda x: _t.__setitem__(0, _t[0] + max(x, 0.2))
rp = RP(start_on=2)
assert fe._start_render(rp, "j") is True and rp.calls == 2, rp.calls
rp = RP(start_on=99)
assert fe._start_render(rp, "j") is False and rp.calls == 3, rp.calls
print("render start retry ok")
