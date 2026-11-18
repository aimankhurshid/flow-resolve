"""Vision signals (docs/PLAN_SIGNALS.md step B3). Pure parts always run (system python, no numpy): z-scores, excite,
line bonus (motion / new shot / close face up, static shot down), flow_hold reads s["vis"] and stays the same without
it, made cuts map play time back to source seconds. The extract part runs on a synthetic mp4 in the FlowEnv venv when
it is mounted (skipped otherwise)."""
import os, sys, json, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_vision as V
import flow_hold as H
import flow_story as FS

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


# ---- pure: 20 s; 0-9 normal, 10-12 lots of motion + close face, 14-16 frozen wide shot, cut at 7
n = 20
sig = dict(secs=n, motion=[.04 + .005 * (k % 3) for k in range(n)], cut=[0] * n,
           fsize=[.03 + .004 * (k % 4) for k in range(n)], text=[5] * n)
for k in (10, 11, 12):
    sig["motion"][k], sig["fsize"][k] = .12, .15
for k in (14, 15, 16):
    sig["motion"][k], sig["fsize"][k] = .002, .01
sig["cut"][7] = 1
base = V.line_bonus(dict(sig), 1, 4)
hot = V.line_bonus(dict(sig), 10, 13)
flat = V.line_bonus(dict(sig), 14, 17)
shot = V.line_bonus(dict(sig), 7.2, 8.5)
t("normal ~0", abs(base) < .25, base)
t("motion + close face up", hot >= .35, hot)
t("static down", flat <= -.4, flat)
t("new shot up", shot > base + .15, (shot, base))
t("bounded", all(-1 <= v <= 1 for v in (base, hot, flat, shot)))
t("missing parts ok", V.line_bonus(dict(secs=n, motion=sig["motion"]), 10, 13) > 0)
t("empty range 0", V.line_bonus(dict(sig), 30, 31) == 0.0)

# ---- flow_hold: vis moves line value a little; absent = unchanged
s0 = dict(hook=.4, wps=3.0, f={})
v0 = H.line_value(s0, 3.0)
t("no vis same", H.line_value(dict(s0, vis=0), 3.0) == v0)
t("vis up small", 0 < H.line_value(dict(s0, vis=1), 3.0) - v0 <= .11)
t("vis down small", 0 < v0 - H.line_value(dict(s0, vis=-1), 3.0) <= .11)

# ---- flow_story with vision_sig: 5-10 s lifted, small overall
fx = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
p = {"type": "auto"}
plain = FS.run(dict(fx), p)
secs = int((fx["end"] - fx["start"]) / fx["fps"]) + 1
vs = dict(secs=secs, motion=[.04 + .005 * (k % 3) for k in range(secs)], cut=[0] * secs,
          fsize=[.03 + .004 * (k % 4) for k in range(secs)])
for k in range(5, 11):
    vs["motion"][k], vs["fsize"][k] = .15, .2
with_v = FS.run(dict(fx, vision_sig=vs), p)
h0, h1 = plain["windows"][0]["hold"], with_v["windows"][0]["hold"]
t("vision lifts 5-10 s", sum(h1["interest"][5:11]) > sum(h0["interest"][5:11]), (h0["interest"][5:11], h1["interest"][5:11]))
t("vision term small", abs(h1["avg_pct"] - h0["avg_pct"]) < 6, (h0["avg_pct"], h1["avg_pct"]))

# ---- made cuts: source 25-31 s busy, played at 5-11 s
Ws = [[w[0], (w[1] - fx["start"]) / fx["fps"], (w[2] - fx["start"]) / fx["fps"]] for w in fx["words"]]
segs = [(20 * 24, 40 * 24), (0, 15 * 24)]
cs = dict(secs=secs, cut=[0] * secs, motion=[.04 + .005 * (k % 3) for k in range(secs)],
          fsize=[.03 + .004 * (k % 4) for k in range(secs)])
for k in range(25, 31):
    cs["motion"][k], cs["fsize"][k] = .15, .2
c0 = H.hold_for_segments(Ws, segs, 24)
c1 = H.hold_for_segments(Ws, segs, 24, vsig=cs)
t("cut no vsig same", c0 == H.hold_for_segments(Ws, segs, 24, vsig=None))
t("cut vision lands at play 5-11 s", sum(c1["interest"][5:11]) > sum(c0["interest"][5:11]),
  (c0["interest"][5:11], c1["interest"][5:11]))

# ---- extract on a synthetic mp4 (FlowEnv venv): 3 s still gray, 3 s moving box, hard cut to a red frame for 2 s,
#      letterboxed in 9:16 like a Short of a landscape clip
PY = os.environ.get("FLOW_ENV", "/Volumes/FlowEnv") + "/venv/bin/python"
FF = os.environ.get("FLOW_FFMPEG", "/opt/homebrew/bin/ffmpeg")
if os.path.exists(PY) and os.path.exists(FF):
    d = tempfile.mkdtemp()
    mp4 = os.path.join(d, "v.mp4")
    flt = ("color=gray:s=320x180:d=6:r=24[g];color=white:s=40x40:d=6:r=24[b];"
           "[g][b]overlay=x='if(lt(t,3),20,20+(t-3)*80)':y=70[m];color=red:s=320x180:d=2:r=24[r];"
           "[m][r]concat=n=2:v=1:a=0,pad=320:568:0:194:black")
    r = subprocess.run([FF, "-v", "error", "-y", "-filter_complex", flt, "-pix_fmt", "yuv420p", mp4],
                       capture_output=True, text=True)
    if r.returncode:
        fails.append("ffmpeg synth failed: " + r.stderr[-300:])
    else:
        code = ("import sys,json; sys.path.insert(0,%r); import flow_vision as V; "
                "print(json.dumps(dict(V.scan(%r,%r,log=lambda m:None), crop=V.crop_box(%r,%r))))"
                ) % (os.path.join(ROOT, "engine"), mp4, FF, mp4, FF)
        r = subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=120,
                           env=dict(os.environ, GLOG_minloglevel="3"))
        if r.returncode:
            fails.append("extract crashed: " + r.stderr[-400:])
        else:
            o = json.loads(r.stdout.strip().splitlines()[-1])
            t("8 seconds", o["secs"] == 8, o["secs"])
            t("letterbox found", o["crop"] and o["crop"][1] < 300, o["crop"])
            t("still part ~no motion", max(o["motion"][1:3]) < .005, o["motion"])
            t("box moves", min(o["motion"][3:6]) > max(o["motion"][1:3]), o["motion"])
            t("cut at 6 s", o["cut"][6] == 1 and sum(o["cut"]) == 1, o["cut"])
            t("no faces in shapes", "face" not in o or sum(o["face"]) == 0, o.get("face"))
else:
    print("vision_sig_test: FlowEnv venv not mounted, extract part skipped")

if fails:
    print("FAIL vision_sig_test:\n  " + "\n  ".join(map(str, fails)))
    sys.exit(1)
print("ok vision_sig_test")
