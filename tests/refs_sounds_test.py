"""Reference library + sound finder (docs/PLAN_SIGNALS.md B1, Aiman 2026-11-18). Offline: features from fake
yt-dlp/whisper/OCR data, winners report, hit detection, sound signatures and clustering."""
import os, sys, math, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_refs as R

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


box = lambda y: [.1, y, .8, .06]
W = [[w, i * .35, i * .35 + .3] for i, w in enumerate("people being mad at you pays makes a lot of views bro".split())]
frames = [(0.5, [{"text": "PEOPLE BEING MAD AT YOU PAYS", "box": box(.15)}, {"text": "PEOPLE BEING", "box": box(.7)}]),
          (1.5, [{"text": "PEOPLE BEING MAD AT YOU PAYS", "box": box(.15)}, {"text": "MAD AT YOU", "box": box(.7)}]),
          (2.5, [{"text": "People being mad at you pays", "box": box(.15)}, {"text": "PAYS MAKES", "box": box(.7)}]),
          (4.0, [{"text": "A LOT OF VIEWS", "box": box(.7)}])]
meta = {"id": "x1", "title": "t", "duration": 30, "view_count": 5000, "like_count": 250, "timestamp": 1000,
        "channel": "Cody"}
f = R.features(meta, W, frames, [3.1, 7.0, 12.5], channel_median=1000, now=1000 + 3600 * 10)
t("outlier", f["outlier"] == 5.0, f["outlier"])
t("per hour", f["per_hour"] == 500.0, f["per_hour"])
t("hook text found (stays, not spoken caption)", f["hook_at_0"] and "people being mad at you pays" in f["hook_text"], f)
t("captions found", f["captions"] and f["cap_words"] and f["cap_words"] <= 4 and f["cap_y"] > .6, f)
t("caption upper case", f["cap_upper"] == 1.0, f["cap_upper"])
t("cuts per 10 s", f["cuts_10s"] == 1.0, f["cuts_10s"])
t("first 3 s words", f["words_3s"] == 9 and f["first_word_at"] == 0.0, f)
f2 = R.features(dict(meta, id="x2"), W, [(0.5, [{"text": "people being", "box": box(.7)}])], [], 1000)
t("caption only -> no hook", not f2["hook_at_0"], f2["hook_text"])
t("frame times", R.frame_times(10) == [0.5, 1.5, 2.5, 4.0, 7.0], R.frame_times(10))
rows = [dict(f, id=str(i), outlier=o, dur=d, hook_at_0=h, age_h=500) for i, (o, d, h) in
        enumerate([(9, 20, True), (6, 22, True), (1, 50, False), (.8, 45, False), (1.1, 40, True), (.5, 55, False),
                   (.9, 48, False), (1.2, 52, False)])]
rep = R.report(rows)
t("report winners by outlier", rep["by"] == "outlier" and [w["id"] for w in rep["winners"]] == ["0", "1"], rep["winners"])
t("report compares", rep["compare"]["dur"]["win"] == 21 and rep["compare"]["hook_at_0"]["win"] == 1.0, rep["compare"])
t("report md", "| dur | 21" in R.report_md(rep))
t("too few", R.report(rows[:2])["compare"] == {})
young = rows + [dict(rows[0], id="new", outlier=50, age_h=20)]
t("Shorts under 3 days left out", "new" not in [w["id"] for w in R.report(young)["winners"]])

try:
    import numpy as np
    import flow_sounds as S
except ImportError:
    np = None
if np is not None:
    sr = S.SR
    tt = np.arange(int(sr * 6)) / sr
    a = .01 * np.sin(2 * math.pi * 220 * tt)                     # quiet bed
    for s0 in (1.0, 4.0):                                         # two identical whooshes
        i = int(s0 * sr)
        n = int(.4 * sr)
        a[i:i + n] += .6 * np.sin(2 * math.pi * (800 + 2000 * np.linspace(0, 1, n)) * tt[:n]) * np.hanning(n)
    hits = S.find_hits(a.astype(np.float32), sr)
    t("two hits found", len(hits) == 2 and abs(hits[0][0] - 1.0) < .1 and abs(hits[1][0] - 4.0) < .1, hits)
    sig = lambda s0, e0, x=a: dict(short=str(s0), channel="c", dur=e0 - s0, sig=S.spectrum_sig(x[int(s0 * sr):int(e0 * sr)], sr))
    h1, h2 = sig(*hits[0]), sig(*hits[1])
    boom = np.sin(2 * math.pi * 60 * tt[:int(.4 * sr)]) * np.exp(-tt[:int(.4 * sr)] * 8)
    h3 = dict(short="b", channel="c", dur=.4, sig=S.spectrum_sig(boom.astype(np.float32), sr))
    t("same whoosh = same sound", S.same_sfx(h1, h2))
    t("boom != whoosh", not S.same_sfx(h1, h3))
    g = S.cluster([h1, h2, h3, dict(h1, short="z")], S.same_sfx)
    t("clusters", sorted(S.uses(x) for x in g) == [1, 3], [S.uses(x) for x in g])
    fp = [int(x) for x in np.random.RandomState(1).randint(0, 2 ** 31, 60)]
    t("fingerprint finds shifted copy", S.fp_match(fp, fp[10:50]) > .99)
    t("fingerprint rejects random", S.fp_match(fp, [int(x) for x in np.random.RandomState(2).randint(0, 2 ** 31, 40)]) < .6)
    T = tempfile.mkdtemp()
    p = os.path.join(T, "bg.wav")
    S.write_wav(p, a, sr)
    for k in range(3):
        pass
    grp = [dict(short=str(k), channel="c%d" % k, a=1.0, b=1.4, dur=.4, src=p) for k in range(3)]
    idx = S.export(T, [grp], [])
    t("export sfx used 3x", idx["sfx"] and idx["sfx"][0]["uses"] == 3 and os.path.exists(os.path.join(T, "sounds", idx["sfx"][0]["file"])), idx)

print("refs sounds ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
