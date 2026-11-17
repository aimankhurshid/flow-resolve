"""Caption grouping + plan: no zero-length captions, no two captions on one frame, nothing outside the timeline."""
import sys, os, json, io, contextlib, random, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E

random.seed(11)
T0 = 108000


def words(n, zero=True, overlap=False):
    out, t = [], T0
    for _ in range(n):
        a = t + random.choice([0, 0, 1, 2, 5, 20, 60])
        if overlap and out and random.random() < .3:
            a = out[-1][1] + random.randint(0, 2)
        b = a + random.randint(0 if zero else 1, 14)        # whisper really gives words with no length
        w = random.choice("I think you know money never why crazy bro".split()) + (random.choice(".?!,") if random.random() < .18 else "")
        out.append([w, a, b]); t = max(t, b)
    return out


for trial in range(300):
    fps = random.choice([24, 25, 30, 50, 60])
    W = words(random.choice([1, 2, 7, 60]), overlap=random.random() < .4)
    hi = max(w[2] for w in W) + random.choice([0, 1, 30])
    for MIN, MAXW, MAXC in E.PACE.values():
        caps = E.group_words(W, [], MIN=MIN, MAXW=MAXW, MAXC=MAXC, fps=fps, lo=T0, hi=hi)
        for i, c in enumerate(caps):
            assert c["end"] > c["start"], ("zero-length caption", c)
            assert c["start"] >= T0 and c["end"] <= hi, ("outside the timeline", c, hi)
            if i:
                assert c["start"] >= caps[i - 1]["end"], ("overlap", caps[i - 1], c)
        st = [c["start"] for c in caps]
        assert len(st) == len(set(st)), "two captions start on the same frame"

# a first word right at the start must not put the caption before the timeline (lead-in is 2 frames)
caps = E.group_words([["Here", T0 + 1, T0 + 6], ["we", T0 + 7, T0 + 10], ["go.", T0 + 11, T0 + 20]], [], fps=30, lo=T0, hi=T0 + 300)
assert caps[0]["start"] >= T0, caps[0]

# 30 fps behaviour is unchanged by the fps scaling
W = words(80, zero=False)
a = E.group_words(W, [], MIN=16, MAXW=3, MAXC=18)
b = E.group_words(W, [], MIN=16, MAXW=3, MAXC=18, fps=30.0)
assert a == b


def run(fn, arg):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): fn(arg)
    except SystemExit:
        pass
    ev = [json.loads(l) for l in buf.getvalue().splitlines() if l.strip()]
    return ev[-1]


def put(key, ws):
    d = os.path.join(E.CACHE, key); os.makedirs(d, exist_ok=True)
    json.dump({"fps": 30.0, "start": T0, "end": T0 + 3000, "cuts": [], "words": ws, "proxy": None}, open(os.path.join(d, "words.json"), "w"))


put("empty", []); put("one", [["Hi", T0 + 10, T0 + 20]])
hook = {"preset": 1, "mode": "neo", "timing": "neo", "lines": []}
assert run(E.cmd_plan, {"key": "empty", "hook": hook})["type"] == "error"          # used to crash with IndexError
assert run(E.cmd_plan, {"key": "one", "hook": hook})["type"] == "planned"
r = run(E.cmd_plan, {"key": "never-analyzed"})
assert r["type"] == "error" and "Analyze" in r["msg"], r                            # used to be a raw FileNotFoundError

# el_at: a V1 clip and a title starting on the same frame -> the title wins
els = ["<Element><Sm2TiVideoClip><Name>clip.mp4</Name><Start>108000</Start></Sm2TiVideoClip></Element>",
       "<Element><Sm2TiVideoClip><Name>Glow Scale Up</Name><Start>108000</Start></Sm2TiVideoClip></Element>"]
assert "Glow" in E.el_at(els, 108000, "Glow Scale Up") and "clip.mp4" in E.el_at(els, 108000)
assert E.el_at(els, 5) is None

# tidy finds every scratch name FLOW makes, and leaves normal names alone
yes = ["Ep FLOW v1", "Ep TIGHT v2", "Ep ORDER v1", "Ep ORDB v1", "Ep ORDC v3", "Ep ORDD v1", "Ep FLOW tmp", "Ep FLOW tmp 2",
       "FLOW styles tmp 1794000000", "Ep export 1080x1350"]
no = ["Ep", "My FLOW notes", "Clip FLOWv1", "Export plan", "ORDER v1x"]
assert all(E.SCRATCH_RE.search(n) for n in yes), [n for n in yes if not E.SCRATCH_RE.search(n)]
assert not any(E.SCRATCH_RE.search(n) for n in no), [n for n in no if E.SCRATCH_RE.search(n)]
print("captions + plan ok")


# viral look: FLOW's own styles, caps, numbers red, strong words yellow, title pill across the clip
put("viral", [["How", T0 + 10, T0 + 20], ["much", T0 + 21, T0 + 30], ["did", T0 + 31, T0 + 40], ["you", T0 + 41, T0 + 50], ["make?", T0 + 51, T0 + 60],
              ["100K", T0 + 80, T0 + 95], ["dollars.", T0 + 96, T0 + 110], ["He's", T0 + 130, T0 + 140], ["a", T0 + 141, T0 + 145], ["fake.", T0 + 146, T0 + 160],
              ["Okay", T0 + 200, T0 + 210], ["then.", T0 + 211, T0 + 220]])
r = run(E.cmd_plan, {"key": "viral", "look": "viral", "words": "2", "pill": "Guess the fake millionaire"})
assert r["type"] == "planned", r
st = {c["text"]: (c["role"], c["style"]) for c in r["captions"]}
assert all(c["text"] == c["text"].upper() for c in r["captions"]), st
assert r["captions"][0]["role"] != "Hook" and not r["captions"][0]["style"].startswith("FLOW Hook"), r["captions"][0]   # no automatic big-text hook
num = [c for c in r["captions"] if "100K" in c["text"]][0]
assert num["style"] == "FLOW Viral Red", num
fake = [c for c in r["captions"] if "FAKE" in c["text"]][0]
assert fake["style"] == "FLOW Viral Yellow", fake
plain = [c for c in r["captions"] if "OKAY" in c["text"]][0]
assert plain["style"] == "FLOW Viral White", plain
assert r["pill"]["text"] == "Guess the fake millionaire" and r["pill"]["style"] == "FLOW Title Pill"
r2 = run(E.cmd_plan, {"key": "viral", "rulebook": {"Normal": "Minimal Word Slide Up"}})
assert all(c["style"] == "Minimal Word Slide Up" for c in r2["captions"][1:]) and r2["pill"] is None
assert any(c["text"] != c["text"].upper() for c in r2["captions"]), "pack look keeps the original case"
print("viral look ok")

# hooks say what the clip says: "Neo original" with no lines typed must NOT paste the preset's sample words
put("hk", [["If", T0 + 10, T0 + 18], ["you", T0 + 19, T0 + 26], ["were", T0 + 27, T0 + 34], ["going", T0 + 35, T0 + 44], ["to", T0 + 45, T0 + 50],
           ["start", T0 + 51, T0 + 60], ["a", T0 + 61, T0 + 64], ["podcast,", T0 + 65, T0 + 80], ["right,", T0 + 81, T0 + 92], ["what", T0 + 93, T0 + 100],
           ["would", T0 + 101, T0 + 108], ["it", T0 + 109, T0 + 114], ["be", T0 + 115, T0 + 120], ["on?", T0 + 121, T0 + 135],
           ["Bird", T0 + 200, T0 + 215], ["podcast.", T0 + 216, T0 + 240]])
r = run(E.cmd_plan, {"key": "hk", "look": "viral", "hook": {"preset": 13, "mode": "neo", "timing": "neo", "lines": []}})
h = r["hook"]
assert h["mode"] == "adapt" and h.get("auto_adapt"), h
assert h["text"] and "STOP" not in h["text"].upper() and h["text"].lower().startswith("if you were"), h
assert 3 <= len(h["words"]) <= E.HOOK_MAX_WORDS + 2, len(h["words"])             # the opening few words, not the whole 14-word sentence
assert all(c["start"] >= h["range"][1] or c["end"] <= h["range"][0] for c in r["captions"]), "captions leave the hook's span alone"
r = run(E.cmd_plan, {"key": "hk", "look": "viral", "hook": {"preset": 13, "mode": "neo", "timing": "neo", "lines": ["Bird", "podcast", "time"]}})
assert r["hook"]["mode"] == "neo" and r["hook"]["lines"] == ["Bird", "podcast", "time"] and not r["hook"].get("auto_adapt"), r["hook"]
r = run(E.cmd_plan, {"key": "hk", "look": "viral", "hook": {"preset": 13, "mode": "neo", "timing": "neo", "lines": ["", "  ", ""]}})
assert r["hook"]["mode"] == "adapt", "blank lines count as no lines"
r = run(E.cmd_plan, {"key": "hk", "look": "viral", "hook": {"preset": 13, "mode": "adapt", "timing": "speech"}})
assert r["hook"]["mode"] == "adapt" and not r["hook"].get("auto_adapt")
print("hook adapts to the speech ok")


# animated hook suggestions for selected words (the 21 library styles, fit to the words, never CTA styles; $$$ is decor)
CAT = [{"id": 1, "family": "Shine", "start": 0, "end": 42, "layers": [[0, 42, 3, "x", "Let's be", .2], [6, 42, 4, "x", "Honest", .2]]},
       {"id": 3, "family": "Shine", "start": 0, "end": 54, "layers": [[0, 54, 3, "x", "This", .2], [5, 49, 4, "x", "Took", .2], [8, 46, 5, "x", "30", .2], [14, 40, 6, "x", "Seconds", .2]]},
       {"id": 7, "family": "Shine", "start": 0, "end": 37, "layers": [[0, 37, 3, "x", "Double your", .2], [8, 29, 4, "x", "$$$", .2], [8, 29, 5, "x", "Income", .2]]},
       {"id": 9, "family": "Shine", "start": 0, "end": 42, "layers": [[0, 42, 3, "x", "Comment", .2], [7, 35, 4, "x", '"text"', .2]]},
       {"id": 13, "family": "Inverted", "start": 0, "end": 53, "layers": [[0, 53, 3, "x", "Stop", .2], [5, 48, 4, "x", "wasting", .2], [12, 41, 5, "x", "Hours", .2]]},
       {"id": 15, "family": "Inverted", "start": 0, "end": 71, "layers": [[0, 71, 3, "x", "Give me just", .2], [11, 60, 4, "x", "10 minutes", .2]]}]
os.makedirs(E.TOOLS, exist_ok=True); json.dump(CAT, open(E.HOOKS_CAT, "w"))
W4 = [["its", 1000, 1010], ["a", 1011, 1016], ["morning", 1017, 1040], ["radio", 1041, 1062]]          # 62 frames spoken
ops = E.suggest_hooks(W4, 30, CAT, limit=6)
ids = [o["id"] for o in ops]
assert 9 not in ids, ("a Comment-style was offered", ids)
assert all("$$$" in o["texts"] for o in ops if o["id"] == 7), ("the $$$ decor layer keeps its text", ops)
assert 1 in ids and 13 in ids, ids        # #3 (4 lines) would end a line on "a": ranked below (Shine keeps 2)
assert all(len(o["texts"]) == o["layers"] and all(t.strip() for t in o["texts"]) for o in ops), ops
assert [o["id"] for o in E.suggest_hooks(W4[:1], 30, CAT)] == [], "one word can't fill 2+ layers"
styles = [{"name": n, "file": n + ".mp4"} for n in ("Glow Pop Up", "Border Fade", "Shine Word Fade", "Minimal Letter Typewriter")]
for chosen in (W4[:1], W4[:2]):
    suggestions = E.suggest_caption_styles(chosen, 30, styles, "Glow Pop Up")
    assert suggestions and all(x["text"] == " ".join(w[0] for w in chosen) for x in suggestions), suggestions
    assert all(0 <= x["fit"] <= 100 for x in suggestions), suggestions
    assert any(x["rebuild"] for x in suggestions if x["name"] != "Glow Pop Up"), suggestions
# the fit is calculated, not a flat 100 (bug 2026-11-16: every card said "Estimated fit 100%")
pack = [{"name": n} for n in ("Gradient Pop Slide", "Retro Letter Typewriter", "Shine Word Fade", "Minimal Fade", "Glow Letter Fade")]   # one per family (the list shows one style per family)
q = [["As", 1000, 1002], ["the", 1002, 1004], ["president?", 1005, 1015]]           # said in 0.5 s
fq = {x["name"]: x for x in E.suggest_caption_styles(q, 30, pack, limit=5)}
assert len({x["fit"] for x in fq.values()}) > 1, ("fits must differ between styles", fq)
assert fq["Gradient Pop Slide"]["fit"] > fq["Retro Letter Typewriter"]["fit"], fq
long9 = [["w%d" % k, 1000 + k * 3, 1002 + k * 3] for k in range(9)]                  # 9 words in under 1 s
fl = {x["name"]: x for x in E.suggest_caption_styles(long9, 30, pack, limit=5)}
bests = [x for x in E.suggest_caption_styles(q, 30, pack, limit=5) if x.get("best")]
assert len(bests) == 1 and bests[0]["name"] == "Gradient Pop Slide" and "said in 0.5 s" in bests[0]["why_best"], bests
same = [{"name": "Glow Pop Up"}, {"name": "Border Pop Up"}]       # equal fit: the one that needs no Rebuild wins
E.STYLE_FAMILY.update({"Glow Pop Up": "popup", "Border Pop Up": "x-other"})
pick = [x for x in E.suggest_caption_styles(q, 30, same, current="Glow Pop Up", limit=2) if x.get("best")][0]
assert pick["name"] == "Glow Pop Up" and "no Rebuild" in pick["why_best"], pick
assert fl["Retro Letter Typewriter"]["fit"] < 50 and "needs" in fl["Retro Letter Typewriter"]["reason"], fl
one = [["BOOM", 1000, 1012]]
f1 = {x["name"]: x for x in E.suggest_caption_styles(one, 30, pack, limit=5)}
assert f1["Gradient Pop Slide"]["fit"] >= f1["Shine Word Fade"]["fit"] and "3-6 words" in f1["Shine Word Fade"]["reason"], f1
os.makedirs(os.path.join(E.TOOLS, "previews"), exist_ok=True)
json.dump(styles, open(os.path.join(E.TOOLS, "previews", "styles_index.json"), "w"))
effect = run(E.cmd_effect_suggest, {"words": W4[:1], "fps": 30, "current_style": "Glow Pop Up"})
assert effect["type"] == "effect_suggest" and effect["captions"] and not effect["hooks"], effect
r = run(E.cmd_hook_suggest, {"words": W4, "fps": 30})
assert r["type"] == "hook_suggest" and r["options"] and r["options"][0]["texts"], r
assert run(E.cmd_hook_suggest, {"words": [["w%d" % i, 1000 + i * 5, 1004 + i * 5] for i in range(12)], "fps": 30})["type"] == "error"
assert run(E.cmd_hook_suggest, {"words": []})["type"] == "error"
# every hook now ends with the picked words (hook_end), whatever the preset's own length: same span for all styles
short = [["go", 1000, 1008], ["now", 1009, 1015]]
o2 = {o["id"]: o for o in E.suggest_hooks(short, 30, CAT, limit=6)}
assert len({o["plen"] for o in o2.values()}) == 1 and o2[1]["plen"] == E.hook_end(short, 30) - 1000, o2
print("hook suggestions ok")
