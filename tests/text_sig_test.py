"""Text-meaning signals (docs/PLAN_SIGNALS.md step B4). Pure parts always run (system python, no numpy): per-unit
bonus (payoff / setup up, topic jump down, short lines ignored), line_bonus overlap, flow_story sets s["txt"],
flow_hold stays the same without it, made cuts map play time back to source time. The extract part runs on the GW-02
fixture in the FlowEnv venv when it is mounted and the MiniLM model is cached (skipped otherwise)."""
import os, sys, json, shutil, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_text as T
import flow_hold as H
import flow_story as FS

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


# ---- pure: units with a setup (0) <-> payoff (6) link and a topic jump at 4
U = [dict(a=k * 3.0, b=k * 3.0 + 2.5, text="w " * 6, pay=None, setup=None, coh=.45 + (k % 3) * .03) for k in range(10)]
U[0]["coh"] = None
U[0]["setup"], U[6]["pay"] = .7, .7
U[4]["coh"] = .02
U[8]["pay"] = .3                        # below MIN_SIM: no credit
sig = dict(units=U)
T.prepare(sig)
t("payoff up", sig["_u"][6] > .2, sig["_u"])
t("setup up", 0 < sig["_u"][0] < sig["_u"][6], sig["_u"])
t("jump down", sig["_u"][4] < -.3, sig["_u"])
t("weak link nothing", sig["_u"][8] == 0, sig["_u"])
t("line bonus overlap", abs(T.line_bonus(sig, 18.0, 20.5) - sig["_u"][6]) < .01)
t("line bonus half", abs(T.line_bonus(sig, 17.0, 19.0) - sig["_u"][6] / 2) < .05, T.line_bonus(sig, 17.0, 19.0))
t("no units zero", T.line_bonus(dict(units=[]), 0, 5) == 0)

# ---- story: s["txt"] set, small effect, no json = no change
fx = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
p = {"type": "auto"}
plain = FS.run(dict(fx), p)
again = FS.run(dict(fx, text_sig=None), p)
t("no sig same", plain["windows"][0]["hold"] == again["windows"][0]["hold"])
secs = (fx["end"] - fx["start"]) / fx["fps"]
hot = dict(units=[dict(a=5.0, b=11.0, text="x " * 6, pay=.75, setup=None, coh=.5),
                  dict(a=30.0, b=34.0, text="x " * 6, pay=None, setup=None, coh=.5)] +
                 [dict(a=float(k), b=k + .9, text="x " * 6, pay=None, setup=None, coh=.45 + (k % 4) * .02)
                  for k in range(12, 30)])
cap = {}
orig = H.hold


def spy(S, *a, **k):
    cap["S"] = S
    return orig(S, *a, **k)


H.hold = spy
with_t = FS.run(dict(fx, text_sig=hot), p)
H.hold = orig
t("txt set", any(s.get("txt") for s in cap["S"]))
h0, h1 = plain["windows"][0]["hold"], with_t["windows"][0]["hold"]
t("text lifts 5-10 s", sum(h1["interest"][5:11]) > sum(h0["interest"][5:11]), (h0["interest"][5:11], h1["interest"][5:11]))
t("text term small", abs(h1["avg_pct"] - h0["avg_pct"]) < 5, (h0["avg_pct"], h1["avg_pct"]))

# ---- made cuts: source 25-31 s pays off, played at 5-11 s
Ws = [[w[0], (w[1] - fx["start"]) / fx["fps"], (w[2] - fx["start"]) / fx["fps"]] for w in fx["words"]]
segs = [(20 * 24, 40 * 24), (0, 15 * 24)]
csig = dict(units=[dict(a=25.0, b=31.0, text="x " * 6, pay=.8, setup=None, coh=.5)])
c0 = H.hold_for_segments(Ws, segs, 24)
c1 = H.hold_for_segments(Ws, segs, 24, tsig=csig)
t("cut text lands at play 5-11 s", sum(c1["interest"][5:11]) > sum(c0["interest"][5:11]),
  (c0["interest"][5:11], c1["interest"][5:11]))

# ---- words_of / units_of on a timeline cache dir (frames -> seconds)
d = tempfile.mkdtemp()
shutil.copy(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json"), os.path.join(d, "words.json"))
W = T.words_of(d)
t("words in seconds", W and 0 <= W[0][1] < 1 and W[-1][2] < secs + 1, W and (W[0], W[-1]))
units = T.units_of(W)
t("units", len(units) > 10 and units[0]["text"].startswith("If"), units[:2])

# ---- extract in the FlowEnv venv (offline, cached MiniLM)
PY = os.environ.get("FLOW_ENV", "/Volumes/FlowEnv") + "/venv/bin/python"
HF = T.TOOLS + "/models/hf"
cached = os.path.isdir(HF + "/hub/models--sentence-transformers--all-MiniLM-L6-v2")
if os.path.exists(PY) and cached and os.environ.get("FLOW_TEXT_HEAVY", "1") == "1":
    r = subprocess.run([PY, os.path.join(ROOT, "engine", "flow_text.py"), d], capture_output=True, text=True,
                       timeout=300, env=dict(os.environ, HF_HOME=HF, HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false"))
    if r.returncode:
        fails.append("extract crashed: " + r.stderr[-400:])
    else:
        s = T.load(d)
        t("json written", s and len(s["units"]) == len(units))
        pod = [u for u in s["units"] if "podcast that every week" in u["text"]]
        t("callback found", pod and (pod[0]["pay"] or 0) >= T.MIN_SIM, pod)
        t("short lines no links", all(u["pay"] is None for u in s["units"] if len(u["text"].split()) < T.MIN_WORDS))
else:
    print("text_sig_test: FlowEnv venv or MiniLM not there, extract part skipped")
shutil.rmtree(d, ignore_errors=True)

if fails:
    print("FAIL text_sig_test:\n  " + "\n  ".join(map(str, fails)))
    sys.exit(1)
print("ok text_sig_test")
