"""Whole-clip hold curve (docs/PLAN_RETENTION.md step 1). Aiman 2026-11-18: score the clip on every second, not its
best lines. GW-02 (posted Short: 40.7% stayed, 32.3% viewed) must come out weak: a dull stretch early, a filler stretch
before the payoff, and a curve that ends low."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_story as FS
import flow_hold as H

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


def sents(text_lines, fps=30, gap=0, wps=3.0):
    """Build words from lines; each word lasts 1/wps s; gap = seconds of silence between lines."""
    W, f = [], 108000
    for ln in text_lines:
        for w in ln.split():
            n = int(fps / wps)
            W.append([w, f, f + n - 1]); f += n
        f += int(gap * fps)
    return W


def run_hold(W, fps=30):
    S = FS.feats(FS.segment(W, fps, []), W, fps)
    return H.hold(S, 0, len(S) - 1, fps), S


# 1. GW-02 source: low average, weak spots found, curve never goes up
d = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
W = [w for w in d["words"] if w[0].strip()]
h, S = run_hold(W, d["fps"])
t("gw02 curve falls", all(b <= a for a, b in zip(h["curve"], h["curve"][1:])), h["curve"][:12])
t("gw02 avg low", h["avg_pct"] < 35, h["avg_pct"])
t("gw02 ends low", h["end"] < 15, h["end"])
t("gw02 has weak spots", len(h["weak"]) >= 2, h["weak"])
t("gw02 filler stretch before payoff", any(36 <= w["a"] <= 45 for w in h["weak"]), h["weak"])
t("gw02 one point per second", len(h["curve"]) == len(h["interest"]) + 1 == int(h["dur"] + .999) + 1, (len(h["curve"]), h["dur"]))

# 2. a punchy clip beats a dull one on every summary number
punchy = sents(["Nobody tells you this: I lost 100k in one week.", "Why? Because I trusted the wrong guy.",
                "He lied to me. The worst mistake of my life!", "Turns out the secret was simple.",
                "Never sign before you read it!"])
dull = sents(["So um yeah we were like talking about stuff.", "And uh it was kind of okay I guess.",
              "Yeah so then we went there and stuff.", "Um and then like yeah it was fine.",
              "So yeah that's kind of it I guess."])
hp, _ = run_hold(punchy)
hd, _ = run_hold(dull)
for k in ("kept3", "kept10", "avg_pct", "end"):
    t("punchy > dull " + k, hp[k] > hd[k], (hp[k], hd[k]))
t("dull clip flagged", hd["weak"] and hd["weak"][0]["why"] in ("filler", "no new info"), hd["weak"])

# 3. dead air is a weak spot even between good lines
gappy = sents(["Nobody tells you this: I lost 100k in one week.", "The worst mistake of my life!"], gap=5)
hg, _ = run_hold(gappy)
t("dead air found", any(w["why"] == "dead air" for w in hg["weak"]), hg["weak"])

# 4. whole clip, not best line: same great opening, dull rest scores lower than great all through
mixed = sents(["Nobody tells you this: I lost 100k in one week."] + ["So um yeah it was like okay I guess."] * 4)
hm, _ = run_hold(mixed)
t("dull rest drags a great opening", hm["avg_pct"] < hp["avg_pct"] - 3, (hm["avg_pct"], hp["avg_pct"]))

# 5. story output carries the hold curve for every window
out = FS.run({"fps": d["fps"], "start": d["start"], "end": d["end"], "cuts": [], "words": d["words"]},
             {"key": "x", "type": "auto", "scope": "auto", "weights": {}})
t("story windows have hold", out.get("windows") and all(w.get("hold") for w in out["windows"]), out.get("error"))
t("win hold json", json.dumps(out["win"]["hold"]) and out["win"]["hold"]["score"] >= 0)

# 6. edge: one short sentence, empty range
h1, _ = run_hold(sents(["Wow."]))
t("one word ok", h1 and h1["curve"][0] == 100 and len(h1["curve"]) == 2, h1)
t("empty range", H.hold([], 0, -1, 30) is None)

# 7. step 2: opening checks (second 0-1 and seconds 3-10) + "start at X s"
t("gw02 opening: no strong word", "no strong word in the first second" in h["open"]["issues"], h["open"])
t("gw02 opening: 3-10 s drag", "seconds 3-10 drag" in h["open"]["issues"], h["open"])
bs = H.best_start(S, 0, len(S) - 1, d["fps"])
t("gw02 start at the president question", bs and bs["text"].startswith("Would you ever") and 15 < bs["at"] < 20, bs)
for ln, want in ((["Um so yeah I lost 100k in one week."], "opens on 'um'"),
                 (["Hey guys welcome back to the show today."], "opens on a greeting"),
                 (["He did it again and nobody saw it coming at all."], "needs context")):
    hh, _ = run_hold(sents(ln + ["The worst mistake of my life!"]))
    t("opening flag " + want, any(want in x for x in hh["open"]["issues"]), hh["open"])
hh, _ = run_hold(sents(["Nobody tells you this: I lost 100k in one week.", "The worst mistake of my life!"]))
t("strong opening has no issues", hh["open"]["issues"] == [], hh["open"])
S2 = FS.feats(FS.segment(sents(["Nobody tells you this: I lost 100k in one week."]), 30, []),
              sents(["Nobody tells you this: I lost 100k in one week."]), 30)
late = H.hold(S2, 0, len(S2) - 1, 30, lead=1.2)
t("late first word flagged and costs viewers", any("first word at 1.2" in x for x in late["open"]["issues"])
  and late["kept3"] < H.hold(S2, 0, len(S2) - 1, 30)["kept3"], late["open"])
t("no start fix for a strong clip", H.best_start(*(lambda S_: (S_, 0, len(S_) - 1, 30))(run_hold(punchy)[1])) is None)
out2 = FS.run({"fps": d["fps"], "start": d["start"], "end": d["end"], "cuts": [], "words": d["words"]},
              {"key": "x", "type": "auto", "scope": "whole", "weights": {}})
t("story win carries start_at", "start_at" in out2["win"]["hold"], list(out2["win"]["hold"]))

# 8. step 8: driver line = the one quotable line, and how late it comes
dl = H.driver_line(S, 0, len(S) - 1, d["fps"])
t("gw02 driver line", dl and dl["text"].startswith("People being mad at you pays"), dl)
t("gw02 driver late (~85%)", dl and dl["late"] and .8 <= dl["pos"] <= .9, dl)
t("story note says open on it", any("Best line comes at" in n for n in out2["notes"]), out2["notes"])
t("every window has a driver key", all("driver" in w["hold"] for w in out2["windows"]))
tease = sents(["We talked about the show for a while.", "Half of them will hate you, but guess what?",
               "Hate pays the bills."])
St = FS.feats(FS.segment(tease, 30, []), tease, 30)
dt = H.driver_line(St, 0, len(St) - 1, 30)
t("tease gives way to the payoff line", dt and dt["text"].startswith("Hate pays"), dt)
early = sents(["Nobody gets rich by saving money.", "My dad told me that when I was ten.", "He was right about it."])
Se = FS.feats(FS.segment(early, 30, []), early, 30)
de = H.driver_line(Se, 0, len(Se) - 1, 30)
t("early driver not late", de and de["i"] == 0 and not de["late"], de)
story = sents(["He said he went there.", "She told me it was fine.", "Then we went home after that."])
Ss = FS.feats(FS.segment(story, 30, []), story, 30)
t("plain story beats have no driver", H.driver_line(Ss, 0, len(Ss) - 1, 30) is None,
  [H.quote_value(Ss, k) for k in range(len(Ss))])

print("hold curve ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
