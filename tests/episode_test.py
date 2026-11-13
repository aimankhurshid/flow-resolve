import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_episode as E
fails = []
def t(n, c):
    if not c: fails.append(n)
t("time format", E.fmt_t(75) == "1:15" and E.fmt_t(3725) == "1:02:05")
recs = [dict(status="keep", tags=["Q&A"], why=[]) for _ in range(4)] + [dict(status="skip", tags=["funny"], why=[]) for _ in range(3)] + [dict(status="skip", tags=["story"], why=[])]
b = E.review_bias(recs)
t("kept tag gets a boost", b["Q&A"] > 0 and b["funny"] < 0)
t("one review moves nothing", "story" not in b)
t("adjust is bounded", abs(E.adjust(dict(score=5, tags=["Q&A"] * 1, why=[]), {"Q&A": 9}) - 6.5) < 1e-6)
t("heat lifts the score", E.adjust(dict(score=5, tags=[], why=[]), {}, heat=1.0) > 5.5)
t("heat for window", E.heat_for([dict(start_time=0, end_time=10, value=0.8), dict(start_time=10, end_time=20, value=0.2)], 5, 15) == 0.5)
t("clip name without a video falls back to the id", E.clip_name("C03", 394, "Hook: you won't $believe*", "context") == "C03 6m34 - Hook you won't $believe - With context")
t("clip name reads like a title", E.clip_name("F13-S01", 23.5, "What if I told you you could fire your whole team?", "spoken", "Radio heart show.mp4") == "Radio heart show 0m24 - What if I told you you could fire - Spoken")
t("clip name versions", E.clip_name("C1", 5, "x", "reorder", "a.mp4").endswith("Reordered") and E.clip_name("C1", 5, "x", "spoken", "a.mp4").endswith("Spoken"))
words = [["a", 10.0, 10.3], ["b.", 10.4, 10.8], ["c", 13.0, 13.4], ["d.", 13.5, 14.0]]
seg = E.plan_segments("spoken", dict(start=10.0, end=14.0), words, 25.0)
t("dead air between b and c is cut", len(seg) == 2 and seg[0][1] < seg[1][0])
t("segments are source frames", seg[0][0] >= 235 and seg[-1][1] <= 375)
t("room before the first word and after the last", seg[0][0] <= 10.0*25-6 and seg[-1][1] >= 14.0*25+9)
seg2 = E.plan_segments("spoken", dict(start=10.0, end=14.0), [["x.", 9.6, 9.9]] + words + [["y", 14.1, 14.4]], 25.0)
t("the neighbouring word never leaks in", seg2[0][0] >= int(9.9*25) and seg2[-1][1] <= int(14.1*25))
t("a short natural pause is kept", len(E.plan_segments("spoken", dict(start=10.0, end=14.0), [["a.", 10.0, 10.3], ["b.", 10.8, 11.1], ["c.", 11.6, 12.0]], 25.0)) == 1)
ro = E.plan_segments("reorder", dict(order=[[10.0, 11.0], [11.1, 12.0]]), [["a.", 10.0, 10.9], ["b.", 11.1, 12.0]], 25.0)
t("pieces that run on do not repeat audio", len(ro) == 1)
mid = [["so", 10.0, 10.3], ["the", 10.4, 10.7], ["thing", 11.8, 12.1], ["is.", 12.2, 12.5], ["Next", 14.0, 14.3], ["one.", 14.4, 14.8]]
sm = E.plan_segments("spoken", dict(start=10.0, end=14.8), mid, 25.0)
t("a long pause in the middle of a sentence is not cut", sm[0][0] <= 250 and any(a <= 11.2*25 and b >= 11.8*25 for a, b in sm))
t("a pause between sentences is cut", len(sm) == 2)
sn = E.plan_segments("spoken", dict(start=11.9, end=13.0), mid, 25.0, tighten=False)
t("a clip that starts and ends mid-sentence is widened to whole sentences", sn[0][0] <= 10.0*25 and sn[0][1] >= 12.5*25)
np_ = [["a", 10.0, 10.3], ["b", 10.4, 10.8], ["c", 13.0, 13.4], ["d", 13.5, 14.0]]
t("no punctuation at all: dead air is still cut", len(E.plan_segments("spoken", dict(start=10.0, end=14.0), np_, 25.0)) == 2)
pw = [["a.", 10.0, 10.8], ["b.", 11.3, 12.0], ["c.", 12.5, 13.5]]
t("pace: normal keeps a 0.5 s breath, fast cuts it", len(E.plan_segments("spoken", dict(start=10.0, end=13.5), pw, 25.0, pace="normal")) == 1 and len(E.plan_segments("spoken", dict(start=10.0, end=13.5), pw, 25.0, pace="fast")) == 3)
cw = [["a.", 10.0, 11.5], ["b.", 11.6, 13.0], ["boring.", 13.1, 15.0], ["still boring.", 15.1, 16.0], ["good.", 16.2, 18.0], ["end.", 18.1, 19.5]]
cs = E.plan_segments("spoken", dict(start=10.0, end=19.5, cuts=[[13.1, 16.0]]), cw, 25.0)
t("cuts take a boring middle out", len(cs) == 2 and cs[0][1] < 15.0 * 25 and cs[1][0] > 13.0 * 25 and cs[1][0] <= 16.2 * 25)
t("no cuts keeps the middle", len(E.plan_segments("spoken", dict(start=10.0, end=19.5), cw, 25.0, tighten=False)) == 1)
tn = E.taste_notes([dict(status="skip", reason="boring start", tags=["funny"]), dict(status="fix", reason="cut mid sentence")])
tc = E.taste_notes([], campaign="Acme", campaign_rules="- Logo in first 3 s\n- Say the code word")
t("campaign rules come from its rules.md, not from the code", "Logo in first 3 s" in tc and "Acme" in tc and "Mike" not in E.taste_notes([]) and "Rebel" not in E.taste_notes([]))
t("taste notes carry the rules and his reasons", "Never cut mid-sentence" in tn and "boring start" in tn and "cut mid sentence" in tn)
lw = [["a.", 10.0, 10.8], ["b.", 12.9, 13.6], ["c.", 13.9, 14.6]]
gap_cut = E.plan_segments("spoken", dict(start=10.0, end=14.6), lw, 25.0)
lg = E.plan_segments("spoken", dict(start=10.0, end=14.6), lw, 25.0, laughs=[(11.0, 12.6)])
t("a 2 s pause becomes a short beat, not a hole", len(gap_cut) == 2 and 0.5 <= (gap_cut[0][1] - 10.8 * 25 + 12.9 * 25 - gap_cut[1][0]) / 25.0 <= 1.0)
t("a laugh inside a pause is never cut", len(lg) == 1 or (lg[1][0] - lg[0][1]) / 25.0 < 0.9)
ll = E.plan_segments("spoken", dict(start=10.0, end=10.8), [["a!", 10.0, 10.8], ["next", 13.0, 13.4]], 25.0, laughs=[(11.0, 12.0)])
t("a laugh right after the line stays in", ll[-1][1] >= 12.0 * 25)
lt = E.plan_segments("spoken", dict(start=10.0, end=10.8), [["a.", 10.0, 10.8], ["next", 14.0, 14.4]], 25.0)
t("the last piece gets a longer breath than a middle one", lt[-1][1] - 10.8 * 25 >= 0.7 * 25)
npw = [["so", 10.0, 10.3], ["this", 10.4, 10.7], ["is", 10.8, 11.0], ["long", 11.1, 11.5], ["then", 13.2, 13.5], ["more", 13.6, 14.0], ["words", 14.1, 14.5]]
t("a transcript with no punctuation gets sentence ends at pauses", E.ensure_punct(npw * 1)[3][0].endswith(".") and len(E.plan_segments("spoken", dict(start=10.0, end=14.5), npw, 25.0)) == 2)
rc = E.plan_segments("reorder", dict(order=[[13.1, 20.0]], cuts=[[15.1, 18.0]]), cw, 25.0)
t("reorder uses the same cuts", len(rc) >= 1 and all(not (15.2 * 25 < (a + b) / 2 < 17.9 * 25) for a, b in rc))
un = E.plan_segments("spoken", dict(start=10.0, end=14.0), words, 25.0, tighten=False)
t("untightened is one piece, with room at both ends", len(un) == 1 and 235 <= un[0][0] < 250 and 350 < un[0][1] <= 375)
ctx = E.plan_segments("context", dict(start=10.0, end=14.0, setup=dict(start=2.0, end=4.0)), words, 25.0)
t("context puts the setup first", ctx[0][0] <= 50 and ctx[0][1] >= 100 and ctx[1][0] >= 235)
t("no setup, no context variant", E.plan_segments("context", dict(start=10, end=14), words, 25.0) == [])
rr = E.plan_segments("reorder", dict(start=10, end=14, order=[[13, 14], [10, 11]]), words, 25.0)
t("reorder follows the given order", len(rr) == 2 and rr[0][0] > rr[1][0] and rr[0][0] <= 325 and rr[0][1] >= 350 and rr[1][0] <= 250)
t("no order, no reorder variant", E.plan_segments("reorder", dict(start=10, end=14), words, 25.0) == [])
txt = E.build_text(dict(file="/x/a.mp4", duration=100, info=dict(title="Ep1")),
    [dict(id="C01", start=10, end=14, dur=4, score=5, tags=["Q&A"], hook="hi", why=["hot take"], context=dict(conf="high", reasons=["r"], setup=dict(start=2, end=4, text="Q?")))],
    [["So what?", 2, 4], ["I think so.", 10, 14]], [dict(start=5, end=7, peak=-20)], [dict(at=8, len=1.5)], [["Zeiders", 10.1, 10.5, .3]], [9.0], [])
t("pack has the shortlist, markers and unsure words", "C01" in txt and "[LAUGH/APPLAUSE 2.0s]" in txt and "[PAUSE 1.5s]" in txt and "[CUT]" in txt and "needs context (high)" in txt)
print("episode ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
