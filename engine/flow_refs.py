"""FLOW reference library (docs/PLAN_SIGNALS.md B1): other channels' Shorts, what they do, and which ones won.

Nobody else's retention is public, so a Short "won" when it beat its own channel: outlier = views / the channel's
median Short views (account size and luck cancel out a bit). For each Short FLOW keeps a low-quality copy locally
(research only, never re-uploaded) and measures: first spoken words, on-screen hook text and when it appears,
burned captions (words per caption, position, upper case), cuts per 10 s, length, ending.
refs_report compares the winners with the rest. Everything lives in FlowTools/data/refs.
"""
import json
import os
import re
import statistics
import subprocess
import time

YOUNG_H = 72                       # a Short younger than 3 days is left out of the winners report
HOOK_T = (0.5, 1.5, 2.5)          # frames read for the opening (hook text that stays = a hook, not a caption)


def rdir(tools):
    return os.path.join(tools, "data", "refs")


def _toks(s):
    return [w for w in re.sub(r"[^a-z0-9' ]+", " ", str(s).lower()).split() if w]


def frame_times(dur):
    ts = [t for t in HOOK_T if t < dur]
    t = 4.0
    while t < dur - .3:
        ts.append(round(t, 1))
        t += 3.0
    return ts


# ---------------------------------------------------------------- features (pure, tested offline)
def caption_lines(lines, words, t, near=2.5):
    """OCR lines that are burned captions: most of their words are spoken within `near` s of the frame."""
    said = {w for (w, a, b) in words if abs(a - t) <= near for w in _toks(w)}
    out = []
    for ln in lines:
        tk = _toks(ln["text"])
        if tk and sum(x in said for x in tk) / len(tk) >= .6:
            out.append(ln)
    return out


def features(meta, words, frames, cuts, channel_median=None, now=None):
    """meta: yt-dlp json; words: [(word, start_s, end_s)]; frames: [(t, [ocr line dicts])]; cuts: [seconds]."""
    dur = float(meta.get("duration") or (words[-1][2] if words else 0) or 1)
    views = int(meta.get("view_count") or 0)
    ts = meta.get("timestamp") or 0
    age_h = max(1.0, ((now or time.time()) - ts) / 3600.0) if ts else None
    first = [w for w in words if w[1] < 3.0]
    f = dict(
        id=meta.get("id"), title=meta.get("title", ""), channel=meta.get("channel") or meta.get("uploader", ""),
        channel_id=meta.get("channel_id", ""), followers=meta.get("channel_follower_count"),
        dur=round(dur, 1), views=views, likes=meta.get("like_count"), comments=meta.get("comment_count"),
        age_h=round(age_h, 1) if age_h else None, per_hour=round(views / age_h, 1) if age_h else None,
        outlier=round(views / channel_median, 2) if channel_median else None,
        first_word_at=round(words[0][1], 2) if words else None,
        words_3s=len(first), first_line=" ".join(w[0] for w in first)[:120],
        wps=round(len(words) / dur, 2) if words else 0,
        cuts_10s=round(len([c for c in cuts if c > .2]) / dur * 10, 2),
        ends_mid=bool(words) and not words[-1][0].rstrip().endswith((".", "!", "?")),
    )
    f["like_rate"] = round(f["likes"] / views, 4) if views and f["likes"] is not None else None
    # opening text: what stays on screen through 0-3 s (a hook title), even when it is also said out loud
    norm = lambda ln: " ".join(_toks(ln["text"]))
    op = [ls for t, ls in frames if t < 3.0]
    stay = []
    if op:
        first = {norm(ln): ln for ln in op[0] if len(_toks(ln["text"])) >= 2}
        stay = [k for k in first if len(op) == 1 or any(k in {norm(x) for x in ls} for ls in op[1:])]
        if len(op) == 1:   # one frame only: keep what isn't a spoken caption
            caps = {norm(x) for x in caption_lines(op[0], words, frames[0][0])}
            stay = [k for k in stay if k not in caps]
    f["hook_text"] = " / ".join(sorted(stay))[:120]
    f["hook_at_0"] = bool(stay)
    if stay:
        ys = [first[k]["box"][1] for k in stay]
        f["hook_y"] = round(sum(ys) / len(ys), 2)
    static = set(stay)
    # burned captions across the whole Short
    cap_n, cap_words, cap_y, cap_up = 0, [], [], []
    for t, ls in frames:
        for ln in caption_lines(ls, words, t):
            if " ".join(_toks(ln["text"])) in static:
                continue
            cap_n += 1
            tk = ln["text"].split()
            cap_words.append(len(tk))
            cap_y.append(ln["box"][1] + ln["box"][3] / 2)
            letters = [c for c in ln["text"] if c.isalpha()]
            cap_up.append(sum(c.isupper() for c in letters) / max(1, len(letters)))
    f["captions"] = cap_n >= max(1, len(frames) // 3)
    f["cap_words"] = round(statistics.median(cap_words), 1) if cap_words else None
    f["cap_y"] = round(statistics.median(cap_y), 2) if cap_y else None
    f["cap_upper"] = round(statistics.median(cap_up), 2) if cap_up else None
    return f


def report(rows, top=.25):
    """Winners (top share by outlier, or by views per hour when no outlier) vs the rest. Returns dict of
    {feature: {win, rest}} medians / shares plus the winner list."""
    rows = [r for r in rows if not (r.get("age_h") and r["age_h"] < YOUNG_H)]   # too new: views still climbing
    key = "outlier" if sum(r.get("outlier") is not None for r in rows) >= len(rows) / 2 else "per_hour"
    rs = sorted([r for r in rows if r.get(key) is not None], key=lambda r: -r[key])
    if len(rs) < 4:
        return dict(by=key, n=len(rs), note="Need at least 4 Shorts with numbers.", winners=rs, compare={})
    k = max(1, int(round(len(rs) * top)))
    win, rest = rs[:k], rs[k:]
    nums = ["dur", "words_3s", "first_word_at", "wps", "cuts_10s", "cap_words", "cap_y", "cap_upper", "like_rate"]
    bools = ["hook_at_0", "captions", "ends_mid"]
    med = lambda g, c: (round(statistics.median([r[c] for r in g if r.get(c) is not None]), 2)
                        if any(r.get(c) is not None for r in g) else None)
    share = lambda g, c: round(sum(1 for r in g if r.get(c)) / len(g), 2)
    cmp_ = {c: dict(win=med(win, c), rest=med(rest, c)) for c in nums}
    cmp_.update({c: dict(win=share(win, c), rest=share(rest, c)) for c in bools})
    return dict(by=key, n=len(rs), winners=[dict(id=r["id"], title=r["title"], channel=r["channel"], views=r["views"],
                                                  score=r[key], hook_text=r.get("hook_text"),
                                                  first_line=r.get("first_line")) for r in win],
                compare=cmp_)


def report_md(rep):
    L = ["# Reference library report (%s)" % time.strftime("%Y-%m-%d"), "",
         "%d Shorts, winners = top 25%% by %s." % (rep["n"], rep["by"]), ""]
    if rep.get("compare"):
        L += ["| Feature | Winners | Rest |", "|---|---|---|"]
        L += ["| %s | %s | %s |" % (k, v["win"], v["rest"]) for k, v in rep["compare"].items()]
        L += ["", "## Winners"]
        L += ["- %s (%s, %s views, %s): hook \"%s\" / opens \"%s\"" % (w["title"][:70], w["channel"], w["views"],
                                                                          w["score"], w["hook_text"] or "-",
                                                                          w["first_line"] or "-")
              for w in rep["winners"]]
    else:
        L.append(rep.get("note", ""))
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- pulling (needs yt-dlp, ffmpeg, whisper, flow_ocr)
class Tools:
    def __init__(self, ytdlp, ffmpeg, whisper, wmodel, ocr):
        self.ytdlp, self.ffmpeg, self.whisper, self.wmodel, self.ocr = ytdlp, ffmpeg, whisper, wmodel, ocr

    def run(self, cmd, timeout=300):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:   # a stuck helper must not stop a 150-Short pull
            return subprocess.CompletedProcess(cmd, 124, e.stdout or "", "timeout")


def list_channel(T, ch, n):
    """Latest n Shorts of a channel (@handle, URL or channel id) with their view counts (flat, fast)."""
    url = ch if ch.startswith("http") else ("https://www.youtube.com/" + (ch if ch.startswith("@") else "channel/" + ch))
    url = url.rstrip("/") + ("" if url.rstrip("/").endswith("/shorts") else "/shorts")
    r = T.run([T.ytdlp, "--flat-playlist", "-J", "--playlist-end", str(n), url], timeout=120)
    if r.returncode:
        raise RuntimeError("yt-dlp couldn't list %s: %s" % (ch, r.stderr.strip()[-200:]))
    d = json.loads(r.stdout)
    return [dict(id=e["id"], views=e.get("view_count"), title=e.get("title", "")) for e in d.get("entries") or []
            if e.get("id")]


def search(T, query, n):
    r = T.run([T.ytdlp, "--flat-playlist", "-J", "ytsearch%d:%s #shorts" % (n, query)], timeout=120)
    d = json.loads(r.stdout or "{}")
    return [dict(id=e["id"], channel_id=e.get("channel_id")) for e in d.get("entries") or [] if e.get("id")]


def analyze_short(T, tools, yid, channel_median=None):
    d = os.path.join(rdir(tools), yid)
    os.makedirs(d, exist_ok=True)
    fj = os.path.join(d, "feats.json")
    if os.path.exists(fj):           # already measured: only the outlier is refreshed (views move, the video doesn't)
        f = json.load(open(fj))
        if channel_median:
            f["outlier"] = round((f.get("views") or 0) / channel_median, 2)
            json.dump(f, open(fj, "w"))
        return {k: v for k, v in f.items() if k not in ("words", "cuts", "frames")}
    url = "https://www.youtube.com/shorts/" + yid
    r = T.run([T.ytdlp, "-j", "--skip-download", url], timeout=120)
    if r.returncode:
        raise RuntimeError("no metadata for %s" % yid)
    meta = json.loads(r.stdout)
    json.dump({k: meta.get(k) for k in ("id", "title", "description", "duration", "view_count", "like_count",
                                         "comment_count", "channel", "channel_id", "channel_follower_count",
                                         "timestamp", "upload_date", "tags")}, open(os.path.join(d, "meta.json"), "w"))
    vid = os.path.join(d, "low.mp4")
    if not os.path.exists(vid):
        T.run([T.ytdlp, "-q", "-f", "worst[height>=240][ext=mp4]/worst[ext=mp4]/worst", "-o", vid, url], timeout=300)
    words, frames, cuts = [], [], []
    if os.path.exists(vid):
        wav = os.path.join(d, "a.wav")
        T.run([T.ffmpeg, "-v", "error", "-y", "-i", vid, "-ar", "16000", "-ac", "1", wav])
        if os.path.exists(wav):
            T.run([T.whisper, "-m", T.wmodel, "-f", wav, "-l", "en", "-ojf", "-of", os.path.join(d, "w")], timeout=600)
            try:
                for seg in json.load(open(os.path.join(d, "w.json"), encoding="utf-8", errors="replace"))["transcription"]:
                    for tk in seg.get("tokens", []):
                        tx = tk.get("text", "")
                        if tx.startswith("[_") or not tx.strip():
                            continue
                        a, b = tk["offsets"]["from"] / 1000.0, tk["offsets"]["to"] / 1000.0
                        if tx.startswith(" ") or not words:
                            words.append([tx.strip(), a, b])
                        else:
                            words[-1][0] += tx
                            words[-1][2] = b
            except (OSError, ValueError, KeyError):
                pass
            os.remove(wav)
        dur = float(meta.get("duration") or 30)
        fr = os.path.join(d, "frames")
        os.makedirs(fr, exist_ok=True)
        paths = []
        for t in frame_times(dur):
            p = os.path.join(fr, "f%05.1f.jpg" % t)
            if not os.path.exists(p):
                T.run([T.ffmpeg, "-v", "error", "-y", "-ss", str(t), "-i", vid, "-frames:v", "1", "-q:v", "4", p])
            if os.path.exists(p):
                paths.append((t, p))
        if T.ocr and os.path.exists(T.ocr) and paths:
            got = {}
            out = []
            for _, p in paths:          # one frame per call: Vision sometimes hangs, a hang then costs one frame
                r = T.run([T.ocr, p], timeout=20)
                out += (r.stdout or "").splitlines()
            for ln in out:
                try:
                    o = json.loads(ln)
                    got[o["file"]] = o["lines"]
                except ValueError:
                    pass
            frames = [(t, got.get(p, [])) for t, p in paths]
        sc = T.run([T.ffmpeg, "-hide_banner", "-i", vid, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"])
        cuts = [float(m) for m in re.findall(r"pts_time:([\d.]+)", sc.stderr)]
    f = features(meta, words, frames, cuts, channel_median)
    json.dump(dict(f, words=words, cuts=cuts, frames=frames), open(fj, "w"))
    return f


def load_rows(tools):
    rows = []
    d = rdir(tools)
    for k in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        try:
            rows.append({x: y for x, y in json.load(open(os.path.join(d, k, "feats.json"))).items()
                         if x not in ("words", "cuts", "frames")})
        except (OSError, ValueError):
            continue
    return rows
