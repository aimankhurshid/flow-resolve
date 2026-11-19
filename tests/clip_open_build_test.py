"""clip_open on a clean clip opens its captioned build (Aiman 2026-11-19: 'with the button it should open that only');
clean:true or a clip with no build opens what was asked."""
import os, sys, json, io, contextlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E


class TL:
    def __init__(self, n): self.n = n
    def GetName(self): return self.n


class P:
    cur = None
    def SetCurrentTimeline(self, t): P.cur = t.GetName(); return True


TLS = {n: TL(n) for n in ("GW-01 Spoken 27s", "GW-02 Spoken 56s", "GW-02 Spoken 56s v1")}
E.project = lambda: P()
E.timeline_by_name = lambda p, n: TLS.get(n)
E.tl_key = lambda p, t: "k_" + t.GetName().replace(" ", "_")
E.clip_builds = lambda p, t: ["GW-02 Spoken 56s v1"] if t.GetName() == "GW-02 Spoken 56s" else []
fails = []


def run(a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        E.cmd_clip_open(a)
    return [json.loads(l) for l in buf.getvalue().splitlines() if '"clip_opened"' in l][0]


r = run({"timeline": "GW-02 Spoken 56s"})
if not (P.cur == "GW-02 Spoken 56s v1" and r["build"] and r["asked"] == "GW-02 Spoken 56s"):
    fails.append("clean clip -> build %s %s" % (P.cur, r))
r = run({"timeline": "GW-02 Spoken 56s", "clean": True})
if P.cur != "GW-02 Spoken 56s" or r["build"]:
    fails.append("clean:true -> clean %s" % P.cur)
r = run({"timeline": "GW-01 Spoken 27s"})
if P.cur != "GW-01 Spoken 27s" or r["build"]:
    fails.append("no build -> as asked %s" % P.cur)
print("clip open build ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
