"""Audio signals (docs/PLAN_SIGNALS.md step B2). Pure parts always run (system python, no numpy): z-scores, excite,
line bonus (laugh / pitch spike up, monotone low energy down), flow_hold reads s["aud"] and stays the same without it.
The extract part runs on a synthetic wav in the FlowEnv venv when it is mounted (skipped otherwise)."""
import os, sys, json, subprocess, tempfile, math, struct, wave
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_audio as A
import flow_hold as H
import flow_story as FS

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


# ---- pure: a 20 s source; 0-9 normal, 10-12 excited (loud + wide pitch + spike), 14-16 flat and quiet, laugh at 8
n = 20
sig = dict(secs=n, voiced=[.8] * n, db=[-25.0] * n, pr=[4.0] * n, rate=[4.0] * n, arousal=[.3] * n,
           laugh=[0.0] * n, clap=[0.0] * n)
for k in range(n):   # a little natural spread so z-scores are sane
    sig["db"][k] += (k % 3) - 1
    sig["pr"][k] += ((k * 7) % 5) / 4.0
for k in (10, 11, 12):
    sig["db"][k], sig["pr"][k], sig["arousal"][k], sig["rate"][k] = -15.0, 11.0, .9, 6.0
for k in (14, 15, 16):
    sig["db"][k], sig["pr"][k], sig["arousal"][k] = -34.0, 1.0, .15
sig["laugh"][8] = .7
sig["voiced"][19] = 0.0
base = A.line_bonus(dict(sig), 1, 4)
hot = A.line_bonus(dict(sig), 10, 13)
flat = A.line_bonus(dict(sig), 14, 17)
punch = A.line_bonus(dict(sig), 6.5, 7.5)   # laugh lands right after the line
t("normal ~0", abs(base) < .25, base)
t("excited up", hot >= .4, hot)
t("flat down", flat <= -.4, flat)
t("laugh after line counts", punch >= .4, punch)
t("bounded", all(-1 <= v <= 1 for v in (base, hot, flat, punch)))
t("silence -> 0", A.line_bonus(dict(sig, laugh=[0.0] * n), 19, 20) == 0.0)
t("missing models ok", A.line_bonus(dict(secs=n, db=sig["db"]), 10, 13) > 0)

# ---- speaker change at a line's start adds a little; same speaker adds nothing
spk = [0] * n
for k in range(5, 8):
    spk[k] = 1
turn = A.line_bonus(dict(sig, spk=spk), 5, 6)
same = A.line_bonus(dict(sig, spk=[0] * n), 5, 6)
t("new speaker up", abs(turn - same - A.TURN) < 1e-6, (turn, same))

# ---- flow_hold: aud moves line value a little; absent = unchanged
s0 = dict(hook=.4, wps=3.0, f={})
v0 = H.line_value(s0, 3.0)
t("no aud same", H.line_value(dict(s0, aud=0), 3.0) == v0)
t("aud up small", 0 < H.line_value(dict(s0, aud=1), 3.0) - v0 <= .16)
t("aud down small", 0 < v0 - H.line_value(dict(s0, aud=-1), 3.0) <= .16)

# ---- flow_story: with audio_sig the windows' hold changes, without it the output is the old one
fx = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
p = {"type": "auto"}
plain = FS.run(dict(fx), p)
secs = int((fx["end"] - fx["start"]) / fx["fps"]) + 1
hotsig = dict(secs=secs, voiced=[.8] * secs, db=[-25.0 + (k % 3) for k in range(secs)],
              pr=[4.0 + (k % 4) for k in range(secs)], laugh=[0.0] * secs, clap=[0.0] * secs)
for k in range(5, 11):
    hotsig["db"][k], hotsig["pr"][k] = -12.0, 12.0
with_a = FS.run(dict(fx, audio_sig=hotsig), p)
t("story runs w/o audio", plain["windows"][0]["hold"]["avg_pct"] > 0)
h0, h1 = plain["windows"][0]["hold"], with_a["windows"][0]["hold"]
t("audio lifts 5-10 s", sum(h1["interest"][5:11]) > sum(h0["interest"][5:11]), (h0["interest"][5:11], h1["interest"][5:11]))
t("audio term small", abs(h1["avg_pct"] - h0["avg_pct"]) < 8, (h0["avg_pct"], h1["avg_pct"]))

# ---- made cuts: hold_for_segments maps play time back to source seconds (source 25-31 s hot, played at 5-11 s)
Ws = [[w[0], (w[1] - fx["start"]) / fx["fps"], (w[2] - fx["start"]) / fx["fps"]] for w in fx["words"]]
segs = [(20 * 24, 40 * 24), (0, 15 * 24)]
cutsig = dict(secs=secs, voiced=[.8] * secs, db=[-25.0 + (k % 3) for k in range(secs)],
              pr=[4.0 + (k % 4) for k in range(secs)], laugh=[0.0] * secs, clap=[0.0] * secs)
for k in range(25, 31):
    cutsig["db"][k], cutsig["pr"][k] = -12.0, 12.0
c0 = H.hold_for_segments(Ws, segs, 24)
c1 = H.hold_for_segments(Ws, segs, 24, sig=cutsig)
t("cut no sig same as before", c0 == H.hold_for_segments(Ws, segs, 24, sig=None))
t("cut audio lands at play 5-11 s", sum(c1["interest"][5:11]) > sum(c0["interest"][5:11]),
  (c0["interest"][5:11], c1["interest"][5:11]))
t("cut audio not at play 20+ s", c1["interest"][22:30] <= c0["interest"][22:30] or
  abs(sum(c1["interest"][22:30]) - sum(c0["interest"][22:30])) < .2)

# ---- extract on a synthetic wav (FlowEnv venv): 3 s quiet monotone hum, 3 s loud gliding tone, 1 s silence
PY = os.environ.get("FLOW_ENV", "/Volumes/FlowEnv") + "/venv/bin/python"
if os.path.exists(PY) and os.environ.get("FLOW_AUDIO_HEAVY", "1") == "1":
    d = tempfile.mkdtemp()
    wav = os.path.join(d, "audio.wav")
    sr, frames, ph = 16000, [], 0.0
    for i in range(7 * sr):
        ts = i / float(sr)
        if ts < 3:
            f, a = 140.0, .03
        elif ts < 6:
            f, a = 140.0 * 2 ** (((ts - 3) % 1.0) * 1.2), .5    # glides over an octave+ every second
        else:
            f, a = 0.0, 0.0
        ph += 2 * math.pi * f / sr
        frames.append(int(32767 * a * math.sin(ph)))
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(struct.pack("<%dh" % len(frames), *frames))
    code = ("import sys,json; sys.path.insert(0,%r); import flow_audio as A, soundfile as sf; "
            "x,_=sf.read(%r,dtype='float32'); n=7; v,f0,pr,r=A.pitch(x,n); "
            "print(json.dumps(dict(db=A.energy(x,n),voiced=v,pr=pr)))") % (os.path.join(ROOT, "engine"), wav)
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=120)
    if r.returncode:
        fails.append("extract crashed: " + r.stderr[-400:])
    else:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        t("loud part louder", min(o["db"][3:6]) > max(o["db"][0:3]) + 10, o["db"])
        t("glide has pitch range", (o["pr"][4] or 0) > (o["pr"][1] or 0) + 5, o["pr"])
        t("silence not voiced", o["voiced"][6] < A.VOICED, o["voiced"])
else:
    print("audio_sig_test: FlowEnv venv not mounted, extract part skipped")

if fails:
    print("FAIL audio_sig_test:\n  " + "\n  ".join(map(str, fails)))
    sys.exit(1)
print("ok audio_sig_test")
