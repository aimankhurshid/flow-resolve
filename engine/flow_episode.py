"""Find clips, the pure parts: the readable episode pack, review bias, and the cut plan for each clip variant.
No Resolve and no ffmpeg in here, so it is all unit-testable."""
import re
import flow_tighten as FT

VARIANTS = {"spoken": "A", "context": "B", "reorder": "C"}
STATUSES = ("keep", "skip", "fix", "review")


def fmt_t(s):
    s = max(0, int(round(s)))
    return "%d:%02d" % (s // 60, s % 60) if s < 3600 else "%d:%02d:%02d" % (s // 3600, (s % 3600) // 60, s % 60)


def heat_for(heatmap, a, b):
    """Average YouTube 'Most Replayed' value (0-1) inside [a, b], or None."""
    v = [h["value"] for h in (heatmap or []) if h["end_time"] > a and h["start_time"] < b]
    return round(sum(v) / len(v), 2) if v else None


def replay_peaks(heatmap, segs, min_value=.55, top=6, lead=8.0, tail=6.0, min_len=15.0, max_len=45.0):
    """YouTube "Most Replayed" peaks as clips: runs of heatmap bars at or above min_value (local peaks), widened to
    start `lead` s before the peak (the setup) and end `tail` s after it, snapped to whole sentences (segs =
    [[text, a_s, b_s]]), 15-45 s. Best first. The heatmap must belong to this exact video (same timing)."""
    hm = sorted([h for h in (heatmap or []) if h.get("end_time", 0) > h.get("start_time", 0)], key=lambda h: h["start_time"])
    segs = [s for s in segs if str(s[0]).strip()]
    if not hm or not segs:
        return []
    runs, cur = [], None
    for h in hm:
        if h["value"] >= min_value:
            if cur and h["start_time"] <= cur["b"] + .5:
                cur["b"], cur["peak"] = h["end_time"], max(cur["peak"], h["value"])
            else:
                cur = {"a": h["start_time"], "b": h["end_time"], "peak": h["value"]}
                runs.append(cur)
        else:
            cur = None
    out = []
    for r in sorted(runs, key=lambda r: -r["peak"]):
        a, b = max(0.0, r["a"] - lead), r["b"] + tail
        if b - a > max_len:                       # long plateau: centre on it
            mid = (r["a"] + r["b"]) / 2.0
            a, b = mid - max_len / 2.0, mid + max_len / 2.0
        i = max([k for k, x in enumerate(segs) if x[1] <= a + .3] or [0])
        j = min([k for k, x in enumerate(segs) if x[2] >= b - .3] or [len(segs) - 1])
        while segs[j][2] - segs[i][1] < min_len and (i > 0 or j < len(segs) - 1):
            if j < len(segs) - 1:
                j += 1
            if segs[j][2] - segs[i][1] < min_len and i > 0:
                i -= 1
        while segs[j][2] - segs[i][1] > max_len + 5 and j > i + 1:
            j -= 1
        sa, sb = round(segs[i][1], 2), round(segs[j][2], 2)
        if any(min(sb, o["end"]) - max(sa, o["start"]) > .5 * (sb - sa) for o in out):
            continue
        out.append({"start": sa, "end": sb, "dur": round(sb - sa, 1), "peak": round(r["peak"], 2),
                    "peak_at": [round(r["a"], 1), round(r["b"], 1)],
                    "hook": " ".join(x[0] for x in segs[i:j + 1] if x[1] < sa + 4.0)[:140], "last": segs[j][0][:100],
                    "text": " ".join(x[0] for x in segs[i:j + 1])})
        if len(out) >= top:
            break
    return out


def review_bias(records, min_n=3):
    """records: dicts from clip_reviews.jsonl (status, tags, why). Returns {chip: delta in [-1, 1]}. A chip needs a few
    reviews before it moves anything, so one odd choice can't swing the ranking."""
    k, s = {}, {}
    for r in records:
        if r.get("status") not in ("keep", "skip"):
            continue
        for chip in set((r.get("tags") or []) + (r.get("why") or [])):
            (k if r["status"] == "keep" else s)[chip] = (k if r["status"] == "keep" else s).get(chip, 0) + 1
    out = {}
    for chip in set(k) | set(s):
        a, b = k.get(chip, 0), s.get(chip, 0)
        if a + b >= min_n:
            out[chip] = round((a - b) / float(a + b + 2), 2)
    return out


PURE_FILLERS = {"um", "uh", "uhm", "umm", "er", "erm", "hmm", "hm", "ah"}


def filler_spans(words, a, b):
    """Spoken 'um / uh / hmm' inside [a, b] seconds, as (start, end). Suggested to the user, never cut by itself."""
    out = []
    for w in words:
        if w[2] < a or w[1] > b:
            continue
        if re.sub(r"[^a-z]", "", str(w[0]).lower()) in PURE_FILLERS:
            out.append((round(float(w[1]), 2), round(float(w[2]), 2)))
    return out


RULES = [
    "Never cut mid-sentence. Starts and ends land on sentence boundaries, with a little room at the head and tail.",
    "Only keep what is interesting: a hook early, a payoff, no dead stretches. Take boring parts out with \"cuts\" (spans inside the clip), don't pad.",
    "Each clip should work on its own: if it needs a setup line, give a setup.",
]   # the same for every campaign. Campaign-specific rules live in <campaign folder>/rules.md


def taste_notes(records, limit=25, campaign="", campaign_rules=""):
    """What the review log says Aiman wants, for the top of the pack: his standing rules, per-tag keep rates, and the
    latest reasons he typed on Skip / Fix, so every smart pass starts from them."""
    L = ["== WHAT AIMAN WANTS (learned, follow this) =="]
    L += ["- " + r for r in RULES]
    cr = [x.strip().lstrip("-* ").strip() for x in str(campaign_rules or "").splitlines() if x.strip()]
    if cr:
        L.append("- Rules for this campaign%s (from its rules.md):" % ((" (" + campaign + ")") if campaign else ""))
        L += ["    " + x for x in cr]
    bias = review_bias(records)
    if bias:
        good = sorted((v, k) for k, v in bias.items() if v > 0)[::-1][:6]
        bad = sorted((v, k) for k, v in bias.items() if v < 0)[:6]
        if good:
            L.append("- He keeps clips tagged: " + ", ".join("%s (%+.2f)" % (k, v) for v, k in good))
        if bad:
            L.append("- He skips clips tagged: " + ", ".join("%s (%+.2f)" % (k, v) for v, k in bad))
    notes = [r for r in records if r.get("status") in ("skip", "fix") and str(r.get("reason", "")).strip()][-limit:]
    if notes:
        L.append("- His own reasons on clips he rejected or wanted fixed (newest last):")
        for r in notes:
            L.append("    %s: %s" % (r["status"], str(r["reason"]).strip()[:140]))
    return "\n".join(L) + "\n\n"


def adjust(clip, bias, heat=None):
    adj = sum(bias.get(c, 0.0) for c in set(clip.get("tags", []) + clip.get("why", [])))
    adj = max(-1.5, min(1.5, adj))
    if heat is not None:
        adj += 1.5 * (heat - 0.5)
    return round(clip["score"] + adj, 2)


VARIANT_LABEL = {"spoken": "Spoken", "context": "With context", "reorder": "Reordered"}


def clip_name(cid, start, title, variant, video=""):
    """A name you can read in the media pool: video, start time, a short title, which version it is.
    e.g. 'Radio heart show 0m24 - What if I told you you could fire - Spoken'."""
    t = re.sub(r"[^\w\s$%&'!?-]", "", title or "").strip()
    if len(t) > 34:
        t = t[:34].rsplit(" ", 1)[0] if " " in t[:34] else t[:34]
    stem = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", str(video or "")).strip()
    stem = re.sub(r"[^\w\s$%&'!?-]", "", stem).strip()[:28].strip() or cid
    head = ("%s %s" % (stem, fmt_t(start).replace(":", "m"))).strip()
    return " - ".join(x for x in (head, t.strip(), VARIANT_LABEL.get(variant, "Spoken")) if x).replace("  ", " ")


_END = re.compile(r"[.?!\u2026][\"')\]]*$")


def sentence_edges(words):
    """(starts, ends) in seconds. A sentence ends on a word that finishes with . ? ! and the next word starts one."""
    ends, starts = [], ([words[0][1]] if words else [])
    for i, w in enumerate(words):
        if _END.search(str(w[0]).strip()):
            ends.append(w[2])
            if i + 1 < len(words):
                starts.append(words[i + 1][1])
    return starts, ends


def snap(a, b, starts, ends, reach=4.0):
    """Move a clip's edges to whole sentences: start at the sentence the clip starts in, end where the sentence it ends
    in finishes (within `reach` seconds, so a clip never balloons)."""
    a, b = float(a), float(b)
    cs = [s for s in starts if s <= a + 0.25 and a - s <= reach]
    ce = [e for e in ends if e >= b - 0.25 and e - b <= reach]
    return (max(cs) if cs else a), (min(ce) if ce else b)


def pad_bounds(a, b, words, head, tail):
    """Widen [a, b] seconds so a cut never lands inside a word: keep `head` before the first word and `tail` after the
    last one, but never more than half the gap to the neighbouring word (so the previous/next sentence doesn't leak in)."""
    inside = [w for w in words if w[2] >= a - 0.05 and w[1] <= b + 0.05]
    if not inside:
        return max(0.0, a - head), b + tail
    first, last = inside[0], inside[-1]
    prev = [w for w in words if w[2] < first[1] - 0.001 and w is not first]
    nxt = [w for w in words if w[1] > last[2] + 0.001 and w is not last]
    lo = first[1] - head
    if prev:
        lo = max(lo, first[1] - (first[1] - prev[-1][2]) * 0.5)
    hi = last[2] + tail
    if nxt:
        hi = min(hi, last[2] + (nxt[0][1] - last[2]) * 0.5)
    return max(0.0, min(lo, a)), max(hi, b)


PACE = {"relaxed": (1.0, 0.30), "normal": (0.6, 0.22), "fast": (0.4, 0.12)}   # (shortest gap that gets cut, speech kept each side)


def ensure_punct(words, gap=0.5):
    """Some transcripts come out with no punctuation at all (one long lowercase run). Sentence logic needs ends, so when
    punctuation is sparse, mark a sentence end after every word followed by a pause of `gap` seconds or more."""
    if not words:
        return words
    n_end = sum(1 for w in words if _END.search(str(w[0]).strip()))
    if n_end * 60 >= len(words):
        return words
    out = []
    for i, w in enumerate(words):
        t = str(w[0])
        if i + 1 < len(words) and words[i + 1][1] - w[2] >= gap and not _END.search(t.strip()):
            t = t.rstrip() + "."
        out.append([t, w[1], w[2]] + list(w[3:]))
    return out


def plan_segments(variant, clip, words, cfps, thr=0.6, pad=0.22, tail=0.45, head=0.30, tighten=True, pace=None,
                  laughs=None, tail_last=0.8):
    """Source-frame segments [(start_frame, end_frame_exclusive)] in PLAY order for one clip variant.
    words = [[text, a_s, b_s]] of the whole video. clip = dict(start, end, setup?, order?, cuts?).
    Every piece gets breathing room at head and tail (the last piece a longer breath); only dead air of `thr` seconds or
    more is cut and each side of a cut keeps `pad` seconds; a pause of 2 s or more is shortened to a 0.7 s beat, never
    removed; laughs are never cut and a laugh right after a line stays in. laughs = [(start_s, end_s)]."""
    fr = lambda s: int(round(float(s) * cfps))
    if pace in PACE:
        thr, pad = PACE[pace]
    words = ensure_punct(words)
    laughs = [(float(a), float(b)) for a, b in (laughs or [])]
    starts, ends = sentence_edges(words)
    at = {fr(e) for e in ends} if len(ends) * 60 >= len(words) else None
    def lextend(b):
        for s0, e0 in laughs:
            if b - 0.3 <= s0 <= b + 1.5:
                nxt = next((w[1] for w in words if w[1] > b + 0.01), None)
                cap = (nxt - 0.05) if nxt else e0 + 0.3
                return min(max(b, e0 + 0.3), cap, b + 3.0)
        return b
    def padded(a, b, tl=None):
        a, b = snap(a, b, starts, ends)
        a2, b2 = pad_bounds(a, b, words, head, tail if tl is None else tl)
        return fr(a2), fr(max(b2, lextend(b)))
    def tight(a, b, tl=None):
        a, b = snap(a, b, starts, ends)
        lo, hi = padded(a, b, tl)
        if not tighten:
            return [(lo, hi)]
        ws = [[w[0], fr(w[1]), fr(w[2])] for w in words if w[2] >= a - 0.05 and w[1] <= b + 0.05]
        keep = [(fr(x - 0.4), fr(y + 0.4)) for x, y in laughs]
        pl = FT.plan(ws, cfps, lo, hi, thr=thr, pad=pad, tail=tail, head=head, at=at, keep_spans=keep,
                     beat_gap=2.0, beat=0.7)
        if not (pl and pl["keep"]):
            return [(lo, hi)]
        out = [(x, y) for x, y in pl["keep"]]
        out[-1] = (out[-1][0], max(out[-1][1], hi))    # the closing breath / laugh asked for in padded() stays in
        return out
    def join(segs):
        # pieces that run on from each other in the source must not repeat the overlap
        out = []
        for s0, s1 in segs:
            if out and out[-1][0] <= s0 <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], s1))
            else:
                out.append((s0, s1))
        return out
    def pieces(a, b):
        # boring stretches inside the clip (clip["cuts"], source seconds) are taken out; slivers under 1 s are dropped
        cuts = sorted((float(x), float(y)) for x, y in (clip.get("cuts") or []) if float(y) > float(x) and float(x) < b and float(y) > a)
        out, cur = [], a
        for x, y in cuts:
            if x - cur >= 1.0:
                out.append((cur, x))
            cur = max(cur, y)
        if b - cur >= 1.0:
            out.append((cur, b))
        return out or [(a, b)]
    if variant == "reorder":
        order = clip.get("order") or auto_order(clip, words) or []
        if not order:
            return []
        segs = [padded(pa, pb, tail_last if k == len(order) - 1 and m == len(ps) - 1 else None)
                for k, (a, b) in enumerate(order) for ps in [pieces(a, b)] for m, (pa, pb) in enumerate(ps)]
        return join(no_replay(segs, fr(0.3)))
    ps = pieces(clip["start"], clip["end"])
    segs = join([x for k, (a, b) in enumerate(ps) for x in tight(a, b, tail_last if k == len(ps) - 1 else None)])
    if variant == "context":
        st = clip.get("setup")
        if not st:
            return []
        return join([padded(st["start"], st["end"])] + segs)
    return segs


def no_replay(segs, min_len):
    """Out-of-order pieces: the head/tail room of one piece must not replay the edge of a piece already played
    (an opening line moved to the front, then the part right after it). Trims the overlap, drops slivers."""
    out = []
    for x, y in segs:
        for u, v in out:
            if x < v and y > u:
                if x >= u:
                    x = v
                elif y <= v:
                    y = u
        if y - x >= min_len:
            out.append((x, y))
    return out


AUTO_MAX = 35.0      # auto Reordered aims at a Short of this length or less (hot takes do best at 20-35 s)
AUTO_EARLY = .25     # a best line in the first quarter is already the opening: no Reordered needed


def auto_order(clip, words, max_len=AUTO_MAX):
    """Reordered (variant C) without a smart pass (plan step 9): open on the clip's best line (the driver line), then
    the setup that leads to it, then what follows it. The line plays once. The setup starts on a real opener and moves
    later until the whole thing fits max_len. words = [[text, a_s, b_s]]. Returns [[a, b], ...] source seconds or None."""
    import flow_story as FS
    import flow_hold as FH
    F = 100
    a0, b0 = float(clip["start"]), float(clip["end"])
    W = [[w[0], int(round(w[1] * F)), int(round(w[2] * F))] for w in words
         if w[0].strip() and w[1] >= a0 - .05 and w[2] <= b0 + .05]
    if len(W) < 8:
        return None
    S = FS.feats(FS.segment(W, F, []), W, F)
    i0, i1 = 0, len(S) - 1
    drv = FH.driver_line(S, i0, i1, F)
    if not drv or drv["pos"] <= AUTO_EARLY or drv["i"] == i0:
        return None
    d = drv["i"]
    sec = lambda k, e: S[k][e] / float(F)
    e = FH.loop_end(S, d, i1)                       # end on the high point, outros dropped (plan step 11)
    tail = [[sec(d + 1, "a"), sec(e, "b")]] if d < e else []
    have = (sec(d, "b") - sec(d, "a")) + sum(b - a for a, b in tail)
    bs = FH.best_start(S, i0, d - 1, F, min_dur=4.0) if d - 1 > i0 else None
    s0 = bs["i"] if bs else i0
    def opener(k):
        f = S[k].get("f") or {}
        return not (f.get("greet") or f.get("filler") or S[k].get("standalone", 0) >= .45 or S[k]["n"] < 4)
    while s0 < d - 1 and (sec(d - 1, "b") - sec(s0, "a")) + have > max_len:
        s0 += 1
        while s0 < d - 1 and not opener(s0):
            s0 += 1
    order = [[sec(d, "a"), sec(d, "b")]]
    if (sec(d - 1, "b") - sec(s0, "a")) + have <= max_len + 5:
        order.append([sec(s0, "a"), sec(d - 1, "b")])
    return [[round(a, 2), round(b, 2)] for a, b in order + tail]


def build_text(meta, clips, segs, laugh_spans, pause_list, lowconf, scenes, turns, min_pause=1.0, taste=""):
    """The file Claude reads for the smart pass: whole transcript with markers, plus the rule-based shortlist."""
    L = []
    L.append("FLOW EPISODE PACK")
    L.append("file: %s" % meta.get("file"))
    L.append("length: %s" % fmt_t(meta.get("duration", 0)))
    info = meta.get("info") or {}
    for k in ("title", "guests", "url", "description", "notes"):
        if info.get(k):
            L.append("%s: %s" % (k, str(info[k]).strip()))
    if info.get("chapters"):
        L.append("chapters: " + " | ".join("%s %s" % (fmt_t(c["start_time"]), c["title"]) for c in info["chapters"]))
    L.append("")
    if taste:
        L.append(taste.rstrip("\n"))
        L.append("")
    L.append("== RULE-BASED SHORTLIST (a starting point, not the answer) ==")
    for c in clips:
        L.append("%s  %s-%s (%ds)  score %.1f  tags: %s" % (c["id"], fmt_t(c["start"]), fmt_t(c["end"]), c["dur"],
                                                          c.get("adj", c["score"]), ", ".join(c.get("tags", []))))
        L.append("    hook: %s" % c.get("hook", ""))
        L.append("    why: %s" % "; ".join(c.get("why", [])))
        cx = c.get("context")
        if cx:
            s = cx.get("setup")
            L.append("    needs context (%s): %s%s" % (cx["conf"], "; ".join(cx["reasons"]),
                     (" -> setup %s-%s: %s" % (fmt_t(s["start"]), fmt_t(s["end"]), s["text"])) if s else ""))
        if c.get("replay") is not None:
            L.append("    most replayed: %.2f" % c["replay"])
    L.append("")
    L.append("== WHOLE TRANSCRIPT ==")
    L.append("markers: [LAUGH/APPLAUSE] loud stretch with no speech | [PAUSE n s] | [CUT] scene or camera change | "
             "[TURN] speaker change | (?word) whisper was unsure of this word")
    ev = []
    for l in laugh_spans:
        ev.append((l["start"], "[LAUGH/APPLAUSE %.1fs]" % (l["end"] - l["start"])))
    for p in pause_list:
        if p["len"] >= min_pause:
            ev.append((p["at"], "[PAUSE %.1fs]" % p["len"]))
    for s in scenes:
        ev.append((s, "[CUT]"))
    for s in turns:
        ev.append((s, "[TURN]"))
    ev.sort()
    unsure = {}
    for w in lowconf:
        unsure[(round(w[1], 1))] = w[0]
    ei = 0
    for text, a, b in segs:
        while ei < len(ev) and ev[ei][0] < a:
            L.append("      %s %s" % (fmt_t(ev[ei][0]), ev[ei][1]))
            ei += 1
        mark = text
        for t0, w in unsure.items():
            if a - 0.2 <= t0 <= b + 0.2 and w and w in mark:
                mark = mark.replace(w, "(?%s)" % w, 1)
        L.append("[%s] %s" % (fmt_t(a), mark))
    for t0, m in ev[ei:]:
        L.append("      %s %s" % (fmt_t(t0), m))
    return "\n".join(L) + "\n"
