"""Captions came in up to seconds early (Aiman, 2026-11-20, SLP-03 Spoken 125s v1): WhisperX failed on clip Analyze and
the fallback read whisper.cpp's word times as they are. With --vad those are on a clock with the silences cut out
(segment times stay real), so the last word sat at 87.9 s of a 125 s clip. The fallback now puts them back on the real
clock (flow_signals.unshift_vad via wcpp_words), retries WhisperX once and records which timing words.json has."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


def tok(t, a, b):
    return {"text": t, "offsets": {"from": a, "to": b}}


# two segments; the 2nd one really starts at 122.57 s but its tokens sit at 87.92 s (35 s of silence cut by the VAD)
js = {"transcription": [
    {"text": " This guy's going", "offsets": {"from": 70, "to": 1830},
     "tokens": [tok("[_BEG_]", 0, 0), tok(" This", 0, 150), tok(" guy's", 150, 400), tok(" going", 400, 1760)]},
    {"text": " Have a nice night.", "offsets": {"from": 122570, "to": 124350},
     "tokens": [tok(" Have", 87920, 88200), tok(" a", 88200, 88300), tok(" nice", 88300, 88900), tok(" night.", 88900, 89700)]},
]}
W = E.fallback_words(js, 108000, 30.0)
ok([w[0] for w in W] == ["This", "guy's", "going", "Have", "a", "nice", "night."], "words: %r" % W)
have = W[3]
ok(abs((have[1] - 108000) / 30.0 - 122.57) < 0.1, "2nd segment back on the real clock: %.2f s" % ((have[1] - 108000) / 30.0))
ok(abs((W[-1][2] - 108000) / 30.0 - 124.35) < 0.1, "last word ends at the segment end: %.2f s" % ((W[-1][2] - 108000) / 30.0))
ok(all(w[2] > w[1] for w in W), "every word at least one frame long")
src = open(os.path.join(root, "engine", "flow_engine.py")).read()
a = src[src.index("def cmd_analyze("):src.index("def group_words(")]
ok("fallback_words(" in a and "for _try in range(2)" in a and '"timing": timing' in a and "align_err.txt" in a,
   "cmd_analyze: retry, fallback on the real clock, timing recorded, error saved")

print("align_fallback_test OK")
