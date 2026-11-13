import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_learn as L

fails = []
def t(n, c):
    if not c: fails.append(n)

def mk(lines, t0=0.0):
    words, x = [], t0
    for ln in lines:
        for w in ln.split():
            words.append([w, round(x, 2), round(x + 0.3, 2)]); x += 0.35
        x += 0.4
    return words

good = ["What if I told you that you can fire your whole team on Monday?", "That is the craziest thing I have ever heard in my life.",
        "We built a tool that edits the whole podcast in one click for you.", "People pay thousands of dollars for that every single month."]
bad = ["Okay.", "Yeah, yeah, yeah.", "Thank you so much, have a good night.", "Okay, okay, okay, you know, like, yeah.", "Good meeting you, bro.", "Take care, bro."]
words = mk(good[:2] + bad[:3] + good[2:] + bad[3:])
clip = dict(start=0.0, end=words[-1][2])
# train on two clips with the boring lines cut by hand
ss = L.sentences(words, 0, clip["end"])
t("sentences are split on punctuation", len(ss) == 10)
cuts = [[s[0][1], s[-1][2]] for s in ss if " ".join(w[0] for w in s) in bad]
samples = L.samples_from_clip(words, clip, "street", cuts)
t("labels follow the cuts", sum(y for _, y in samples) == len(bad) and len(samples) == 10)
m = L.train(samples)
t("the model trains and saves weights", m["n"] == 10 and m["w"] and m["pos"] == len(bad))
sug = L.suggest_cuts(words, clip, m, "street", 0.6)
t("it suggests cutting the boring lines", len(sug) >= 2)
first = ss[0][0][1]
t("the hook (first sentence) is never cut", all(a > first + 0.5 for a, b in sug))
inside_good = [s for s in ss if " ".join(w[0] for w in s) in good]
t("good lines are not cut", all(not any(a - 0.05 <= (s[0][1] + s[-1][2]) / 2 <= b + 0.05 for a, b in sug) for s in inside_good))
# a protected sentence always stays
sug2 = L.suggest_cuts(words, clip, m, "street", 0.6, protect=["good meeting"])
t("a campaign-protected sentence stays", not any(a <= ss[-2][0][1] <= b for a, b in sug2) and True)
# at most 45% of the clip is ever cut
sug3 = L.suggest_cuts(words, clip, m, "street", 0.01)
t("never more than 45 percent cut", sum(b - a for a, b in sug3) <= 0.45 * (clip["end"] - clip["start"]) + 0.01)
t("no model, no cuts", L.suggest_cuts(words, clip, None, "street") == [])
# reasons move the threshold
t("'boring' lowers the threshold", L.threshold_from_reviews([dict(status="skip", reason="so boring and drags")]) < 0.6)
t("'choppy' raises it", L.threshold_from_reviews([dict(status="fix", reason="cut off mid sentence, choppy")]) > 0.6)
t("keep reasons are ignored", L.threshold_from_reviews([dict(status="keep", reason="boring")]) == 0.6)
t("threshold stays in range", 0.4 <= L.threshold_from_reviews([dict(status="skip", reason="boring")] * 50) <= 0.85)
# video type
street = mk(["Yo what is your name?", "I am Luca.", "What would the podcast be about?", "Fitness.", "Why not start it?", "No time."])
mono = mk(["So the thing about building a company is that you never really know which of the decisions you made early on will matter most later."] * 4)
t("street interview is spotted", L.video_type(street, turns=0) == "street")
t("a monologue is spotted", L.video_type(mono, turns=0) == "monologue")
t("many speaker turns means street", L.video_type(mono, turns=40, duration=60) == "street")
t("protect words come from the rules file", "mike" in L.protect_words("- Mike Majlak prominently featured") and "majlak" in L.protect_words("- Mike Majlak prominently featured"))
lo, hi = L.wilson(17, 21)
t("wilson interval is wider than the point estimate", lo < 17 / 21.0 < hi and hi - lo > 0.1)
import random
random.seed(1)
def grp(n):
    g = []
    for _ in range(n):
        y = 1 if random.random() < 0.35 else 0
        g.append(({"bias": 1.0, "ack": float(y) if random.random() < 0.9 else float(1 - y), "len": random.random()}, y))
    return g
groups = [grp(30) for _ in range(5)]
oof = L.oof_scores(groups)
t("out-of-fold scores cover every sample", len(oof) == 150)
thr, info = L.pick_threshold(oof, target=0.75)
t("threshold is picked from out-of-fold precision", 0.3 <= thr <= 0.9 and (not info["auto"] or info["precision"] >= 0.75))
t("too little data falls back to the default", L.pick_threshold(oof[:5])[0] == 0.6)
if fails:
    print("FAIL", fails); sys.exit(1)
print("learn ok")
