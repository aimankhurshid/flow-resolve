"""FLOW signals: extra facts about a long video that the transcript alone doesn't give. Pure python (the ffmpeg
calls live in flow_engine). Everything here is a heuristic and says so: it narrows things down, a person decides.

  laughs        loud stretches where nobody is speaking (laughter, applause, a bang)
  pauses        gaps between words (dramatic beats)
  words_conf    words whisper was unsure about (names are the usual mishears)
  scene_cuts    camera / scene changes from ffmpeg's showinfo output
  speaker_turns speaker changes, only when whisper ran in tinydiarize mode
  tags          what kind of clip this is (hot take, Q&A, story, funny, number, debate, reaction)
  context_flag  a clip that leans on something said earlier, plus the likely setup
"""
import re
import bisect
from flow_moments import _feat, _words, REACT, TAKE, NUM


def _speech_index(words):
    iv = sorted((float(w[1]), float(w[2])) for w in words)
    return [a for a, _ in iv], [b for _, b in iv]


def _speaking(starts, ends, a, b):
    """True when any word overlaps [a, b)."""
    i = bisect.bisect_right(starts, b) - 1
    while i >= 0 and i >= bisect.bisect_left(starts, a - 8):
        if ends[i] > a and starts[i] < b:
            return True
        i -= 1
    return False


def laughs(loud, words, step=0.5, pct=0.6, min_len=0.8, join=1.0):
    """Loud stretches with no words in them. loud = [[t_s, rms_db]]."""
    vals = sorted(x[1] for x in loud if x[1] > -60)
    if not vals or not words:
        return []
    thr = vals[min(len(vals) - 1, int(pct * len(vals)))]
    st, en = _speech_index(words)
    out = []
    for t, db in loud:
        if db < thr or _speaking(st, en, t, t + step):
            continue
        if out and t - out[-1]["end"] <= join:
            out[-1]["end"] = round(t + step, 2)
            out[-1]["peak"] = max(out[-1]["peak"], db)
        else:
            out.append({"start": round(t, 2), "end": round(t + step, 2), "peak": db})
    return [x for x in out if x["end"] - x["start"] >= min_len]


def pauses(words, min_gap=0.6):
    out = []
    for a, b in zip(words, words[1:]):
        g = float(b[1]) - float(a[2])
        if g >= min_gap:
            out.append({"at": round(float(a[2]), 2), "len": round(g, 2)})
    return out


def unshift_vad(js, min_shift_ms=350):
    """whisper.cpp with --vad removes silence before it listens, and gives segment times on the real clock but token
    (word) times on the shortened clock, so words drift earlier and earlier through the video. Put every token back
    on the real clock using its own segment's times. Fixes js in place and returns it."""
    for s in js.get("transcription", []):
        toks = s.get("tokens", [])
        real = [t for t in toks if t.get("text", "").strip() and not t["text"].startswith("[_") and "SPEAKER_TURN" not in t["text"]]
        if not real:
            continue
        a, b = s["offsets"]["from"], s["offsets"]["to"]
        ta, tb = real[0]["offsets"]["from"], real[-1]["offsets"]["to"]
        ds, de = a - ta, b - tb
        if max(abs(ds), abs(de)) < min_shift_ms:
            continue
        span = float(tb - ta)
        for t in toks:
            frac = min(1.0, max(0.0, (t["offsets"]["from"] - ta) / span)) if span > 0 else 0.0
            d = ds + (de - ds) * frac
            t["offsets"]["from"] = int(round(t["offsets"]["from"] + d))
            t["offsets"]["to"] = int(round(t["offsets"]["to"] + d))
    return js


def words_conf(js, thr=0.5):
    """whisper.cpp -ojf json -> [[word, start_s, end_s, mean_p]] for words it was unsure about."""
    out, cur = [], None
    def flush():
        if cur and re.search(r"[A-Za-z]{2,}", cur[0]):
            p = sum(cur[3]) / len(cur[3])
            if p < thr:
                out.append([cur[0], cur[1], cur[2], round(p, 2)])
    for s in js.get("transcription", []):
        for tk in s.get("tokens", []):
            txt = tk.get("text", "")
            if txt.startswith("[") or not txt.strip() or "p" not in tk:
                continue
            a, b = tk["offsets"]["from"] / 1000.0, tk["offsets"]["to"] / 1000.0
            if txt.startswith(" ") or cur is None:
                flush()
                cur = [txt.strip(), a, b, [tk["p"]]]
            else:
                cur[0] += txt.strip()
                cur[2] = b
                cur[3].append(tk["p"])
    flush()
    return out


def speaker_turns(js):
    out = []
    for s in js.get("transcription", []):
        for tk in s.get("tokens", []):
            if "SPEAKER_TURN" in tk.get("text", ""):
                out.append(round(tk["offsets"]["from"] / 1000.0, 2))
    return out


def scene_cuts(text):
    return sorted({round(float(m), 2) for m in re.findall(r"pts_time:([\d.]+)", text)})


# ---------------------------------------------------------------- tags
SEQ = re.compile(r"\b(then|and then|next|finally|one day|so i|so we|last (year|time|week)|years ago|when i was|this one time|"
                 r"that night|the next day|afterwards|turns out|so basically)\b", re.I)
LAUGH_WORDS = re.compile(r"\b(haha+|lol|laugh\w*|funny|hilarious|dying|i'?m dead|cracking up)\b|\[(laugh|laughter)\w*\]", re.I)


def tags(clip, segs, laugh_spans=None):
    """clip = dict(start, end, text, why, parts). segs = the clip's own segments [[text, a, b]]."""
    f = _feat(clip.get("text", ""))
    why = " ".join(clip.get("why", []))
    parts = clip.get("parts", {}) or {}
    t = []
    nl = sum(1 for l in (laugh_spans or []) if clip["start"] <= l["start"] < clip["end"])
    if f["take"] or "hot take" in why or "opens with a take" in why:
        t.append("hot take")
    q = [i for i, s in enumerate(segs) if "?" in s[0]]
    if q and q[0] < max(1, len(segs) * 0.6) and q[0] + 1 < len(segs) and "?" not in segs[-1][0]:
        t.append("Q&A")
    if len(SEQ.findall(clip.get("text", ""))) >= 2 and clip["end"] - clip["start"] >= 18:
        t.append("story")
    if nl or LAUGH_WORDS.search(clip.get("text", "")):
        t.append("funny")
    if f["num"] or "number" in why:
        t.append("number")
    if "back-and-forth" in why or parts.get("banter", 0) >= 0.8:
        t.append("debate")
    if f["react"] or "reaction" in why or nl:
        t.append("reaction")
    seen, out = set(), []
    for x in t:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out or ["moment"]


# ---------------------------------------------------------------- context
DANGLING = re.compile(r"^(that|this|those|these|it|he|she|they|him|her|them|which|because|so that|and that)\b", re.I)
BACKREF = re.compile(r"\b(as i (said|mentioned)|like i said|like you said|you said|remember when|that thing|back to|"
                     r"we talked about|i was saying|the one i|same guy|that guy|that girl)\b", re.I)
STOP = set("""about above after again against because before being below between could doing during every from further
have having here hers herself himself into itself just like more most myself other ought ours ourselves over same should
some such than that their theirs them themselves then there these they this those through under until very were what when
where which while whom with would your yours yourself yourselves really think going know yeah okay right thing things
people something anything gonna wanna kind""".split())


def _keywords(text):
    out = set()
    for w in re.findall(r"[A-Za-z0-9$%']+", text):
        lw = w.lower().strip("'")
        if len(lw) >= 4 and lw not in STOP:
            out.add(lw)
        elif re.fullmatch(r"\d[\d,.]*", w):
            out.add(lw)
    return out


def context_flag(segs, start, end, back=240.0):
    """segs = every transcript segment [[text, a, b]]. Returns None when the clip stands on its own, else
    dict(reasons, conf, setup={start,end,text}|None). conf: high / medium / unclear."""
    first = [s for s in segs if s[1] >= start - 0.05 and s[1] < start + 12][:2]
    if not first:
        return None
    ftxt = " ".join(s[0] for s in first)
    prev = [s for s in segs if s[2] <= start + 0.3]
    prev = prev[-1] if prev else None
    reasons = []
    answer = bool(prev and prev[0].rstrip().endswith("?") and start - prev[2] < 8 and "?" not in first[0][0])
    if answer:
        reasons.append("starts with an answer, the question is just before")
    if DANGLING.match(first[0][0].strip()):
        reasons.append("opens on a reference (\"%s…\")" % " ".join(first[0][0].split()[:2]))
    if BACKREF.search(ftxt):
        reasons.append("refers back to something said earlier")
    if not reasons:
        return None
    if answer:
        return dict(reasons=reasons, conf="high", setup=dict(start=round(prev[1], 2), end=round(prev[2], 2), text=prev[0]))
    # look back for the line that shares the most rare words with the opening
    df = {}
    for s in segs:
        for k in _keywords(s[0]):
            df[k] = df.get(k, 0) + 1
    want = {k for k in _keywords(ftxt) if df.get(k, 99) <= 8}
    best = None
    for s in segs:
        if s[2] > start - 1.0 or s[1] < start - back:
            continue
        shared = [k for k in _keywords(s[0]) if k in want]
        if not shared:
            continue
        sc = sum(1.0 / df[k] for k in shared) + 0.5 * len(shared)
        if best is None or sc > best[0]:
            best = (sc, s, shared)
    if best is None:
        return dict(reasons=reasons, conf="unclear", setup=None)
    sc, s, shared = best
    conf = "high" if len(shared) >= 3 else "medium" if len(shared) >= 1 and (sc >= 0.8) else "unclear"
    if conf == "unclear":
        return dict(reasons=reasons, conf=conf, setup=None)
    a, b = s[1], s[2]
    nxt = [x for x in segs if abs(x[1] - b) < 0.6 and x is not s]
    if nxt and nxt[0][2] - a <= 9:
        b = nxt[0][2]
    return dict(reasons=reasons, conf=conf, shared=shared[:4], setup=dict(start=round(a, 2), end=round(b, 2), text=s[0]))
