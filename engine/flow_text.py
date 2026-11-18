"""FLOW text-meaning signals (signals plan step B4): sentence embeddings for a source's transcript, cached as
text_sig.json in its cache dir. Feeds the hold curve a SMALL bonus per line (flow_hold.line_value reads s["txt"]):
a line that pays off an earlier one (a callback, the answer to a question set up before) gets value, and so does
the setup; a sudden jump to an unrelated topic (needs context the viewer doesn't have) loses some.

Two halves:
- extract (heavy, FlowEnv venv only): `venv/bin/python flow_text.py <cache_dir> [out.json]`. Reads words.json
  (timeline cache, frames) or transcript.json (episode cache, seconds), splits sentences the same way flow_story
  does, embeds them with sentence-transformers all-MiniLM-L6-v2 (models in FlowTools/models/hf). Offline after the
  first download.
- prepare / line_bonus (pure python, no numpy): used by flow_story / flow_hold inside the engine.

Times in the json are seconds from the source start (audio.wav time), like audio_sig / vision_sig.
"""
import json
import math
import os
import sys
import time

TOOLS = os.environ.get("FLOW_TOOLS", "/Volumes/AimanTB/Resolve_Work/FlowTools")
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CTX = 3             # sentences before a line that make its "current topic"
GAP = 6.0           # a payoff is at least this many seconds after its setup ...
BACK = 180.0        # ... and at most this many (a Short's range)
MIN_SIM = .4        # raw cosine a setup <-> payoff link needs at all; full credit at MIN_SIM + SPAN
SPAN = .3
MIN_WORDS = 4       # shorter lines ("Yes, sir.") only match on surface words: no links, no topic score
JUMP = -1.3         # topic-coherence z below this = jump to an unrelated topic
PAY_W, SET_W, JUMP_P = .25, .15, .4


# ---------------------------------------------------------------- pure part (engine side)
def _zs(xs):
    vals = [x for x in xs if x is not None]
    if len(vals) < 4:
        return [0.0] * len(xs)
    mu = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
    return [0.0 if x is None else (x - mu) / sd for x in xs]


def prepare(sig):
    """Per-unit bonus (-1..1), cached on the dict."""
    if "_u" in sig:
        return sig
    U = sig.get("units") or []
    zc = _zs([u.get("coh") for u in U])
    out = []
    for k, u in enumerate(U):
        v = PAY_W * max(0.0, min(1.0, ((u.get("pay") or 0) - MIN_SIM) / SPAN))
        v += SET_W * max(0.0, min(1.0, ((u.get("setup") or 0) - MIN_SIM) / SPAN))
        if u.get("coh") is not None and zc[k] < JUMP:
            v -= JUMP_P
        out.append(max(-1.0, min(1.0, v)))
    sig["_u"] = out
    return sig


def line_bonus(sig, a, b):
    """-1..1 for a line spoken from a to b seconds (source time). 0 = no signal. Overlap-weighted over the units."""
    prepare(sig)
    acc = tot = 0.0
    for u, v in zip(sig.get("units") or [], sig["_u"]):
        lo, hi = max(a, u["a"]), min(b, u["b"])
        if hi > lo:
            acc += (hi - lo) * v
            tot += hi - lo
    return round(acc / tot, 3) if tot else 0.0


def load(d):
    """text_sig.json in a cache dir, or None."""
    f = os.path.join(d, "text_sig.json")
    try:
        return json.load(open(f)) if os.path.exists(f) else None
    except (OSError, ValueError):
        return None


def words_of(d):
    """Transcript words of a cache dir as [[text, a, b]] seconds from the source start, or None."""
    try:
        w = json.load(open(os.path.join(d, "words.json")))
        fps, t0 = float(w["fps"]), w.get("start", 0)
        return [[x[0], (x[1] - t0) / fps, (x[2] - t0) / fps] for x in w["words"]]
    except (OSError, ValueError, KeyError):
        pass
    try:
        return [list(x[:3]) for x in json.load(open(os.path.join(d, "transcript.json")))["words"]]
    except (OSError, ValueError, KeyError):
        return None


def units_of(words):
    """Sentences (flow_story.segment) as [{"a", "b", "text"}] in seconds."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import flow_story as FS
    W = [[w[0], int(round(w[1] * 100)), int(round(w[2] * 100))] for w in words if w[0].strip()]
    return [dict(a=W[s["w0"]][1] / 100.0, b=W[s["w1"]][2] / 100.0,
                 text=" ".join(W[i][0] for i in range(s["w0"], s["w1"] + 1)).strip())
            for s in FS.segment(W, 100, [])]


def links(units, E):
    """Raw setup / payoff / coherence per unit from unit-normalised embeddings E (numpy, n x d)."""
    import numpy as np
    n = len(units)
    sim = E @ E.T
    ok = [len(u["text"].split()) >= MIN_WORDS for u in units]
    for k, u in enumerate(units):
        u["pay"] = u["setup"] = None
        if k and ok[k]:
            ctx = E[max(0, k - CTX):k].mean(0)
            u["coh"] = round(float(E[k] @ ctx / (np.linalg.norm(ctx) or 1)), 3)
        else:
            u["coh"] = None
    for j in range(n):
        best, src = None, None
        for i in range(j - 3, -1, -1) if ok[j] else ():
            gap = units[j]["a"] - units[i]["b"]
            if gap > BACK:
                break
            if gap >= GAP and ok[i] and (best is None or sim[i, j] > best):
                best, src = float(sim[i, j]), i
        if src is not None:
            units[j]["pay"] = round(best, 3)
            units[j]["src"] = src
            if units[src]["setup"] is None or best > units[src]["setup"]:
                units[src]["setup"] = round(best, 3)
    return units


# ---------------------------------------------------------------- extract (venv side)
def extract(d, log=print):
    t = time.time()
    words = words_of(d)
    if not words:
        raise SystemExit("no transcript in " + d)
    units = units_of(words)
    from sentence_transformers import SentenceTransformer
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    m = SentenceTransformer(MODEL, device=dev)
    E = m.encode([u["text"] for u in units], batch_size=64, normalize_embeddings=True, convert_to_numpy=True)
    log("embed %d lines %.1fs (%s)" % (len(units), time.time() - t, dev))
    links(units, E)
    return dict(v=1, model=MODEL, units=units)


def main(argv):
    d = argv[1]
    out = argv[2] if len(argv) > 2 else os.path.join(d, "text_sig.json")
    sig = extract(d, log=lambda m: print(m, file=sys.stderr, flush=True))
    tmp = out + ".tmp"
    json.dump(sig, open(tmp, "w"))
    os.replace(tmp, out)
    print(out)


if __name__ == "__main__":
    main(sys.argv)
