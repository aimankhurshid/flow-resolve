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


def adjust(clip, bias, heat=None):
    adj = sum(bias.get(c, 0.0) for c in set(clip.get("tags", []) + clip.get("why", [])))
    adj = max(-1.5, min(1.5, adj))
    if heat is not None:
        adj += 1.5 * (heat - 0.5)
    return round(clip["score"] + adj, 2)


def clip_name(cid, start, title, variant):
    t = re.sub(r"[^\w\s$%&'!?-]", "", title or "").strip()[:30].strip()
    return ("%s %s %s (%s)" % (cid, fmt_t(start).replace(":", "m"), t, VARIANTS.get(variant, "A"))).replace("  ", " ")


def plan_segments(variant, clip, words, cfps, thr=0.35, pad=0.10, tail=0.30, tighten=True):
    """Source-frame segments [(start_frame, end_frame_exclusive)] in PLAY order for one clip variant.
    words = [[text, a_s, b_s]] of the whole video. clip = dict(start, end, setup?, order?)."""
    fr = lambda s: int(round(float(s) * cfps))
    def tight(a, b):
        lo, hi = fr(a), fr(b)
        if not tighten:
            return [(lo, hi)]
        ws = [[w[0], fr(w[1]), fr(w[2])] for w in words if w[2] >= a - 0.05 and w[1] <= b + 0.05]
        pl = FT.plan(ws, cfps, lo, hi, thr=thr, pad=pad, tail=tail)
        return [(x, y) for x, y in pl["keep"]] if pl and pl["keep"] else [(lo, hi)]
    if variant == "reorder":
        order = clip.get("order") or []
        if not order:
            return []
        out = []
        for a, b in order:
            out += [(fr(a), fr(b))]
        return out
    segs = tight(clip["start"], clip["end"])
    if variant == "context":
        st = clip.get("setup")
        if not st:
            return []
        return [(fr(st["start"]), fr(st["end"]))] + segs
    return segs


def build_text(meta, clips, segs, laugh_spans, pause_list, lowconf, scenes, turns, min_pause=1.0):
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
