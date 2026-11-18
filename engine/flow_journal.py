"""FLOW clip journal: one record per clip from analyze to posted Short to YouTube results (Aiman 2026-11-18).

Every engine command that changes something writes one line to FlowTools/data/journal/<clip>.jsonl: when, which
command, the small arguments, what came back, and for caption edits the before -> after of each changed line.
Read-only commands (status, previews, suggestions) are not logged. Nothing leaves the computer: Claude reads these
files from disk when asked to learn from results.

Posted Shorts are matched to their clip by what is SAID, not by file name or length, because Aiman finishes most clips
in CapCut (length and name change there): the Short's audio is transcribed and its word triples are looked up in every
FLOW transcript. That also gives the exact source seconds that were posted.
"""
import json
import os
import re
import time

SKIP = {"status", "export_info", "preview", "clip_preview", "pvsource", "episode_info", "preflight", "selftest",
        "effect_suggest", "hook_suggest", "sync_check", "textscan", "journal_match", "journal_results", "refs_pull", "refs_report", "sounds_find"}
QUIET = {"log", "progress", "heartbeat", "beat"}
MATCH_MIN = .45      # share of the Short's word triples found in one transcript to call it a match
MATCH_GAP = .15      # and this far ahead of the next best, or it is "unsure" and the panel asks


def jdir(tools):
    return os.path.join(tools, "data", "journal")


def safe(name):
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", str(name or "misc")).strip()[:80] or "misc"


def small(v, depth=0):
    """Keep what's useful in a log line: short strings, numbers, small lists; big things become their size."""
    if isinstance(v, (int, float, bool)) or v is None:
        return v
    if isinstance(v, str):
        return v if len(v) <= 200 else v[:200] + "…"
    if isinstance(v, (list, tuple)):
        if len(v) <= 12 and depth < 2:
            return [small(x, depth + 1) for x in v]
        return {"n": len(v)}
    if isinstance(v, dict):
        if depth >= 2 or len(v) > 25:
            return {"keys": len(v)}
        return {k: small(x, depth + 1) for k, x in v.items()}
    return str(v)[:80]


def cap_texts(plan):
    out = []
    for c in (plan or {}).get("captions") or []:
        if isinstance(c, dict):
            out.append(str(c.get("text") or " ".join(str(w[0]) for w in c.get("words") or [] if w)))
    return out


def cap_diff(before, after):
    """Line-by-line before -> after for changed captions (by position), plus added / removed counts."""
    ch = [dict(i=i, was=a, now=b) for i, (a, b) in enumerate(zip(before, after)) if a != b]
    return dict(changed=ch[:40], n_changed=len(ch), added=max(0, len(after) - len(before)),
                removed=max(0, len(before) - len(after)))


def _load_index(d):
    try:
        return json.load(open(os.path.join(d, "index.json")))
    except (OSError, ValueError):
        return {"clips": {}, "timelines": {}, "posted": {}}


def _save_index(d, idx):
    tmp = os.path.join(d, "index.json.tmp")
    with open(tmp, "w") as f:
        json.dump(idx, f, indent=1)
    os.replace(tmp, os.path.join(d, "index.json"))


def clip_of(args, events):
    """Which clip a command is about: plan/args key first, then a timeline name, then what came back."""
    for src in [args, (args or {}).get("plan") or {}] + list(events):
        if isinstance(src, dict):
            for k in ("key", "timeline", "name", "tl"):
                if src.get(k) and isinstance(src[k], str):
                    return src[k], k
    return None, None


def record(tools, cmd, args, events, dur, ok=True, now=None):
    """Append one journal line for a finished command. Never raises: the journal must not break a real job."""
    if cmd in SKIP:
        return None
    try:
        d = jdir(tools)
        os.makedirs(d, exist_ok=True)
        args = args if isinstance(args, dict) else {}
        evs = [e for e in events if isinstance(e, dict) and e.get("type") not in QUIET]
        who, kind = clip_of(args, evs)
        idx = _load_index(d)
        key = who if kind == "key" else idx["timelines"].get(who, who)
        ln = dict(t=now or time.strftime("%Y-%m-%d %H:%M:%S"), cmd=cmd, ok=ok, secs=round(dur, 1),
                  args={k: small(v) for k, v in args.items() if k != "plan"},
                  out=[small(e) for e in evs][-6:])
        if isinstance(args.get("plan"), dict):
            before = idx["clips"].get(key, {}).get("caps")
            after = cap_texts(args["plan"])
            if before is not None:
                ln["captions"] = cap_diff(before, after)
            idx["clips"].setdefault(key, {})["caps"] = after
        c = idx["clips"].setdefault(key, {})
        c["last"] = ln["t"]
        for e in evs:   # remember every timeline name / export file that belongs to this clip
            for k in ("timeline", "name"):
                v = e.get(k)
                if isinstance(v, str) and v and kind == "key":
                    idx["timelines"][v] = key
                    c.setdefault("timelines", [])
                    if v not in c["timelines"]:
                        c["timelines"].append(v)
            if e.get("type") == "exported" and e.get("path"):
                c.setdefault("exports", []).append(dict(t=ln["t"], path=e["path"], size=e.get("size")))
        if kind != "key" and who:
            idx["timelines"].setdefault(who, key)
        with open(os.path.join(d, safe(key) + ".jsonl"), "a") as f:
            f.write(json.dumps(ln) + "\n")
        _save_index(d, idx)
        return key
    except Exception:
        return None


# ---------------------------------------------------------------- posted Short -> clip, by what is said
def _toks(text):
    return [w for w in re.sub(r"[^a-z0-9' ]+", " ", str(text).lower()).split() if w]


def triples(toks):
    return {tuple(toks[i:i + 3]) for i in range(len(toks) - 2)}


def match_words(posted_text, candidates):
    """candidates: [(id, [[word, start_s, end_s], ...])]. Returns ranked [{id, score, a, b}], a/b = source seconds
    of the first and last matched triple (the cut that was posted)."""
    pt = _toks(posted_text)
    want = triples(pt)
    if not want:
        return []
    out = []
    for cid, words in candidates:
        tk = [(_toks(w[0]) or [""])[0] for w in words]
        pos = {}
        for i in range(len(tk) - 2):
            pos.setdefault(tuple(tk[i:i + 3]), []).append(i)
        hit = [t for t in want if t in pos]
        if not hit:
            continue
        idxs = sorted(i for t in hit for i in pos[t][:1])
        a, b = words[idxs[0]][1], words[min(len(words) - 1, idxs[-1] + 2)][2]
        out.append(dict(id=cid, score=round(len(hit) / len(want), 3), a=a, b=b))
    out.sort(key=lambda m: -m["score"])
    # copies of one clip (v1, v2, a duplicated timeline) have the same transcript: one family, not a tie
    fam = []
    for m in out:
        same = next((f for f in fam if f["score"] == m["score"] and abs(f["a"] - m["a"]) < .5 and abs(f["b"] - m["b"]) < .5), None)
        if same:
            same.setdefault("copies", []).append(m["id"])
        else:
            fam.append(m)
    return fam


def verdict(ranked, idx=None):
    """sure / unsure / none. Close candidates are usually two cuts of one moment (Spoken vs With context): the one
    that FLOW exported wins; if none or both were exported, it stays unsure and Aiman picks. May reorder ranked."""
    if not ranked or ranked[0]["score"] < MATCH_MIN:
        return "none"
    close = [m for m in ranked if ranked[0]["score"] - m["score"] < MATCH_GAP]
    if len(close) == 1:
        return "sure"
    clips = (idx or {}).get("clips", {})
    exp = [m for m in close if any(clips.get(c.split(":", 1)[1], {}).get("exports")
                                   for c in [m["id"]] + m.get("copies", []))]
    if len(exp) == 1:
        ranked.remove(exp[0])
        ranked.insert(0, exp[0])
        return "sure"
    return "unsure"


def cache_candidates(tools):
    """Every FLOW transcript on disk: built clips (cache/<key>/words.json, frames) and whole sources
    (cache/m_*/transcript.json, seconds). All returned in seconds; clips before sources so a clip wins a tie."""
    cdir = os.path.join(tools, "cache")
    clips, srcs = [], []
    for k in sorted(os.listdir(cdir)) if os.path.isdir(cdir) else []:
        try:
            wf, tf = os.path.join(cdir, k, "words.json"), os.path.join(cdir, k, "transcript.json")
            if os.path.exists(wf):
                d = json.load(open(wf))
                fps, s0 = float(d.get("fps") or 30), d.get("start", 0)
                clips.append(("clip:" + k, [[w[0], (w[1] - s0) / fps, (w[2] - s0) / fps] for w in d["words"]]))
            elif os.path.exists(tf):
                d = json.load(open(tf))
                srcs.append(("source:" + k, [[w[0], w[1], w[2]] for w in d["words"] if len(w) >= 3],
                             ))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return clips + srcs


def save_posted(tools, yt_id, ranked, how, info=None):
    d = jdir(tools)
    os.makedirs(d, exist_ok=True)
    idx = _load_index(d)
    best = ranked[0] if ranked else None
    rec = dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), yt=yt_id, how=how, match=best, others=ranked[1:3],
               info=info or {})
    idx["posted"][yt_id] = rec
    if best and how in ("sure", "confirmed"):
        key = best["id"].split(":", 1)[1]
        for k2 in [key] + [c.split(":", 1)[1] for c in best.get("copies", [])]:
            idx["clips"].setdefault(k2, {}).setdefault("posted", [])
            if yt_id not in idx["clips"][k2]["posted"]:
                idx["clips"][k2]["posted"].append(yt_id)
        with open(os.path.join(d, safe(key) + ".jsonl"), "a") as f:
            f.write(json.dumps(dict(t=rec["t"], cmd="posted", yt=yt_id, how=how, src=[best["a"], best["b"]],
                                    score=best["score"], info=small(info or {}))) + "\n")
    _save_index(d, idx)
    return rec


def save_results(tools, yt_id, stats):
    """YouTube numbers for a posted Short (pulled by Claude through Chrome): appended to its clip's journal."""
    d = jdir(tools)
    os.makedirs(d, exist_ok=True)
    idx = _load_index(d)
    p = idx["posted"].get(yt_id) or {}
    key = (p.get("match") or {}).get("id", "misc:unmatched").split(":", 1)[1] if p.get("how") in ("sure", "confirmed") \
        else "unmatched"
    ln = dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), cmd="results", yt=yt_id, stats=small(stats))
    with open(os.path.join(d, safe(key) + ".jsonl"), "a") as f:
        f.write(json.dumps(ln) + "\n")
    return key
