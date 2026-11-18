"""FLOW Story step. Pure python, no dependencies, runs offline.

Input : words.json data ({"fps","start","end","cuts","words":[[text,startFrame,endFrame],...]}) + options
Output: video type, scored windows, roles (hook/bridge/build/payoff), hook-text options (always verbatim
        from the transcript), order modes with assembly ranges, honesty checks, campaign checks, markers.

Weights, bands and thresholds are tunable defaults taken from the research report, not sourced constants.
Nothing here writes or invents dialogue: every suggested hook text is a run of consecutive spoken words.
"""
import re

import flow_hold

# ------------------------------------------------------------------ config
# band = (min s, max s) target length for the type; why = shown in the panel
TYPES = {
    "hot_take":  dict(label="Hot take / one-liner", band=(30, 60), mod=dict(hook=1.2), teaser=True,
                      prior=dict(A=.9, B=.6, C=.5, D=.2), note="The line itself opens the clip."),
    "story":     dict(label="Story", band=(45, 90), mod=dict(arc=1.3), teaser=True,
                      prior=dict(A=.3, B=.8, C=.5, D=.7), note="Open on tension, keep the turn for the end."),
    "comedy":    dict(label="Comedy", band=(15, 25), mod=dict(pay=1.3), teaser=False,
                      prior=dict(A=.6, B=0, C=.5, D=.1), note="Short setup, never spend the punchline early."),
    "debate":    dict(label="Debate / pushback", band=(30, 60), mod=dict(emo=1.2), teaser=True,
                      prior=dict(A=.6, B=.5, C=.8, D=.3), note="Open on the pushback, bridge to the claim."),
    "advice":    dict(label="Advice / lesson", band=(25, 45), mod=dict(pay=1.1), teaser=True,
                      prior=dict(A=.8, B=.5, C=.6, D=.2), note="One idea, quotable takeaway. Multi-step clips poorly."),
    "reveal":    dict(label="Reveal / secret", band=(30, 60), mod=dict(hook=1.1, pay=1.1), teaser=True,
                      prior=dict(A=.5, B=.9, C=.5, D=.5), note="Show a fragment of the reveal, then earn it."),
    "emotional": dict(label="Emotional / feel-good", band=(30, 60), mod=dict(emo=1.3), teaser=True,
                      prior=dict(A=.4, B=.6, C=.5, D=.7), note="Band is a guess: no source found for this type."),
    "interview": dict(label="Q&A / interview answer", band=(30, 60), mod=dict(), teaser=True,
                      prior=dict(A=.5, B=.5, C=.8, D=.3), note="Question tail (5 words) then the answer."),
    "freestyle": dict(label="Freestyle / bars", band=(15, 45), mod=dict(emo=1.1), teaser=False,
                      prior=dict(A=.9, B=.1, C=0, D=0), note="Strongest bars first. Campaign usually sets the track."),
}
BASE_W = dict(hook=25, arc=20, pay=20, emo=15, spec=10, length=10)
PROFILES = {
    "balanced":  {},
    "cold_feed": dict(hook=1.4, length=.8),
    "story":     dict(arc=1.4, pay=1.1, hook=.9),
    "punchline": dict(pay=1.4, hook=1.1),
}
MODES = {
    "A": ("Cold-line", "Line first, rest follows, cut within 1s after it lands."),
    "B": ("Teaser", "Duplicate a payoff fragment (3s max) up front, keep the full payoff in place."),
    "C": ("Question-first", "Last 5 words of the question, then the answer."),
    "D": ("Tension-open", "Duplicate the tensest line from the first third, then play in order."),
    "E": ("Chronological", "As spoken, dead air cut. Safe fallback."),
}
HOOK_TYPES = {
    "question": "Question", "contrarian": "Contrarian", "reveal": "Reveal", "stat": "Number",
    "conflict": "Conflict", "confession": "Confession", "quote": "Quote", "tension": "Tension",
}

ABSOL = {"never", "always", "nobody", "everyone", "everybody", "worst", "best", "greatest", "only", "first",
         "last", "most", "every", "ever", "nothing", "everything", "biggest", "hardest"}
CONTR_PH = ["everyone thinks", "everybody thinks", "people think", "actually", "overrated", "underrated",
            "the truth", "the real reason", "not true", "myth", "no one", "nobody", "wrong about",
            "you're wrong", "that's not", "the problem is", "most people"]
PUSHBACK = ["that's not true", "not true", "no way", "you're wrong", "that's wrong", "that's a lie",
            "stop lying", "you don't", "are you serious", "come on"]
CONFLICT = {"disrespect", "disrespected", "hate", "beef", "diss", "fight", "fought", "lied", "lie", "liar",
            "fake", "fraud", "snitch", "betrayed", "traitor", "enemy", "war", "jealous", "mad", "angry",
            "problem", "wrong", "sued", "arrested", "split", "divorce", "fired", "quit", "quitting"}
TENSION = {"but", "until", "suddenly", "except", "however", "problem", "wrong", "mistake", "secret", "truth",
           "lie", "lied", "almost", "nearly", "couldn't", "afraid", "scared", "broke", "lost", "fight",
           "hate", "worst", "trouble", "trapped", "risk", "dangerous", "didn't", "wouldn't", "can't"}
TENSION_PH = ["next thing", "out of nowhere", "all of a sudden", "i thought", "little did"]
RESOLVE_PH = ["that's why", "that's how", "turns out", "finally", "ended up", "the answer", "the point is",
              "which is why", "the lesson", "in the end", "that's when", "i realized", "i knew", "now i",
              "at the end of the day", "and that's", "that was the"]
REVEAL_PH = ["secret", "turns out", "found out", "nobody knows", "the truth", "never told", "didn't know",
             "i can finally", "revealed", "the real reason", "behind the scenes"]
CONFESS_PH = ["i never told", "honestly", "to be honest", "i'll be real", "i have to admit", "i lied",
              "i was scared", "i was broke", "my biggest", "i regret", "i'm not proud"]
EMO = {"love", "hate", "cry", "cried", "crying", "scared", "afraid", "angry", "crazy", "insane", "hurt", "pain",
       "broke", "died", "dead", "death", "mom", "dad", "mother", "father", "god", "blessed", "grateful", "proud",
       "ashamed", "heart", "soul", "tears", "miss", "lonely", "depressed", "happy", "unbelievable", "wild",
       "nuts", "disrespect", "family", "baby", "brother", "sister", "grandma", "grandmother"}
INTENSE = {"crazy", "insane", "wild", "unbelievable", "nuts", "unreal", "ridiculous", "disgusting", "terrible",
           "amazing", "incredible", "stupid", "shocked", "shocking", "literally"}
MONEY = {"million", "billion", "thousand", "hundred", "dollars", "bucks", "grand", "percent", "k", "mil"}
NUMWORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twenty", "thirty",
            "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "first", "second", "third"}
FILLER_START = {"um", "uh", "like", "so", "and", "but", "well", "yeah", "okay", "ok", "basically", "right",
                "you", "i"}  # "you know"/"i mean" handled by phrase check
FILLER_PH = ["you know", "i mean", "kind of", "sort of"]
DEIXIS = {"he", "she", "they", "it", "that", "this", "those", "these", "him", "her", "them", "his", "their",
          "there", "then", "which", "who"}
GREET = {"hey", "hi", "hello", "welcome", "yo", "sup", "what's"}
LAUGH = {"haha", "hahaha", "lol", "laughs", "laughter", "[laughter]", "laughing", "lmao"}
NEGATION = {"never", "not", "don't", "didn't", "isn't", "wasn't", "can't", "won't", "no", "nobody", "wouldn't",
            "couldn't", "shouldn't", "aren't", "weren't", "haven't", "hasn't", "if", "supposedly", "allegedly"}
FRAME_PH = ["people say", "they say", "they think", "i heard", "he said", "she said", "he told me", "she told me",
            "they told me", "rumor", "i'd never say", "some people"]
SENSITIVE = {"died", "dead", "death", "arrested", "jail", "prison", "beef", "split", "divorce", "quitting",
             "fraud", "scam", "cancer", "rehab", "overdose", "sued", "fired", "cheated", "pregnant"}
STOP = set("""a an the and or but so if of to in on at for with from by as is are was were be been am i you he she it
we they me him her us them my your his its our their this that these those there here what when where who whom
which why how do does did done have has had will would can could should just very really then than too also not
no yes yeah like um uh oh okay ok about into out up down over under again""".split())
PROFANITY = {"fuck", "fucking", "fucked", "shit", "bitch", "damn", "dick", "pussy", "ass", "asshole", "hell",
             "bastard", "motherfucker", "bullshit"}
NEG_SENT = {"hate", "trash", "terrible", "worst", "fake", "fraud", "liar", "lied", "disgusting", "stupid",
            "sucks", "garbage", "cringe", "washed", "corny", "scam", "overrated", "loser", "idiot"}
NOSTART = {"and", "but", "so", "um", "uh", "like", "yeah", "well", "okay", "ok", "because", "or"}

MOODS = {  # mood -> (label, YouTube Audio Library mood filter words, evergreen idea from the report)
    "suspense": ("Suspense / beef", "Dark, Dramatic", "Zimmer 'Tick-Tock'-style tension bed"),
    "hype":     ("Hype / flex", "Bright, Funky", "phonk / trap bed"),
    "emotional": ("Emotional / victory", "Sad, Inspirational, Calm", "slow piano or guitar (Zimmer 'Time', Einaudi)"),
    "funny":    ("Funny", "Happy, Funky", "meme or original sound"),
    "reveal":   ("Reveal", "Dramatic, Bright", "short riser into the line"),
    "neutral":  ("Neutral", "Calm", "no music, or a very quiet bed"),
}


# ------------------------------------------------------------------ helpers
def norm(w):
    return re.sub(r"[^\w'\[\]$%]", "", w.lower())


COMMON_START = {"now", "honestly", "nobody", "everybody", "everyone", "nothing", "everything", "what", "when", "why",
                "how", "that", "that's", "there", "there's", "it's", "he's", "she's", "i'm", "we're", "they're",
                "you're", "then", "maybe", "sometimes", "people", "somebody", "anybody", "one", "two", "three",
                "look", "listen", "man", "bro", "dude", "yeah", "no", "yes", "okay", "right", "again", "still",
                "after", "before", "because", "if", "once", "while", "since", "until", "today", "tonight",
                "back", "first", "last", "next", "every", "some", "most", "many", "all", "even", "only", "not",
                "never", "always", "just", "really", "actually", "basically", "literally", "obviously"}


def is_name_first(w):
    t = norm(w)
    return (w[:1].isupper() and t not in STOP and t not in FILLER_START and t not in COMMON_START
            and t not in GREET and t not in DEIXIS and t not in ABSOL and t not in INTENSE
            and not t.endswith(("'s", "n't", "'ll", "'re", "'ve", "'d")))


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def has_phrase(text, phrases):
    return [p for p in phrases if p in text]


def band_fit(dur, lo, hi):
    if lo <= dur <= hi:
        return 1.0
    if dur < lo:
        return max(0.0, 1 - (lo - dur) / (lo * 0.7))
    return max(0.0, 1 - (dur - hi) / (hi * 0.8))


# ------------------------------------------------------------------ segmentation
def segment(W, fps, cuts):
    """Sentences from punctuation, gaps >= 400 ms (once >= 4 words), video cuts. Returns list of dicts."""
    gap_f = max(2, int(round(0.4 * fps)))
    S, cur = [], []

    def flush():
        if cur:
            S.append(dict(i=len(S), w0=cur[0], w1=cur[-1]))
            cur.clear()

    for i, (t, a, b) in enumerate(W):
        if cur and any(W[i - 1][2] < c <= a for c in cuts) and len(cur) >= 3:
            flush()
        cur.append(i)
        last = i == len(W) - 1
        nxt_gap = (W[i + 1][1] - b) if not last else 99999
        end_p = t.rstrip()[-1:] in ".?!" and not re.fullmatch(r"(Mr|Mrs|Ms|Dr|St|Jr|Sr|vs)\.", t)
        if last or end_p or (nxt_gap >= gap_f and len(cur) >= 4) or len(cur) >= 30 and t.endswith(","):
            flush()
    flush()
    return S


def feats(S, W, fps):
    """Attach text + per-line signals (0..1) to every sentence."""
    wps_all = []
    for s in S:
        ws = W[s["w0"]:s["w1"] + 1]
        s["words"] = ws
        s["text"] = " ".join(x[0] for x in ws)
        s["a"], s["b"] = ws[0][1], ws[-1][2]
        s["n"] = len(ws)
        s["dur"] = max(0.05, (s["b"] - s["a"]) / fps)
        s["wps"] = s["n"] / s["dur"]
        wps_all.append(s["wps"])
    med = sorted(wps_all)[len(wps_all) // 2] if wps_all else 3.0
    for k, s in enumerate(S):
        toks = [norm(x[0]) for x in s["words"]]
        low = " ".join(toks)
        raw = s["text"]
        first = toks[0] if toks else ""
        s["pre_gap"] = ((s["a"] - S[k - 1]["b"]) / fps) if k else 0.0
        q = raw.rstrip().endswith("?")
        contr = has_phrase(low, CONTR_PH)
        absol = [t for t in toks if t in ABSOL]
        push = has_phrase(low, PUSHBACK)
        conflict = [t for t in toks if t in CONFLICT]
        tens = [t for t in toks if t in TENSION] + has_phrase(low, TENSION_PH)
        resolve = has_phrase(low, RESOLVE_PH)
        reveal = has_phrase(low, REVEAL_PH)
        confess = has_phrase(low, CONFESS_PH)
        emo = [t for t in toks if t in EMO]
        intense = [t for t in toks if t in INTENSE]
        num = bool(re.search(r"\d", raw)) or any(t in MONEY for t in toks) or "$" in raw
        numw = [t for t in toks if t in NUMWORDS]
        proper = [x[0].strip(".,?!\"'") for j, x in enumerate(s["words"])
                  if j > 0 and x[0][:1].isupper() and norm(x[0]) not in ("i", "i'm", "i'll", "i've", "i'd")]
        # a sentence-initial capital is only a name when the next word is capitalised too ("Josh Hokit ..."); a lone
        # capital there is usually "See", "Whether", "Surprising": an ordinary word, not something to punch
        w0 = s["words"][0][0]
        n0 = norm(s["words"][1][0]) if len(s["words"]) > 1 else ""
        nxt_cap = bool(n0) and s["words"][1][0][:1].isupper() and n0 not in ("i", "i'm", "i'll", "i've", "i'd") \
            and not norm(w0).endswith(("ing", "ly"))
        proper += [w0.strip(".,?!\"'")] if is_name_first(w0) and nxt_cap else []
        laugh = any(t in LAUGH for t in toks) or (k + 1 < len(S) and any(norm(x[0]) in LAUGH for x in S[k + 1]["words"][:2]))
        second = any(t in ("you", "your", "you're", "you've") for t in toks)
        filler = first in FILLER_START and first not in ("you", "i") or bool(has_phrase(low[:14], FILLER_PH))
        greet = first in GREET
        dx = 0.0
        if first in DEIXIS:
            dx = .5
        if low.startswith(("like i said", "as i said", "and ", "but ", "so ", "because ")):
            dx = max(dx, .45)
        if greet:
            dx = max(dx, .3)
        s["f"] = dict(q=q, contr=contr, absol=absol, push=push, conflict=conflict, tens=tens, resolve=resolve,
                      reveal=reveal, confess=confess, emo=emo, intense=intense, num=num, numw=numw,
                      proper=proper, laugh=laugh, second=second, filler=filler, greet=greet,
                      excl="!" in raw, profanity=[t for t in toks if t in PROFANITY])
        # --- hook signal
        h = 0.0
        h += .40 if q else 0
        h += min(.30, .15 * len(contr) + .10 * len(absol) + .25 * len(push))
        h += .15 if num else 0
        h += min(.15, .08 * len(proper))
        h += .15 if (conflict or tens) else 0
        h += .15 if 4 <= s["n"] <= 12 else (-.15 if s["n"] > 20 else 0)
        h += .05 if second else 0
        h += .10 if (reveal or confess) else 0
        h -= .20 if filler else 0
        h -= .40 if greet else 0
        h -= .35 * dx
        s["hook"] = clamp(h)
        # --- payoff signal
        p = 0.0
        p += .20 if "!" in raw else 0
        p += .20 if s["n"] <= 15 else 0
        p += .10 if s["n"] <= 8 else 0
        p += min(.40, .25 * len(resolve))
        p += .15 if emo else 0
        p += .10 if raw.rstrip()[-1:] in ".?!" else 0
        p += .30 if laugh else 0
        p += .10 if (contr or absol) else 0
        p -= .15 if filler and s["n"] < 4 else 0
        s["pay"] = clamp(p)
        # --- tension, emotion, specificity
        s["tens"] = clamp(.3 * len(tens) + (.2 if q else 0) + .2 * min(1, len(emo)) + .2 * min(1, len(conflict)))
        e = .3 * min(2, len(emo)) + .25 * min(2, len(intense)) + (.15 if "!" in raw else 0) + (.1 if s["n"] <= 5 else 0)
        e += clamp((s["wps"] - med) / (med * .5 + .01)) * .2
        s["emo"] = clamp(e)
        s["spec"] = clamp(.3 * num + .2 * min(2, len(proper)) + .2 * min(1, len(numw)) + (.1 if s["n"] >= 5 else 0))
        s["standalone"] = dx
        # --- hook type tags
        tags = []
        if q: tags.append("question")
        if contr or push or len(absol) >= 2: tags.append("contrarian")
        if reveal: tags.append("reveal")
        if num: tags.append("stat")
        if conflict: tags.append("conflict")
        if confess: tags.append("confession")
        if tens and not tags: tags.append("tension")
        if not tags and s["n"] <= 12 and not filler and not greet and dx < .4: tags.append("quote")
        s["tags"] = tags
        cp = contr + push
        s["why"] = (["question"] if q else []) \
            + (["contrarian: " + cp[0]] if cp else []) \
            + (["number"] if num else []) + (["name: " + proper[0]] if proper else []) \
            + (["conflict: " + conflict[0]] if conflict else []) + (["reveal"] if reveal else []) \
            + (["opens on '" + first + "'"] if dx >= .45 else [])
    return S


# ------------------------------------------------------------------ type detection
def detect_type(S):
    if not S:
        return "hot_take", [], 0
    n = len(S)
    sc = {k: 0.0 for k in TYPES}
    full = " ".join(s["text"].lower() for s in S)
    qs = sum(1 for s in S if s["f"]["q"])
    past = len(re.findall(r"\b(was|were|had|went|got|said|told|came|took|saw|knew|thought|used to|one day|years ago|last year|when i|when he|when she|then he|then she|then i)\b", full))
    sc["story"] = past / max(1, n) * .35 + (.3 if re.search(r"\b(one day|one night|that night|years ago|last year|back then|back in|when i was|so we|and then|in 20\d\d|twenty \w+)\b", full) else 0)
    sc["hot_take"] = sum(len(s["f"]["contr"]) + len(s["f"]["absol"]) * .6 + (.5 if re.search(r"\b(i think|in my opinion|overrated|underrated|best|worst|greatest)\b", s["text"].lower()) else 0) for s in S) / max(1, n) * .55
    sc["comedy"] = sum(1 for s in S if s["f"]["laugh"]) * .5 + len(re.findall(r"\b(bro|dude|lmao|funny|joke|hilarious|laughing)\b", full)) * .2
    sc["debate"] = sum(len(s["f"]["push"]) for s in S) * .5 + (.4 if re.search(r"\b(you're wrong|that's not|let me finish|hold on|come on)\b", full) else 0)
    sc["advice"] = len(re.findall(r"\b(you need to|you gotta|you have to|make sure|the key is|my advice|tip|don't ever|you should|learn to)\b", full)) * .35
    sc["reveal"] = sum(len(s["f"]["reveal"]) for s in S) * .5
    sc["emotional"] = sum(len(s["f"]["emo"]) for s in S) / max(1, n) * .5 + (.3 if re.search(r"\b(passed away|grateful|thankful|proud of|cried|miss (him|her|you))\b", full) else 0)
    sc["interview"] = min(.9, (.3 + qs * .12)) if (S[0]["f"]["q"] and n >= 3) else qs * .1
    sc["emotional"] += len(re.findall(r"\b(surprise|brand new|giveaway|give you|keys to|your car|your new|we got you|dream)\b", full)) * .4
    sc["freestyle"] = len(re.findall(r"\b(bars|freestyle|verse|beat|hook|cypher|rapped)\b", full)) * .35
    ranked = sorted(sc.items(), key=lambda x: -x[1])
    top = ranked[0][1]
    out = [dict(id=k, label=TYPES[k]["label"], score=round(v, 2)) for k, v in ranked[:4]]
    best = ranked[0][0] if top >= .25 else "hot_take"
    conf = 0 if top < .25 else clamp((top - ranked[1][1]) / (top + .01) * .6 + min(top, 1) * .4)
    return best, out, round(conf, 2)


# ------------------------------------------------------------------ window scoring
def weights_for(typ, profile, custom):
    w = dict(BASE_W)
    mod = dict(TYPES[typ]["mod"])
    for k, v in PROFILES.get(profile, {}).items():
        mod[k] = mod.get(k, 1) * v
    for k, v in (custom or {}).items():
        if k in w:
            mod[k] = mod.get(k, 1) * float(v)
    return {k: w[k] * mod.get(k, 1.0) for k in w}


def score_window(S, i0, i1, fps, typ, W8, band, goal=None):
    seg = S[i0:i1 + 1]
    dur = (seg[-1]["b"] - seg[0]["a"]) / fps
    boost = lambda s: s["hook"] + (.25 if goal and goal in s["tags"] else 0)
    hook = max(clamp(boost(s)) for s in seg[:2])
    if TYPES[typ]["teaser"] and len(seg) >= 3:
        hook = max(hook, .75 * max(s["pay"] for s in seg[len(seg) // 2:]))
    n = len(seg)
    first2 = max(1, round(n * .67))
    tp = max(s["tens"] for s in seg[:first2])
    rp = max(s["pay"] for s in seg[max(0, n - max(1, round(n * .35))):])
    arc = .4 * min(1, tp / .5) + .4 * min(1, rp / .5) + .2
    if n < 3: arc *= .6
    if typ == "story" and not any(s["f"]["tens"] for s in seg): arc *= .5
    pay = max(s["pay"] for s in seg[-2:])
    emo = sum(sorted((s["emo"] for s in seg), reverse=True)[:3]) / min(3, n)
    spec = min(1, sum(s["spec"] for s in seg) / n * 2)
    ln = band_fit(dur, band[0], band[1])
    pen = seg[0]["standalone"]
    parts = dict(hook=hook, arc=arc, pay=pay, emo=emo, spec=spec, length=ln)
    tot = sum(W8.values())
    raw = sum(W8[k] * parts[k] for k in parts) / tot * 100
    pen_pts = pen * 20
    score = clamp((raw - pen_pts) / 100) * 100
    return dict(i0=i0, i1=i1, a=seg[0]["a"], b=seg[-1]["b"], dur=round(dur, 1), score=round(score),
                parts={k: round(v * 100) for k, v in parts.items()}, penalty=round(pen_pts))


def find_windows(S, fps, typ, W8, band, goal, top=5, rng=None):
    """Windows start/end on sentence bounds with duration in band (slightly widened). Greedy non-overlap."""
    lo, hi = band
    cand = []
    for i0 in range(len(S)):
        if rng and not (rng[0] <= S[i0]["a"] and S[i0]["b"] <= rng[1]):
            continue
        for i1 in range(i0, len(S)):
            if rng and S[i1]["b"] > rng[1]:
                break
            dur = (S[i1]["b"] - S[i0]["a"]) / fps
            if dur > hi * 1.15:
                break
            if dur < lo * .85:
                continue
            cand.append(score_window(S, i0, i1, fps, typ, W8, band, goal))
    cand.sort(key=lambda c: -c["score"])
    keep = []
    for c in cand:
        if all(min(c["b"], k["b"]) - max(c["a"], k["a"]) < .4 * min(c["b"] - c["a"], k["b"] - k["a"]) for k in keep):
            keep.append(c)
        if len(keep) >= top:
            break
    return keep


# ------------------------------------------------------------------ hook text options
def span_options(s, goal):
    """Verbatim runs of consecutive words, max 7. Returns list of (i0, i1, score)."""
    ws = s["words"]
    n = len(ws)
    toks = [norm(x[0]) for x in ws]
    out = []
    for L in range(min(7, n), 3, -1) if n > 7 else [n]:
        for a in range(0, n - L + 1):
            b = a + L - 1
            sub = toks[a:b + 1]
            sc = 0.0
            sc += sum(.25 for t in sub if t in ABSOL or t in CONFLICT or t in EMO or t in INTENSE)
            sc += .3 if any(re.search(r"\d", ws[j][0]) or toks[j] in MONEY for j in range(a, b + 1)) else 0
            sc += .2 * min(2, sum(1 for j in range(a, b + 1) if j > 0 and ws[j][0][:1].isupper()))
            sc += .35 if ws[b][0].rstrip()[-1:] in "?.!" else (.15 if ws[b][0].rstrip()[-1:] == "," else 0)
            sc += .30 if a == 0 else 0
            sc -= .35 if (b < n - 1 and ws[b][0].rstrip()[-1:] not in ",;:") else 0
            sc -= .5 if sub[0] in NOSTART else 0
            sc -= .3 if sub[-1] in STOP and ws[b][0].rstrip()[-1:] not in "?.!" else 0
            sc += .1 * L / 7
            if goal == "question" and ws[b][0].rstrip().endswith("?"): sc += .3
            out.append((a, b, sc))
    out.sort(key=lambda x: -x[2])
    return out


def checks_for_span(s, a, b):
    """H2/H3 on a span of sentence s (word idx a..b)."""
    ws = s["words"]
    toks = [norm(x[0]) for x in ws]
    issues = []
    if a > 0:
        before = toks[max(0, a - 8):a]
        neg = [t for t in before if t in NEGATION]
        if neg:
            issues.append(("H2", "fail", "Starts after '%s' (drops a negation or condition)" % neg[-1]))
    low_all = " ".join(toks)
    low_span = " ".join(toks[a:b + 1])
    for p in FRAME_PH:
        if p in low_all and p not in low_span:
            issues.append(("H3", "fail", "Drops the framing '%s' (hearsay would read as their own claim)" % p))
            break
    if b < len(ws) - 1:
        after = toks[b + 1:b + 4]
        neg = [t for t in after if t in ("not", "never", "n't", "no")]
        if neg and toks[b] in ("is", "was", "are", "am", "do", "does", "did", "would", "can", "will", "should"):
            issues.append(("H2", "fail", "Cuts off right before '%s'" % neg[0]))
    return issues


def hook_options(S, i0, i1, goal, typ, fps, pos_rng):
    """One best verbatim span per sentence, 8 best overall. Position label tells which mode can use it."""
    n = i1 - i0 + 1
    out = []
    for k in range(i0, i1 + 1):
        s = S[k]
        rel = (k - i0) / max(1, n - 1) if n > 1 else 0
        if s["n"] < 2:
            continue
        opts = span_options(s, goal)
        if not opts:
            continue
        a, b, sc = opts[0]
        issues = checks_for_span(s, a, b)
        # if the top span fails a check, take the next that does not
        for a2, b2, sc2 in opts:
            iss = checks_for_span(s, a2, b2)
            if not iss:
                a, b, sc, issues = a2, b2, sc2, iss
                break
        ws = s["words"][a:b + 1]
        text = " ".join(x[0] for x in ws).strip()
        text = re.sub(r"[,;:]+$", "", text)
        full = (a == 0 and b == s["n"] - 1)
        base = s["hook"] if k - i0 < 3 else max(s["hook"], s["pay"] * .85 if TYPES[typ]["teaser"] else 0)
        base += .25 if goal and goal in s["tags"] else 0
        base += .1 * clamp(sc / 1.2)
        base -= .4 if issues else 0
        where = "opening" if rel <= .25 else ("payoff" if rel >= .6 else "middle")
        out.append(dict(id=k, sent=k, text=text, start=ws[0][1], end=ws[-1][2], words=len(ws),
                        trimmed=not full, tags=s["tags"] or ["quote"], where=where, score=round(clamp(base) * 100),
                        why=s["why"][:3], issues=[dict(id=i, status=st, msg=m) for i, st, m in issues],
                        proper=[p for p in s["f"]["proper"] if p and p.lower() not in STOP],
                        _tens=s["tens"], _rel=rel))
    out.sort(key=lambda o: -o["score"])
    return out


def check_custom(text, S, i0, i1):
    """H1/H4 for a user-typed hook: content words must exist in the clip; sensitive words need a verbatim match."""
    clip = " ".join(norm(x[0]) for k in range(i0, i1 + 1) for x in S[k]["words"])
    clipset = set(clip.split())
    miss = []
    for t in re.findall(r"[\w'$%]+", text.lower()):
        if t in STOP or len(t) < 3:
            continue
        stem = t.rstrip("s")
        if t not in clipset and stem not in clipset and not any(c.startswith(stem[:5]) for c in clipset if len(stem) >= 5):
            miss.append(t)
    sens = [t for t in re.findall(r"[\w']+", text.lower()) if t in SENSITIVE and t not in clipset]
    res = []
    if sens:
        res.append(dict(id="H4", status="fail", msg="Sensitive word not said in the clip: " + ", ".join(sens)))
    if miss:
        res.append(dict(id="H1", status="warn", msg="Not in the clip's words: " + ", ".join(miss[:6])))
    if not res:
        res.append(dict(id="H1", status="ok", msg="Every word is supported by the clip."))
    if len(text.split()) > 7:
        res.append(dict(id="len", status="warn", msg="%d words. Keep a text hook at 7 or fewer." % len(text.split())))
    return res


# ------------------------------------------------------------------ campaign
def campaign_checks(camp, S, i0, i1, fps, dur_after, t0):
    out = []
    if not camp or not any(camp.get(k) for k in ("min", "max", "blocked", "clients", "ranges", "credit", "hashtags", "disclosure")):
        return out, ""
    mn, mx = camp.get("min"), camp.get("max")
    if mn and dur_after < float(mn):
        out.append(dict(id="len", status="fail", msg="%.0fs is under the brief's minimum of %ss" % (dur_after, mn)))
    if mx and dur_after > float(mx):
        out.append(dict(id="len", status="fail", msg="%.0fs is over the brief's maximum of %ss" % (dur_after, mx)))
    text = " ".join(S[k]["text"].lower() for k in range(i0, i1 + 1))
    bl = [x.strip().lower() for x in re.split(r"[,\n]", camp.get("blocked", "")) if x.strip()]
    hits = []
    for w in bl:
        for k in range(i0, i1 + 1):
            if re.search(r"\b" + re.escape(w) + r"\b", S[k]["text"].lower()):
                hits.append("%s @ %.1fs" % (w, (S[k]["a"] - t0) / fps))
    if hits:
        out.append(dict(id="blocked", status="fail", msg="Blocked words in the clip: " + "; ".join(hits[:8])))
    if camp.get("ranges"):
        okr = False
        a_s, b_s = (S[i0]["a"] - t0) / fps, (S[i1]["b"] - t0) / fps
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", camp["ranges"]):
            if float(m.group(1)) <= a_s and b_s <= float(m.group(2)):
                okr = True
        out.append(dict(id="ranges", status="ok" if okr else "fail",
                        msg="Inside an allowed range" if okr else "Outside the allowed ranges you entered"))
    cl = [x.strip().lower() for x in re.split(r"[,\n]", camp.get("clients", "")) if x.strip()]
    if cl:
        flag = []
        for k in range(i0, i1 + 1):
            toks = [norm(x[0]) for x in S[k]["words"]]
            for ci, t in enumerate(toks):
                if any(t == c.split()[0] for c in cl):
                    near = toks[max(0, ci - 8):ci + 9]
                    bad = [x for x in near if x in NEG_SENT]
                    if bad:
                        flag.append("'%s' near '%s' @ %.1fs" % (bad[0], t, (S[k]["a"] - t0) / fps))
        if flag:
            out.append(dict(id="sentiment", status="warn", msg="Possible negative talk about the client (my inference): " + "; ".join(flag[:4])))
    parts = [camp.get("disclosure", "").strip(), camp.get("credit", "").strip(), camp.get("hashtags", "").strip()]
    tpl = " ".join(p for p in parts if p)
    if tpl:
        out.append(dict(id="H8", status="info", msg="Copy the caption exactly as the brief says (template below)."))
    return out, tpl


# ------------------------------------------------------------------ roles, modes
def question_tail(s, n=5):
    ws = s["words"][-n:]
    return dict(text=" ".join(x[0] for x in ws), start=ws[0][1], end=ws[-1][2])


def teaser_fragment(s, fps, maxs=3.0):
    ws = s["words"]
    best = None
    for L in range(min(9, len(ws)), 1, -1):
        sub = ws[-L:]
        if (sub[-1][2] - sub[0][1]) / fps <= maxs and norm(sub[0][0]) not in NOSTART:
            best = sub
            break
    if not best:
        best = ws[-2:]
    return dict(text=re.sub(r"[,;:]+$", "", " ".join(x[0] for x in best)), start=best[0][1], end=best[-1][2])


def build_roles(S, i0, i1):
    seg = S[i0:i1 + 1]
    n = len(seg)
    tail = seg[max(0, n - max(1, round(n * .4))):]
    pay = max(tail, key=lambda s: s["pay"])
    pay_k = pay["i"]
    hook_k = max(seg[:3], key=lambda s: s["hook"])["i"]
    bridge_k = None
    for s in seg[:3]:
        if s["f"]["q"] and s["i"] != pay_k:
            bridge_k = s["i"]
            break
    if bridge_k is None and seg[0]["standalone"] < .3 and seg[0]["i"] not in (hook_k, pay_k) and n >= 4:
        bridge_k = seg[0]["i"]
    roles = {}
    for s in seg:
        k = s["i"]
        roles[k] = "payoff" if k == pay_k else "hook" if k == hook_k else "bridge" if k == bridge_k else "build"
    return roles, hook_k, bridge_k, pay_k


def pattern_interrupt(S, i0, i1, fps):
    t0 = S[i0]["a"]
    cand = [s for s in S[i0:i1 + 1] if 10 <= (s["a"] - t0) / fps <= 25 and s["i"] < i1]
    if (S[i1]["b"] - t0) / fps < 18 or not cand:
        return None
    return max(cand, key=lambda s: s["emo"] + s["tens"])


def pick_mode_hook(mode, opts, S, i0, i1, hook_k, pay_k, bridge_k):
    if mode == "A":
        pool = [o for o in opts if o["sent"] <= S[i0]["i"] + 2 and o["sent"] >= i0]
    elif mode == "B":
        pool = [o for o in opts if o["sent"] == pay_k or o["where"] == "payoff"]
    elif mode == "C":
        pool = [o for o in opts if o["sent"] != bridge_k and o["sent"] <= i0 + max(2, (i1 - i0) // 3)]
    elif mode == "D":
        pool = [o for o in opts if o["where"] in ("opening", "middle") and o["sent"] != i0]
        pool.sort(key=lambda o: -o["_tens"])
    else:
        pool = [o for o in opts if o["sent"] == i0]
    pool = [o for o in pool if not o["issues"]]
    if mode != "D":
        pool.sort(key=lambda o: -o["score"])
    return pool[0] if pool else None


def make_modes(S, i0, i1, fps, typ, opts, roles, hook_k, bridge_k, pay_k, dur, sig, band):
    T = TYPES[typ]
    pay = S[pay_k]
    dur_all = dur
    out = {}
    tail = int(round(1.0 * fps))
    for m, (name, desc) in MODES.items():
        el, why, seg, add = True, "", [], 0.0
        o = None
        if m != "E":
            o = pick_mode_hook(m, opts, S, i0, i1, hook_k, pay_k, bridge_k)
        in_f, out_f = S[i0]["a"], S[i1]["b"]
        if m == "A":
            if not (dur <= 15 or typ in ("hot_take", "debate", "advice", "freestyle")):
                el, why = False, "Best for one-liners, hot takes and clips under 15s"
            elif not o:
                el, why = False, "No clean line in the first 3 sentences"
            else:
                hs = S[o["sent"]]
                in_f = hs["a"]
                out_f = min(S[i1]["b"], pay["b"] + tail)
                seg = [dict(role="hook", a=in_f, b=hs["b"], dup=False), dict(role="rest", a=hs["b"], b=out_f, dup=False)]
        elif m == "B":
            if not T["teaser"]:
                el, why = False, "Teasers spend the punchline, not allowed for this type"
            elif dur < 20:
                el, why = False, "Under 20s: the whole clip is the hook"
            elif pay["pay"] < .3:
                el, why = False, "No strong payoff line found"
            else:
                fr = teaser_fragment(pay, fps)
                seg = [dict(role="teaser", a=fr["a"] if "a" in fr else fr["start"], b=fr["end"], dup=True, text=fr["text"]),
                       dict(role="rest", a=S[i0]["a"], b=min(S[i1]["b"], pay["b"] + tail), dup=False)]
                out_f = seg[1]["b"]
                add = (fr["end"] - fr["start"]) / fps
        elif m == "C":
            qk = next((s for s in S[i0:i0 + 4] if s["f"]["q"] and s["i"] != pay_k), None)
            if not qk:
                el, why = False, "No question in the opening to bridge from"
            elif S[i0]["standalone"] < .3 and qk["i"] == i0 and typ not in ("interview", "debate"):
                el, why = True, ""
            if qk and el:
                qt = question_tail(qk)
                nxt = S[qk["i"] + 1] if qk["i"] < i1 else qk
                in_f = qt["start"]
                out_f = min(S[i1]["b"], pay["b"] + tail)
                seg = [dict(role="bridge", a=qt["start"], b=qt["end"], dup=False, text=qt["text"]),
                       dict(role="answer", a=nxt["a"], b=out_f, dup=False)]
        elif m == "D":
            third = [s for s in S[i0:i0 + max(2, (i1 - i0 + 1) // 3 + 1)] if s["i"] != i0 and s["tens"] >= .3]
            if typ not in ("story", "emotional", "reveal", "debate", "interview") and not third:
                el, why = False, "No tense line in the first third"
            elif not third:
                el, why = False, "No tense line in the first third"
            else:
                tk = max(third, key=lambda s: s["tens"])
                seg = [dict(role="tension", a=tk["a"], b=tk["b"], dup=True, text=tk["text"]),
                       dict(role="rest", a=S[i0]["a"], b=min(S[i1]["b"], pay["b"] + tail), dup=False)]
                out_f = seg[1]["b"]
                add = (tk["b"] - tk["a"]) / fps
        else:
            seg = [dict(role="rest", a=S[i0]["a"], b=out_f, dup=False)]
        if m != "E" and el and not o and m in ("B", "C", "D"):
            o = pick_mode_hook(m, opts, S, i0, i1, hook_k, pay_k, bridge_k)
        newdur = (out_f - in_f) / fps + add if m not in ("B", "D") else (out_f - S[i0]["a"]) / fps + add
        fit = T["prior"].get(m, .3) if m != "E" else .15
        fit *= (.5 + .5 * clamp(sig))
        if m == "A" and dur <= 15: fit = max(fit, .9)
        if m != "E" and el and not o:
            el, why = False, "No hook text without a honesty-check problem"
        seg = [x for x in seg if x["b"] - x["a"] >= 2]   # a piece with no length would be an empty cut
        if el and not seg:
            el, why = False, "Nothing left to play in this order"
        out[m] = dict(id=m, name=name, desc=desc, eligible=el, why=why, fit=round(fit if el else 0, 2),
                      hook=o["id"] if o else None, segments=seg, new_dur=round(newdur, 1),
                      trim_in=in_f if m != "B" and m != "D" else S[i0]["a"], trim_out=out_f,
                      dup=any(x.get("dup") for x in seg))
    return out


def markers_for(S, i0, i1, fps, roles, mode, hook_text, inter):
    col = dict(hook="Red", bridge="Yellow", build="Blue", payoff="Green")
    mk = []
    # first sentence of each role run
    prev = None
    for k in range(i0, i1 + 1):
        r = roles[k]
        if r != prev and r in col:
            mk.append(dict(frame=S[k]["a"], color=col[r], name=r.capitalize(), note=S[k]["text"][:140], dur=1))
        prev = r
    for x in mk:
        if x["name"] == "Hook" and hook_text:
            x["note"] = "Text hook: " + hook_text + " | line: " + x["note"]
    if inter:
        mk.append(dict(frame=inter["a"], color="Pink", name="Pattern interrupt",
                       note="Freeze-frame, zoom, or B-roll here (0.5s). Clips sag between 10s and 25s.", dur=1))
    if mode:
        mk.append(dict(frame=mode["trim_in"], color="Cream", name="Trim in", note="Suggested in-point (mode %s)" % mode["id"], dur=1))
        mk.append(dict(frame=mode["trim_out"], color="Cream", name="Trim out", note="Suggested out-point: ends 1s after the payoff", dur=1))
        for sg in mode["segments"]:
            if sg.get("dup"):
                mk.append(dict(frame=sg["a"], color="Purple", name="Duplicate " + sg["role"],
                               note="Fragment to copy to the start: \"" + sg.get("text", "") + "\" (stays in place too)", dur=max(1, sg["b"] - sg["a"])))
    return mk


def mood_for(S, i0, i1, typ):
    seg = S[i0:i1 + 1]
    c = dict(suspense=0, hype=0, emotional=0, funny=0, reveal=0)
    for s in seg:
        f = s["f"]
        c["suspense"] += len(f["tens"]) * .5 + len(f["conflict"])
        c["hype"] += (1 if f["excl"] else 0) + len(f["intense"]) * .6 + (1 if f["num"] else 0) * .4
        c["emotional"] += len(f["emo"]) * .7
        c["funny"] += (2 if f["laugh"] else 0)
        c["reveal"] += len(f["reveal"]) * 1.2
    prior = dict(comedy="funny", story="suspense", reveal="reveal", emotional="emotional", debate="suspense", freestyle="hype")
    if typ in prior: c[prior[typ]] += 1.5
    k = max(c, key=c.get)
    return k if c[k] >= 1.5 else "neutral"


def keywords(S, i0, i1, skip):
    seen, out = set(), []
    for k in range(i0, i1 + 1):
        f = S[k]["f"]
        for p in f["proper"]:
            p = p.strip(".,?!\"'")
            if p and p.lower() not in seen and p.lower() not in STOP and len(p) > 2:
                seen.add(p.lower()); out.append(p)
        for t in f["emo"] + f["intense"] + f["conflict"] + [norm(x[0]) for x in S[k]["words"] if norm(x[0]) in MONEY or re.search(r"\d", x[0])]:
            if t not in seen and t not in STOP:
                seen.add(t); out.append(t)
    return [x for x in out if x.lower() not in skip][:10]


def proof_list(S, i0, i1):
    out = []
    for k in range(i0, i1 + 1):
        for t in S[k]["f"]["proper"]:
            if t and t not in out:
                out.append(t)
        for x in S[k]["words"]:
            t = x[0].strip(".,?!\"'")
            if re.search(r"\d", t) and t not in out:
                out.append(t)
    return out[:20]


# ------------------------------------------------------------------ main
def run(data, p):
    fps = data["fps"]
    t0 = data["start"]
    W = [w for w in data["words"] if w[0].strip()]
    if len(W) < 5:
        return dict(error="Not enough words to build a story. Analyze a clip with speech first.")
    S = feats(segment(W, fps, data.get("cuts", [])), W, fps)
    auto_t, ranked, conf = detect_type(S)
    typ = p.get("type") if p.get("type") in TYPES else auto_t
    goal = p.get("goal") if p.get("goal") in HOOK_TYPES else None
    profile = p.get("profile", "balanced")
    W8 = weights_for(typ, profile, p.get("weights"))
    camp = p.get("campaign") or {}
    band = list(TYPES[typ]["band"])
    camp = dict(camp)
    for k in ("min", "max"):   # "30s" or text typed in the Min/Max box: ignore it instead of crashing
        try:
            v = float(camp.get(k)) if str(camp.get(k) or "").strip() else None
        except (TypeError, ValueError):
            v = None
        if v is None or v <= 0:
            camp.pop(k, None)
        else:
            camp[k] = int(v) if v == int(v) else v
    if camp.get("min") or camp.get("max"):
        mn = camp.get("min")
        mx = camp.get("max")
        lo, hi = band
        # campaign wins where it conflicts with the type band
        if mn: lo = max(mn, lo) if (mx is None or mn <= hi) else mn
        if mx: hi = min(mx, hi) if (mn is None or mx >= lo) else mx
        if lo > hi: lo, hi = (mn or lo), (mx or hi)
        band = [lo, hi]
    rng = p.get("range")
    total = (S[-1]["b"] - S[0]["a"]) / fps
    scope = p.get("scope", "auto")
    windows = []
    if rng:
        sel = [s for s in S if s["a"] >= rng[0] - 2 and s["b"] <= rng[1] + 2]
        if not sel:
            return dict(error="No speech inside that range.")
        windows = [score_window(S, sel[0]["i"], sel[-1]["i"], fps, typ, W8, band, goal)]
    elif scope == "find" or (scope == "auto" and total > band[1] * 1.4):
        windows = find_windows(S, fps, typ, W8, band, goal, top=5)
        if not windows:
            windows = [score_window(S, 0, len(S) - 1, fps, typ, W8, band, goal)]
    else:
        windows = [score_window(S, 0, len(S) - 1, fps, typ, W8, band, goal)]
    med_wps = sorted(s["wps"] for s in S)[len(S) // 2]
    for k, s_ in enumerate(S):   # quotable value per line feeds the hold curve (plan step 8)
        s_["quote"] = round(.9 * flow_hold.quote_value(S, k), 3)
    sig = data.get("audio_sig")
    if sig:   # audio signals (signals plan B2): small per-line bonus; audio.wav time = (frame - timeline start) / fps
        import flow_audio
        t0 = data.get("start", 0)
        for s_ in S:
            s_["aud"] = flow_audio.line_bonus(sig, (s_["a"] - t0) / fps, (s_["b"] - t0) / fps)
    vsig = data.get("vision_sig")
    if vsig:  # vision signals (signals plan B3): pv_src.mp4 has the same time origin as audio.wav
        import flow_vision
        t0 = data.get("start", 0)
        for s_ in S:
            s_["vis"] = flow_vision.line_bonus(vsig, (s_["a"] - t0) / fps, (s_["b"] - t0) / fps)
    tsig = data.get("text_sig")
    if tsig:  # text meaning (signals plan B4): setup <-> payoff links, topic jumps; same time origin
        import flow_text
        t0 = data.get("start", 0)
        for s_ in S:
            s_["txt"] = flow_text.line_bonus(tsig, (s_["a"] - t0) / fps, (s_["b"] - t0) / fps)
    lead = max(0.0, (S[windows[0]["i0"]]["a"] - rng[0]) / fps) if rng else 0.0
    for w in windows:   # whole-clip hold curve per window (docs/PLAN_RETENTION.md steps 1-2)
        w["hold"] = flow_hold.hold(S, w["i0"], w["i1"], fps, med_wps, lead if rng else 0.0)
    wi = min(int(p.get("window", 0)), len(windows) - 1)
    win = windows[wi]
    win["hold"]["start_at"] = flow_hold.best_start(S, win["i0"], win["i1"], fps, min(band[0], 15), med_wps)
    for w in windows:
        w["hold"]["driver"] = flow_hold.driver_line(S, w["i0"], w["i1"], fps)
        w["hold"]["fixes"] = flow_hold.slow_fixes(S, w["i0"], w["i1"], fps, w["hold"], med_wps)   # plan step 4
    drv = win["hold"]["driver"]
    i0, i1 = win["i0"], win["i1"]
    roles, hook_k, bridge_k, pay_k = build_roles(S, i0, i1)
    opts = hook_options(S, i0, i1, goal, typ, fps, None)
    sig = win["score"] / 100
    modes = make_modes(S, i0, i1, fps, typ, opts, roles, hook_k, bridge_k, pay_k, win["dur"], sig, band)
    # recommended mode: highest fit among eligible; honesty downgrade to E
    forced = p.get("mode")
    elig = [m for m in modes.values() if m["eligible"] and m["id"] != "E"]
    rec = max(elig, key=lambda m: m["fit"])["id"] if elig else "E"
    notes = []
    if drv and drv["late"]:
        notes.append("Best line comes at %d%% (%.0f s): \"%s\". Most viewers leave before it. Open on it (Reordered)."
                     % (round(drv["pos"] * 100), drv["at"], drv["text"][:80]))
    chosen = forced if forced in modes and modes[forced]["eligible"] else rec
    if forced in modes and not modes[forced]["eligible"]:
        notes.append("Mode %s isn't possible here: %s. Using %s." % (forced, modes[forced]["why"], rec))
    mode = modes[chosen]
    hook_opt = next((o for o in opts if o["id"] == mode["hook"]), opts[0] if opts else None)
    # custom hook text
    custom = (p.get("custom_hook") or "").strip()
    custom_checks = check_custom(custom, S, i0, i1) if custom else []
    hook_text = custom or (hook_opt["text"] if hook_opt else "")
    # honesty summary
    H = []
    if hook_opt and not custom:
        bad = hook_opt["issues"]
        H.append(dict(id="H1", status="ok", msg="Hook text is spoken word for word at %.1fs." % ((hook_opt["start"] - t0) / fps)))
        for i in bad:
            H.append(dict(id=i["id"], status=i["status"], msg=i["msg"]))
    for c in custom_checks:
        H.append(c)
    H.append(dict(id="H2", status="ok" if not any(x["id"] == "H2" and x["status"] == "fail" for x in H) else "fail",
                  msg="No in or out point removes a nearby negation." if not any(x["id"] == "H2" for x in H) else "See above."))
    H.append(dict(id="H3", status="ok", msg="Hearsay stays framed (checked on hook text)."))
    if mode["dup"]:
        H.append(dict(id="H6", status="ok", msg="Fragment is copied to the front. The original stays in place."))
    if hook_text and (hook_opt and hook_opt.get("proper") or re.search(r"\b[A-Z][a-z]+", custom)):
        H.append(dict(id="H5", status="warn", msg="Confirm the name in the hook matches who is speaking (no speaker labels yet)."))
    pl = proof_list(S, i0, i1)
    if pl:
        H.append(dict(id="H7", status="info", msg="Proofread names and numbers: " + ", ".join(pl)))
    # downgrade
    if any(x["status"] == "fail" and x["id"] in ("H1", "H2", "H3", "H4") for x in H) and chosen != "E" and not custom:
        notes.append("Honesty check failed on the hook for mode %s. Falling back to Chronological." % chosen)
        chosen = "E"
        mode = modes["E"]
    camp_c, tpl = campaign_checks(camp, S, i0, i1, fps, mode["new_dur"], t0)
    prof = [w for k in range(i0, i1 + 1) for w in S[k]["f"]["profanity"]]
    if p.get("flag_language") and prof:
        camp_c.append(dict(id="language", status="info", msg="Strong language: " + ", ".join(sorted(set(prof))) +
                           " (list is not complete; add words to Blocked if the brief bans them)"))
    inter = pattern_interrupt(S, i0, i1, fps)
    mood = mood_for(S, i0, i1, typ)
    ml = MOODS[mood]
    pol = camp.get("music", "none" if camp and any(camp.get(k) for k in ("min", "max", "blocked", "credit")) else "allowed")
    music = dict(mood=mood, label=ml[0], policy=pol)
    if pol == "none":
        music["note"] = "No music (default for paid campaigns). Mood: %s." % ml[0]
    elif pol == "campaign_track_only":
        music["note"] = "Only the campaign's track or the official sound. Centre the strongest ~8s."
    else:
        music["note"] = "%s. YouTube Audio Library mood filters: %s. Duck 15-25 dB under speech, master near -14 LUFS. Idea: %s (commercial tracks risk Content ID)." % (ml[0], ml[1], ml[2])
    gaps = [(S[k]["a"] - S[k - 1]["b"]) / fps for k in range(i0 + 1, i1 + 1)]
    dead = [g for g in gaps if g > .6]
    fx = win["hold"]["fixes"]
    mks = markers_for(S, i0, i1, fps, roles, mode, hook_text, None if fx["interrupts"] else inter)
    mks += flow_hold.fix_markers(fx)
    lines = [dict(i=s["i"], text=s["text"], a=s["a"], b=s["b"], role=roles.get(s["i"], "out"),
                  hook=round(s["hook"] * 100), pay=round(s["pay"] * 100), tags=s["tags"], why=s["why"][:3],
                  standalone=round(s["standalone"] * 100)) for s in S if i0 <= s["i"] <= i1]
    opts_out = [{k: v for k, v in o.items() if not k.startswith("_")} for o in opts[:10]]
    skip = {w.lower() for w in hook_text.split()}
    warn = []
    if S[i0]["standalone"] >= .4:
        warn.append("Opens on '%s' with no antecedent. Use the Question-first mode or earlier in-point." % S[i0]["words"][0][0].strip(".,"))
    if win["dur"] < band[0] * .85 or win["dur"] > band[1] * 1.15:
        warn.append("%.0fs is outside the %d-%ds band for %s." % (win["dur"], band[0], band[1], TYPES[typ]["label"]))
    return dict(
        fps=fps, start=t0, total=round(total, 1),
        vtype=typ, type_auto=auto_t, type_conf=conf, type_ranked=ranked,
        types=[dict(id=k, label=v["label"], band=v["band"], note=v["note"]) for k, v in TYPES.items()],
        hook_types=HOOK_TYPES, modes_info=MODES, goal=goal, profile=profile, weights={k: round(v, 1) for k, v in W8.items()},
        band=band, windows=windows, window=wi, win=win,
        lines=lines, hook_k=hook_k, bridge_k=bridge_k, pay_k=pay_k,
        options=opts_out, custom_checks=custom_checks, hook_text=hook_text,
        modes=modes, rec=rec, mode=chosen, notes=notes, warn=warn,
        checks=H, campaign=camp_c, caption_template=tpl, music=music,
        markers=mks, keywords=keywords(S, i0, i1, skip),
        dead=dict(n=len(dead), secs=round(sum(dead), 1)),
        interrupt=(dict(a=inter["a"], text=inter["text"]) if inter else None),
    )
