"""Tangent cuts (docs/PLAN_RETENTION.md step 10, Aiman 2026-11-18): slow-spot and wandering lines become cuts, never
the first line, the best line, the setup the best line needs, a question/name that sets something up, or a protected
word; at most 45% of the clip."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_hold as H

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


d = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
fps, s0 = d["fps"], d["start"]
W = [[w[0], (w[1] - s0) / fps, (w[2] - s0) / fps] for w in d["words"]]
clip = {"start": 0.0, "end": 59.0}
c = H.tangent_cuts(W, clip)
said = lambda a, b: " ".join(w[0] for w in W if a - .05 <= w[1] < b)
cut_text = " | ".join(said(a, b) for a, b in c)
t("made-that-up tangent cut", "made that up" in cut_text, cut_text)
t("you-know-what-I'm-saying tangent cut", "you know what I'm saying" in cut_text, cut_text)
t("best line kept", "mad at you pays" not in cut_text, cut_text)
t("setup of the best line kept", "whatever side of the fence" not in cut_text and "The other 50%" not in cut_text, cut_text)
t("costume reveal kept", "George Washington" not in cut_text, cut_text)
t("first line kept", "start a podcast" not in cut_text, cut_text)
t("under 45%", sum(b - a for a, b in c) <= .45 * 59, c)
t("protected word kept", "made that up" not in " | ".join(said(a, b) for a, b in H.tangent_cuts(W, clip, protect=["made"])))
t("merge + cap", H.merge_cuts([[1, 2], [5, 9]], [[1.9, 3]], total=10) == [[5, 9]] and H.merge_cuts([[1, 2]], [[1.9, 3]]) == [[1, 3]], H.merge_cuts([[1, 2], [5, 9]], [[1.9, 3]], total=10))
t("short clip: no cuts", H.tangent_cuts(W[:6], {"start": 0, "end": 3}) == [])
print("tangent cuts ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
