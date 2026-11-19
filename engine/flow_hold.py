"""FLOW hold curve: how many viewers a clip keeps at each second, scored over the WHOLE clip, not its best lines.

Pure python, no dependencies. Input = sentences from flow_story.feats (each has a/b frames, n, wps, hook, pay, emo,
spec, tens, standalone, f{filler, greet, laugh, ...}). Output = predicted curve (percent left per second), kept at 3 s
and 10 s, average percent viewed, the weak spots (from-to seconds + why) and the biggest drop.

Why (Aiman's channel, 14 Shorts pulled 2026-11-18): the first 0-3 s mostly hold, then weak clips fall off a cliff at
4-10 s and slide to 11-16% by the end; the best clip drops to about 80% by 10 s and then stays flat near 60%. So the
hazard is split into three zones (swipe 0-3 s, post-hook 3-10 s, body 10 s+) and every second counts.
The rates below are starting guesses shaped on those curves; step 6 of docs/PLAN_RETENTION.md refits them on real
results.
"""
import math

ZONES = ((3, .04, .16), (10, .02, .10), (10 ** 9, .008, .045))   # (until second, base hazard, extra when dull)
CARRY = .8          # a strong line keeps people for a few seconds: interest decays 20% a second after it
WEAK = .35          # a second below this interest is "dull"
WEAK_RUN = 3        # dull seconds in a row before it counts as a weak spot
OPEN_HIT = .03      # extra swipe per second in 0-3 s for each opening problem
LATE = .3           # a first word later than this (s) is a late start
START_GAIN = 5      # "start at X s" only when it keeps this many more points at 10 s
AUD_W = .15         # audio bonus weight (flow_audio.line_bonus -> s["aud"], -1..1); 0 when no audio_sig.json
VIS_W = .1          # vision bonus weight (flow_vision.line_bonus -> s["vis"], -1..1); 0 when no vision_sig.json
TXT_W = .1          # text-meaning bonus weight (flow_text.line_bonus -> s["txt"], -1..1); 0 when no text_sig.json
STRONG = {"never", "always", "nobody", "everyone", "worst", "best", "only", "secret", "truth", "lied", "crazy",
          "insane", "wild", "million", "billion", "thousand", "hundred", "dollars", "percent", "hate", "love",
          "mad", "pays", "money", "broke", "rich", "fired", "quit", "died", "wrong", "stop", "why", "how"}


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def line_value(s, med_wps):
    """How much a sentence gives the viewer (0..1): best of its signals, minus filler / greetings / 'he/that' starts,
    plus a laugh; a line said much slower than this speaker's normal pace drags. s["aud"] (flow_audio, -1..1) adds
    a small audio term: excited voice / laugh / pitch spike up, monotone low energy down."""
    f = s.get("f") or {}
    v = max(s.get("hook", 0), s.get("pay", 0), s.get("emo", 0), s.get("spec", 0), s.get("tens", 0), s.get("quote", 0))
    v -= .15 if f.get("filler") else 0
    v -= .25 if f.get("greet") else 0
    v -= .3 * s.get("standalone", 0)
    v += .2 if f.get("laugh") else 0
    v += AUD_W * s.get("aud", 0)
    v += VIS_W * s.get("vis", 0)
    v += TXT_W * s.get("txt", 0)
    if med_wps and s.get("wps", med_wps) < .6 * med_wps:
        v -= .15
    return _clamp(v)


def _why(s, med_wps):
    if s is None:
        return "dead air"
    f = s.get("f") or {}
    if f.get("greet"):
        return "greeting"
    if f.get("filler"):
        return "filler"
    if med_wps and s.get("wps", med_wps) < .6 * med_wps:
        return "slow"
    if s.get("standalone", 0) >= .45:
        return "needs context"
    return "no new info"


def hold(S, i0, i1, fps, med_wps=None, lead=0.0):
    """lead = seconds of picture before the first word (a clip cut with head room)."""
    seg = S[i0:i1 + 1]
    if not seg:
        return None
    fps = float(fps or 30)
    if med_wps is None:
        w = sorted(s.get("wps", 3.0) for s in S) or [3.0]
        med_wps = w[len(w) // 2]
    t0 = seg[0]["a"]
    dur = max(.1, (seg[-1]["b"] - t0) / fps)
    secs = max(1, int(math.ceil(dur - 1e-6)))
    vals = {id(s): line_value(s, med_wps) for s in seg}
    inter, whys, carry = [], [], 0.0
    for k in range(secs):
        lo, hi = t0 + k * fps, t0 + (k + 1) * fps
        act = [s for s in seg if s["a"] < hi and s["b"] > lo]
        if act:
            best = max(act, key=lambda s: vals[id(s)])
            v = vals[id(best)]
        else:
            best, v = None, .05
        carry = max(v, carry * CARRY)
        inter.append(round(_clamp(.6 * v + .4 * carry), 3))
        whys.append(_why(best, med_wps))
    op = open_check(seg, fps, inter, lead)
    swipe_more = min(.09, OPEN_HIT * len(op["issues"]))   # each opening problem makes more people swipe in 0-3 s
    curve, cur = [100.0], 1.0
    for k, v in enumerate(inter):
        base, extra = next((b, e) for until, b, e in ZONES if k < until)
        cur *= 1 - (base + extra * (1 - v) + (swipe_more if k < 3 else 0))
        curve.append(round(cur * 100, 1))
    at = lambda t: curve[min(len(curve) - 1, t)]
    avg = sum(curve[1:]) / len(curve[1:])
    # weak spots: runs of dull seconds, named by the most common reason
    weak, k = [], 0
    while k < secs:
        if inter[k] < WEAK:
            j = k
            while j + 1 < secs and inter[j + 1] < WEAK:
                j += 1
            if j - k + 1 >= WEAK_RUN:
                rs = whys[k:j + 1]
                weak.append(dict(a=k, b=j + 1, why=max(set(rs), key=rs.count)))
            k = j + 1
        else:
            k += 1
    drops = [(curve[k] - curve[min(len(curve) - 1, k + 3)], k) for k in range(len(curve) - 1)]
    d, dk = max(drops) if drops else (0, 0)
    first = sum(inter[:3]) / len(inter[:3])
    mid = inter[3:10] or inter[-1:]
    body = inter[10:] or inter[-1:]
    end_v = vals[id(seg[-1])]
    return dict(
        dur=round(dur, 1), interest=inter, curve=curve,
        kept3=at(3), kept10=at(10), end=curve[-1], avg_pct=round(avg, 1), score=round(avg),
        parts=dict(first=round(first * 100), middle=round(sum(mid) / len(mid) * 100),
                   body=round(sum(body) / len(body) * 100), ending=round(end_v * 100)),
        weak=weak, drop=dict(at=dk, pts=round(d, 1)), open=op,
    )


def _first_word(s):
    w = (s.get("words") or [[""]])[0][0]
    return w.lower().strip(".,?!\"'")


def open_check(seg, fps, inter, lead=0.0):
    """What the viewer gets in second 0-1 and seconds 3-10. Returns {issues: [...], first: text heard in 0-1 s}.
    Aiman's Shorts hold 0-3 s and then fall off at 4-10 s, so the line after the hook is checked too."""
    import flow_story as FS          # lazy: flow_story imports this module
    first = seg[0]
    f = first.get("f") or {}
    issues = []
    if lead > LATE:
        issues.append("first word at %.1f s" % lead)
    w0 = _first_word(first)
    if f.get("greet"):
        issues.append("opens on a greeting")
    elif f.get("filler") or w0 in FS.NOSTART:
        issues.append("opens on '%s'" % w0)
    elif first.get("standalone", 0) >= .45:
        issues.append("opens on '%s' (needs context)" % w0)
    t1 = first["a"] + fps * max(0.0, 1.0 - lead)
    heard = [w for s in seg for w in s.get("words", []) if w[1] < t1]
    toks = [FS.norm(w[0]) for w in heard]
    strong = any(t in STRONG or t in FS.ABSOL or t in FS.EMO or t in FS.INTENSE or t in FS.MONEY or
                 any(c.isdigit() for c in t) for t in toks) or "?" in " ".join(w[0] for w in heard)
    if not strong:
        issues.append("no strong word in the first second")
    mid = inter[3:10]
    if len(mid) >= 3 and sum(mid) / len(mid) < WEAK:
        issues.append("seconds 3-10 drag")
    return dict(issues=issues, first=" ".join(w[0] for w in heard))


def best_start(S, i0, i1, fps, min_dur=15.0, med_wps=None):
    """Try starting later, on a stronger line in the first half (even mid-thought). Compared on viewers kept at 10 s,
    which doesn't depend on clip length. Returns {at (s from window start), text, kept10, gain} or None."""
    base = hold(S, i0, i1, fps, med_wps)
    if not base:
        return None
    best = None
    for k in range(i0 + 1, min(i1, i0 + max(1, (i1 - i0) // 2)) + 1):
        s = S[k]
        f = s.get("f") or {}
        if f.get("greet") or f.get("filler") or s.get("standalone", 0) >= .45 or s.get("n", 0) < 4 \
                or (s.get("hook", 0) < .3 and line_value(s, med_wps) < .5):   # a real opener, not "Thank you, sir."
            continue
        if (S[i1]["b"] - s["a"]) / float(fps) < min_dur:
            break
        h = hold(S, k, i1, fps, med_wps)
        g = h["kept10"] - base["kept10"]
        if g >= START_GAIN and (best is None or g > best["gain"]):
            best = dict(i=k, at=round((s["a"] - S[i0]["a"]) / float(fps), 1), text=s["text"],
                        kept10=h["kept10"], gain=round(g, 1))
    return best


# ---------------------------------------------------------------- driver line (plan step 8)
GENERIC = {"people", "everyone", "everybody", "nobody", "haters", "money", "success", "life", "most", "being",
           "hate", "attention", "views", "fame", "if", "whatever", "nothing", "everything", "always", "never"}
PUNCH = {"pays", "wins", "works", "kills", "sells", "matters", "sucks", "lies", "beats", "makes", "gets", "hurts",
         "changes", "means", "wins", "loses", "pay", "win", "kill", "sell", "matter", "lie", "beat", "hate", "love"}
PAST = {"said", "told", "was", "were", "went", "had", "did", "came", "got", "asked", "thought"}
TEASE = ("guess what", "you know what", "here's the thing", "here is the thing", "the truth is", "listen")


def quote_value(S, k):
    return _clamp(_quote_raw(S, k))


def _quote_raw(S, k):
    """How quotable sentence k is on its own (0..1): a short general claim with a punchy verb, a number or an absolute,
    told to 'you', not a past-tense story beat or a 'he/that' line. A line that only teases ("... but guess what?")
    gives its value to the next line."""
    import flow_story as FS
    s = S[k]
    toks = [FS.norm(w[0]) for w in s.get("words", [])]
    n = len(toks)
    if not n:
        return 0.0
    low = " ".join(toks)
    f = s.get("f") or {}
    q = 0.0
    q += .25 if 4 <= n <= 14 else (-.2 if n < 4 else 0)
    q += .1 if n <= 9 else 0
    q += .25 if toks[0] in GENERIC else 0
    q += .2 if any(t == "being" or (t.endswith("ing") and len(t) > 4) for t in toks[:3]) else 0
    q += .2 if any(t in PUNCH for t in toks) else 0
    q += .15 if f.get("num") else 0
    q += .15 if (f.get("absol") or f.get("contr")) else 0
    q += .1 if f.get("second") else 0
    q -= .3 * min(1, s.get("standalone", 0) * 2)
    q -= .3 if sum(t in PAST for t in toks) >= 2 else 0
    q -= .2 if f.get("filler") else 0
    if any(p in low for p in TEASE) and s["text"].rstrip().endswith("?"):
        q -= .4
    if k and S[k - 1]["text"].rstrip().endswith("?") and any(p in " ".join(FS.norm(w[0]) for w in S[k - 1].get("words", []))
                                                         for p in TEASE):
        q += .3
    return q


def driver_line(S, i0, i1, fps):
    """The one line the clip is about. Returns {i, text, at (s), pos (0-1 of the clip), score, late} or None.
    late = it comes after the first half, so most viewers leave before they hear it (GW-02: posted the Spoken cut,
    its line came at ~85%, average view 11 s)."""
    seg = range(i0, i1 + 1)
    if not len(seg):
        return None
    best = max(seg, key=lambda k: _quote_raw(S, k))   # unclamped, so two "1.0" lines still rank
    q = quote_value(S, best)
    if q < .45:
        return None
    t0, t1 = S[i0]["a"], S[i1]["b"]
    pos = (S[best]["a"] - t0) / float(max(1, t1 - t0))
    return dict(i=best, text=S[best]["text"], at=round((S[best]["a"] - t0) / float(fps), 1), pos=round(pos, 2),
                score=round(q * 100), late=pos > .5)


# ---------------------------------------------------------------- tangent cuts (plan step 10)
TANGENT = ("i don't know", "i think i might have made that up", "made that up", "you know what i'm saying",
           "you know what i mean", "like, there's", "i'm just saying", "anyway", "where was i", "what was i saying",
           "long story short", "or whatever", "and stuff", "or something", "kind of thing")
CUT_MAX = .45


def _sents_of(words, a0, b0, F=100):
    import flow_story as FS
    W = [[w[0], int(round(w[1] * F)), int(round(w[2] * F))] for w in words
         if w[0].strip() and w[1] >= a0 - .05 and w[2] <= b0 + .05]
    if len(W) < 8:
        return None
    return FS.feats(FS.segment(W, F, []), W, F)


def tangent_cuts(words, clip, protect=None, max_frac=CUT_MAX, F=100):
    """Spans [a, b] (source seconds) to take out of a clip: sentences in a hold-curve slow spot, or that wander
    (tangent / filler phrases, plain acks). Never the first line, the best line (driver), the suggested start line,
    or a line with a protected word; at most max_frac of the clip. words = [[text, a_s, b_s]]."""
    import flow_story as FS
    a0, b0 = float(clip["start"]), float(clip["end"])
    S = _sents_of(words, a0, b0, F)
    if not S or len(S) < 4:
        return []
    i1 = len(S) - 1
    h = hold(S, 0, i1, F)
    drv = driver_line(S, 0, i1, F)
    bs = best_start(S, 0, i1, F, min_dur=8.0)
    keep = {0, i1} | ({drv["i"]} if drv else set()) | ({bs["i"]} if bs else set())
    if drv and drv["i"] + 1 <= i1 and S[drv["i"] + 1]["n"] <= 8:
        keep.add(drv["i"] + 1)                       # a short follow-up to the best line belongs to it
    if drv:   # the setup the best line needs: up to 3 lines back that share a content word with the chain
        content = lambda k: {FS.norm(x[0]) for x in S[k].get("words", [])} - FS.STOP - {""}
        chain, k = content(drv["i"]), drv["i"] - 1
        while k > 0 and drv["i"] - k <= 4 and content(k) & chain:
            keep.add(k)
            chain |= content(k)
            k -= 1
    prot = {p.lower() for p in (protect or [])}
    t0 = S[0]["a"]
    slow = set()
    for w in h["weak"]:
        for k, s in enumerate(S):
            mid = ((s["a"] + s["b"]) / 2.0 - t0) / F
            if w["a"] <= mid < w["b"]:
                slow.add(k)
    cand = []
    for k, s in enumerate(S):
        if k in keep:
            continue
        low = " ".join(FS.norm(x[0]) for x in s.get("words", []))
        if prot and any(p in low for p in prot):
            continue
        tang = any(p in low for p in TANGENT)
        f = s.get("f") or {}
        ack = s["n"] <= 3 and line_value(s, None) < .45 and not f.get("proper")
        story = f.get("q") or f.get("proper")          # a question or a name usually sets something up: not "slow"
        if tang or ack or (k in slow and not story and line_value(s, None) < .45):
            cand.append((k, 1.0 if tang else .8 if k in slow else .6))
    spans = []
    for k, sc in cand:
        if spans and spans[-1][1] == k - 1:
            spans[-1][1] = k
            spans[-1][2] = max(spans[-1][2], sc)
        else:
            spans.append([k, k, sc])
    out = [[S[x]["a"] / float(F), S[y]["b"] / float(F), sc] for x, y, sc in spans]
    total = max(.1, (S[i1]["b"] - t0) / float(F))
    while out and sum(b - a for a, b, _ in out) > max_frac * total:
        out.remove(min(out, key=lambda x: (x[2], -(x[1] - x[0]))))
    return [[round(a, 2), round(b, 2)] for a, b, _ in sorted(out)]


def merge_cuts(*lists, total=None, max_frac=CUT_MAX):
    """Union of cut lists (source seconds); capped at max_frac of total (longest spans dropped last)."""
    spans = sorted([list(x) for L in lists for x in (L or [])])
    out = []
    for a, b in spans:
        if out and a <= out[-1][1] + .05:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    if total:
        while out and sum(b - a for a, b in out) > max_frac * total:
            out.remove(min(out, key=lambda x: x[1] - x[0]))
    return out


# ---------------------------------------------------------------- loop ending (plan step 11)
OUTRO = ("that's right", "that's what he said", "thank you", "thanks", "appreciate", "see you", "peace", "follow",
         "subscribe", "good to meet you", "nice to meet you", "have a good", "take care", "alright", "all right",
         "okay", "yeah", "for sure", "god bless", "that's it")


def is_outro(s):
    import flow_story as FS
    low = " ".join(FS.norm(x[0]) for x in s.get("words", [])).strip(" -")
    return s["n"] <= 8 and (any(low.startswith(p) or low == p for p in OUTRO) or (s["n"] <= 3 and line_value(s, None) < .45))


def loop_end(S, i0, i1):
    """Index of the line to end on: drop trailing outros / acks, then end on the last strong line (a punchline or a
    quotable line) if one is close to the end, so the Short stops on the high point and loops back cleanly."""
    k = i1
    while k > i0 and is_outro(S[k]):
        k -= 1
    strong = lambda j: max(S[j].get("pay", 0), quote_value(S, j)) >= .55
    for j in range(k, max(i0, k - 3) - 1, -1):     # the high point within the last few lines
        if strong(j):
            return j
    return k


def end_trim(words, clip, F=100):
    """New end (source seconds) for a clip after dropping its outro, or None when nothing changes by 1 s or more."""
    S = _sents_of(words, float(clip["start"]), float(clip["end"]), F)
    if not S or len(S) < 3:
        return None
    k = loop_end(S, 0, len(S) - 1)
    end = S[k]["b"] / float(F)
    return round(end, 2) if float(clip["end"]) - end >= 1.0 else None


# ---------------------------------------------------------------- which cut to post (plan step 12)
def hold_for_segments(words, segs, fps, F=100, sig=None, vsig=None, tsig=None):
    """Hold curve of a made cut: the words inside each piece, laid end to end in play order (pieces are source
    frames at fps). sig = the source's audio_sig.json (flow_audio): each line gets its audio bonus from the source
    seconds it was cut from; vsig = vision_sig.json (flow_vision) and tsig = text_sig.json (flow_text), mapped the same
    way. Returns hold() dict or None."""
    out, t, pieces = [], 0.0, []
    for a, b in segs:
        a_s, b_s = a / float(fps), b / float(fps)
        for w in words:
            if w[1] >= a_s - .02 and w[2] <= b_s + .02 and w[0].strip():
                out.append([w[0], t + (w[1] - a_s), t + (w[2] - a_s)])
        pieces.append((t, t + b_s - a_s, a_s))
        t += b_s - a_s
    S = _sents_of(out, 0, t + 1, F)
    terms = []
    if sig:
        import flow_audio
        terms.append(("aud", sig, flow_audio.line_bonus))
    if vsig:
        import flow_vision
        terms.append(("vis", vsig, flow_vision.line_bonus))
    if tsig:
        import flow_text
        terms.append(("txt", tsig, flow_text.line_bonus))
    for key, sg, bonus in (terms if S else []):
        for s in S:   # play time -> source time, piece by piece, weighted by how long the line sits in each
            pa, pb = s["a"] / float(F), s["b"] / float(F)
            tot = acc = 0.0
            for p0, p1, src in pieces:
                lo, hi = max(pa, p0), min(pb, p1)
                if hi > lo:
                    acc += (hi - lo) * bonus(sg, src + lo - p0, src + hi - p0)
                    tot += hi - lo
            if tot:
                s[key] = round(acc / tot, 3)
    return hold(S, 0, len(S) - 1, F) if S else None


def mark_best(items):
    """items: made dicts with id + watch. Sets best=True on the highest watch per clip id (only when 2+ versions)."""
    by = {}
    for m in items:
        if m.get("watch") is not None:
            by.setdefault(m["id"], []).append(m)
    for g in by.values():
        if len(g) > 1:
            top = max(g, key=lambda m: m["watch"])
            for m in g:
                m["best"] = m is top
    return items


# ---------------------------------------------------------------- slow-spot fixes + pattern interrupts (plan step 4)
EVERY = 3.0         # winners on the 6 reference channels change the picture ~3 times per 10 s (rest: 2.2)
GAP_MAX = 3.5       # a stretch longer than this with nothing changing gets an interrupt


def _word_power(w, first):
    """How much a single word can carry an emphasis caption (0..1)."""
    import flow_story as FS
    t = FS.norm(w[0])
    if not t or t in FS.STOP:
        return 0.0
    if t in STRONG or t in PUNCH or t in FS.ABSOL or t in FS.MONEY:
        return 1.0
    if any(c.isdigit() for c in t) or t in FS.NUMWORDS:
        return .9
    if t in FS.EMO or t in FS.INTENSE:
        return .85
    if not first and w[0][:1].isupper() and t not in ("i", "i'm", "i'll", "i've", "i'd"):
        return .7
    return .4 if len(t) >= 6 else .2


def strongest_word(seg, a=None, b=None):
    """(word, frame, power) of the strongest word in these sentences, inside frames [a, b) when given."""
    best = None
    for s in seg:
        for j, w in enumerate(s.get("words", [])):
            if (a is not None and w[1] < a) or (b is not None and w[1] >= b):
                continue
            p = _word_power(w, j == 0)
            if best is None or p > best[2]:
                best = (w[0].strip(".,?!\"'"), w[1], p)
    return best


FILLER_CUT_SHARE = .25      # one filler cut never takes more than this share of the clip


def filler_cut_ok(S, ks, secs, dur):
    """Can this 'filler' stretch be cut? E2E 2026-11-19 (GW-01, 26 s): three full sentences flagged only for their first
    word (Like / Yeah / So) were cut, 8 s = a third of the clip, and they were the setup of the hook. A filler cut is
    only offered while it stays a small share of the clip; otherwise the spot gets an emphasis or a zoom."""
    return secs <= FILLER_CUT_SHARE * max(1.0, dur)


def slow_fixes(S, i0, i1, fps, h=None, med_wps=None):
    """One fix per weak spot, picked by the engine, plus pattern interrupts where nothing changes for > 3.5 s.
    Fix = cut (filler / dead air / greeting / tangent and it's not the first or best line), emph (an emphasis caption on
    the strongest word there, when one is strong enough) or zoom (a punch-in when there is nothing to cut or punch).
    All times are seconds from the window start; frame = source frame for markers.
    Returns {fixes: [...], interrupts: [...], pace: {now, after, target}}."""
    import flow_story as FS
    seg = S[i0:i1 + 1]
    if not seg:
        return dict(fixes=[], interrupts=[], pace=dict(now=0, after=0, target=round(10 / EVERY, 1)))
    fps = float(fps or 30)
    h = h or hold(S, i0, i1, fps, med_wps)
    t0 = seg[0]["a"]
    sec = lambda fr: round((fr - t0) / fps, 1)
    drv = driver_line(S, i0, i1, fps)
    keep = {i0} | ({drv["i"]} if drv else set())
    fixes = []
    for w in h["weak"]:
        lo, hi = t0 + w["a"] * fps, t0 + w["b"] * fps
        ks = [k for k in range(i0, i1 + 1) if lo <= (S[k]["a"] + S[k]["b"]) / 2.0 < hi]
        low = " ".join(FS.norm(x[0]) for k in ks for x in S[k].get("words", []))
        tang = any(p in low for p in TANGENT)
        base = dict(a=w["a"], b=w["b"], why=w["why"])
        if ks and not (set(ks) & keep) and (w["why"] in ("filler", "dead air", "greeting") or tang) \
                and not (w["why"] == "filler" and not tang and not filler_cut_ok(S, ks, (S[ks[-1]]["b"] - S[ks[0]]["a"]) / fps, h["dur"])):
            ca, cb = S[ks[0]]["a"], S[ks[-1]]["b"]
            fixes.append(dict(base, fix="cut", at=sec(ca), to=sec(cb), frame=ca, dur=max(1, cb - ca),
                              label="cut %s-%s s (%s)" % (sec(ca), sec(cb), "tangent" if tang else w["why"])))
            continue
        if w["why"] == "dead air" and not ks:
            fixes.append(dict(base, fix="cut", at=w["a"], to=w["b"], frame=int(lo), dur=max(1, int(hi - lo)),
                              label="cut %d-%d s (dead air)" % (w["a"], w["b"])))
            continue
        sw = strongest_word(seg, lo, hi)
        if sw and sw[2] >= .7:
            fixes.append(dict(base, fix="emph", at=sec(sw[1]), word=sw[0].upper(), frame=sw[1], dur=1,
                              label="punch \"%s\" at %s s" % (sw[0].upper(), sec(sw[1]))))
            continue
        fr = S[ks[0]]["a"] if ks else int(lo)
        fixes.append(dict(base, fix="zoom", at=sec(fr), frame=fr, dur=1, label="zoom in at %s s" % sec(fr)))
    # pattern interrupts: a jump cut, an emphasis caption or a zoom all count as a change on screen
    dur = h["dur"]
    cuts = [(f["at"], f["to"]) for f in fixes if f["fix"] == "cut"]
    changes = sorted({0.0} | {f["to"] if f["fix"] == "cut" else f["at"] for f in fixes})
    gaps = sorted({0.0} | {c for f in fixes for c in ((f["at"], f["to"]) if f["fix"] == "cut" else (f["at"],))})
    starts = [(s["a"], k) for k, s in enumerate(seg)]
    inter, last, n_kind = [], 0.0, 0
    for nxt in gaps[1:] + [dur]:
        if any(ca <= last < cb - .05 for ca, cb in cuts):   # inside a cut: the jump at its end is the change
            last = max(last, nxt)
            continue
        while nxt - last > GAP_MAX and dur - last > GAP_MAX:
            want = last + EVERY
            # snap to a line start within 1 s (a new thought is a natural cut), else to the strongest word there
            near = [(abs(sec(a) - want), a) for a, _ in starts if abs(sec(a) - want) <= 1.0 and last + 1.5 < sec(a) < nxt - .5]
            if near:
                fr = min(near)[1]
            else:
                sw = strongest_word(seg, t0 + (want - 1) * fps, t0 + (want + 1) * fps)
                fr = sw[1] if sw and last + 1.5 < sec(sw[1]) < nxt - .5 else int(t0 + want * fps)
            at = sec(fr)
            kind = ("punch in", "punch out")[n_kind % 2]
            n_kind += 1
            inter.append(dict(at=at, frame=fr, kind=kind, label="%s at %s s" % (kind, at)))
            last = at
        last = max(last, nxt)
    per10 = lambda n: round(n / max(1.0, dur) * 10, 1)
    return dict(fixes=fixes, interrupts=inter,
                pace=dict(now=per10(len(changes) - 1), after=per10(len(changes) - 1 + len(inter)),
                          target=round(10 / EVERY, 1)))


def fix_markers(fx):
    """Timeline markers for slow_fixes() (source frames; story_apply turns them into timeline frames)."""
    out = []
    for f in fx.get("fixes", []):
        if f["fix"] == "cut":
            out.append(dict(frame=f["frame"], color="Red", name="Cut?", dur=f["dur"],
                            note="Slow spot (%s): cut it" % f["why"]))
        elif f["fix"] == "emph":
            out.append(dict(frame=f["frame"], color="Orange", name="Punch: " + f["word"], dur=1,
                            note="Slow spot (%s): emphasis caption, glow + bigger on %s" % (f["why"], f["word"])))
        else:
            out.append(dict(frame=f["frame"], color="Pink", name="Zoom", dur=1,
                            note="Slow spot (%s): punch-in zoom 110-115%% here" % f["why"]))
    for x in fx.get("interrupts", []):
        out.append(dict(frame=x["frame"], color="Pink", name="Interrupt",
                        note="Nothing changes for 3+ s: %s (zoom 110%% / back), B-roll or a sound hit" % x["kind"], dur=1))
    return out


# ---------------------------------------------------------------- captions + hooks use the curve (plan step 5)
# Baseline from the reference library (FlowTools/data/refs/report.md, 125 Shorts on 6 channels, winners = top 25%):
# 2 words per caption, ALL CAPS, caption centre at 0.54 of the height from the top (rest: 0.59), hook text on screen at
# 0 s (71% of winners). FLOW's y runs 0 (bottom) .. 1 (top), so 0.54 from the top = 0.46.
REFS = dict(cap_words=2, upper=True, cap_y=0.46, hook_at=0.0)
PACE_LOW = .85      # words per second below this share of the clip's normal pace = a slow stretch


def curve_marks(words, fps, start=None):
    """The clip's hold curve turned into frame spans, worked out once per clip so every caption can be looked up:
    weak spots, the best line (driver), the punchline (loop end), the normal pace. words = the whole clip's words
    [[text, startFrame, endFrame]]; start = the clip's first frame (default: its first word). None with too little speech."""
    import flow_story as FS
    fps = float(fps or 30)
    W = [[str(w[0]), int(w[1]), int(w[2])] for w in words if str(w[0]).strip()]
    if len(W) < 8:
        return None
    S = FS.feats(FS.segment(W, fps, []), W, fps)
    if not S:
        return None
    i1 = len(S) - 1
    med = sorted(s.get("wps", 3.0) for s in S)[len(S) // 2]
    for k, s_ in enumerate(S):
        s_["quote"] = round(.9 * quote_value(S, k), 3)
    s0 = W[0][1] if start is None else int(start)
    h = hold(S, 0, i1, fps, med, max(0.0, (S[0]["a"] - s0) / fps))
    t0 = S[0]["a"]
    drv = driver_line(S, 0, i1, fps)
    ek = loop_end(S, 0, i1)
    end = (S[ek]["a"], S[ek]["b"]) if ek is not None and line_value(S[ek], med) >= .5 else None
    return dict(fps=fps, start=s0, med=med, kept3=h["kept3"], issues=h["open"]["issues"],
                weak=[(int(t0 + w["a"] * fps), int(t0 + w["b"] * fps), w["why"]) for w in h["weak"]],
                driver=(S[drv["i"]]["a"], S[drv["i"]]["b"], drv["text"]) if drv else None, end=end)


def context_at(marks, words):
    """Where the caption / hook for these words sits on the curve: {at0, slow, punch, pace_low, why[], kept3, issues}.
    at0 = it is on screen in the first second; slow = it overlaps a weak spot; punch = it is on the best line or the
    punchline; pace_low = said slower than the clip's normal pace."""
    if not marks or not words:
        return None
    fps = marks["fps"]
    a, b = int(words[0][1]), max(int(w[2]) for w in words)
    ov = lambda x, y: x < b and y > a
    slow = any(ov(x, y) for x, y, _ in marks["weak"])
    best = bool(marks["driver"] and ov(*marks["driver"][:2]))
    punch = best or bool(marks["end"] and ov(*marks["end"]))
    span = max(1.0 / fps, (b - a) / fps)
    pace_low = len(words) >= 2 and len(words) / span < PACE_LOW * marks["med"]
    at0 = a - marks["start"] <= fps
    why = [x for x, on in (("first second", at0), ("slow spot", slow), ("best line" if best else "punchline", punch),
                           ("slow talk", pace_low)) if on]
    return dict(at0=at0, slow=slow, punch=punch, pace_low=pace_low, why=why, at=round((a - marks["start"]) / fps, 1),
                kept3=marks["kept3"], issues=marks["issues"])


def caption_context(words_all, fps, words, start=None):
    """curve_marks + context_at in one call (one caption)."""
    return context_at(curve_marks(words_all, fps, start), words)


def hook_gain(ctx, texts, secs):
    """Predicted extra viewers at 3 s (points) when this hook text is on screen from 0 s.
    Only a hook that covers the first second helps the swipe decision. Each opening problem it covers adds back the
    swipe it caused (OPEN_HIT a second over 0-3 s): a strong word / number in the text fixes 'no strong word in the
    first second'; any readable text helps a late first word or a weak opener. A hook that takes > 3 s to read gives
    back less."""
    import flow_story as FS
    if not ctx or not ctx.get("at0"):
        return 0.0
    toks = [FS.norm(x) for t in texts for x in str(t).split()]
    strong = any(t in STRONG or t in PUNCH or t in FS.ABSOL or t in FS.MONEY or t in FS.EMO or
                 any(c.isdigit() for c in t) for t in toks)
    fixed = 0
    for iss in ctx.get("issues", []):
        if iss.startswith("no strong word"):
            fixed += 1 if strong else 0
        elif iss.startswith("first word at") or iss.startswith("opens on"):
            fixed += .5
    fixed += .5 if strong else .25          # text on screen at 0 s beats a bare frame even with a clean opener
    read = 1.0 if secs <= 3 else max(.4, 3.0 / secs)
    k3 = float(ctx.get("kept3") or 70)
    return round(k3 * ((1 + OPEN_HIT * fixed * read) ** 3 - 1), 1)
