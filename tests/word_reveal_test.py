"""Word-by-word reveal (Aiman 2026-11-21): each word of a caption shows from the frame it is said (Text+ Write On End
expression), the default for every style; plan reveal "all" = whole caption at its first word."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E

# SLP-05 'Which one': caption 108084-108095, words at 108086 and 108092 -> 'one' on from title frame 8
st = E.reveal_steps([["Which", 108086, 108089], ["one", 108092, 108095]], "Which one", 108084, 11)
assert st == [(8, 0.6111)], st
assert E.reveal_expr(st) == "iif(time < 8, 0.6111, 1)", E.reveal_expr(st)
# 3 words over 2 lines (split_lines puts \n for a space: same length), steps in order
st = E.reveal_steps([["podcasts", 10, 14], ["and", 15, 17], ["more", 20, 24]], "podcasts\nand more", 8, 20)
assert [f for f, _ in st] == [7, 12] and st[0][1] < st[1][1] < 1, st
assert E.reveal_expr(st).startswith("iif(time < 7, ") and E.reveal_expr(st).count("iif") == 2
# one word / text that doesn't match its words -> all at once
assert E.reveal_steps([["podcast", 1, 9]], "podcast", 0, 10) == []
assert E.reveal_steps([["a", 1, 2], ["b", 3, 4]], "something else entirely", 0, 10) == []
# a hook took a word: the run of words that spells the text is used
st = E.reveal_steps([["so", 0, 2], ["Which", 5, 8], ["one", 9, 12]], "WHICH ONE", 4, 10)
assert st == [(5, 0.6111)], st
# words moved onto a neighbour by a hook, said after it ends -> all at once (never hidden past the title's end)
assert E.reveal_steps([["hi", 0, 3], ["there", 30, 33]], "hi there", 0, 10) == []
# a word said before the title starts (lead-in / merged before) is on from frame 0
assert E.reveal_steps([["so", -5, -1], ["hi", 0, 3], ["there", 6, 9]], "so hi there", 0, 10) == [(6, round(5.5 / 11, 4))]

# plan setting: default word, 'all' opt-out, new plans carry it
c = {"start": 108084, "end": 108095, "words": [["Which", 108086, 108089], ["one", 108092, 108095]]}
assert E.reveal_mode({}) == "word" and E.reveal_mode({"reveal": "all"}) == "all"
assert E.caption_reveal(c, "Which one", 11, {}) == "iif(time < 8, 0.6111, 1)"
assert E.caption_reveal(c, "Which one", 11, {"reveal": "all"}) == "1"


class Inp:
    def __init__(self, ident): self.id, self.expr = ident, ""
    def GetAttrs(self): return {"INPS_ID": self.id}
    def GetExpression(self): return self.expr
    def SetExpression(self, e): self.expr = e         # returns None like Resolve


class Tool:
    def __init__(self, text):
        self.v, self.ins, self.sets = {"StyledText": text, "Size": 0.1, "End": 1.0}, {1: Inp("Start"), 2: Inp("End")}, 0
    def GetInputList(self): return self.ins
    def SetInput(self, k, v): self.v[k] = v
    def GetInput(self, k): return self.v.get(k)


x = Tool("Which one")
assert E.set_reveal(x, "1", fresh=True) == "same" and x.ins[2].expr == ""        # fresh build, all on: no Fusion edit
assert E.set_reveal(x, "iif(time < 8, 0.6111, 1)") is True and x.ins[2].expr.startswith("iif")
assert E.set_reveal(x, "1") is True and x.ins[2].expr == "1"                  # off = '1', never cleared (End 0 = no text)


class NoWriteOn:
    def GetInputList(self): return {1: Inp("StyledText")}
assert E.set_reveal(NoWriteOn(), "1") is None

# Apply: only the reveal setting changed (or a build from before word-by-word) -> End rewritten, text untouched
class Item:
    def __init__(self, c):
        self.c, self.tool, self.m = c, Tool(c["text"]), {0: {"customData": "flow:caption"}}
    def GetName(self): return self.c["style"]
    def GetStart(self): return self.c["start"]
    def GetEnd(self): return self.c["end"]
    def GetDuration(self): return self.c["end"] - self.c["start"]
    def GetClipEnabled(self): return True
    def GetMarkers(self): return self.m
    def GetFusionCompByIndex(self, i): return None


class TL:
    def __init__(self, items): self.items = items
    def GetName(self): return "Clip v1"
    def GetTrackCount(self, k): return 2
    def GetItemListInTrack(self, k, n): return self.items if n == 2 else []


E.text_tool = lambda it: it.tool
W = "FLOW Viral White"
caps = [dict(c, style=W, text="Which one"), {"start": 108095, "end": 108107, "style": W, "text": "podcast",
                                              "words": [["podcast", 108096, 108105]]}]
old = {"key": "k", "base_size": {W: 0.1}, "size": "medium", "scale": 1, "y": None, "captions": caps}
items = [Item(c) for c in caps]
E.apply_changes(TL(items), dict(old), dict(old, reveal_built="word"))      # nothing changed: no edit
assert items[0].tool.ins[2].expr == "", items[0].tool.ins[2].expr
done, rb, _ = E.apply_changes(TL(items), dict(old), old)                    # built before word-by-word: upgrade End only
assert items[0].tool.ins[2].expr == "iif(time < 8, 0.6111, 1)" and items[0].tool.v["StyledText"] == "Which one", items[0].tool.v
assert items[1].tool.ins[2].expr == "" and not rb                          # one word: nothing written
done, rb, _ = E.apply_changes(TL(items), dict(old, reveal="all"), dict(old, reveal_built="word"))
assert items[0].tool.ins[2].expr == "1", items[0].tool.ins[2].expr          # opt-out goes on in place
print("word_reveal_test ok")
