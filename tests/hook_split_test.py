"""Animated hooks split the picked words across their 2/3/4 layers smartly (Aiman 2026-11-18: "some neoeditfx hooks
have 3 layers or 4 layers, make the hook dynamic and smart"). A big punch layer gets one strong word, chunks break at
punctuation and never end on a function word, decor layers ($$$) keep their own text and take no words."""
import os, sys, json, tempfile, itertools
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E

CAT = json.load(open(os.path.join(ROOT, "data", "hooks_catalog.json")))
BY = {h["id"]: h for h in CAT}
fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


def W(s):
    return [[w, 1000 + k * 10, 1008 + k * 10] for k, w in enumerate(s.split())]


def layers(pid):
    return sorted(BY[pid]["layers"], key=lambda l: l[0])


def split(pid, s):
    chunks, texts = E.hook_layer_texts(W(s), layers(pid))
    return [[w[0] for w in c] for c in chunks], texts


# punch layer (big size) gets the one strong word
c, x = split(3, "it only took me 30 minutes")       # This / Took / 30 (punch) / Seconds
t("30 on the punch layer", c[2] == ["30"], c)
c, x = split(13, "stop wasting your time on edits")  # Stop / wasting (punch) / Hours
t("wasting on the punch layer", c[1] == ["wasting"], c)
c, x = split(6, "if you edit videos watch this")    # If you're an / EDITOR (punch) / Watch this
t("videos on the punch layer", c[1] == ["videos"], c)

# never end a chunk on a function word
for pid, s in ((2, "the secret to growing your page"), (11, "the one trick nobody tells you about"),
               (14, "if i lost all of my editing skills")):
    c, x = split(pid, s)
    t("no chunk ends on a function word #%d" % pid,
      all(ch and ch[-1].lower() not in E.HOOK_FUNC_WORDS for ch in c[:-1]), c)

# break at punctuation
c, x = split(1, "wait, this changes everything")
t("break after the comma", c[0] == ["wait,"], c)

# decor layers take no words and keep their own text; presets 7 and 19 are usable now
c, x = split(7, "double your editing income")
t("#7 decor keeps $$$", x[1] == "$$$" and c[1] == [], (c, x))
t("#7 words on the word layers", c[0] and c[2] and sum(c, []) == "double your editing income".split(), c)
c, x = split(19, "the advice i ignored too long")
t("#19 decor keeps $$$", x[0] == "$$$" and c[0] == [], (c, x))

# every word layer gets >= 1 word, order kept, all words used, for every preset and 2..10 words
vocab = "the secret nobody tells you about 30 editors, wasting hours on captions".split()
for h in CAT:
    if any('"text"' in (l[4] or "") for l in h["layers"]):
        continue
    ls = sorted(h["layers"], key=lambda l: l[0])
    need = sum(1 for l in ls if not E.hook_decor(l[4]))
    for n in range(need, 11):
        ws = W(" ".join(vocab[:n]))
        c, x = E.hook_layer_texts(ws, ls)
        words_only = [ch for ch, l in zip(c, ls) if not E.hook_decor(l[4])]
        t("all layers filled #%d n=%d" % (h["id"], n), all(words_only) and sum(c, []) == ws, c)
        t("texts match chunks #%d" % h["id"], all(
            (tx == l[4]) if E.hook_decor(l[4]) else tx == " ".join(w[0] for w in ch) for ch, tx, l in zip(c, x, ls)), x)

# suggest: the best hook for the words ranks first, 3/4-layer hooks win when the words suit them
ops = E.suggest_hooks(W("this took 30 seconds"), 30, CAT, limit=4)
t("4 words that fit #3 -> #3 first", ops and ops[0]["id"] == 3, [(o["id"], o["fit"]) for o in ops])
ops = E.suggest_hooks(W("stop wasting hours"), 30, CAT, limit=4)
t("3 words that fit #13 -> 3-layer first", ops and ops[0]["layers"] == 3, [(o["id"], o["fit"]) for o in ops])
ops = E.suggest_hooks(W("double your editing income"), 30, CAT, limit=6)
t("$$$ preset offered with its decor text", any(o["id"] == 7 and "$$$" in o["texts"] for o in ops),
  [(o["id"], o["texts"]) for o in ops])
allops = E.suggest_hooks(W("comment the word below now"), 30, CAT, limit=40)
t("CTA presets still skipped", not {9, 16, 21} & {o["id"] for o in allops}, [o["id"] for o in allops])
t("fit differs by split quality", len({o["fit"] for o in allops}) > 3, [o["fit"] for o in allops])


# apply: decor lines in the hook copy keep their text (no Fusion edit), word lines get the chunks in order
class Tool:
    def __init__(self, text, size):
        self.v = {"StyledText": text, "Size": size}
        self.sets = []

    def GetInput(self, k):
        return self.v.get(k)

    def SetInput(self, k, v):
        self.sets.append(k)
        self.v[k] = v


ls = layers(7)          # Double your (487-8) / $$$ / Income  (the $$$ and Income lines start on the same frame)
tools = [Tool("Double your", 0.13), Tool("Income", 0.30), Tool("$$$", 0.67)]   # copy items can come in either tie order
chunks, texts = E.hook_layer_texts(W("double your editing income"), ls)
E.write_hook_lines(tools, ls, chunks)
t("decor tool untouched", tools[2].sets == [] and tools[2].v["StyledText"] == "$$$", tools[2].sets)
t("word tools written in order", tools[0].v["StyledText"] + " | " + tools[1].v["StyledText"] ==
  " | ".join(" ".join(w[0] for w in ch) for ch in chunks if ch), [tl.v for tl in tools])

# build: each layer clones its own element by track (two layers start on one frame in #7 and #19)
xml = ("<Sm2TiTrack DbId=a><Type>0</Type><Element><Start>108487</Start>A</Element></Sm2TiTrack>"
       "<Sm2TiTrack DbId=b><Type>0</Type></Sm2TiTrack>"
       "<Sm2TiTrack DbId=c><Type>0</Type><Element><Start>108487</Start>B</Element></Sm2TiTrack>")
E.CLIP_RE_SAVE = E.CLIP_RE
E.CLIP_RE = r"<Element>.*?</Element>"
ea, eb = E.hook_layer_el(xml, [487, 516, 1, "x", "$$$", .6]), E.hook_layer_el(xml, [487, 516, 3, "x", "Income", .3])
E.CLIP_RE = E.CLIP_RE_SAVE
t("tied layers get their own element", ea and eb and "A" in ea and "B" in eb, (ea, eb))

print("hook split ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
