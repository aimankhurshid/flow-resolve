"""FLOW Tighten: plan silence cuts from word timings (+ optional audio silence intervals). Pure python."""
import re


def silent_intervals(stderr_text, t0, fps):
    """Parse ffmpeg silencedetect output into record-frame intervals."""
    out, cur = [], None
    for line in stderr_text.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            cur = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: (-?[\d.]+)", line)
        if m and cur is not None:
            out.append((t0 + int(round(cur * fps)), t0 + int(round(float(m.group(1)) * fps))))
            cur = None
    if cur is not None:
        out.append((t0 + int(round(cur * fps)), 10 ** 9))
    return out


def plan(words, fps, lo, hi, thr=0.35, pad=0.10, tail=0.30, silent=None, protect=None, protect_s=0.6, minseg=4, head=None, at=None, keep_spans=None, beat_gap=None, beat=0.7):
    """Return dict(keep=[[a,b],...], cuts=[[a,b],...], removed_frames). Frames are record frames.
    thr: only gaps at least this long are candidates. pad: speech kept on each side of a cut.
    silent: intervals where the audio is really quiet; a cut only happens inside them (keeps laughs, reactions).
    protect: record frame of a line whose lead-in pause is kept up to protect_s (dramatic beat before a payoff)."""
    ws = [w for w in words if w[2] > lo and w[1] < hi]
    if not ws:
        return None
    thr_f, pad_f, tail_f = int(round(thr * fps)), int(round(pad * fps)), int(round(tail * fps))
    head_f = pad_f if head is None else int(round(head * fps))
    cuts = []
    for i in range(len(ws) - 1):
        ga, gb = ws[i][2], ws[i + 1][1]
        if gb - ga < thr_f:
            continue
        if at is not None and ga not in at:
            continue    # only cut where a sentence ends, never in the middle of one
        pf = pad_f
        if beat_gap is not None and gb - ga >= int(round(beat_gap * fps)):
            pf = max(pad_f, int(round(beat * fps / 2.0)))    # a long pause is a beat: shorten it, never remove it
        c0, c1 = ga + pf, gb - pf
        if protect is not None and ga <= protect <= gb + 1:
            c1 = min(c1, gb - int(round(protect_s * fps)))
        if c1 - c0 < 3:
            continue
        if silent is not None:
            cand = []
            for s0, s1 in silent:
                a, b = max(c0, s0), min(c1, s1)
                if b - a >= 3:
                    cand.append([a, b])
        else:
            cand = [[c0, c1]]
        for k0, k1 in (keep_spans or []):
            # never cut into a laugh / reaction: take its span out of this cut
            nxt_ = []
            for x0, x1 in cand:
                if k1 <= x0 or k0 >= x1:
                    nxt_.append([x0, x1])
                    continue
                if k0 > x0:
                    nxt_.append([x0, k0])
                if k1 < x1:
                    nxt_.append([k1, x1])
            cand = nxt_
        cuts += [x for x in cand if x[1] - x[0] >= 3]
    start = max(lo, ws[0][1] - head_f)
    end = min(hi, ws[-1][2] + tail_f)
    keep, cur = [], start
    for a, b in sorted(cuts):
        if a > cur:
            keep.append([cur, a])
        cur = max(cur, b)
    if end > cur:
        keep.append([cur, end])
    keep = [k for k in keep if k[1] - k[0] >= minseg]
    removed = (end - start) - sum(b - a for a, b in keep)
    return dict(keep=keep, cuts=[c for c in cuts], start=start, end=end, removed=removed)


def remap_time(f, keep):
    """Old record frame -> new offset (frames from new timeline start). Frames in a cut snap to the next kept frame."""
    acc = 0
    for a, b in keep:
        if f < a:
            return acc
        if f <= b:
            return acc + (f - a)
        acc += b - a
    return acc


def remap_words(words, keep, new_start):
    out = []
    for t, a, b in words:
        if b <= keep[0][0] or a >= keep[-1][1]:
            continue
        # keep only words that sit inside a kept span
        if not any(k0 <= a < k1 or k0 < b <= k1 for k0, k1 in keep):
            continue
        out.append([t, new_start + remap_time(a, keep), new_start + remap_time(b, keep)])
    return out


def remap_words_multi(words, segs, new_start):
    """Words for a reordered timeline. segs = [(a, b), ...] in PLAY order (absolute frames, may repeat a span).
    A word is copied into a segment when its middle lies inside it. Returns words sorted by new time."""
    out = []
    acc = 0
    for a, b in segs:
        for t, wa, wb in words:
            mid = (wa + wb) / 2.0
            if a <= mid < b:
                out.append([t, new_start + acc + (max(wa, a) - a), new_start + acc + (min(wb, b) - a)])
        acc += b - a
    out.sort(key=lambda w: w[1])
    return out
