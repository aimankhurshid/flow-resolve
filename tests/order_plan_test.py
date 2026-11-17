"""Aiman 2026-11-18: a new Story order (reorder → '<clip> ORD<X> v1') started with fresh captions, so his word-strip
edits (styles, glow, colours, text fixes) and placed hooks were lost. The engine maps the clip's saved plan through the
same segments as the words and saves it under the new key; hooks go back on at their new times when the ORD is built."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


hook_cap = {"text": "George Washington.", "start": 137, "end": 159, "w0": 139, "words": [["George", 139, 140], ["Washington.", 142, 159]],
            "style": "Glow Pop Up", "id": 9}
sp = {"key": "clip", "fps": 30, "start": 100, "look": "pack", "y": 0.38, "size": "small", "built": "GW-02 Spoken 56s v1",
      "built_id": "x", "source_id": "y", "hook_lines": [{"track": 3, "start": 1}],
      "captions": [
          {"text": "yo, who", "start": 105, "end": 115, "w0": 106, "words": [["yo,", 106, 110], ["who", 110, 115]], "style": "Inverted Pop Slide", "id": 2},
          {"text": "are YOU", "start": 116, "end": 130, "w0": 117, "words": [["are", 117, 120], ["you", 121, 130]], "style": "FLOW Viral Red",
           "color": "red", "mul": 1.25, "edited": True, "id": 3},
          {"text": "cut me", "start": 160, "end": 175, "w0": 161, "words": [["cut", 161, 165], ["me", 166, 175]], "id": 4},
          {"text": "the end", "start": 200, "end": 220, "w0": 201, "words": [["the", 201, 205], ["end", 206, 220]], "style": "Glow", "id": 5}],
      "hooks": [{"id": "GW hook 10 #4", "timeline": "GW-02 Spoken 56s v1", "preset": 10, "words": [["George", 139, 140], ["Washington.", 142, 159]],
                 "range": [139, 160], "lines": [{"track": 3, "start": 137}], "off": [137], "texts": [], "caps": [hook_cap]}],
      "hook": {"preset": 10, "range": [139, 160], "words": [["George", 139, 140], ["Washington.", 142, 159]], "placed": True}}

# order: teaser copy of the hook span first (dup), then the opening, then the hook span (original), then the end.
# the 'cut me' caption (160-175) is in no segment: dropped
segs = [(136, 160), (104, 131), (136, 160), (199, 221)]
dups = [True, False, False, False]
m = E.order_plan(sp, segs, dups, 1000, "ord")
ok(m["key"] == "ord" and m["start"] == 1000, "new key and start")
for k in ("built", "built_id", "source_id", "hook_lines"):
    ok(k not in m, "%s dropped: it belongs to the old build" % k)
ok(m["look"] == "pack" and m["y"] == 0.38 and m["size"] == "small", "look / height / size kept")
C = m["captions"]
texts = [c["text"] for c in C]
ok(texts == ["George Washington.", "yo, who", "are YOU", "George Washington.", "the end"], "captions in play order: %r" % texts)
ok(all(c["start"] < d["start"] for c, d in zip(C, C[1:])), "sorted by new time")
ok(len({c["id"] for c in C}) == len(C), "ids unique (the dup copy gets its own id)")
g1, yo, are, g2, end = C
ok(g1["start"] == 1001 and g1["words"][0] == ["George", 1003, 1004] and g1["w0"] == 1003, "teaser copy at the front: %r" % g1)
ok(g1["style"] == g2["style"] == "Glow Pop Up", "style at both places")
off = 24 - 104   # segment 2 starts at 1000+24
ok(yo["start"] == 105 + 1000 + off and yo["words"] == [["yo,", 106 + 1000 + off, 110 + 1000 + off], ["who", 110 + 1000 + off, 115 + 1000 + off]],
   "opening moved: %r" % yo)
ok(are["style"] == "FLOW Viral Red" and are["color"] == "red" and are["mul"] == 1.25 and are["edited"] is True and are["text"] == "are YOU",
   "his edits + text fix follow the words: %r" % are)
ok(g2["start"] == 1000 + 24 + 27 + 1, "original hook span after the opening: %r" % g2)
ok(end["start"] == 1000 + 24 + 27 + 24 + 1, "end segment: %r" % end)
H = m["hooks"]
ok(len(H) == 1, "hook only once (not on the teaser copy): %r" % H)
h = H[0]
ok(h["preset"] == 10 and h["words"] == [["George", g2["words"][0][1], g2["words"][0][2]], ["Washington.", g2["words"][1][1], g2["words"][1][2]]],
   "hook at its ORIGINAL place, new times: %r" % h)
ok(not h.get("timeline") and not h.get("lines") and not h.get("off") and not h.get("caps") and not h.get("id"),
   "hook not placed yet (Build puts it on): %r" % h)
ok(m["hook"]["placed"] is False and m["hook"]["range"][0] == g2["words"][0][1], "plan.hook moved too: %r" % m["hook"])

# a caption split by a cut keeps only the words inside the segment, with their own text
part = E.order_plan(dict(sp, hooks=[], hook=None), [(104, 119)], [False], 0, "p")["captions"]
ok([c["text"] for c in part] == ["yo, who", "are"], "split caption keeps its kept words: %r" % part)
ok(part[1]["words"] == [["are", 13, 15]] and part[1]["style"] == "FLOW Viral Red", "kept piece keeps its style: %r" % part[1])
# a hook whose words were cut is dropped, never placed on the wrong words
ok(E.order_plan(sp, [(104, 131)], [False], 0, "q")["hooks"] == [], "hook dropped when its words are cut")
# only teaser copies of the hook: no original place, so no hook
ok(E.order_plan(sp, [(136, 160)], [True], 0, "r")["hooks"] == [], "dup-only: no hook")

# cmd_reorder saves it under the new key (plan with only_saved finds it), and the panel sends the dup flags
src = open(os.path.join(ROOT, "engine", "flow_engine.py")).read()
body = src[src.index("def cmd_reorder"):src.index("def src_size")]
ok("order_plan(" in body and "save_plan(" in body, "cmd_reorder maps + saves the plan")
html = open(os.path.join(ROOT, "plugin", "index.html")).read()
ok("dups:m.segments.map(s=>!!s.dup)" in html, "panel sends which segments are teaser copies")
# live 2026-11-18: 'GW-02 Spoken 56s ORDC v1' was read as a FLOW build ("clean timeline is gone", live preview refused).
# Reorder / tighten copies are clean timelines; a build OF one still is a build.
for n in ("GW-02 Spoken 56s ORDC v1", "GW-02 Spoken 56s ORDER v2", "GW-02 Spoken 56s TIGHT v1"):
    ok(not E.FLOW_SUFFIX.search(n), "%s is a clean copy, not a build" % n)
ok(E.FLOW_SUFFIX.search("GW-02 Spoken 56s ORDC v1 v1") and E.FLOW_SUFFIX.search("GW-02 Spoken 56s v1"), "builds still recognised")
ok(E.FLOW_SUFFIX.sub("", "GW-02 Spoken 56s ORDC v1 v1") == "GW-02 Spoken 56s ORDC v1", "a build of an order points at the order")

# live 2026-11-18: the build of 'X ORDC v1' was named 'X ORDC v2' (short names strip the v1), then Apply said "open the
# captioned timeline" because that name looks like an order copy. Builds of an order keep its name; an existing build
# with such a name is still a build (its saved plan says built=<name>).
ok(E.short_build_name(["GW-02 Spoken 56s ORDC v1"], "GW-02 Spoken 56s ORDC v1") == "GW-02 Spoken 56s ORDC v1 v1", "build of an order")
ok(E.short_build_name(["GW-02 Spoken 56s v1"], "GW-02 Spoken 56s") == "GW-02 Spoken 56s v2", "normal short names unchanged")
os.makedirs(os.path.join(E.CACHE, "oldbuild"), exist_ok=True)
E.save_plan({"key": "oldbuild", "built": "GW-02 Spoken 56s ORDC v2", "captions": []})
E._built_names.at = 0
ok(E.FLOW_SUFFIX.search("GW-02 Spoken 56s ORDC v2"), "an order-looking name a saved plan built is a build")
ok(not E.FLOW_SUFFIX.search("GW-02 Spoken 56s ORDC v1"), "the order copy itself still isn't")

# ✕ Drop on a hook not placed yet only edits the saved plan (survives a reload), never touches Resolve
os.makedirs(os.path.join(E.CACHE, "ord2"), exist_ok=True)
E.save_plan(dict(m, key="ord2"))
got = []
E.emit = lambda t, **k: got.append(dict(k, type=t))
E.project = lambda: (_ for _ in ()).throw(AssertionError("Resolve touched"))
E.cmd_hook_remove({"key": "ord2", "words": h["words"]})
saved = json.load(open(os.path.join(E.CACHE, "ord2", "plan.json")))
ok(saved["hooks"] == [] and len(saved["captions"]) == len(C), "dropped from the saved plan, captions untouched: %r" % saved["hooks"])
ok(got and got[-1]["type"] == "hook_removed" and got[-1]["hooks"] == [], "panel told: %r" % got)
print("order plan ok")
