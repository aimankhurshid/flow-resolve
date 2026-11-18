"""FLOW vision signals (signals plan step B3): per-second faces / framing, motion, scene cuts and on-screen text for a
source's picture, cached as vision_sig.json in its cache dir. Feeds the hold curve a SMALL bonus per line
(flow_hold.line_value reads s["vis"]): movement, a new shot or a close face raises a line, a static wide shot where
nothing changes lowers it.

Two halves (like flow_audio):
- extract (heavy, FlowEnv venv only): `venv/bin/python flow_vision.py <video> [out.json]`. ffmpeg decodes 2 frames/s
  at 640 px with black letterbox bars cropped off; cv2 + numpy for motion and cuts, OpenCV YuNet face detector
  (FlowTools/models/yunet, 230 KB; finds the small faces of a landscape shot inside a 9:16 frame) for faces,
  FlowTools/bin/flow_ocr (Apple Vision) on 1 frame/s (every 2 s over 10 min) for on-screen text. Each part is
  optional: a failure just leaves its keys out. No CLIP (ViT-B/32 is ~600 MB; not worth it yet).
- prepare / line_bonus (pure python, no numpy): used by flow_story / flow_hold inside the engine.
Video: timeline caches use pv_src.mp4 (the live-preview render, same time origin as audio.wav; proxy.mp4 is audio
only); episode caches use the source file (flow_engine.vision_src picks it).
"""
import json
import math
import os
import subprocess
import sys
import time

TOOLS = os.environ.get("FLOW_TOOLS", "/Volumes/AimanTB/Resolve_Work/FlowTools")
MODELS = TOOLS + "/models"
FPS = 2             # frames sampled per second
SIDE = 640          # long side of the sampled frames (px), after the letterbox crop
YUNET = MODELS + "/yunet/face_detection_yunet_2023mar.onnx"
CUT = .45           # histogram (Bhattacharyya) distance between frames that counts as a new shot
STILL = .012        # mean frame change below this (0..1) with no cut and no close face = static shot (absolute: a
                    # handheld one-shot clip is never "static" just because one second moves less than the rest)
EX_W = {"motion": .45, "fsize": .35, "textchg": .2}   # weights of the excite score (z-scores)


# ---------------------------------------------------------------- pure part (engine side)
def _zs(xs):
    vals = [x for x in xs if x is not None]
    if len(vals) < 3:
        return [0.0] * len(xs)
    mu = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
    return [((x - mu) / sd if x is not None else 0.0) for x in xs]


def prepare(sig):
    """Adds z-scores (against this source's own picture) and the excite score per second. Idempotent."""
    if sig.get("_ex") is not None:
        return sig
    n = int(sig.get("secs") or len(sig.get("motion") or []))
    if sig.get("text") and "textchg" not in sig:
        tx = sig["text"]
        sig["textchg"] = [0.0] + [abs((tx[k] or 0) - (tx[k - 1] or 0)) for k in range(1, len(tx))]
    z = {k: _zs(sig[k]) for k in EX_W if sig.get(k)}
    ex = []
    for i in range(n):
        tw = sum(EX_W[k] for k in z)
        ex.append(sum(EX_W[k] * z[k][i] for k in z if i < len(z[k])) / tw if tw else 0.0)
    sig["_z"], sig["_ex"] = z, ex
    return sig


def line_bonus(sig, a, b):
    """-1..1 for a line shown from a to b seconds (source time). 0 = no signal."""
    prepare(sig)
    n = len(sig["_ex"])
    ks = list(range(max(0, int(a)), min(n, int(math.ceil(b)))))
    if not ks:
        return 0.0
    ex = sum(sig["_ex"][k] for k in ks) / len(ks)
    v = max(-.4, min(.4, ex * .4))
    cuts = sig.get("cut") or []
    new_shot = any(cuts[k] for k in range(max(0, int(a - .5)), min(len(cuts), int(math.ceil(b)))))
    if new_shot:
        v += .2
    mo, zf = sig.get("motion"), sig["_z"].get("fsize")
    if mo and not new_shot and sum(mo[k] or 0 for k in ks) / len(ks) < STILL and \
            (not zf or sum(zf[k] for k in ks) / len(ks) <= 0):
        v -= .3
    return round(max(-1.0, min(1.0, v)), 3)


def load(d):
    """vision_sig.json in a cache dir, or None."""
    f = os.path.join(d, "vision_sig.json")
    try:
        return json.load(open(f)) if os.path.exists(f) else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- extract (venv side)
def _probe(video, ffmpeg):
    ffprobe = ffmpeg.replace("ffmpeg", "ffprobe") if "ffmpeg" in os.path.basename(ffmpeg) else "ffprobe"
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", video], capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    return int(st.get("width") or 0), int(st.get("height") or 0), float((j.get("format") or {}).get("duration") or 0)


def crop_box(video, ffmpeg="ffmpeg"):
    """Picture area without black letterbox bars (ffmpeg cropdetect over the first 30 s): (w, h, x, y) or None."""
    import collections
    import re
    r = subprocess.run([ffmpeg, "-hide_banner", "-t", "30", "-i", video, "-vf", "fps=2,cropdetect=24:2:0", "-an",
                        "-f", "null", "-"], capture_output=True, text=True)
    got = collections.Counter(re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr))
    return tuple(int(x) for x in got.most_common(1)[0][0]) if got else None


def frames(video, ffmpeg="ffmpeg"):
    """Yields (t, rgb uint8 array) at FPS frames per second, letterbox cropped, long side SIDE px."""
    import numpy as np
    w, h, dur = _probe(video, ffmpeg)
    if not w:
        raise RuntimeError("no video stream in %s" % video)
    vf = ["fps=%d" % FPS]
    cb = crop_box(video, ffmpeg)
    if cb and cb[0] >= 32 and cb[1] >= 32 and (cb[0] < w - 8 or cb[1] < h - 8):
        vf.append("crop=%d:%d:%d:%d" % cb)
        w, h = cb[0], cb[1]
    if w >= h:
        W, H = SIDE, int(round(h * SIDE / float(w) / 2)) * 2
    else:
        W, H = int(round(w * SIDE / float(h) / 2)) * 2, SIDE
    vf.append("scale=%d:%d" % (W, H))
    p = subprocess.Popen([ffmpeg, "-v", "error", "-i", video, "-vf", ",".join(vf), "-an",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    sz, i = W * H * 3, 0
    try:
        while True:
            buf = p.stdout.read(sz)
            if len(buf) < sz:
                break
            yield (i + .5) / FPS, np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


def scan(video, ffmpeg="ffmpeg", log=print):
    """One pass over the frames: motion, cuts, faces. Returns per-second lists + the frames to OCR (t, jpg path)."""
    import cv2
    import numpy as np
    det = None
    try:
        det = cv2.FaceDetectorYN.create(YUNET, "", (320, 320), .6)
    except Exception as e:  # noqa: BLE001 - faces are optional
        log("faces off: %s" % e)
    per = {}
    prev_g = prev_h = None
    for t, rgb in frames(video, ffmpeg):
        k = int(t)
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        small = cv2.resize(g, (64, 64), interpolation=cv2.INTER_AREA).astype("float32")
        hist = cv2.calcHist([g], [0], None, [32], [0, 256])
        cv2.normalize(hist, hist)
        mo = float(np.mean(np.abs(small - prev_g)) / 255.0) if prev_g is not None else 0.0
        cut = prev_h is not None and cv2.compareHist(prev_h, hist, cv2.HISTCMP_BHATTACHARYYA) > CUT
        prev_g, prev_h = small, hist
        d = per.setdefault(k, dict(mo=[], cut=0, face=[], n=0, fs=0.0))
        d["mo"].append(0.0 if cut else mo)    # a cut is not motion
        d["cut"] |= int(cut)
        if det is not None:
            H, W = g.shape
            det.setInputSize((W, H))
            _, fc = det.detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            boxes = [] if fc is None else [(float(f[2]), float(f[3])) for f in fc]
            d["face"].append(1 if boxes else 0)
            d["n"] = max(d["n"], len(boxes))
            if boxes:   # biggest face as a share of the picture (close-up = big)
                d["fs"] = max(d["fs"], max(bw * bh / float(W * H) for bw, bh in boxes))
    n = (max(per) + 1) if per else 0
    out = dict(secs=n, motion=[], cut=[])
    if det is not None:
        out.update(face=[], faces=[], fsize=[])
    for k in range(n):
        d = per.get(k) or dict(mo=[0.0], cut=0, face=[0], n=0, fs=0.0)
        out["motion"].append(round(sum(d["mo"]) / max(1, len(d["mo"])), 4))
        out["cut"].append(d["cut"])
        if det is not None:
            out["face"].append(round(sum(d["face"]) / max(1, len(d["face"])), 2))
            out["faces"].append(d["n"])
            out["fsize"].append(round(d["fs"], 4))
    return out


def ocr_text(video, n, ffmpeg="ffmpeg", tmp=None):
    """Characters of on-screen text per second (Apple Vision via flow_ocr), sampled every 1 s (2 s over 10 min)."""
    import shutil
    import tempfile
    ocr = TOOLS + "/bin/flow_ocr"
    if not os.path.exists(ocr):
        raise RuntimeError("no flow_ocr")
    step = 1 if n <= 600 else 2
    d = tmp or tempfile.mkdtemp(prefix="flow_vis_")
    try:
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", video, "-vf", "fps=1/%d,scale=720:-2" % step, "-q:v", "4",
                        os.path.join(d, "f%05d.jpg")], check=True)
        files = sorted(f for f in os.listdir(d) if f.endswith(".jpg"))
        got = {}
        for i in range(0, len(files), 30):       # 30 frames per call; Vision sometimes hangs, a hang costs 30 frames
            part = [os.path.join(d, f) for f in files[i:i + 30]]
            try:
                r = subprocess.run([ocr] + part, capture_output=True, text=True, timeout=90)
            except subprocess.TimeoutExpired:
                continue
            for ln in (r.stdout or "").splitlines():
                try:
                    o = json.loads(ln)
                except ValueError:
                    continue
                got[os.path.basename(o["file"])] = sum(len(x.get("text", "")) for x in o.get("lines", [])
                                                       if x.get("conf", 1) >= .5)
        out = [None] * n
        for j, f in enumerate(files):
            for k in range(j * step, min(n, (j + 1) * step)):
                out[k] = got.get(f)
        return out
    finally:
        if tmp is None:
            shutil.rmtree(d, ignore_errors=True)


def extract(video, ffmpeg="ffmpeg", log=print):
    t = time.time()
    sig = dict(v=1, made=time.time(), models=[], fps=FPS)
    sig.update(scan(video, ffmpeg, log))
    sig["models"] += ["cv2"] + (["yunet"] if "face" in sig else [])
    log("scan %.1fs" % (time.time() - t))
    t = time.time()
    try:
        sig["text"] = ocr_text(video, sig["secs"], ffmpeg)
        sig["models"].append("vision_ocr")
    except Exception as e:  # noqa: BLE001
        log("ocr failed: %s" % e)
    log("ocr %.1fs" % (time.time() - t))
    return sig


def main(argv):
    video = argv[1]
    out = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(video), "vision_sig.json")
    ffmpeg = os.environ.get("FLOW_FFMPEG") or ("/opt/homebrew/bin/ffmpeg" if os.path.exists("/opt/homebrew/bin/ffmpeg") else "ffmpeg")
    sig = extract(video, ffmpeg, log=lambda m: print(m, file=sys.stderr, flush=True))
    tmp = out + ".tmp"
    json.dump(sig, open(tmp, "w"))
    os.replace(tmp, out)
    print(json.dumps(dict(out=out, secs=sig["secs"], models=sig["models"])))


if __name__ == "__main__":
    main(sys.argv)
