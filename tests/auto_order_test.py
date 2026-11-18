"""Auto Reordered (docs/PLAN_RETENTION.md step 9, Aiman 2026-11-18): without a smart pass, variant C opens on the
clip's best line, then the setup, then what follows; the line plays once and the Short stays near 35 s."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_episode as FE

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


d = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
fps, s0 = d["fps"], d["start"]
W = [[w[0], (w[1] - s0) / fps, (w[2] - s0) / fps] for w in d["words"]]
clip = {"start": 0.0, "end": 59.0}
o = FE.auto_order(clip, W)
first = " ".join(w[0] for w in W if o and o[0][0] - .05 <= w[1] < o[0][1])
t("GW-02 C opens on the driver line", o and first.startswith("People being mad at you pays"), (o, first))
t("GW-02 C fits", o and sum(b - a for a, b in o) <= FE.AUTO_MAX + 1, o)
t("setup comes before the payoff part", o and len(o) == 3 and o[1][1] <= o[0][0] and o[2][0] >= o[0][1], o)
segs = FE.plan_segments("reorder", clip, W, 24)
t("timeline pieces made", len(segs) == 3 and segs[0][0] > segs[1][0], segs)
used = []
for a, b in segs:
    t("no replayed frames", all(b <= u or a >= v for u, v in used), (a, b, used))
    used.append((a, b))
t("smart pass order still wins", FE.plan_segments("reorder", dict(clip, order=[[10, 20]]), W, 24)[0][0] < 24 * 11)

# best line already first -> no Reordered (it would be the same as Spoken)
early = [[w, i * .35, i * .35 + .3] for i, w in enumerate(
    ("Nobody gets rich by saving money. My dad told me that when I was ten years old. "
     "He was right about it and I still think about it every single day of my life.").split())]
t("early driver -> no C", FE.auto_order({"start": 0, "end": 30}, early) is None)
t("too few words -> no C", FE.auto_order({"start": 0, "end": 5}, early[:5]) is None)
t("no_replay trims edges", FE.no_replay([(100, 200), (180, 300), (50, 120)], 5) == [(100, 200), (200, 300), (50, 100)],
  FE.no_replay([(100, 200), (180, 300), (50, 120)], 5))

print("auto order ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
