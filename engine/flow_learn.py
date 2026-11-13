"""FLOW learns what to cut. Pure stdlib, small enough for an 8 GB Mac, nothing downloaded.

What it does
  video_type(words, ...)   street interview / conversation / monologue, from how the talk is shaped
  sentences(words, a, b)   the sentences inside a clip, with features (length, fillers, repeats, closers, questions...)
  train(samples)           logistic regression over those features: "is this sentence boring, take it out?"
  suggest_cuts(...)        spans to remove inside a clip, never the hook, never a sentence a campaign rule protects

What it learns from (all of it is saved under FlowTools/data/model/)
  * the cuts already chosen by hand in smart.json (the seed)
  * clips he marks Keep (the cuts they carried were right)
  * the reasons he types on Skip / Fix: words like "boring, drags" make it cut more, "cut off, choppy" make it cut less
Each time timelines are made the model is retrained from all of that (a few hundred sentences, well under a second).
"""
import math
import re

_END = re.compile(r"[.?!…][\"')\]]*$")
FILLER = {"um", "uh", "like", "you", "know", "i", "mean", "okay", "ok", "yeah", "right", "so", "just", "well", "bro", "dude",
          "man", "uh-huh", "hmm", "oh", "wait", "listen", "anyways", "anyway", "swear", "god"}
CLOSER = re.compile(r"\b(thank(s| you)|take care|have (a )?(good|nice|great|fun)|good meeting|nice to meet|nice meeting|"
                    r"see you|appreciate|congratulations|bye|cheers|love you)\b", re.I)
ACK = {"yes", "yeah", "yep", "okay", "ok", "sure", "right", "cool", "nice", "bet", "yes sir", "hell yeah", "uh-huh", "hey",
       "dude", "bro", "what", "wow", "amazing", "no", "all right", "alright", "exactly", "true", "fair"}
PROFANE = re.compile(r"\b(fuck\w*|shit\w*|damn|hell|ass|bitch)\b", re.I)
TYPES = ("street", "conversation", "monologue")
MORE = re.compile(r"boring|drag|slow|too long|dead|waste|filler|cut more|useless|pointless|nothing|dull|repeat|rambl", re.I)
LESS = re.compile(r"too much|cut off|choppy|missing|confus|incomplete|cut less|lost|abrupt|mid|jump|context|doesn.?t make sense", re.I)


def _norm(t):
    return re.sub(r"[^\w' -]", "", str(t).lower()).strip()


def video_type(words, turns=0, duration=None):
    """street = many speakers, short exchanges, lots of questions; monologue = one voice, long sentences;
    conversation = the rest. turns = number of speaker changes if known."""
    if not words:
        return "monologue"
    dur = float(duration or (words[-1][2] - words[0][1]) or 1.0)
    sents = _split(words)
    qn = sum(1 for s in sents if s[-1][0].strip().endswith("?"))
    qfrac = qn / float(max(1, len(sents)))
    avg = len(words) / float(max(1, len(sents)))
    tpm = (turns or 0) / (dur / 60.0)
    if (turns and tpm >= 3.0) or (qfrac >= 0.15 and avg <= 9):
        return "street"
    if avg >= 14 and qfrac < 0.08:
        return "monologue"
    return "conversation"


def _split(words):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if _END.search(str(w[0]).strip()):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def sentences(words, a, b):
    """Sentences (lists of [text, start, end]) whose words fall inside [a, b]."""
    return [s for s in _split([w for w in words if w[2] >= a - 0.05 and w[1] <= b + 0.05]) if s]


def features(sents, i, vtype="conversation", protect=None):
    """Numbers (0-1 ish) describing sentence i of a clip. Same function for training and for suggesting."""
    s = sents[i]
    toks = [_norm(w[0]) for w in s]
    toks = [t for t in toks if t]
    n = max(1, len(toks))
    text = " ".join(toks)
    dur = max(0.2, s[-1][2] - s[0][1])
    prev = set(_norm(w[0]) for w in sents[i - 1]) if i > 0 else set()
    cur = set(toks)
    jac = len(prev & cur) / float(max(1, len(prev | cur))) if prev else 0.0
    gap_b = (s[0][1] - sents[i - 1][-1][2]) if i > 0 else 0.0
    gap_a = (sents[i + 1][0][1] - s[-1][2]) if i + 1 < len(sents) else 0.0
    last = str(s[-1][0]).strip()
    f = {
        "bias": 1.0,
        "len": min(n, 30) / 30.0,
        "short": 1.0 if n <= 3 else 0.0,
        "dur": min(dur, 12.0) / 12.0,
        "filler": sum(1 for t in toks if t in FILLER) / float(n),
        "ack": 1.0 if text in ACK or (n <= 3 and all(t in ACK or t in FILLER for t in toks)) else 0.0,
        "closer": 1.0 if CLOSER.search(text) else 0.0,
        "q": 1.0 if last.endswith("?") else 0.0,
        "excl": 1.0 if last.endswith("!") else 0.0,
        "repeat": jac,
        "profane": min(1.0, len(PROFANE.findall(text)) / 2.0),
        "number": 1.0 if re.search(r"\d", text) else 0.0,
        "gap_b": min(gap_b, 3.0) / 3.0,
        "gap_a": min(gap_a, 3.0) / 3.0,
        "pos": i / float(max(1, len(sents) - 1)),
        "first": 1.0 if i == 0 else 0.0,
        "last": 1.0 if i == len(sents) - 1 else 0.0,
        "protected": 1.0 if protect and any(p in text for p in protect) else 0.0,
    }
    for t in TYPES:
        f["type_" + t] = 1.0 if vtype == t else 0.0
    # type-specific length: a long sentence in a street interview is rarely filler, in a monologue it often is
    for t in TYPES:
        f["len_" + t] = f["len"] if vtype == t else 0.0
        f["closer_" + t] = f["closer"] if vtype == t else 0.0
    return f


def _sig(z):
    if z < -30:
        return 0.0
    if z > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-z))


def predict(model, f):
    return _sig(sum(model["w"].get(k, 0.0) * v for k, v in f.items()))


def train(samples, epochs=400, lr=0.3, l2=0.02, init=None):
    """samples = [(features_dict, label)] label 1 = boring (cut), 0 = keep. Plain gradient descent."""
    w = dict(init or {})
    if not samples:
        return {"w": w, "n": 0, "pos": 0}
    npos = sum(1 for _, y in samples if y)
    wpos = 0.5 * len(samples) / max(1, npos)                 # classes are lopsided: weigh the rarer one up
    wneg = 0.5 * len(samples) / max(1, len(samples) - npos)
    for _ in range(epochs):
        g = {}
        for f, y in samples:
            p = _sig(sum(w.get(k, 0.0) * v for k, v in f.items()))
            e = (p - y) * (wpos if y else wneg)
            for k, v in f.items():
                if v:
                    g[k] = g.get(k, 0.0) + e * v
        n = float(len(samples))
        for k in set(g) | set(w):
            if k == "bias":
                w[k] = w.get(k, 0.0) - lr * g.get(k, 0.0) / n
            else:
                w[k] = w.get(k, 0.0) - lr * (g.get(k, 0.0) / n + l2 * w.get(k, 0.0))
    return {"w": {k: round(v, 4) for k, v in w.items()}, "n": len(samples), "pos": npos}


def samples_from_clip(words, clip, vtype, cuts, protect=None):
    """Label every sentence of the clip: 1 if inside one of `cuts` (source seconds), else 0."""
    ss = sentences(words, float(clip["start"]), float(clip["end"]))
    out = []
    for i, s in enumerate(ss):
        mid = (s[0][1] + s[-1][2]) / 2.0
        y = 1 if any(float(a) - 0.05 <= mid <= float(b) + 0.05 for a, b in cuts) else 0
        out.append((features(ss, i, vtype, protect), y))
    return out


def threshold_from_reviews(records, base=0.6):
    """Reasons typed on Skip / Fix move the cut threshold: 'boring' lowers it (cut more), 'choppy' raises it."""
    thr = base
    for r in records:
        if r.get("status") not in ("skip", "fix"):
            continue
        t = str(r.get("reason", ""))
        if MORE.search(t):
            thr -= 0.03
        if LESS.search(t):
            thr += 0.03
    return round(max(0.4, min(0.85, thr)), 2)


def protect_words(rules_text):
    """Capitalised names in a campaign's rules.md (Mike, Majlak, Rebel, Audio...) mark sentences that must stay."""
    seen = []
    for m in re.finditer(r"\b[A-Z][a-zA-Z]{3,}\b", str(rules_text or "")):
        w = m.group(0).lower()
        if w not in seen and w not in ("clips", "quality", "hashtag", "description", "logo", "overlay", "capcut", "tag", "say"):
            seen.append(w)
    return seen


def suggest_cuts(words, clip, model, vtype="conversation", thr=0.6, protect=None, max_frac=0.45, min_span=1.5):
    """Spans [a, b] (source seconds) to remove inside the clip. The first sentence (the hook) always stays, a sentence a
    campaign rule protects always stays, and at most `max_frac` of the clip is ever cut."""
    a0, b0 = float(clip["start"]), float(clip["end"])
    ss = sentences(words, a0, b0)
    if len(ss) < 4 or not model or not model.get("w"):
        return []
    ps = []
    for i, s in enumerate(ss):
        f = features(ss, i, vtype, protect)
        ps.append(0.0 if (i == 0 or f["protected"]) else predict(model, f))
    spans, run = [], []
    for i, p in enumerate(ps):
        if p >= thr:
            run.append(i)
        else:
            if run:
                spans.append(run)
            run = []
    if run:
        spans.append(run)
    out = []
    for r in spans:
        a, b = ss[r[0]][0][1], ss[r[-1]][-1][2]
        mp = sum(ps[i] for i in r) / len(r)
        if b - a >= min_span or mp >= 0.8:
            out.append([round(a, 2), round(b, 2), mp])
    total = max(0.1, b0 - a0)
    while out and sum(b - a for a, b, _ in out) > max_frac * total:
        out.remove(min(out, key=lambda x: x[2]))
    return [[a, b] for a, b, _ in sorted(out)]


def wilson(k, n, z=1.96):
    """95% interval for a proportion k/n (small samples: the plain k/n is too confident)."""
    if n <= 0:
        return (0.0, 1.0)
    p = k / float(n)
    d = 1 + z * z / n
    c = (p + z * z / (2.0 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4.0 * n * n)) / d
    return (round(max(0.0, c - h), 2), round(min(1.0, c + h), 2))


def oof_scores(groups, epochs=150):
    """Leave-one-video-out: groups = [[(features, label), ...] per video]. Returns [(probability, label)] where every
    probability comes from a model that never saw that video."""
    out = []
    for gi, g in enumerate(groups):
        rest = [x for gj, h in enumerate(groups) if gj != gi for x in h]
        if not rest or not g:
            continue
        m = train(rest, epochs=epochs)
        out += [(predict(m, f), y) for f, y in g]
    return out


def pick_threshold(oof, target=0.75, min_pos=8, default=0.6):
    """Lowest threshold whose out-of-fold precision reaches `target` with at least `min_pos` predicted cuts: the most
    cutting we can do while staying careful. Returns (threshold, info)."""
    best = None
    for k in range(30, 91, 5):
        thr = k / 100.0
        tp = sum(1 for p, y in oof if p >= thr and y)
        fp = sum(1 for p, y in oof if p >= thr and not y)
        npred = tp + fp
        if npred < min_pos:
            continue
        if tp / float(npred) >= target:
            best = (thr, tp, npred)
            break
    if best is None:
        return default, {"auto": False, "n_oof": len(oof)}
    thr, tp, npred = best
    npos = sum(1 for _, y in oof if y)
    return thr, {"auto": True, "precision": round(tp / float(npred), 2), "recall": round(tp / float(max(1, npos)), 2),
                 "wilson": wilson(tp, npred), "predicted": npred, "n_oof": len(oof)}
