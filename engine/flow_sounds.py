"""FLOW sound finder (Aiman 2026-11-18): the sound effects and background beds that the reference Shorts reuse.

For each Short in FlowTools/data/refs: Demucs takes the voice out (two stems), the rest is split into
  - a bed: the background under the whole Short (music), fingerprinted with chromaprint (fpcalc -raw), and
  - hits: short bursts (0.08-2.5 s) that jump well above the background (whooshes, booms, dings, risers),
    described by a 32-band log spectrum + length.
Sounds heard in 3+ different Shorts are exported to FlowTools/sounds/{sfx,beds}/ with an index of where they were used.
These belong to other people: keep them as a reference / for your own edits, and expect Content ID on music beds.
"""
import json
import os
import shutil
import subprocess
import wave

import numpy as np

SR = 22050
HOP = 0.02                      # 20 ms frames
HIT_MIN, HIT_MAX = .3, 2.5      # seconds (shorter = clicks / leftover voice, not a sound effect)
HIT_DB = -28                    # a real sound effect is loud: mean level of the hit at least this
HIT_JUMP = 3.0                  # x the running background level
SFX_SIM = .965                  # spectral cosine for "same sound"
BED_SIM = .72                   # chromaprint bit match for "same music"
MIN_USES = 3


def sdir(tools):
    return os.path.join(tools, "sounds")


def read_wav(p):
    with wave.open(p) as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        a = np.frombuffer(w.readframes(n), dtype=np.int16 if sw == 2 else np.int32).astype(np.float32)
    a = a.reshape(-1, ch).mean(1) if ch > 1 else a
    return a / (32768.0 if sw == 2 else 2 ** 31), sr


def write_wav(p, a, sr):
    a = np.clip(a, -1, 1)
    with wave.open(p, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


def rms_frames(a, sr):
    h = max(1, int(sr * HOP))
    n = len(a) // h
    return np.sqrt((a[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)


def find_hits(a, sr):
    """Short bursts well above the running background. Returns [(start_s, end_s)]."""
    r = rms_frames(a, sr)
    if not len(r):
        return []
    k = max(3, int(1.5 / HOP))
    pad = np.pad(r, (k, k), mode="edge")
    bg = np.array([np.median(pad[i:i + 2 * k]) for i in range(len(r))])
    loud = r > np.maximum(bg * HIT_JUMP, 10 ** (-40 / 20))
    hits, i = [], 0
    while i < len(loud):
        if loud[i]:
            j = i
            while j + 1 < len(loud) and loud[j + 1]:
                j += 1
            a_, b_ = i * HOP, (j + 1) * HOP + .15          # keep the tail
            if HIT_MIN <= b_ - a_ <= HIT_MAX:
                hits.append((round(a_, 2), round(b_, 2)))
            i = j + 1
        else:
            i += 1
    return hits


def spectrum_sig(seg, sr):
    """32 log-spaced bands, mean + std of log energy over the segment, plus length: a small sound signature."""
    n = 1024
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    fr = np.lib.stride_tricks.sliding_window_view(seg, n)[::n // 2] * np.hanning(n)
    sp = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    edges = np.unique(np.geomspace(2, sp.shape[1] - 1, 33).astype(int))
    bands = np.stack([sp[:, a:b].sum(1) for a, b in zip(edges[:-1], edges[1:])], 1)
    lb = np.log10(bands + 1e-10)
    v = np.concatenate([lb.mean(0), lb.std(0)])
    v = v - v.mean()
    return (v / (np.linalg.norm(v) + 1e-9)).tolist()


def same_sfx(x, y):
    if not (.75 <= x["dur"] / y["dur"] <= 1.33):
        return False
    return float(np.dot(x["sig"], y["sig"])) >= SFX_SIM


def fp_match(f1, f2, min_overlap=8):
    """Best share of equal bits between two chromaprint raw fingerprints over any offset."""
    if len(f1) < min_overlap or len(f2) < min_overlap:
        return 0.0
    a, b = np.array(f1, dtype=np.uint32), np.array(f2, dtype=np.uint32)
    best = 0.0
    for off in range(-(len(b) - min_overlap), len(a) - min_overlap + 1):
        x = a[max(0, off):max(0, off) + len(b) - max(0, -off)]
        y = b[max(0, -off):max(0, -off) + len(x)]
        if len(x) < min_overlap:
            continue
        diff = np.unpackbits((x ^ y).view(np.uint8)).sum()
        best = max(best, 1 - diff / (32.0 * len(x)))
    return best


def cluster(items, same):
    """Greedy clusters: an item joins the first cluster whose first member is the same sound."""
    groups = []
    for it in items:
        g = next((g for g in groups if same(g[0], it)), None)
        (g.append(it) if g is not None else groups.append([it]))
    return groups


def uses(g):
    return len({m["short"] for m in g})


# ---------------------------------------------------------------- per Short (needs demucs + fpcalc)
def separate(py, vid, outdir):
    """Background (no voice) of a Short as 22 kHz mono wav, cached as bg.wav next to the video."""
    bg = os.path.join(outdir, "bg.wav")
    if os.path.exists(bg):
        return bg
    tmp = os.path.join(outdir, "_sep")
    r = subprocess.run([py, "-m", "demucs.separate", "-n", "htdemucs", "--two-stems", "vocals", "-d", "mps",
                        "-o", tmp, vid], capture_output=True, text=True, timeout=900)
    nv = None
    for root, _, files in os.walk(tmp):
        for f in files:
            if f.startswith("no_vocals"):
                nv = os.path.join(root, f)
    if not nv:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("demucs failed: " + r.stderr.strip()[-200:])
    subprocess.run(["/opt/homebrew/bin/ffmpeg", "-v", "error", "-y", "-i", nv, "-ar", str(SR), "-ac", "1", bg], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return bg


def chroma(fpcalc, wav):
    r = subprocess.run([fpcalc, "-raw", "-json", "-length", "120", wav], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)["fingerprint"]
    except (ValueError, KeyError):
        return []


def short_sounds(bg, short_id, channel, fpcalc):
    a, sr = read_wav(bg)
    out = dict(hits=[], bed=None)
    level = float(np.sqrt((a ** 2).mean())) if len(a) else 0
    r = rms_frames(a, sr)
    if len(r) and (r > 10 ** (-38 / 20)).mean() > .6 and level > 10 ** (-35 / 20):   # something plays most of the time
        out["bed"] = dict(short=short_id, channel=channel, fp=chroma(fpcalc, bg), dur=len(a) / sr, src=bg)
    for s, e in find_hits(a, sr):
        seg = a[int(s * sr):int(e * sr)]
        if not len(seg) or 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9) < HIT_DB:
            continue
        out["hits"].append(dict(short=short_id, channel=channel, a=s, b=e, dur=e - s, sig=spectrum_sig(seg, sr), src=bg))
    return out


def export(tools, sfx_groups, bed_groups):
    d = sdir(tools)
    for sub in ("sfx", "beds"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    idx = dict(sfx=[], beds=[], note="Reused in the reference Shorts. Other people's audio: reference / own edits only; "
                                     "music beds may trigger Content ID.")
    for n, g in enumerate(sorted([g for g in sfx_groups if uses(g) >= MIN_USES], key=lambda g: -uses(g)), 1):
        rep = max(g, key=lambda m: m["dur"])
        a, sr = read_wav(rep["src"])
        f = "sfx_%02d_x%d_%.1fs.wav" % (n, uses(g), rep["dur"])
        write_wav(os.path.join(d, "sfx", f), a[int(rep["a"] * sr):int(rep["b"] * sr)], sr)
        idx["sfx"].append(dict(file="sfx/" + f, uses=uses(g), channels=sorted({m["channel"] for m in g}),
                               where=[dict(short=m["short"], at=m["a"]) for m in g][:20]))
    for n, g in enumerate(sorted([g for g in bed_groups if uses(g) >= MIN_USES], key=lambda g: -uses(g)), 1):
        rep = max(g, key=lambda m: m["dur"])
        a, sr = read_wav(rep["src"])
        f = "bed_%02d_x%d.wav" % (n, uses(g))
        write_wav(os.path.join(d, "beds", f), a[:int(20 * sr)], sr)
        idx["beds"].append(dict(file="beds/" + f, uses=uses(g), channels=sorted({m["channel"] for m in g}),
                                shorts=sorted({m["short"] for m in g})))
    json.dump(idx, open(os.path.join(d, "index.json"), "w"), indent=1)
    return idx
