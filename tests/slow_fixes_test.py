"""Slow-spot fixes + pattern interrupts (docs/PLAN_RETENTION.md step 4). Every weak spot gets ONE fix picked by the
engine (cut / emphasis caption / zoom), and nothing goes > 3.5 s without a change (winners on the 6 reference
channels: ~3 cuts per 10 s, the rest 2.2)."""
import os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_story as FS
import flow_hold as H

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


def sents(lines, fps=30, gap=0, wps=3.0):
    W, f = [], 108000
    for ln in lines:
        for w in ln.split():
            n = int(fps / wps)
            W.append([w, f, f + n - 1]); f += n
        f += int(gap * fps)
    return W


def build(W, fps=30):
    S = FS.feats(FS.segment(W, fps, []), W, fps)
    h = H.hold(S, 0, len(S) - 1, fps)
    return S, h, H.slow_fixes(S, 0, len(S) - 1, fps, h)


def gaps_ok(fx, dur):
    cuts = [(f["at"], f["to"]) for f in fx["fixes"] if f["fix"] == "cut"]
    pts = sorted([0.0, dur] + [f["at"] for f in fx["fixes"]] + [f["to"] for f in fx["fixes"] if f["fix"] == "cut"]
                 + [x["at"] for x in fx["interrupts"]])
    bad = [(a, b) for a, b in zip(pts, pts[1:]) if b - a > H.GAP_MAX + 1.0
           and not any(ca <= a and b <= cb + .05 for ca, cb in cuts)]
    return bad


# 1. GW-02: one fix per weak spot, the filler stretch before the payoff is cut, the early one is not a cut
d = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
W = [w for w in d["words"] if w[0].strip()]
S, h, fx = build(W, d["fps"])
t("gw02 one fix per weak spot", len(fx["fixes"]) == len(h["weak"]), (fx["fixes"], h["weak"]))
t("gw02 every fix is one of 3", all(f["fix"] in ("cut", "emph", "zoom") for f in fx["fixes"]), fx["fixes"])
late = [f for f in fx["fixes"] if 36 <= f["a"] <= 45]
t("gw02 filler stretch -> cut", late and late[0]["fix"] == "cut", fx["fixes"])

# 1b. E2E 2026-11-19: a "filler" stretch that is a third of a short clip is not cut (it was the hook's setup)
t("filler cut share", H.filler_cut_ok([], [], 4.0, 26.0) is True and H.filler_cut_ok([], [], 8.1, 26.0) is False,
   (H.filler_cut_ok([], [], 4.0, 26.0), H.filler_cut_ok([], [], 8.1, 26.0)))
t("gw02 cut never takes the first line", all(f["at"] > 0.5 for f in fx["fixes"] if f["fix"] == "cut"), fx["fixes"])
drv = H.driver_line(S, 0, len(S) - 1, d["fps"])
t("gw02 cut never takes the best line", not any(f["fix"] == "cut" and f["at"] <= drv["at"] < f["to"]
                                                for f in fx["fixes"]), (drv, fx["fixes"]))
t("gw02 pace before is low", fx["pace"]["now"] < 1.5, fx["pace"])
t("gw02 pace after near winners (2.5-3.6 per 10 s)", 2.5 <= fx["pace"]["after"] <= 3.6, fx["pace"])
t("gw02 no 4.5 s stretch without a change", not gaps_ok(fx, h["dur"]), gaps_ok(fx, h["dur"]))
t("gw02 no interrupt inside a cut", not any(f["at"] <= x["at"] < f["to"] for f in fx["fixes"] if f["fix"] == "cut"
                                            for x in fx["interrupts"]), fx["interrupts"])
t("gw02 interrupts alternate in/out", [x["kind"] for x in fx["interrupts"][:2]] == ["punch in", "punch out"], fx["interrupts"][:2])

# 2. a slow spot with a strong word gets an emphasis caption on THAT word (upper case), not a zoom
slow = sents(["Nobody tells you this: I lost 100k in one week.",
              "And then we kind of went over there with the guys.", "It was just a normal Tuesday, we sat around.",
              "Then we sat in the car and it was a million degrees.", "We waited around the corner for an hour.",
              "Never sign before you read it!"], wps=1.6)
S2, h2, fx2 = build(slow)
em = [f for f in fx2["fixes"] if f["fix"] == "emph"]
t("strong word in a slow spot -> emphasis", h2["weak"] and em, (h2["weak"], fx2["fixes"]))
t("emphasis word is upper case + strong", em and em[0]["word"] in ("MILLION", "TUESDAY", "HOUR", "NEVER"), em)

# 3. a dull spot with nothing to punch and no filler -> zoom
dull = sents(["Nobody tells you this: I lost 100k in one week.", "We went to the place over there by the road.",
              "We sat down there and we had some of the food.", "Then we went back home and sat on the couch.",
              "Never sign before you read it!"], wps=1.6)
S3, h3, fx3 = build(dull)
t("plain dull spot -> zoom", any(f["fix"] == "zoom" for f in fx3["fixes"]), fx3["fixes"])

# 4. markers: one per fix + one per interrupt, colors set; story run carries fixes and markers
mk = H.fix_markers(fx)
t("markers count", len(mk) == len(fx["fixes"]) + len(fx["interrupts"]), len(mk))
t("cut marker red with a span", any(m["name"] == "Cut?" and m["color"] == "Red" and m["dur"] > 30 for m in mk), mk[:3])
out = FS.run(d, {})
wf = out["win"]["hold"].get("fixes")
t("story win.hold.fixes", wf and wf["fixes"] and wf["interrupts"], wf and wf["pace"])
names = [m["name"] for m in out["markers"]]
t("story markers include fixes", "Cut?" in names and "Interrupt" in names, names)
t("old single interrupt marker replaced", names.count("Pattern interrupt") == 0, names)

print("slow fixes ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
