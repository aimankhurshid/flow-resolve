"""FLOW audio signals (signals plan step B2): per-second energy, pitch range, speech rate, laughter / applause, speech
arousal and who is speaking for a source's audio.wav, cached as audio_sig.json next to it. Feeds the hold curve a SMALL bonus per
line (flow_hold.line_value reads s["aud"]): an excited voice, a laugh or a pitch spike raises a line, monotone low
energy lowers it.

Two halves:
- extract (heavy, FlowEnv venv only): `venv/bin/python flow_audio.py <audio.wav> [out.json]`. numpy + parselmouth
  (pitch, syllable nuclei), PANNs Cnn14_DecisionLevelMax (framewise laughter / applause / cheering / shout) and
  emotion2vec_plus_base (funasr) for arousal. Each model is optional: if one fails its keys are left out.
  Models live in FlowTools/models (panns/, hf/). Runs offline, outside Resolve.
- prepare / line_bonus (pure python, no numpy): used by flow_story inside the engine.
"""
import json
import math
import os
import sys
import time

TOOLS = os.environ.get("FLOW_TOOLS", "/Volumes/AimanTB/Resolve_Work/FlowTools")
MODELS = TOOLS + "/models"
SR = 16000
VOICED = .2         # a second with less voiced pitch than this is not speech (silence, music, noise)
LAUGH = .3          # PANNs laughter / applause probability that counts
SPIKE = 1.8         # pitch-range z above this = pitch spike
FLAT = -.6          # energy AND pitch-range z both below this = monotone low energy
# emotion2vec_plus classes -> arousal (0 calm .. 1 excited)
AROUSAL = {"angry": 1.0, "surprised": .9, "happy": .75, "fearful": .7, "disgusted": .55, "other": .4,
           "unknown": .35, "neutral": .2, "sad": .1}
TURN = .15          # a line that starts on a new speaker (fresh voice) gets this much
SPK_TH = .85        # cosine distance for one speaker (average linkage over 1.5 s wespeaker embeddings)
EX_W = {"db": .3, "pr": .3, "arousal": .25, "rate": .15}   # weights of the excite score (z-scores)


# ---------------------------------------------------------------- pure part (engine side)
def _zs(xs, mask):
    vals = [x for x, m in zip(xs, mask) if m and x is not None]
    if len(vals) < 3:
        return [0.0] * len(xs)
    mu = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
    return [((x - mu) / sd if (m and x is not None) else 0.0) for x, m in zip(xs, mask)]


def prepare(sig):
    """Adds z-scores (against this source's own speech seconds) and the excite score per second. Idempotent."""
    if sig.get("_ex") is not None:
        return sig
    n = int(sig.get("secs") or len(sig.get("db") or []))
    voiced = sig.get("voiced") or [1.0] * n
    mask = [v >= VOICED for v in voiced]
    z = {k: _zs(sig[k], mask) for k in EX_W if sig.get(k)}
    ex = []
    for i in range(n):
        tw = sum(EX_W[k] for k in z)
        ex.append(sum(EX_W[k] * z[k][i] for k in z) / tw if tw else 0.0)
    sig["_mask"], sig["_z"], sig["_ex"] = mask, z, ex
    return sig


def line_bonus(sig, a, b):
    """-1..1 for a line spoken from a to b seconds (audio.wav time). 0 = no signal."""
    prepare(sig)
    n = len(sig["_ex"])
    ks = [k for k in range(max(0, int(a)), min(n, int(math.ceil(b)))) if sig["_mask"][k]]
    v = 0.0
    if ks:
        ex = sum(sig["_ex"][k] for k in ks) / len(ks)
        v = max(-.4, min(.4, ex * .4))
        zpr, zdb = sig["_z"].get("pr"), sig["_z"].get("db")
        if zpr and max(zpr[k] for k in ks) >= SPIKE:
            v += .25
        if zpr and zdb and sum(zpr[k] for k in ks) / len(ks) < FLAT and sum(zdb[k] for k in ks) / len(ks) < FLAT:
            v -= .4
    spk = sig.get("spk")
    if spk and ks:   # speaker change at the line's start: a new voice re-grabs attention
        k0 = ks[0]
        prev = [spk[j] for j in range(max(0, k0 - 2), k0) if spk[j] is not None]
        if prev and spk[k0] is not None and spk[k0] != prev[-1]:
            v += TURN
    # laughter / applause land on the line or right after it (the reaction to the punchline)
    r = range(max(0, int(a)), min(n, int(math.ceil(b + 1.5))))
    hit = max([max((sig.get(c) or [0] * n)[k] for c in ("laugh", "clap")) for k in r] or [0])
    if hit >= LAUGH:
        v += .5
    return round(max(-1.0, min(1.0, v)), 3)


def load(d):
    """audio_sig.json in a cache dir, or None."""
    f = os.path.join(d, "audio_sig.json")
    try:
        return json.load(open(f)) if os.path.exists(f) else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- extract (venv side)
def _per_sec(vals, rate, n, fn):
    out = []
    for k in range(n):
        seg = vals[int(k * rate):int((k + 1) * rate)]
        out.append(fn(seg))
    return out


def energy(x, n):
    import numpy as np
    out = []
    for k in range(n):
        s = x[k * SR:(k + 1) * SR]
        rms = float(np.sqrt(np.mean(s.astype("float64") ** 2))) if len(s) else 0.0
        out.append(round(20 * math.log10(max(rms, 1e-5)), 2))
    return out


def pitch(x, n):
    """Per second: voiced fraction, median pitch (semitones re 100 Hz), pitch range p90-p10 (semitones), and the
    syllable rate (intensity peaks on voiced frames, de Jong style, smoothed over 3 s)."""
    import numpy as np
    import parselmouth
    snd = parselmouth.Sound(x.astype("float64"), SR)
    p = snd.to_pitch(time_step=.01, pitch_floor=75, pitch_ceiling=500)
    f0 = p.selected_array["frequency"]
    pt = p.xs()
    st = np.where(f0 > 0, 12 * np.log2(np.maximum(f0, 1) / 100.0), np.nan)
    voiced, med, rng = [], [], []
    for k in range(n):
        m = (pt >= k) & (pt < k + 1)
        s = st[m]
        v = s[~np.isnan(s)]
        voiced.append(round(float(len(v)) / max(1, int(m.sum())), 2))
        med.append(round(float(np.median(v)), 2) if len(v) >= 5 else None)
        rng.append(round(float(np.percentile(v, 90) - np.percentile(v, 10)), 2) if len(v) >= 10 else None)
    it = snd.to_intensity(minimum_pitch=75, time_step=.01)
    db = it.values[0]
    tt = it.xs()
    thr = float(np.percentile(db, 50))
    peaks = []
    for i in range(1, len(db) - 1):
        if db[i] > db[i - 1] and db[i] >= db[i + 1] and db[i] > thr:
            lo = min(db[max(0, i - 8):i + 1].min(), db[i:i + 9].min())
            if db[i] - lo >= 2.0:
                fv = p.get_value_at_time(tt[i])
                if fv and not math.isnan(fv):
                    peaks.append(tt[i])
    cnt = [0] * n
    for t in peaks:
        if 0 <= int(t) < n:
            cnt[int(t)] += 1
    rate = []
    for k in range(n):
        w = [cnt[j] for j in range(max(0, k - 1), min(n, k + 2)) if voiced[j] >= VOICED]
        rate.append(round(sum(w) / len(w), 2) if w and voiced[k] >= VOICED else None)
    return voiced, med, rng, rate


def events(x, n):
    """PANNs sound event detection: per-second max probability of laughter, applause/cheering, shout/yell."""
    import importlib
    import importlib.util
    import types
    import torch
    import torchaudio
    if "panns_inference" not in sys.modules:   # stub package: skip its __init__ (it wgets a csv into ~/ on import)
        spec = importlib.util.find_spec("panns_inference")
        pk = types.ModuleType("panns_inference")
        pk.__path__ = list(spec.submodule_search_locations)
        sys.modules["panns_inference"] = pk
    mod = importlib.import_module("panns_inference.models")
    model = mod.Cnn14_DecisionLevelMax(sample_rate=32000, window_size=1024, hop_size=320, mel_bins=64, fmin=50,
                                       fmax=14000, classes_num=527)
    ck = torch.load(MODELS + "/panns/Cnn14_DecisionLevelMax.pth", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"])
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model.to(dev).eval()
    y = torchaudio.functional.resample(torch.from_numpy(x.astype("float32")), SR, 32000)
    groups = {"laugh": [16, 18, 19, 20, 21], "clap": [66, 67], "shout": [8, 11]}
    out = {g: [0.0] * n for g in groups}
    CH = 30 * 32000
    with torch.no_grad():
        for c0 in range(0, len(y), CH):
            seg = y[c0:c0 + CH]
            if len(seg) < 32000:
                seg = torch.nn.functional.pad(seg, (0, 32000 - len(seg)))
            fw = model(seg[None, :].to(dev))["framewise_output"][0].float().cpu().numpy()    # (frames, 527), 100 frames / s
            s0 = c0 // 32000
            for g, ids in groups.items():
                pr = fw[:, ids].max(axis=1)
                for k in range(int(math.ceil(len(pr) / 100.0))):
                    if s0 + k < n:
                        out[g][s0 + k] = max(out[g][s0 + k], round(float(pr[k * 100:(k + 1) * 100].max()), 3))
    return out


def arousal(x, n, voiced, win=3, hop=2):
    """emotion2vec_plus_base on 3 s windows every 2 s -> arousal 0..1 per second (None where not speech)."""
    os.environ.setdefault("HF_HOME", MODELS + "/hf")
    os.environ.setdefault("MODELSCOPE_CACHE", MODELS + "/modelscope")
    from funasr import AutoModel
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    if n > 600:   # long episodes: 4 s windows every 4 s keeps it near real time / 4
        win, hop = 4, 4
    m = AutoModel(model="emotion2vec/emotion2vec_plus_base", hub="hf", disable_update=True, device=dev,
                  log_level="ERROR")
    cent = {}
    for c in range(0, max(1, n - 1), hop):
        a = max(0, c + hop / 2.0 - win / 2.0)
        seg = x[int(a * SR):int((a + win) * SR)]
        if len(seg) < SR // 2:
            continue
        r = m.generate(seg, granularity="utterance", extract_embedding=False, disable_pbar=True)[0]
        ar = sum(AROUSAL.get(str(l).split("/")[-1].strip().lower(), .35) * float(s)
                 for l, s in zip(r["labels"], r["scores"]))
        cent[c + hop / 2.0] = round(ar, 3)
    out = []
    for k in range(n):
        if voiced[k] < VOICED or not cent:
            out.append(None)
            continue
        c = min(cent, key=lambda t: abs(t - (k + .5)))
        out.append(cent[c])
    return out


def speakers(x, n, voiced):
    """Who speaks each second: pyannote wespeaker-voxceleb-resnet34-LM embeddings (open, no HF token) on 1.5 s
    windows, average-linkage clustering, clusters under 3 s folded into the nearest big one, 3 s median smoothing.
    Returns speaker ids (0 = most talk) or None where not speech."""
    import numpy as np
    import torch
    from pyannote.audio import Inference, Model
    from scipy.cluster.hierarchy import fcluster, linkage
    os.environ.setdefault("HF_HOME", MODELS + "/hf")
    inf = Inference(Model.from_pretrained("pyannote/wespeaker-voxceleb-resnet34-LM"), window="whole")
    ks = [k for k in range(n) if voiced[k] >= VOICED and len(x) >= int((k + 1) * SR)]
    if len(ks) < 4:
        return [0 if v >= VOICED else None for v in voiced]
    E = np.stack([inf({"waveform": torch.from_numpy(x[int(k * SR):int((k + 1.5) * SR)])[None], "sample_rate": SR})
                  for k in ks])
    E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9
    lab = fcluster(linkage(E, "average", metric="cosine"), SPK_TH, "distance")
    cnt = {l: int((lab == l).sum()) for l in set(lab)}
    big = [l for l in cnt if cnt[l] >= 3] or [max(cnt, key=cnt.get)]
    cent = {l: E[lab == l].mean(axis=0) for l in big}
    lab = [l if l in cent else max(cent, key=lambda c: float(E[i] @ cent[c])) for i, l in enumerate(lab)]
    sm = [max(set(lab[max(0, i - 1):i + 2]), key=lab[max(0, i - 1):i + 2].count) for i in range(len(lab))]
    order = sorted(set(sm), key=lambda l: -sm.count(l))
    out = [None] * n
    for k, l in zip(ks, sm):
        out[k] = order.index(l)
    return out


def extract(wav, log=print):
    import soundfile as sf
    x, sr = sf.read(wav, dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        import torch
        import torchaudio
        x = torchaudio.functional.resample(torch.from_numpy(x), sr, SR).numpy()
    n = max(1, int(math.ceil(len(x) / float(SR))))
    sig = dict(v=1, secs=n, made=time.time(), db=energy(x, n), models=[])
    t = time.time()
    try:
        sig["voiced"], sig["f0"], sig["pr"], sig["rate"] = pitch(x, n)
        sig["models"].append("praat")
    except Exception as e:  # noqa: BLE001 - every model is optional
        log("pitch failed: %s" % e)
    log("pitch %.1fs" % (time.time() - t))
    t = time.time()
    try:
        sig.update(events(x, n))
        sig["models"].append("panns")
    except Exception as e:  # noqa: BLE001
        log("panns failed: %s" % e)
    log("panns %.1fs" % (time.time() - t))
    t = time.time()
    try:
        sig["arousal"] = arousal(x, n, sig.get("voiced") or [1.0] * n)
        sig["models"].append("emotion2vec")
    except Exception as e:  # noqa: BLE001
        log("emotion2vec failed: %s" % e)
    log("emotion2vec %.1fs" % (time.time() - t))
    t = time.time()
    try:
        sig["spk"] = speakers(x, n, sig.get("voiced") or [1.0] * n)
        sig["turns"] = sum(1 for a, b in zip(sig["spk"], sig["spk"][1:]) if a is not None and b is not None and a != b)
        sig["models"].append("wespeaker")
    except Exception as e:  # noqa: BLE001
        log("speakers failed: %s" % e)
    log("speakers %.1fs" % (time.time() - t))
    return sig


def main(argv):
    wav = argv[1]
    out = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(wav), "audio_sig.json")
    sig = extract(wav, log=lambda m: print(m, file=sys.stderr, flush=True))
    tmp = out + ".tmp"
    json.dump(sig, open(tmp, "w"))
    os.replace(tmp, out)
    print(json.dumps(dict(out=out, secs=sig["secs"], models=sig["models"])))


if __name__ == "__main__":
    main(sys.argv)
