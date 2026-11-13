"""One-time repair: rebuild words/segments in every cached transcript from its saved wcpp.json with word times put back
on the real clock (see flow_signals.unshift_vad). No re-transcribing. Usage: python fix_cached_times.py [cache_dir]"""
import os, sys, json, glob
here = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(here, "..", "engine"), os.path.join(here, "..", "app"), here):
    if os.path.exists(os.path.join(cand, "flow_engine.py")):
        sys.path.insert(0, cand)
        break
import flow_engine as fe
cache = sys.argv[1] if len(sys.argv) > 1 else fe.CACHE
n = 0
for wp in sorted(glob.glob(os.path.join(cache, "*", "wcpp.json"))):
    d = os.path.dirname(wp)
    tf = os.path.join(d, "transcript.json")
    if not os.path.exists(tf):
        continue
    try:
        words, segs = fe.wcpp_words(json.load(open(wp, encoding="utf-8", errors="replace")))
        data = json.load(open(tf))
    except Exception as e:
        print("skip", os.path.basename(d), e)
        continue
    if not words:
        continue
    moved = max((abs(a[1] - b[1]) for a, b in zip(data.get("words", []), words)), default=0)
    data["words"], data["segments"], data["times_fixed"] = words, segs, True
    json.dump(data, open(tf, "w"))
    n += 1
    print("fixed %s (words moved by up to %.1f s)" % (os.path.basename(d), moved))
print("done: %d transcripts" % n)
