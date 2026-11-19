"""A campaign's rules.md, universal. Lines like `key: value` are rules FLOW can check; every other line is a note that
goes to the smart pass as plain text. Nothing here knows any brand: all values come from the user's file.

  hashtags:    #RebelAudio #Another        required hashtags
  mentions:    @brandhandle                required @mentions
  description: One sentence the post must contain verbatim.
  disclosure:  #ad                         must appear near the top of the post text
  duration:    15-60                       seconds, min-max (either side optional: 15- or -60)
  logo:        yes                         reminder only, FLOW can't see the picture
"""
import re

KEYS = ("hashtags", "mentions", "description", "disclosure", "duration", "logo")
IG_HASHTAG_CAP = 5     # Instagram caps a caption at 5 hashtags (announced Dec 2025)


def parse(text):
    r = {"hashtags": [], "mentions": [], "description": "", "disclosure": "", "min_s": None, "max_s": None, "logo": False,
         "notes": [], "structured": False}
    for ln in str(text or "").splitlines():
        raw = ln.strip().lstrip("-*• ").strip()
        if not raw:
            continue
        m = re.match(r"^([A-Za-z]+)\s*:\s*(.*)$", raw)
        if not m or m.group(1).lower() not in KEYS:
            r["notes"].append(raw)
            continue
        k, v = m.group(1).lower(), m.group(2).strip()
        r["structured"] = True
        if k == "hashtags":
            r["hashtags"] += [("#" + t.lstrip("#")) for t in re.split(r"[\s,]+", v) if t.strip("#")]
        elif k == "mentions":
            r["mentions"] += [("@" + t.lstrip("@")) for t in re.split(r"[\s,]+", v) if t.strip("@")]
        elif k == "description":
            r["description"] = v
        elif k == "disclosure":
            r["disclosure"] = v
        elif k == "logo":
            r["logo"] = v.lower() in ("yes", "true", "required", "1", "y")
        elif k == "duration":
            d = re.match(r"^\s*(\d+(?:\.\d+)?)?\s*[-–to]*\s*(\d+(?:\.\d+)?)?\s*(?:s|sec|seconds)?\s*$", v)
            if d:
                if d.group(1):
                    r["min_s"] = float(d.group(1))
                if d.group(2) and (d.group(2) != d.group(1) or "-" in v):
                    r["max_s"] = float(d.group(2))
    return r


def post_text(rules, title=""):
    """The text to paste with the clip: disclosure first (it must be near the top), then the description, then tags."""
    parts = []
    if rules.get("disclosure"):
        parts.append(rules["disclosure"])
    if rules.get("description"):
        parts.append(rules["description"])
    tags = " ".join(rules.get("hashtags", []) + rules.get("mentions", []))
    if tags:
        parts.append(tags)
    return "\n".join(parts)


def preflight(rules, text, dur=None, logo_on=None):
    """Tiered check. block = the campaign brief would reject it; warn = worth a look. Returns [{tier, msg}]."""
    out = []
    low = (text or "").lower()
    for h in rules.get("hashtags", []):
        if h.lower() not in low:
            out.append({"tier": "block", "msg": "Missing hashtag " + h})
    for m in rules.get("mentions", []):
        if m.lower() not in low:
            out.append({"tier": "block", "msg": "Missing mention " + m})
    d = rules.get("description")
    if d and re.sub(r"\s+", " ", d.lower()).strip() not in re.sub(r"\s+", " ", low):
        out.append({"tier": "block", "msg": "Description sentence is not in the post text"})
    dis = rules.get("disclosure")
    if dis:
        i = low.find(dis.lower())
        if i < 0 or i > 150:
            out.append({"tier": "block", "msg": "Disclosure (%s) must be near the top of the post text" % dis})
    if dur is not None:
        if rules.get("min_s") is not None and dur < rules["min_s"]:
            out.append({"tier": "block", "msg": "Too short: %.0f s (campaign minimum %.0f s)" % (dur, rules["min_s"])})
        if rules.get("max_s") is not None and dur > rules["max_s"]:
            out.append({"tier": "block", "msg": "Too long: %.0f s (campaign maximum %.0f s)" % (dur, rules["max_s"])})
    if len(re.findall(r"#\w+", text or "")) > IG_HASHTAG_CAP:
        out.append({"tier": "warn", "msg": "More than %d hashtags: Instagram caps captions at %d" % (IG_HASHTAG_CAP, IG_HASHTAG_CAP)})
    if rules.get("logo") and logo_on is False:   # logo_on: the timeline was read (E2E P2-7: warned with V5 watermark on)
        out.append({"tier": "warn", "msg": "The campaign wants a logo and there's no watermark on the timeline: press Add watermark"})
    elif rules.get("logo") and logo_on is None:
        out.append({"tier": "warn", "msg": "The campaign wants a logo: add it in your editor (FLOW can't check the picture)"})
    return out
