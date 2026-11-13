"""Leave-one-video-out check of FLOW's cut model on the real picks: train on all other videos, then see what it
would cut in this one against the cuts chosen by hand. Prints precision / recall per video. Mac only (reads FlowTools)."""
import glob, json, os, sys
T = os.environ.get("FLOW_TOOLS", "/Volumes/AimanTB/Resolve_Work/FlowTools")
sys.path.insert(0, os.path.join(T, "app"))
import flow_learn as FL

data = {}
for ed in sorted(glob.glob(T + "/episodes/*")):
    key = os.path.basename(ed)
    try:
        sm = json.load(open(ed + "/smart.json")); ep = json.load(open(ed + "/episode.json"))
        words = json.load(open(T + "/cache/%s/transcript.json" % key))["words"]
    except Exception:
        continue
    vt = FL.video_type(words, (ep.get("stats") or {}).get("speaker_turns", 0), ep.get("duration"))
    data[key] = (os.path.basename(ep.get("file", "")), words, vt, sm.get("clips", []))

tp = fp = fn = 0
for key, (name, words, vt, clips) in data.items():
    samples = []
    for k2, (_, w2, vt2, c2) in data.items():
        if k2 == key:
            continue
        for c in c2:
            g = FL.samples_from_clip(w2, c, vt2, c.get("cuts") or [])
            if len(g) >= 3:
                samples += g
    model = FL.train(samples)
    a = b = c_ = 0
    for c in clips:
        ss = FL.sentences(words, c["start"], c["end"])
        if len(ss) < 4:
            continue
        hand = c.get("cuts") or []
        sug = FL.suggest_cuts(words, c, model, vt, float(os.environ.get("THR", "0.6")))
        for s in ss:
            mid = (s[0][1] + s[-1][2]) / 2
            h = any(x - .05 <= mid <= y + .05 for x, y in hand)
            m = any(x - .05 <= mid <= y + .05 for x, y in sug)
            a += h and m; b += (not h) and m; c_ += h and (not m)
    tp += a; fp += b; fn += c_
    print("%-26s type=%-12s hit %d  extra %d  missed %d" % (name[:26], vt, a, b, c_))
pr = tp / float(max(1, tp + fp)); rc = tp / float(max(1, tp + fn))
lo, hi = FL.wilson(tp, tp + fp)
print("precision 95%% interval %.2f-%.2f" % (lo, hi))
print("TOTAL  precision %.2f  recall %.2f  (hit %d, extra %d, missed %d)" % (pr, rc, tp, fp, fn))
