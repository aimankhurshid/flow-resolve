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
# step 11: loop ending, outros dropped
import flow_episode as FE
o = FE.auto_order(clip, W)
t("Reordered ends on the punchline, not the outro", o and "Haters are going to hate" in said(*o[-1]) and "what he said" not in said(*o[-1]), o and said(*o[-1]))
t("clip end trimmed before the outro", H.end_trim(W, clip) and H.end_trim(W, clip) < 56.4, H.end_trim(W, clip))
S2 = H._sents_of([[w, i * .35, i * .35 + .3] for i, w in enumerate(
    "Nobody gets rich by saving money. That is the truth about it. Thank you so much. Yeah.".split())], 0, 30)
t("outro + ack dropped", S2 and H.loop_end(S2, 0, len(S2) - 1) <= 1, S2 and [s["text"] for s in S2])
t("no trim when it ends strong", H.end_trim([[w, i * .35, i * .35 + .3] for i, w in enumerate(
    "So we talked for a while about it. Then he said one thing. Nobody gets rich by saving money!".split())],
    {"start": 0, "end": 7.0}) is None)

# step 12: predicted watch per made cut, best version marked
segsA = FE.plan_segments("spoken", clip, W, 24)
segsC = FE.plan_segments("reorder", clip, W, 24)
hA, hC = H.hold_for_segments(W, segsA, 24), H.hold_for_segments(W, segsC, 24)
t("Reordered predicted to hold better than Spoken (GW-02)", hA and hC and hC["avg_pct"] > hA["avg_pct"] + 5, (hA and hA["avg_pct"], hC and hC["avg_pct"]))
items = H.mark_best([dict(id="C1", watch=hA["avg_pct"]), dict(id="C1", watch=hC["avg_pct"]), dict(id="C2", watch=30)])
t("best marked per clip", [m.get("best") for m in items] == [False, True, None], items)

print("tangent cuts ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
