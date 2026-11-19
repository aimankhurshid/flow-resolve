"""Captions + hooks use the hold curve (docs/PLAN_RETENTION.md step 5). Word-by-word styles rank up where talk is slow,
punch styles on the best line / punchline / slow spots, hooks rank by fit + predicted stayed gain and say so when they
aren't on screen in the first second. Refs baseline (6 channels, 125 Shorts): 2 words, ALL CAPS, y 0.46, hook at 0 s."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_hold as H
import flow_engine as E

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


d = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
fps = d["fps"]
W = [w for w in d["words"] if w[0].strip()]
m = H.curve_marks(W, fps, d.get("start"))


def words_at(txt):
    tk = txt.lower().split()
    for i in range(len(W)):
        if [x[0].lower().strip(".,?!") for x in W[i:i + len(tk)]] == tk:
            return W[i:i + len(tk)]


# 1. marks + context
t("marks: driver is the pays line", m["driver"] and "mad at you pays" in m["driver"][2], m["driver"])
t("marks: weak spots", len(m["weak"]) >= 2, m["weak"])
drv = words_at("people being mad at you")
c_drv = H.context_at(m, drv)
t("driver words -> punch, best line", c_drv["punch"] and "best line" in c_drv["why"] and not c_drv["at0"], c_drv)
c0 = H.context_at(m, W[:3])
t("opening words -> at0", c0["at0"] and c0["at"] <= 1.0, c0)
slow_w = [w for w in W if m["weak"][1][0] <= w[1] < m["weak"][1][1]][:3]
c_slow = H.context_at(m, slow_w)
t("words in a weak spot -> slow", c_slow["slow"] and "slow spot" in c_slow["why"], c_slow)

# 2. caption ranking moves with the curve
names = ["Minimal Fade", "Minimal Word Slide Up", "Minimal Letter Typewriter", "Glow Pop Up", "Border Scale Up",
         "Outline Slide Left", "Inverted Flicker", "Shine Fade"]
st = [{"name": n} for n in names]
base = E.rank_caption_styles(drv, fps, st)
withc = E.rank_caption_styles(drv, fps, st, "", c_drv)
top = withc[0]["name"]
t("best line: a punch style wins", E._punchy(top.lower()), [(x["name"], x["score"]) for x in withc[:3]])
t("best line: reason says so", "punch style on the best line" in withc[0]["reason"], withc[0])
t("no ctx: unchanged scores", all(x.get("bonus", 0) == 0 for x in base), base[:2])
slow_ctx = dict(c_slow, punch=False, slow=False, pace_low=True, why=["slow talk"])
rs = E.rank_caption_styles(slow_w, fps, st, "", slow_ctx)
fast = [x for x in rs if x["motion"] in E.FAST_MOTION]
t("slow talk: word-by-word gets a bonus", fast and all(x["bonus"] >= 10 for x in fast), [(x["name"], x["bonus"]) for x in rs])
t("slow talk: word-by-word outranks plain fade",
  min(rs.index(x) for x in fast) < [x["name"] for x in rs].index("Minimal Fade"), [x["name"] for x in rs])
sug = E.suggest_caption_styles(drv, fps, st, "", 4, c_drv)
t("best pick says where it sits", "here: best line" in sug[0]["why_best"], sug[0].get("why_best"))

# 3. hooks: fit + stayed gain; not at 0 s = no gain + a note
cat = [{"id": 1, "family": "Shine", "start": 0, "end": 42, "layers": [[0, 42, 3, "Minimal Word Slide Up", "Let's be", 0.2122],
        [6, 42, 4, "Shine Letter Slide Right", "Honest", 0.2665]]},
       {"id": 2, "family": "Glow", "start": 0, "end": 42, "layers": [[0, 42, 3, "Glow Pop Up", "One big line here", 0.2]]}]
open_w = W[:5]
c_open = H.context_at(m, open_w)
hk0 = E.suggest_hooks(open_w, fps, cat, ctx=c_open)
t("hook at 0 s gains viewers", hk0 and all(h["gain"] > 0 for h in hk0), hk0)
t("hook gain shown", hk0 and "viewers at 3 s" in hk0[0]["note"], hk0 and hk0[0]["note"])
hkd = E.suggest_hooks(drv, fps, cat, ctx=c_drv)
t("hook on a late line: no gain + note", hkd and all(h["gain"] == 0 and "not at 0 s" in h["note"] for h in hkd), hkd)
strong = H.hook_gain(dict(at0=True, kept3=70, issues=["no strong word in the first second"]), ["PEOPLE MAD PAYS"], 2)
weak = H.hook_gain(dict(at0=True, kept3=70, issues=["no strong word in the first second"]), ["SO WE WENT"], 2)
slowr = H.hook_gain(dict(at0=True, kept3=70, issues=["no strong word in the first second"]), ["PEOPLE MAD PAYS"], 6)
t("strong hook text gains more", strong > weak > 0, (strong, weak))
t("slow-to-read hook gains less", strong > slowr > 0, (strong, slowr))
t("no ctx = old behaviour", all(h["gain"] == 0 for h in E.suggest_hooks(open_w, fps, cat)))

# 4. glow captions: the caption on the best line gets a punch style
caps = [dict(text=" ".join(w[0] for w in ws), words=ws, start=ws[0][1], end=ws[-1][2]) for ws in (W[:2], drv[:2], W[40:42])]
have = ["Glow Fade", "Glow Pop Up", "Glow Word Slide Up", "Glow Slide Left"]
E.pick_neo_glow(caps, fps, have, m)
t("glow: best-line caption punchy", E._punchy(caps[1]["style"].lower()), [c["style"] for c in caps])

# 5. refs baseline
t("refs baseline", H.REFS == dict(cap_words=2, upper=True, cap_y=0.46, hook_at=0.0), H.REFS)
g2 = E.group_words([[w[0], w[1], w[2]] for w in W], [], MAXW=min(3, H.REFS["cap_words"]), fps=fps, slack=0)
g3 = E.group_words([[w[0], w[1], w[2]] for w in W], [], MAXW=3, fps=fps)
avg = lambda g: sum(len(c["words"]) for c in g) / float(len(g))
t("auto words -> about 2 per caption (was 3)", avg(g2) <= 2.1 < 2.8 < avg(g3), (avg(g2), avg(g3)))

# 6. no preview index (FlowTools/previews is empty on Aiman's Mac): caption suggestions come from style_catalog.json
import tempfile, io, contextlib
tmp = tempfile.mkdtemp()
json.dump({"Pack A": ["Glow Pop Up", "Minimal Fade"], "Pack B": ["Border Word Slide Up"]}, open(os.path.join(tmp, "style_catalog.json"), "w"))
old, E.TOOLS = E.TOOLS, tmp
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    E.cmd_effect_suggest({"words": drv, "fps": fps})
E.TOOLS = old
ev = [json.loads(l) for l in buf.getvalue().splitlines() if '"effect_suggest"' in l]
t("captions from the catalog when no preview index", ev and len(ev[0]["captions"]) >= 2, buf.getvalue()[-300:])

print("curve captions ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
