import sys, os, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_textscan as T
import flow_engine as E
W, H = 120, 214
fails = []
def t(n, c):
    if not c: fails.append(n)
def frame(rows, seed):
    rnd = random.Random(seed)
    f = bytearray(W * H)
    for y in range(H):
        for x in range(W):
            f[y * W + x] = 90 + rnd.randint(-6, 6)
        if any(a <= y < b for a, b in rows):      # text-like: tight light/dark stripes
            for x in range(W):
                f[y * W + x] = 250 if (x // 2) % 2 == 0 else 5
    return bytes(f)
# 1. clean footage: nothing found, default kept
fr = [frame([], i) for i in range(6)]
r = T.analyze(fr, W, H)
t("clean footage has no text", r["text"] == [] and r["y"] == 0.32 and not r["moved"])
# 2. burned-in captions at the very bottom (rows ~88-94%): default 0.32 is clear
fr = [frame([(int(H * .88), int(H * .94))], i) for i in range(6)]
r = T.analyze(fr, W, H)
t("bottom text found", len(r["text"]) == 1 and r["text"][0]["hi"] < 0.16)
t("default stays when bottom text is far", r["y"] == 0.32)
# 3. text right where our caption goes (62-72% down = ~30% from bottom): caption moves off it
fr = [frame([(int(H * .62), int(H * .74))], i) for i in range(6)]
r = T.analyze(fr, W, H)
t("mid text found", len(r["text"]) == 1)
t("caption moves clear of the text", r["moved"] and all(r["y"] + .075 < s["lo"] or r["y"] - .075 > s["hi"] for s in r["text"]))
# 4. text that only shows in one of six frames is not persistent
fr = [frame([(int(H * .62), int(H * .74))] if i == 0 else [], i) for i in range(6)]
t("one-frame text is ignored", T.analyze(fr, W, H)["text"] == [])
# 5. the whole frame is busy
fr = [frame([(0, H)], i) for i in range(6)]
r = T.analyze(fr, W, H)
t("busy frame reports busy", r["busy"] and r["y"] is None)
# engine side
t("y clamped", E.clamp_y(5) == 0.78 and E.clamp_y(-1) == 0.14 and E.clamp_y(None) is None and E.clamp_y("x") is None)
t("scale clamped (floor 1%)", E.clamp_scale(9) == 1.6 and E.clamp_scale(None) == 1.0 and E.clamp_scale(0.01) == 0.01 and E.clamp_scale(0) == 0.01 and E.clamp_scale(0.3) == 0.3)
t("per-caption size clamped", E.clamp_mul(9) == 2.0 and E.clamp_mul(0.1) == 0.1 and E.clamp_mul(0) == 0.01 and E.clamp_mul(None) == 1.0 and E.clamp_mul("x") == 1.0 and E.clamp_mul(1.25) == 1.25)
_c = [{"text": "B", "start": 30, "end": 30}, {"text": "A", "start": 10, "end": 40}, {"text": " ", "start": 50, "end": 60}, {"text": "C", "start": 30, "end": 35}]
_f = E.fix_caption_times(_c)
t("captions are put in order, empty ones dropped", [x["text"] for x in _f] == ["A", "B", "C"])
t("captions never overlap and are at least a frame long", all(x["end"] > x["start"] and (i == 0 or x["start"] >= _f[i - 1]["end"]) for i, x in enumerate(_f)))
t("no two captions share a start frame", len({x["start"] for x in _f}) == len(_f))
t("the input list is not changed", _c[0]["start"] == 30 and len(_c) == 4)
t("default y unchanged", E.place_y("FLOW Viral White", None) == 0.32 and E.place_y("FLOW Viral Glow", None) == 0.36)
t("glow keeps its offset", abs(E.place_y("FLOW Viral Glow", 0.5) - E.place_y("FLOW Viral White", 0.5) - 0.04) < 1e-6)
t("hook sits at the caption height (no flip at .55)", E.place_y("FLOW Hook Big", 0.6) == 0.6 and E.place_y("FLOW Hook Big", 0.4) == 0.4
  and E.place_y("FLOW Hook Big", 0.54) == E.place_y("FLOW Viral White", 0.54))
t("pill never moves", E.place_y(E.PILL_STYLE, 0.6) == E.FLOW_Y[E.PILL_STYLE])
t("W is wider than I", E.width_units("WWWW") > E.width_units("IIII") * 2)
t("ordinary text ~ its length", 0.8 < E.width_units("THE BEST DAY") / 12 < 1.2)
print("textscan ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
