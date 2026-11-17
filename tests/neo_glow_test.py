"""Look -> Glow = the whole NeoEditFX glow set (Aiman 2026-11-17), not FLOW Viral Glow: the plan picks a glow preset per
caption from every installed Caption Creator Pack glow style (spread over the set, never the same twice in a row),
punch words / numbers are red; the colour is a per-caption field so a recolour stays Live in place (Red1/Green1/Blue1 on
the Template Text+), another preset needs Rebuild; a build writes colour only for red; no pack installed or a preset
Resolve can't read = FLOW Viral Glow as before. The word-bar glow (FLOW Viral Glow) is untouched."""
import json, os, sys, tempfile, zipfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E

EV = []
E.emit = lambda kind, **kw: EV.append(dict(kw, type=kind))


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


# a fake installed Caption Creator Pack.drfx with the glow folder (+ junk that must be ignored)
d = tempfile.mkdtemp()
with zipfile.ZipFile(os.path.join(d, E.NEO_PACK), "w") as z:
    for n in E.NEO_GLOW:
        sub = "Word" if " Word " in n else "Letter" if " Letter " in n else "Full Text"
        z.writestr("Edit/Titles/Caption Creator Pack/03 Glow/%s/%s.setting" % (sub, n), "{}")
        z.writestr("__MACOSX/Edit/Titles/Caption Creator Pack/03 Glow/%s/._%s.setting" % (sub, n), "x")
    z.writestr("Edit/Titles/Caption Creator Pack/01 Minimal/Full Text/Minimal Pop Up.setting", "{}")
E.NEO_DIRS = [tempfile.mkdtemp(), d]
ok(E.neo_glow_installed() == E.NEO_GLOW and len(E.NEO_GLOW) == 22, "all 22 glow presets found: %r" % E.neo_glow_installed())

# plan with Look glow
key = "kglow"
os.makedirs(os.path.join(E.CACHE, key))
words, f = [], 0
for sent in ["Who are you?", "I have 3 dogs.", "This is amazing!", "We met George Washington today.", "He said hi.",
             "Thank you so much.", "That was crazy!", "See you soon.", "Wow.", "Okay then let's go now."]:
    for w in sent.split():
        words.append([w, f, f + 9]); f += 10
    f += 15
json.dump({"words": words, "cuts": [], "fps": 30.0, "start": 0, "end": f}, open(os.path.join(E.CACHE, key, "words.json"), "w"))
EV.clear()
E.cmd_plan({"key": key, "look": "glow", "words": "auto", "pacing": "smooth"})
pl = EV[-1]
caps = pl["captions"]
ok(pl["type"] == "planned" and all(c["style"] in E.NEO_GLOW for c in caps), "every caption uses a NeoEditFX glow preset: %r" % [c["style"] for c in caps])
ok(not any(c["style"].startswith("FLOW Viral Glow") for c in caps), "no FLOW Viral Glow on Look -> Glow")
ok(len({c["style"] for c in caps}) >= min(5, len(caps)), "spread over the set: %r" % [c["style"] for c in caps])
ok(all(a["style"] != b["style"] for a, b in zip(caps, caps[1:])), "never the same preset twice in a row")
ok(all(c["color"] == ("red" if c["role"] in ("Punch", "Number") else "white") for c in caps), "punch/number red, rest white")
ok(any(c["color"] == "red" for c in caps) and any(c["color"] == "white" for c in caps), "both colours present")
ok(all(not E.caps_style(c["style"]) for c in caps), "pack styles keep his case (not FLOW caps)")

# not installed: old FLOW Viral Glow look
E.NEO_DIRS = [tempfile.mkdtemp()]
EV.clear()
E.cmd_plan({"key": key, "look": "glow"})
ok({c["style"] for c in EV[-1]["captions"]} <= {"FLOW Viral Glow", "FLOW Viral Glow Red"} and not any("color" in c for c in EV[-1]["captions"]),
   "pack missing = FLOW Viral Glow fallback")
E.NEO_DIRS = [d]


class Tool:
    def __init__(self, text): self.v = {"StyledText": text, "Size": 0.2}
    def SetInput(self, k, v): self.v[k] = v
    def GetInput(self, k): return self.v.get(k)


# build-time colour: only red is written (white = the template's own), never on other styles
t1, t2, t3 = Tool("a"), Tool("b"), Tool("c")
E.set_neo_color(t1, {"style": "Glow Pop Up", "color": "white"})
E.set_neo_color(t2, {"style": "Glow Scale Up", "color": "red"})
E.set_neo_color(t3, {"style": "FLOW Viral White", "color": "red"})
ok("Red1" not in t1.v and t2.v.get("Green1") == 0.18 and t2.v.get("Red1") == 1 and "Red1" not in t3.v, "build colour writes: %r %r %r" % (t1.v, t2.v, t3.v))


# Apply / Live in place
class Item:
    def __init__(self, name, a, b, text): self.name, self.a, self.b, self.tool, self.m = name, a, b, Tool(text), {0: {"customData": "flow:caption"}}
    def GetName(self): return self.name
    def GetStart(self): return self.a
    def GetEnd(self): return self.b
    def GetClipEnabled(self): return True
    def SetClipEnabled(self, v): return True
    def GetMarkers(self): return self.m
    def AddMarker(self, *a): return True
    def GetFusionCompByIndex(self, i): return None


class TL:
    def __init__(self, items): self.items = items
    def GetName(self): return "GW-01 Spoken 27s v1"
    def GetTrackCount(self, k): return 2
    def GetItemListInTrack(self, k, n): return self.items if n == 2 else []


E.text_tool = lambda it: it.tool
old = {"key": "k", "size": "medium", "scale": 1, "y": None, "base_size": {"Glow Pop Up": 0.2, "Glow Fade": 0.2}, "captions": [
    {"start": 0, "end": 10, "style": "Glow Pop Up", "text": "Hey", "color": "white"},
    {"start": 10, "end": 20, "style": "Glow Pop Up", "text": "Wow", "color": "red"},
    {"start": 20, "end": 30, "style": "Glow Fade", "text": "Same", "color": "white"},
    {"start": 30, "end": 40, "style": "Glow Fade", "text": "Other", "color": "white"}]}
items = [Item(c["style"], c["start"], c["end"], c["text"]) for c in old["captions"]]
new = json.loads(json.dumps(old))
new["captions"][0]["color"] = "red"            # recolour -> in place
new["captions"][1]["color"] = "white"          # back to white -> written (force)
new["captions"][3]["style"] = "Glow Slide Up"  # another preset = another title -> Rebuild
done, rebuild, removed = E.apply_changes(TL(items), new, old)
ok(done == 2 and [r["start"] for r in rebuild] == [30] and rebuild[0]["why"] == "style", "recolour in place, preset swap = Rebuild: %r %r" % (done, rebuild))
ok(items[0].tool.v.get("Green1") == 0.18 and items[1].tool.v.get("Green1") == 1, "Red1/Green1/Blue1 written in place: %r %r" % (items[0].tool.v, items[1].tool.v))
ok("Red1" not in items[2].tool.v and items[2].tool.v["StyledText"] == "Same", "unchanged caption not touched")
new2 = json.loads(json.dumps(old)); new2["captions"][2]["text"] = "Changed"
done, rebuild, _ = E.apply_changes(TL([Item(c["style"], c["start"], c["end"], c["text"]) for c in old["captions"]]), new2, old)
ok(done == 1 and not rebuild, "text edit on a glow preset stays in place")

# a preset Resolve can't read: FLOW Viral Glow fallback, red stays red
plan = {"captions": [{"style": "Glow Pop Up", "color": "red"}, {"style": "Glow Fade", "color": "white"}, {"style": "Minimal Pop Up"}]}
ok(E.neo_fallback(plan, ["Glow Pop Up", "Glow Fade"]) == 2 and [c["style"] for c in plan["captions"]] ==
   ["FLOW Viral Glow Red", "FLOW Viral Glow", "Minimal Pop Up"], "fallback: %r" % plan)
E.NEO_DIRS = [tempfile.mkdtemp()]
plan = {"captions": [{"style": "Glow Tracking", "color": "white"}]}
ok(E.neo_fallback(plan) == 1 and plan["captions"][0]["style"] == "FLOW Viral Glow", "not installed at build = fallback")
ok(E.LOOKS["glow"]["Normal"] == "FLOW Viral Glow", "old FLOW Viral Glow look kept as the fallback rulebook")
print("ok  neo_glow_test")
