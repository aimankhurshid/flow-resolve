"""FLOW pre-flight: fail-safe checks before export. Pure logic; Resolve objects are passed in.

Status values: pass, fail, warn, unverified, manual (waiting for your tick).
Rule: an automatic check says pass ONLY when it positively found the evidence. Missing evidence or an
exception is never a pass.
"""
import os, re


def norm(s):
    return re.sub(r"\s+", " ", (s or "").lower())


def term_in(term, text):
    t = term.strip().lower()
    if not t:
        return False
    if t.startswith("#"):
        return re.search(r"(?<![\w#])" + re.escape(t) + r"(?![\w])", text) is not None
    return re.search(r"(?<![\w])" + re.escape(t) + r"(?![\w])", text) is not None


def union_len(spans, lo, hi):
    spans = sorted((max(a, lo), min(b, hi)) for a, b in spans if min(b, hi) > max(a, lo))
    tot, cur = 0, None
    for a, b in spans:
        if cur is None or a > cur[1]:
            if cur:
                tot += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    if cur:
        tot += cur[1] - cur[0]
    return tot


def check_text(chk, caption, transcript):
    terms = [x.strip() for x in chk.get("terms", []) if x.strip()]
    if not terms:
        return dict(status="unverified", msg="No words entered for this check.")
    where = chk.get("where", "either")
    anyall = chk.get("mode", "all")
    cap, tr = norm(caption), norm(transcript)
    def hit(txt):
        h = [t for t in terms if term_in(t, txt)]
        return (len(h) >= 1) if anyall == "any" else (len(h) == len(terms)), h
    c_ok, c_h = hit(cap) if cap else (False, [])
    t_ok, t_h = hit(tr) if tr else (False, [])
    miss_c = [t for t in terms if t not in c_h]
    if where == "caption":
        if not cap:
            return dict(status="unverified", msg="Paste your post caption above so I can check it.")
        return dict(status="pass", msg="In the caption: " + ", ".join(c_h)) if c_ok else \
            dict(status="fail", msg="Missing from the caption: " + ", ".join(miss_c))
    if where == "transcript":
        if not tr:
            return dict(status="unverified", msg="No transcript for this timeline. Run Analyze, or tick it yourself.")
        return dict(status="pass", msg="Said in the clip: " + ", ".join(t_h)) if t_ok else \
            dict(status="warn", msg="Not found in the transcript: " + ", ".join(t for t in terms if t not in t_h) + ". Whisper can mishear names. Check by ear and tick.")
    # either: each term may be satisfied by the caption or the transcript
    if not cap and not tr:
        return dict(status="unverified", msg="No caption pasted and no transcript. I can't see either.")
    found = [t for t in terms if t in c_h or t in t_h]
    ok = (len(found) >= 1) if anyall == "any" else (len(found) == len(terms))
    if ok:
        return dict(status="pass", msg="Found: " + ", ".join(found))
    miss = [t for t in terms if t not in found]
    return dict(status="fail" if cap else "warn",
                msg="Not in the caption%s: %s" % (" or the transcript" if tr else "", ", ".join(miss)))


def check_length(camp, dur_s):
    mn, mx = camp.get("min"), camp.get("max")
    try:
        mn = float(mn) if mn not in (None, "") else None
        mx = float(mx) if mx not in (None, "") else None
    except ValueError:
        return dict(status="unverified", msg="Min/max length isn't a number.")
    if mn is None and mx is None:
        return None
    if mn is not None and dur_s < mn:
        return dict(status="fail", msg="%.1f s is under the minimum of %s s." % (dur_s, mn))
    if mx is not None and dur_s > mx:
        return dict(status="fail", msg="%.1f s is over the maximum of %s s." % (dur_s, mx))
    return dict(status="pass", msg="%.1f s is inside %s–%s s." % (dur_s, mn or 0, mx or "∞"))


def check_watermark(items, files, lo, hi):
    """items: list of dict(name, path, start, end, enabled, opacity, track). files: registered watermark file paths."""
    stems = {os.path.splitext(os.path.basename(f))[0].lower() for f in files if f}
    if not stems:
        return dict(status="unverified", msg="No watermark file added for this campaign. Add it in Campaigns, or tick it yourself.")
    found, spans, hidden = [], [], []
    for it in items:
        nm = (it.get("name") or "").lower()
        stem = os.path.splitext(os.path.basename(it.get("path") or it.get("name") or ""))[0].lower()
        if stem in stems or any(s in nm for s in stems):
            if it.get("enabled", True) and (it.get("opacity") is None or float(it["opacity"]) > 0):
                found.append(it); spans.append((it["start"], it["end"]))
            else:
                hidden.append(it)
    total = max(1, hi - lo)
    if not found:
        if hidden:
            return dict(status="fail", msg="Watermark is on the timeline but disabled or at 0% opacity.")
        return dict(status="fail", msg="Watermark clip not found on any video track.")
    cov = union_len(spans, lo, hi) / total
    if cov >= 0.97:
        return dict(status="pass", msg="Watermark covers %d%% of the timeline. I can't see its position or size, so look once." % round(cov * 100))
    return dict(status="warn", msg="Watermark covers only %d%% of the timeline." % round(cov * 100))


def check_music(extra_audio_items, policy):
    if policy not in ("none", "campaign_track_only"):
        return None
    if extra_audio_items:
        return dict(status="warn", msg="%d clip(s) on audio tracks above A1. Is that music?" % len(extra_audio_items))
    return dict(status="pass", msg="Nothing on audio tracks above A1.")


def run(camp, ctx):
    """camp: campaign dict. ctx: dict(dur_s, lo, hi, items, extra_audio, caption, transcript, ticks)."""
    out = []
    def add(id, label, auto, res):
        if res is None:
            return
        out.append(dict(id=id, label=label, auto=auto, **res))
    def safe(fn, *a):
        try:
            return fn(*a)
        except Exception as e:  # fail-safe: an error is never a pass
            return dict(status="unverified", msg="Check crashed: %s" % e)
    add("length", "Length", True, safe(check_length, camp, ctx["dur_s"]))
    for c in camp.get("checks", []):
        t = c.get("type")
        if t == "watermark":
            add(c["id"], c.get("label") or "Watermark", True, safe(check_watermark, ctx["items"], camp.get("watermark", []), ctx["lo"], ctx["hi"]))
        elif t == "text":
            add(c["id"], c.get("label") or "Required words", True, safe(check_text, c, ctx["caption"], ctx["transcript"]))
        elif t == "music":
            add(c["id"], c.get("label") or "No music", True, safe(check_music, ctx["extra_audio"], "none"))
        else:
            ticked = bool(ctx.get("ticks", {}).get(c["id"]))
            add(c["id"], c.get("label") or "Check", False,
                dict(status="pass" if ticked else "manual", msg="You ticked it." if ticked else "Tick it once you've looked."))
    sc = {s: sum(1 for r in out if r["status"] == s) for s in ("pass", "fail", "warn", "unverified", "manual")}
    ready = sc["fail"] == 0 and sc["warn"] == 0 and sc["unverified"] == 0 and sc["manual"] == 0
    return dict(results=out, counts=sc, ready=ready)


def selftest():
    """Negative controls: every check must FAIL when it should, not just pass when it should."""
    T = []
    def t(name, ok):
        T.append(dict(name=name, ok=bool(ok)))
    chk = dict(terms=["#DoubleCoverage", "Expedia"], where="caption", mode="all")
    t("caption with both terms passes", check_text(chk, "Fun clip #DoubleCoverage thanks Expedia", "")["status"] == "pass")
    t("caption missing the hashtag fails", check_text(chk, "Fun clip thanks Expedia", "")["status"] == "fail")
    t("hashtag inside a longer tag does not count", check_text(dict(terms=["#DoubleCoverage"], where="caption"), "#DoubleCoverages", "")["status"] == "fail")
    t("word inside a longer word does not count", check_text(dict(terms=["Expedia"], where="caption"), "expediate this", "")["status"] == "fail")
    t("empty caption is unverified, never a pass", check_text(chk, "", "")["status"] == "unverified")
    t("transcript miss is only a warning", check_text(dict(terms=["Expedia"], where="transcript"), "", "talk about travel")["status"] == "warn")
    t("terms split across caption and transcript pass for either", check_text(dict(terms=["#DC", "car"], where="either", mode="all"), "nice #DC", "a brand new car")["status"] == "pass")
    t("one term missing everywhere fails for either", check_text(dict(terms=["#DC", "plane"], where="either", mode="all"), "nice #DC", "a brand new car")["status"] == "fail")
    t("empty term list is unverified", check_text(dict(terms=[], where="either"), "x", "y")["status"] == "unverified")
    t("under minimum length fails", check_length(dict(min=20, max=60), 12)["status"] == "fail")
    t("over maximum length fails", check_length(dict(min=20, max=60), 75)["status"] == "fail")
    t("inside the length band passes", check_length(dict(min=20, max=60), 30)["status"] == "pass")
    t("no length rule gives no result", check_length({}, 30) is None)
    wm = ["/x/DC_watermark.png"]
    it = lambda **k: dict(dict(name="DC_watermark.png", path="/a/DC_watermark.png", start=0, end=100, enabled=True, opacity=100.0), **k)
    t("watermark present, full length passes", check_watermark([it()], wm, 0, 100)["status"] == "pass")
    t("watermark missing fails", check_watermark([dict(name="clip.mp4", path="/a/clip.mp4", start=0, end=100)], wm, 0, 100)["status"] == "fail")
    t("watermark half length warns", check_watermark([it(end=50)], wm, 0, 100)["status"] == "warn")
    t("watermark at 0% opacity fails", check_watermark([it(opacity=0)], wm, 0, 100)["status"] == "fail")
    t("watermark disabled fails", check_watermark([it(enabled=False)], wm, 0, 100)["status"] == "fail")
    t("no watermark file registered is unverified", check_watermark([it()], [], 0, 100)["status"] == "unverified")
    t("overlapping watermark pieces are not double counted", check_watermark([it(end=50), it(start=25, end=60)], wm, 0, 100)["status"] == "warn")
    t("a check that crashes is never a pass", run(dict(checks=[dict(id="w", type="watermark")], watermark=wm), dict(dur_s=1, lo=0, hi=1, items=[dict(name="DC_watermark.png", start="x", end=None)], extra_audio=[], caption="", transcript=""))["results"][0]["status"] != "pass")
    r = run(dict(checks=[dict(id="m", type="manual", label="Host on screen")]), dict(dur_s=1, lo=0, hi=1, items=[], extra_audio=[], caption="", transcript="", ticks={}))
    t("an untouched manual check blocks ready", r["ready"] is False)
    r = run(dict(checks=[dict(id="m", type="manual", label="Host on screen")]), dict(dur_s=1, lo=0, hi=1, items=[], extra_audio=[], caption="", transcript="", ticks={"m": True}))
    t("a ticked manual check lets ready through", r["ready"] is True)
    return dict(tests=T, passed=sum(1 for x in T if x["ok"]), total=len(T))
