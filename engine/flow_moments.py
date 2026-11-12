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
    return (max(v), sum(v) / len(v)) if v else None


def score_window(segs, i, j, loud=None, base=None, extra=None):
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
    short = sum(1 for s in segs[i:j + 1] if s[2] - s[1] < 2.0)
    turn = min(2.0, 0.25 * short * k * 3)
    if short * k >= 2.5:
        reasons.append("fast back-and-forth")
    parts["banter"] = turn

    # 4. ending: finish on a reaction / punchy line, not mid-sentence
    e = 0.0
    ft = _feat(tail)
    if tail.rstrip()[-1:] in ".?!" and not WEAK_END.search(tail.rstrip(".?!, ")):
        e += 0.5
    else:
        e -= 2.0; reasons.append("ends mid-thought")
    if ft["react"] or ft["ex"] or ft["q"] or (ft["n"] <= 6 and (ft["strong"] or ft["num"])):
        e += 1.5; reasons.append("ends on a reaction/punchline")
    gap_after = (segs[j + 1][1] - b) if j + 1 < len(segs) else 2.0
    if gap_after >= 0.6:
        e += 0.5
    parts["ending"] = e

    # 5. loudness: a spike over the video's normal level = laugh / shout / reaction
    l = 0.0
    lv = _loud(loud, a, b)
    if lv and base is not None:
        peak = lv[0] - base
        if peak >= 6:
            l = min(2.0, (peak - 4) * 0.4); reasons.append("loud reaction in the room")
    parts["loud"] = l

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
        base = v[len(v) // 2] if v else None
    cands = []
    for i in range(len(segs)):
        # start only where a sentence starts (previous line ended, or there was a pause)
        if i > 0 and segs[i - 1][0].rstrip()[-1:] not in ".?!" and segs[i][1] - segs[i - 1][2] < 0.5:
            continue
        for j in range(i, len(segs)):
            dur = segs[j][2] - segs[i][1]
            if dur > max_len:
                break
            if dur < min_len:
                continue
            sc, why, parts = score_window(segs, i, j, loud, base, extra)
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
