"""FLOW text scan: find where the footage already has text (burned-in captions, lower thirds) so FLOW's captions
don't land on top of it. Pure python on small gray frames. A heuristic: text rows have many strong, close
horizontal edges and keep them from frame to frame."""

EDGE = 48        # gray-level jump that counts as an edge
DENSE = 0.11     # share of a row's pixels that are edges before it looks like text
KEEP = 0.55      # share of the sampled frames a band must look like text in


def row_scores(frame, w, h):
    out = []
    for y in range(h):
        r = frame[y * w:(y + 1) * w]
        n = 0
        for x in range(w - 1):
            if abs(r[x] - r[x + 1]) > EDGE:
                n += 1
        out.append(n / float(w))
    return out


def find_text(frames, w, h, nbands=40):
    """frames: list of gray byte strings (w*h). Returns list of dict(lo, hi, score): vertical spans as fractions
    from the BOTTOM of the frame (0 bottom, 1 top)."""
    if not frames:
        return []
    per = [row_scores(f, w, h) for f in frames]
    bh = max(1, h // nbands)
    bands = []
    for b in range(0, h - bh + 1, bh):
        hits, tot = 0, 0.0
        for rs in per:
            sc = sum(rs[b:b + bh]) / bh
            tot += sc
            if sc >= DENSE:
                hits += 1
        bands.append((b, hits / float(len(frames)), tot / len(frames)))
    spans, cur = [], None
    for b, keep, sc in bands:
        if keep >= KEEP:
            if cur and b - cur[1] <= bh:
                cur[1] = b + bh
                cur[2] = max(cur[2], sc)
            else:
                cur = [b, b + bh, sc]
                spans.append(cur)
    return [dict(lo=round(1 - hi / float(h), 3), hi=round(1 - lo / float(h), 3), score=round(sc, 3)) for lo, hi, sc in spans]


def pick_clear(text, default=0.32, half=0.075, lo=0.18, hi=0.72, step=0.01):
    """Closest caption height to `default` whose caption box (centre +- half) touches no text span.
    None when the whole range is busy."""
    def free(y):
        return all(y + half < t["lo"] or y - half > t["hi"] for t in text)
    best = None
    y = lo
    while y <= hi + 1e-9:
        if free(y) and (best is None or abs(y - default) < abs(best - default)):
            best = y
        y += step
    return None if best is None else round(best, 3)


def analyze(frames, w, h, default=0.32):
    text = find_text(frames, w, h)
    y = pick_clear(text, default)
    return dict(text=text, y=y, moved=(y is not None and abs(y - default) > 0.005), busy=(y is None and bool(text)))
