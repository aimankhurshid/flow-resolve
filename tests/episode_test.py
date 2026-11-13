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
t("clip name", E.clip_name("C03", 394, "Hook: you won't $believe*", "context") == "C03 6m34 Hook you won't $believe (B)")
words = [["a", 10.0, 10.3], ["b", 10.4, 10.8], ["c", 13.0, 13.4], ["d", 13.5, 14.0]]
seg = E.plan_segments("spoken", dict(start=10.0, end=14.0), words, 25.0)
t("dead air between b and c is cut", len(seg) == 2 and seg[0][1] < seg[1][0])
t("segments are source frames", seg[0][0] >= 240 and seg[-1][1] <= 360)
t("untightened is one piece", E.plan_segments("spoken", dict(start=10.0, end=14.0), words, 25.0, tighten=False) == [(250, 350)])
ctx = E.plan_segments("context", dict(start=10.0, end=14.0, setup=dict(start=2.0, end=4.0)), words, 25.0)
t("context puts the setup first", ctx[0] == (50, 100) and ctx[1][0] >= 240)
t("no setup, no context variant", E.plan_segments("context", dict(start=10, end=14), words, 25.0) == [])
t("reorder follows the given order", E.plan_segments("reorder", dict(start=10, end=14, order=[[12, 14], [10, 11]]), words, 25.0) == [(300, 350), (250, 275)])
t("no order, no reorder variant", E.plan_segments("reorder", dict(start=10, end=14), words, 25.0) == [])
txt = E.build_text(dict(file="/x/a.mp4", duration=100, info=dict(title="Ep1")),
    [dict(id="C01", start=10, end=14, dur=4, score=5, tags=["Q&A"], hook="hi", why=["hot take"], context=dict(conf="high", reasons=["r"], setup=dict(start=2, end=4, text="Q?")))],
    [["So what?", 2, 4], ["I think so.", 10, 14]], [dict(start=5, end=7, peak=-20)], [dict(at=8, len=1.5)], [["Zeiders", 10.1, 10.5, .3]], [9.0], [])
t("pack has the shortlist, markers and unsure words", "C01" in txt and "[LAUGH/APPLAUSE 2.0s]" in txt and "[PAUSE 1.5s]" in txt and "[CUT]" in txt and "needs context (high)" in txt)
print("episode ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
