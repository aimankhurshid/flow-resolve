"""Shape / Picture on a clip that already has a captioned build (Aiman 2026-11-17): the change reaches the build IN PLACE.
Timeline size + V1 footage Scaling only; captions, hooks, plan.json untouched; no new timelines; nothing rewritten when
already right. A fake Resolve, no Resolve needed."""
import sys, os, json, io, contextlib, tempfile
TOOLS = tempfile.mkdtemp()
os.environ["FLOW_TOOLS"] = TOOLS
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as fe

fails = []
def t(n, c):
    if not c: fails.append(n)

CALLS = []
class Item:
    def __init__(s, name, scaling=None): s.n, s.sc = name, scaling
    def GetName(s): return s.n
    def GetProperty(s, k): return s.sc if k == "Scaling" else None
    def SetProperty(s, k, v):
        CALLS.append((s.n, k, v))
        if s.n.startswith("Fusion Title") or s.n.startswith("GW hook"): raise AssertionError("scaling written to a caption/hook")
        if k == "Scaling": s.sc = v
        return True
class TL:
    def __init__(s, name, uid, tracks, wh=(1080, 1920)):
        s.n, s.uid, s.tracks, s.set = name, uid, tracks, {"timelineResolutionWidth": str(wh[0]), "timelineResolutionHeight": str(wh[1]), "useCustomSettings": "1"}
    def GetName(s): return s.n
    def GetUniqueId(s): return s.uid
    def GetSetting(s, k): return s.set.get(k)
    def SetSetting(s, k, v): s.set[k] = v; return True
    def GetTrackCount(s, k): return len(s.tracks)
    def GetItemListInTrack(s, k, i): return list(s.tracks[i - 1]) if k == "video" else []
class Proj:
    def __init__(s, tls): s.tls, s.cur = tls, tls[0]
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, k): return s.tls[k - 1]
    def GetCurrentTimeline(s): return s.cur
    def SetCurrentTimeline(s, x): s.cur = x; return True

def build(sc=3):
    clean = TL("GW-01 Spoken 27s", "u-clean", [[Item("g.mp4", sc), Item("g.mp4", sc)]])
    b1 = TL("GW-01 Spoken 27s v1", "u-b1", [[Item("g.mp4", sc), Item("g.mp4", sc)], [Item("Fusion Title", None)] * 5, [Item("GW hook 10", None)], [Item("GW hook 10", None)]])
    other = TL("GW-02 Spoken 30s", "u-other", [[Item("h.mp4", sc)]])
    mine = TL("My edit", "u-mine", [[Item("x.mp4", 0)]])
    return clean, b1, other, mine

class Rs:
    SCALE_USE_PROJECT, SCALE_FIT, SCALE_FILL = 0.0, 2.0, 3.0     # the real Resolve hands these as FLOATS; Scaling reads back as int
    pages = []
    def GetCurrentPage(s): return "edit"
    def OpenPage(s, p): s.pages.append(p); return True
fe._R = Rs()
fe.save = lambda: None

def run(args):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): fe.cmd_clips_shape(args)
    except SystemExit: pass
    return json.loads(buf.getvalue().strip().splitlines()[-1])

# the saved plan links the build to the clean clip, and holds hooks + caption geometry
clean, b1, other, mine = build()
P = Proj([mine, clean, b1, other]); fe.project = lambda: P
os.makedirs(fe.CACHE + "/k1")
plan_txt = json.dumps({"key": "k1", "source_id": "u-clean", "built_id": "u-b1", "built": "GW-01 Spoken 27s v1", "y": 0.7, "size": "small",
                       "captions": [{"start": 0, "end": 10, "text": "hi", "style": "S"}], "hooks": [{"preset": 10, "timeline": "GW hook 10", "off": [0]}]})
open(fe.CACHE + "/k1/plan.json", "w").write(plan_txt)

r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "16x9", "fit": "fit"})
t("the clean clip is reshaped", clean.set["timelineResolutionWidth"] == "1920" and clean.tracks[0][0].sc == 2)
t("its captioned build is reshaped too (size + Fit on V1)", b1.set["timelineResolutionWidth"] == "1920" and b1.set["timelineResolutionHeight"] == "1080" and all(i.sc == 2 for i in b1.tracks[0]))
t("captions and hooks get no Scaling write", not any(c[0].startswith("Fusion Title") or c[0].startswith("GW hook") for c in CALLS))
t("another clip's timelines are not touched", other.set["timelineResolutionWidth"] == "1080" and other.tracks[0][0].sc == 3 and mine.set["timelineResolutionWidth"] == "1080")
t("no timelines added or removed", [x.n for x in P.tls] == ["My edit", "GW-01 Spoken 27s", "GW-01 Spoken 27s v1", "GW-02 Spoken 30s"])
t("plan.json (captions, height, hook records) is byte for byte the same", open(fe.CACHE + "/k1/plan.json").read() == plan_txt)
t("reported: both done, the build named", r["done"] == ["GW-01 Spoken 27s", "GW-01 Spoken 27s v1"] and r["builds"] == ["GW-01 Spoken 27s v1"] and r["failed"] == [])
t("the open timeline is put back", P.cur is mine)

# asking from the build itself finds the clean clip and the rest of the family
clean, b1, other, mine = build()
P.tls = [mine, clean, b1, other]; P.cur = mine
r = run({"items": [{"timeline": "GW-01 Spoken 27s v1"}], "shape": "4x5", "fit": "fill"})
t("from the build: clean clip + build both get 4:5", clean.set["timelineResolutionHeight"] == "1350" and b1.set["timelineResolutionHeight"] == "1350")

# same again: nothing is written (Resolve is touched as little as possible)
CALLS.clear(); Rs.pages.clear()
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "4x5", "fit": "fill"})
t("same settings: no Scaling write, both 'same'", CALLS == [] and r["done"] == [] and len(r["same"]) == 2)

# "keep" leaves that part alone: Fit only, the size stays
clean, b1, other, mine = build()
P.tls = [mine, clean, b1, other]; P.cur = mine
run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "keep", "fit": "fit"})
t("keep shape: size untouched, Fit applied", b1.set["timelineResolutionHeight"] == "1920" and all(i.sc == 2 for i in b1.tracks[0]))
run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "16x9", "fit": "keep"})
t("keep picture: size changed, Scaling untouched", b1.set["timelineResolutionHeight"] == "1080" and all(i.sc == 2 for i in b1.tracks[0]))

# a build whose V1 already has the right Scaling but the wrong size only gets the size
clean, b1, other, mine = build(sc=2)
P.tls = [mine, clean, b1, other]; P.cur = mine; CALLS.clear()
run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "1x1", "fit": "fit"})
t("only what differs is written", CALLS == [] and b1.set["timelineResolutionWidth"] == "1080" and b1.set["timelineResolutionHeight"] == "1080")

# Resolve refusing the size is reported, the build keeps what it had
clean, b1, other, mine = build()
P.tls = [mine, clean, b1, other]; P.cur = mine
b1.SetSetting = lambda k, v: False if k.startswith("timelineRes") else TL.SetSetting(b1, k, v)
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "16x9", "fit": ""})
t("a refused size is reported as failed, not done", "GW-01 Spoken 27s v1" in r["failed"] and "GW-01 Spoken 27s v1" not in r["done"] and r["warn"])

# made.json: the 'same settings' guard and the cached preview know the picture changed
clean, b1, other, mine = build()
P.tls = [mine, clean, b1, other]; P.cur = mine
os.makedirs(fe.EPI + "/e1"); open(fe.EPI + "/e1/made.json", "w").write(json.dumps([{"timeline": "GW-01 Spoken 27s", "sig": "abc"}, {"timeline": "GW-02 Spoken 30s", "sig": "zzz"}]))
open(fe.CACHE + "/k1/pv_src.json", "w").write(json.dumps({"timeline": "GW-01 Spoken 27s"}))
run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "16x9", "fit": "fit"})
mm = json.load(open(fe.EPI + "/e1/made.json"))
t("made sig of the reshaped clip cleared, others kept", mm[0]["sig"] is None and mm[1]["sig"] == "zzz")
t("old preview video marked stale", not os.path.exists(fe.CACHE + "/k1/pv_src.json"))

# a Resolve object without SCALE_* attributes still works (fallback 0/2/3)
class RsBare:
    def GetCurrentPage(s): return "edit"
    def OpenPage(s, p): return True
fe._R = RsBare()
clean, b1, other, mine = build(sc=3)
P.tls = [mine, clean, b1, other]; P.cur = mine
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "keep", "fit": "fit"})
t("float constants (2.0) vs int read-back (2) is NOT a failure; and with no SCALE_* constants Fit is still written (2)", r["failed"] == [] and all(i.sc == 2 for i in b1.tracks[0] + clean.tracks[0]))
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "keep", "fit": "fill"})
t("no SCALE_* constants: Fill is 3", r["failed"] == [] and all(i.sc == 3 for i in b1.tracks[0]))
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "keep", "fit": "fit"})
r = run({"items": [{"timeline": "GW-01 Spoken 27s"}], "shape": "keep", "fit": "fit"})
t("already Fit = same, not failed", r["failed"] == [] and r["done"] == [] and len(r["same"]) == 2)

# shape_now: read only, says what the clip is now
clean, b1, other, mine = build(sc=2)
P.tls = [mine, clean, b1, other]; P.cur = mine; CALLS.clear()
def now(n):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): fe.cmd_shape_now({"timeline": n})
    return json.loads(buf.getvalue().strip().splitlines()[-1])
n1 = now("GW-01 Spoken 27s v1")
t("shape_now: 9:16 Fit", n1["shape"] == "9x16" and n1["fit"] == "fit" and (n1["w"], n1["h"]) == (1080, 1920))
b1.set["timelineResolutionWidth"], b1.set["timelineResolutionHeight"] = "1920", "1080"; b1.tracks[0][0].sc = 3
n2 = now("GW-01 Spoken 27s v1")
t("shape_now: 16:9, mixed picture when pieces differ", n2["shape"] == "16x9" and n2["fit"] == "mixed")
b1.tracks[0][1].sc = 3
t("shape_now: Fill", now("GW-01 Spoken 27s v1")["fit"] == "fill")
t("shape_now: writes nothing, missing timeline answers empty", CALLS == [] and now("nope")["shape"] is None)

print("reshape build ok" if not fails else "FAIL " + "; FAIL ".join(fails))
sys.exit(1 if fails else 0)
