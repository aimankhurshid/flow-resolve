"""Find moments: score every possible clip window in a long transcript and return the best ones.

Pure Python, no Resolve. Input is the transcript made by `mtranscribe`:
  segments [[text, start_s, end_s]], optional loudness [[t_s, rms_db]] (0.5 s steps).

The rules come from data/reference (my own Shorts analytics + viral refs):
  - the first ~4 s must hook (people leave at 3-4 s)
  - short setup, payoff early, end on the payoff
  - numbers / names / strong claims / reactions travel
  - under ~60 s
This is a rule-based ranker, not a virality predictor. It only narrows 27 min down to a shortlist.
"""
import re

NUM = re.compile(r"(\$\s?\d[\d,.]*\s?(k|m|b|million|billion|thousand|grand)?|\b\d[\d,.]*\s?(k|x|m|%|million|billion|thousand|grand|bucks|dollars|percent)\b|\b(million|billion|thousand|hundred grand)\b)", re.I)
STRONG = set("""never always worst best craziest crazy insane insanely wild biggest huge massive literally actually
honestly seriously liar lying lied fake scam scammer broke rich millionaire billionaire lost won fired
quit hate love destroyed exposed secret truth wrong impossible unbelievable ridiculous stupid dumb genius
illegal banned forbidden cap larp larping bullsh*t f*ck f*cking sh*t damn bro dude""".split())
TAKE = re.compile(r"\b(i think|i don'?t think|i believe|honestly|to be honest|the truth is|the problem is|"
                  r"nobody|everyone|everybody|most people|unpopular|overrated|underrated|you should|you shouldn'?t|"
                  r"there'?s no way|no way|i guarantee|i bet|hear me out)\b", re.I)
REACT = re.compile(r"\b(what\?|no way|oh my god|oh brother|bro|wait|hold on|are you serious|that'?s crazy|"
                  r"come on|get out|shut up|wow|damn|holy)\b|\[(laugh|laughter|applause)\w*\]|\*laugh", re.I)
FILLER_START = re.compile(r"^(so|and|but|um+|uh+|yeah|yep|okay|ok|right|well|like|i mean|you know|all right|alright)\b[, ]", re.I)
WEAK_END = re.compile(r"\b(and|but|so|because|or|the|a|to|of|like|that|with|is|are|was|if|when)[,]?$", re.I)


def _words(t):
    return re.findall(r"[A-Za-z0-9$%*']+", t.lower())


def _feat(text):
    w = _words(text)
    return {
        "n": len(w),
        "num": len(NUM.findall(text)),
        "strong": sum(1 for x in w if x in STRONG),
        "take": len(TAKE.findall(text)),
        "react": len(REACT.findall(text)),
        "q": text.count("?"),
        "ex": text.count("!"),
    }


def _loud(loud, a, b):
    if not loud:
        return None
    v = [x[1] for x in loud if a <= x[0] < b]
    return v or None


def _pct(sorted_vals, q):
    if not sorted_vals:
        return None
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]


def _norm(t):
    return " ".join(re.findall(r"[a-z0-9]+", t.lower().replace("'", "")))


def repeated_later(segs, min_words=4, min_gap=30.0):
    """Index set of segments whose text is said again later in the video (cold-open trailers reuse lines)."""
    seen = {}
    for k, s in enumerate(segs):
        n = _norm(s[0])
        if len(n.split()) >= min_words:
            seen.setdefault(n, []).append(k)
    out = set()
    for n, ks in seen.items():
        for k in ks:
            if any(segs[o][1] - segs[k][1] >= min_gap for o in ks):
                out.add(k)
    return out


def trailer_end(segs, first=120.0, need=3):
    """Cold-open trailers reuse lines from later in the video. If 3+ lines (5+ words each) from the first
    2 minutes are said again after those 2 minutes, return the time the trailer ends (else 0)."""
    if not segs:
        return 0.0
    t0 = segs[0][1]
    later = set(_norm(s[0]) for s in segs if s[1] - t0 >= first)
    ks = [k for k, s in enumerate(segs) if s[1] - t0 < first and len(_norm(s[0]).split()) >= 5 and _norm(s[0]) in later]
    return segs[max(ks)][2] if len(ks) >= need else 0.0


def score_window(segs, i, j, loud=None, base=None, extra=None, short_rate=None):
    """Score segments i..j (inclusive). Returns (score, reasons, parts)."""
    a, b = segs[i][1], segs[j][2]
    dur = b - a
    text = " ".join(s[0] for s in segs[i:j + 1])
    hook = " ".join(s[0] for s in segs[i:j + 1] if s[1] < a + 4.0)
    tail = segs[j][0]
    f, fh = _feat(text), _feat(hook)
    reasons, parts = [], {}

    # 1. hook: what is said in the first 4 s
    h = 0.0
    if fh["num"]:
        h += 2.0; reasons.append("number in the hook")
    if fh["q"]:
        h += 1.5; reasons.append("opens with a question")
    if fh["strong"]:
        h += min(2.0, 0.8 * fh["strong"]); reasons.append("strong words up front")
    if fh["take"]:
        h += 1.5; reasons.append("opens with a take")
    if fh["react"]:
        h += 1.0
    if FILLER_START.match(segs[i][0]):
        h -= 1.5; reasons.append("starts on a filler word")
    if fh["n"] < 6:
        h -= 1.0; reasons.append("slow first 4 s")
    parts["hook"] = h

    # 2. body density (per 10 s so long windows don't win by size)
    k = 10.0 / max(dur, 1)
    body = min(3.0, 1.2 * f["num"] * k) + min(2.0, 0.6 * f["strong"] * k) + min(2.0, 1.0 * f["take"] * k) \
        + min(2.0, 0.8 * (f["react"] + f["ex"]) * k)
    if f["num"] >= 2:
        reasons.append("numbers said out loud")
    if f["take"] >= 2:
        reasons.append("hot take")
    parts["body"] = body

    # 3. back-and-forth: many short lines = banter / game moment
    #    only counts when it is faster than this video's normal pace
    short = sum(1 for s in segs[i:j + 1] if s[2] - s[1] < 2.0) * k
    turn = 0.0
    if short_rate:
        rel = short / short_rate
        if rel >= 1.3:
            turn = min(2.0, (rel - 1.0) * 2.5); reasons.append("fast back-and-forth")
    elif short >= 2.5:
        turn = 1.0; reasons.append("fast back-and-forth")
    parts["banter"] = round(turn, 2)

    # 4. ending: finish on a reaction / punchy line, not mid-sentence
    e = 0.0
    ft = _feat(tail)
    if tail.rstrip()[-1:] in ".?!" and not WEAK_END.search(tail.rstrip(".?!, ")):
        e += 0.5
    else:
        e -= 2.0; reasons.append("ends mid-thought")
    open_q = tail.rstrip().endswith("?") and ft["n"] > 3 and not ft["react"]   # a new question = no payoff
    if open_q:
        e -= 1.5; reasons.append("ends on an unanswered question")
    elif ft["react"] or ft["ex"] or ft["q"] or (ft["n"] <= 6 and (ft["strong"] or ft["num"])):
        e += 1.5; reasons.append("ends on a reaction/punchline")
    gap_after = (segs[j + 1][1] - b) if j + 1 < len(segs) else 2.0
    if gap_after >= 0.6:
        e += 0.5
    parts["ending"] = e

    # 5. loudness: a spike over the video's normal level = laugh / shout / reaction
    l = 0.0
    lv = _loud(loud, a, b)
    if lv and base:
        p50, p90, p99 = base
        hot = sum(1 for x in lv if x >= p90) / len(lv)      # normal share is 10%
        if p90 - p50 >= 2 and hot >= 0.25:                   # needs real dynamic range, flat audio scores 0
            l += min(1.2, (hot - 0.10) * 4)
        if p99 - p50 >= 4 and max(lv) >= p99:
            l += 0.8
        if l >= 0.8:
            reasons.append("loud reaction in the room")
    parts["loud"] = round(l, 2)

    # 6. length: best 15-45 s
    if dur < 15:
        ln = -1.0
    elif dur <= 45:
        ln = 1.0
    else:
        ln = 1.0 - (dur - 45) / 15.0
    parts["length"] = ln

    # 7. campaign words (optional): things the brief says to clip
    x = 0.0
    if extra:
        hits = sum(1 for kw in extra if kw.lower() in text.lower())
        x = min(2.0, 0.7 * hits)
        if hits:
            reasons.append("matches the brief")
    parts["brief"] = x

    return round(h + body + turn + e + l + ln + x, 2), reasons, parts


def find_moments(segments, loud=None, min_len=12.0, max_len=60.0, top=15, extra=None):
    segs = [s for s in segments if s[0].strip()]
    base = None
    if loud:
        v = sorted(x[1] for x in loud if x[1] > -60)
        if v:
            base = (_pct(v, 0.50), _pct(v, 0.90), _pct(v, 0.99))
    rep = repeated_later(segs)
    skip_until = trailer_end(segs)
    total = (segs[-1][2] - segs[0][1]) if segs else 0
    short_rate = (sum(1 for s in segs if s[2] - s[1] < 2.0) * 10.0 / total) if total > 0 else None
    cands = []
    for i in range(len(segs)):
        # start only where a sentence starts (previous line ended, or there was a pause)
        if i > 0 and segs[i - 1][0].rstrip()[-1:] not in ".?!" and segs[i][1] - segs[i - 1][2] < 0.5:
            continue
        if segs[i][1] < skip_until:
            continue
        for j in range(i, len(segs)):
            dur = segs[j][2] - segs[i][1]
            if dur > max_len:
                break
            if dur < min_len:
                continue
            # skip trailer windows: a quarter or more of the words are said again later in the video
            wn = sum(len(segs[x][0].split()) for x in range(i, j + 1))
            wr = sum(len(segs[x][0].split()) for x in range(i, j + 1) if x in rep)
            if wn and wr / wn >= 0.25:
                continue
            sc, why, parts = score_window(segs, i, j, loud, base, extra, short_rate)
            cands.append((sc, i, j, why, parts))
    cands.sort(key=lambda c: -c[0])
    picked = []
    for sc, i, j, why, parts in cands:
        a, b = segs[i][1], segs[j][2]
        clash = False
        for p in picked:
            ov = min(b, p["end"]) - max(a, p["start"])
            if ov > 0.3 * min(b - a, p["end"] - p["start"]):
                clash = True
                break
        if clash:
            continue
        seen, why2 = set(), []
        for w in why:
            if w not in seen:
                seen.add(w); why2.append(w)
        picked.append({"start": round(a, 2), "end": round(b, 2), "dur": round(b - a, 1), "score": sc,
                       "hook": " ".join(s[0] for s in segs[i:j + 1] if s[1] < a + 4.0)[:140],
                       "last": segs[j][0][:100], "why": why2, "parts": parts,
                       "text": " ".join(s[0] for s in segs[i:j + 1])})
        if len(picked) >= top:
            break
    return picked
