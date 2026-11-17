"""Auto captions on Keep (2026-11-17, Aiman): Keep queues the clip's captioned build; several Keeps build ONE AT A TIME
in the order Keep was pressed, a failed build is reported and does not stop the next one, a clip already built or
already queued is never built twice, the switch (prefs.autoCap) turns it off, the plan uses his saved panel defaults,
a build left half-done by a dead job is retried once, and what he had open in Resolve is put back."""
import json, os, re, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E

EV = []
E.emit = lambda kind, **kw: EV.append(dict(kw, type=kind))
E.bug = lambda *a, **k: EV.append({"type": "bug", "msg": a[1]})
E.save = lambda: None


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


class TL:
    def __init__(self, name): self.name = name
    def GetName(self): return self.name
    def GetUniqueId(self): return "id-" + self.name


TLS = [TL("GW-01 Spoken 27s"), TL("GW-02 Spoken 56s"), TL("GW-03 Reordered 31s"), TL("GW-03 Reordered 31s v1"), TL("Other")]


class P:
    cur = TLS[4]
    def GetTimelineCount(self): return len(TLS)
    def GetTimelineByIndex(self, k): return TLS[k - 1]
    def GetCurrentTimeline(self): return P.cur
    def SetCurrentTimeline(self, t): P.cur = t; return True


p = P()
E.project = lambda: p
E.tl_key = lambda _p, t: "k_" + re.sub(r"\W", "", t.GetName())
E.same_timeline = lambda a, b: a is not None and b is not None and a.GetName() == b.GetName()
E.shape_family = lambda _p, t: [t] + [x for x in TLS if re.match(re.escape(t.GetName()) + r" v\d+$", x.GetName())]
E.make_current = lambda _p, t: setattr(P, "cur", t)
CALLS = []


def an(args):
    CALLS.append(("analyze", P.cur.GetName()))
    k = E.tl_key(p, P.cur)
    os.makedirs(os.path.join(E.CACHE, k), exist_ok=True)
    open(os.path.join(E.CACHE, k, "words.json"), "w").write("{}")
    E.emit("analyzed", key=k, timeline=P.cur.GetName())


def ts(args):
    CALLS.append(("textscan", args["key"]))
    E.emit("textscan", key=args["key"], y=0.7, busy=False, text=[])


def pl(params):
    CALLS.append(("plan", params))
    E.emit("planned", key=params["key"], captions=[{"text": "hi"}], look=params["look"])


def bd(plan):
    name = next(t.GetName() for t in TLS if E.tl_key(p, t) == plan["key"])
    CALLS.append(("build", name))
    if name == "GW-01 Spoken 27s":
        E.fail("Resolve stopped responding (build).")       # the first build fails: the next must still run
    TLS.append(TL(name + " v1"))
    P.cur = TLS[-1]                                      # a build opens the new timeline
    E.emit("built", timeline=name + " v1", verified=5, captions=5)


E.cmd_analyze, E.cmd_textscan, E.cmd_plan, E.cmd_build = an, ts, pl, bd
os.makedirs(os.path.dirname(E.PREFS_FILE), exist_ok=True)
json.dump({"look": "glow", "words": "1", "size": "small", "pacing": "fast", "rulebook": {"Normal": "X"},
           "place": {"k_GW02Spoken56s": {"y": 0.33, "scale": 0.5}}}, open(E.PREFS_FILE, "w"))

# switch off: nothing is queued
json.dump({"autoCap": False}, open(E.PREFS_FILE + ".off", "w"))
real = E.PREFS_FILE
E.PREFS_FILE = E.PREFS_FILE + ".off"
r = E.autocap_add(p, TLS[0])
ok(r["off"] and not r["queued"] and not E._ac_live(E._ac_load()), "switch off = nothing queued: %r" % r)
E.PREFS_FILE = real

# queue in Keep order, never twice
r1 = E.autocap_add(p, TLS[0]); r2 = E.autocap_add(p, TLS[1])
ok(r1["queued"] == ["GW-01 Spoken 27s"] and r2["queued"] == ["GW-02 Spoken 56s"] and r2["left"] == 2, "two Keeps queued: %r %r" % (r1, r2))
r = E.autocap_add(p, TLS[0])
ok(not r["queued"] and "queue" in r["skipped"][0]["why"], "Keep again on a queued clip = not queued twice: %r" % r)
r = E.autocap_add(p, TLS[2])
ok(not r["queued"] and "already has" in r["skipped"][0]["why"], "a clip with a build is never built again: %r" % r)
ok([i["timeline"] for i in E._ac_live(E._ac_load())] == ["GW-01 Spoken 27s", "GW-02 Spoken 56s"], "queue order = Keep order")

# 1 of 2 fails, reported, the queue goes on
EV.clear()
E.cmd_autocap_next({})
st = [e for e in EV if e["type"] == "autocap_state"]
res = [e for e in EV if e["type"] == "autocap"][-1]
ok(st and st[0]["n"] == 1 and st[0]["of"] == 2, "progress says 1 of 2: %r" % st)
ok(res["state"] == "failed" and "Resolve stopped responding" in res["msg"] and res["left"] == 1, "failed build reported: %r" % res)
ok(sum(e["type"] == "bug" for e in EV) == 1, "failed build logged once in bugs.jsonl (not twice)")
ok(P.cur.GetName() == "Other", "his open timeline is put back: %s" % P.cur.GetName())
ok(not any(e["type"] == "error" for e in EV), "an inner fail() doesn't end the job with an error event")

# 2 of 2 builds with his saved defaults
EV.clear()
E.cmd_autocap_next({})
res = [e for e in EV if e["type"] == "autocap"][-1]
ok(res["state"] == "done" and res["built"] == "GW-02 Spoken 56s v1" and res["n"] == 2 and res["of"] == 2 and res["left"] == 0,
   "second one built: %r" % res)
plans = [c[1] for c in CALLS if c[0] == "plan"]
ok(plans[-1]["look"] == "glow" and plans[-1]["words"] == "1" and plans[-1]["size"] == "small" and plans[-1]["pacing"] == "fast"
   and plans[-1]["rulebook"] == {"Normal": "X"} and plans[-1]["reuse"] is True, "plan = his saved panel defaults: %r" % plans[-1])
ok(plans[-1]["y"] == 0.33 and plans[-1]["scale"] == 0.5, "his saved placement for the clip is used")
ok(("textscan", "k_GW01Spoken27s") in CALLS and plans[0]["y"] == 0.7, "no saved placement: scan for text like the blue button")
ok([c[1] for c in CALLS if c[0] == "build"] == ["GW-01 Spoken 27s", "GW-02 Spoken 56s"], "built one at a time, in order")
ok(P.cur.GetName() == "Other", "his open timeline is put back after a good build too")

# nothing left
EV.clear()
E.cmd_autocap_next({})
ok(EV[-1]["type"] == "autocap" and EV[-1].get("idle"), "empty queue = idle, nothing runs")
ok([c for c in CALLS if c[0] == "build"].__len__() == 2, "no extra build")

# built clip kept again: skipped
r = E.autocap_add(p, TLS[1])
ok(not r["queued"] and "already has" in r["skipped"][0]["why"], "Keep on a built clip doesn't build again: %r" % r)

# queued then built by hand before its turn: skipped at run time (never twice)
TLS.append(TL("Hand 10s")); r = E.autocap_add(p, TLS[-1]); TLS.append(TL("Hand 10s v1"))
EV.clear(); E.cmd_autocap_next({})
ok(EV[-1]["state"] == "skipped" and len([c for c in CALLS if c[0] == "build"]) == 2, "built meanwhile = skipped: %r" % EV[-1])

# audio switched off on the clip: clear reason, no render
class Mute(TL):      # like Resolve: a timeline that isn't open always reads "off" (seen live 2026-11-18)
    def GetTrackCount(self, kind): return 1
    def GetIsTrackEnabled(self, kind, i): return self.name != "Mute 7s" and P.cur is self
class Open(Mute):
    pass
TLS.append(Open("Open 6s")); E.autocap_add(p, TLS[-1]); P.cur = TLS[4]
EV.clear(); E.cmd_autocap_next({})
ok(EV[-1]["state"] == "done", "A1 on but the clip isn't open yet: still built (read after opening it): %r" % EV[-1])
E.cmd_build = bd
TLS.append(Mute("Mute 7s")); E.autocap_add(p, TLS[-1]); n0 = len(CALLS)
EV.clear(); E.cmd_autocap_next({})
ok(EV[-1]["state"] == "failed" and "switched off" in EV[-1]["msg"] and len(CALLS) == n0, "audio off = says so, nothing rendered: %r" % EV[-1])

# Skip / un-Keep before its turn takes it out
TLS.append(TL("Drop 5s")); E.autocap_add(p, TLS[-1]); E.autocap_drop("Drop 5s")
ok(not E._ac_live(E._ac_load()), "Skip before its build = out of the queue")

# a job that died mid-build: retried once, then reported
TLS.append(TL("Dead 9s")); E.autocap_add(p, TLS[-1])
d = E._ac_load(); [i.update(state="building") for i in d["items"] if i["timeline"] == "Dead 9s"]; E._ac_save(d)
E.cmd_build = lambda plan: E.fail("Resolve quit")
EV.clear(); E.cmd_autocap_next({})
it = [i for i in E._ac_load()["items"] if i["timeline"] == "Dead 9s"][0]
ok(it["state"] == "failed" and it["tries"] == 1, "stale building retried (tries 1) and reported: %r" % it)
d = E._ac_load(); [i.update(state="building", tries=1) for i in d["items"] if i["timeline"] == "Dead 9s"]; E._ac_save(d)
EV.clear(); E.cmd_autocap_next({})
it = [i for i in E._ac_load()["items"] if i["timeline"] == "Dead 9s"][0]
ok(it["state"] == "failed" and "stopped twice" in it["msg"] and EV[-1].get("idle"), "dead twice = failed, not retried forever: %r" % it)
print("ok  autocap_queue_test")
