"""Most Replayed peaks become clips (Aiman 2026-11-19): real rewatch data from the YouTube episode picks moments the
rules might miss; snapped to whole sentences, 15-45 s, the setup before the peak kept."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_episode as FE

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


segs = [["Line %d." % k, k * 4.0, k * 4.0 + 3.6] for k in range(150)]          # 10 min, a sentence every 4 s
hm = [{"start_time": k * 6.0, "end_time": k * 6.0 + 6, "value": .2} for k in range(100)]
for k in (50, 51):
    hm[k]["value"] = 1.0                                                        # peak 300-312 s
hm[80]["value"] = .7                                                            # smaller peak 480-486 s
hm[81]["value"] = .3
p = FE.replay_peaks(hm, segs)
t("two peaks, best first", len(p) == 2 and p[0]["peak"] == 1.0 and p[1]["peak"] == .7, p)
t("starts before the peak (setup)", p and p[0]["start"] <= 300 - 4 and p[0]["start"] >= 300 - 12, p and p[0])
t("ends after the peak", p and p[0]["end"] >= 312, p and p[0])
t("whole sentences", p and any(abs(s[1] - p[0]["start"]) < .01 for s in segs) and any(abs(s[2] - p[0]["end"]) < .01 for s in segs))
t("length 15-50", all(15 <= x["dur"] <= 50 for x in p), [x["dur"] for x in p])
t("small peak widened to 15 s", p and p[1]["dur"] >= 15, p and p[1])
t("no heatmap -> nothing", FE.replay_peaks(None, segs) == [] and FE.replay_peaks(hm, []) == [])
flat = [dict(h, value=.3) for h in hm]
t("flat graph -> nothing", FE.replay_peaks(flat, segs) == [])
plateau = [dict(h, value=.9 if 20 <= k <= 40 else .1) for k, h in enumerate(hm)]
pp = FE.replay_peaks(plateau, segs)
t("long plateau capped", pp and pp[0]["dur"] <= 50, pp)
print("replay peaks ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
