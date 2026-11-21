"""Pack names alone never establish ownership; partial phrases keep outside words."""
import json
import os
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_engine as fe


class Item:
    def __init__(self, name, start, end, text):
        self.name, self.start, self.end, self.text = name, start, end, text
    def GetName(self): return self.name
    def GetStart(self): return self.start
    def GetEnd(self): return self.end
    def GetClipEnabled(self): return getattr(self, 'on', True)
    def SetClipEnabled(self, v): self.on = v; return True
    def GetMarkers(self): return {}
    def GetInput(self, key): return self.text


class Timeline:
    def GetTrackCount(self, kind): return 3
    def GetItemListInTrack(self, kind, track):
        return {2: [prev, partial, full], 3: [unrelated]}.get(track, [])


prev = Item("Glow Pop Up", 0, 10, "to meet you.")
partial = Item("Glow Pop Up", 10, 30, "Hey, thank you")
full = Item("Glow Pop Up", 30, 50, "first president")
unrelated = Item("Glow Pop Up", 30, 50, "first president")
with tempfile.TemporaryDirectory() as root:
    os.mkdir(os.path.join(root, "key"))
    with open(os.path.join(root, "key", "plan.json"), "w") as f:
        json.dump({"captions": [
            {"start": 0, "end": 10, "style": prev.name, "text": prev.text},
            {"start": 10, "end": 30, "style": partial.name, "text": partial.text,
             "words": [["Hey,", 10, 15], ["thank", 15, 22], ["you", 22, 30]]},
            {"start": 30, "end": 50, "style": full.name, "text": full.text}]}, f)
    base = type("Base", (), {"GetTrackCount": lambda self, kind: 1})()
    with patch.object(fe, "CACHE", root), patch.object(fe, "flow_base", return_value=base), \
         patch.object(fe, "tl_key", return_value="key"), patch.object(fe, "text_tool", side_effect=lambda it: it):
        gone, edits = fe.hook_captions(None, Timeline(), 15, 50)
        # the half-covered caption goes (it would sit on top of the hook); its outside word moves to the caption before
        assert gone == [partial, full], gone
        assert [e[:3] for e in edits] == [(prev, "to meet you. Hey,", 0)] and edits[0][3] == [["Hey,", 10, 15]], edits
        full.text = "User changed this"
        assert fe.hook_captions(None, Timeline(), 15, 50)[0] == [partial]
        full.text = "first president"
    # clean timeline deleted: the clip key the panel sends still finds the plan
    with patch.object(fe, "CACHE", root), patch.object(fe, "flow_base", return_value=None), \
         patch.object(fe, "text_tool", side_effect=lambda it: it):
        assert fe.hook_captions(None, Timeline(), 15, 50) == ([], [])
        gone, edits = fe.hook_captions(None, Timeline(), 15, 50, "key")
        assert gone == [partial, full] and [e[:3] for e in edits] == [(prev, "to meet you. Hey,", 0)]
# live 2026-11-18 (GW-02 Spoken 56s v1): word-bar Glow on "George Washington." -> plan style Glow Pop Up, Resolve still has
# Inverted Pop Slide until Rebuild. Hook #10 starts 2 frames inside it: FLOW's own (marked) caption must still go
class Marked(Item):
    def GetMarkers(self): return {0: {"customData": "flow:caption"}}
g0 = Marked("Inverted Pop Slide", 0, 24, "This is George.")
g1 = Marked("Inverted Pop Slide", 24, 46, "George Washington.")
class TL2:
    def GetTrackCount(self, kind): return 2
    def GetItemListInTrack(self, kind, track): return [g0, g1] if track == 2 else []
with tempfile.TemporaryDirectory() as root:
    os.mkdir(os.path.join(root, "key"))
    with open(os.path.join(root, "key", "plan.json"), "w") as f:
        json.dump({"captions": [
            {"start": 0, "end": 24, "style": "Inverted Pop Slide", "text": "This is George.", "words": [["This", 2, 8], ["is", 8, 12], ["George.", 12, 22]]},
            {"start": 24, "end": 46, "style": "Glow Pop Up", "text": "George Washington.",
             "words": [["George", 26, 34], ["Washington.", 34, 44]]}]}, f)
    with patch.object(fe, "CACHE", root), patch.object(fe, "flow_base", return_value=base), \
         patch.object(fe, "tl_key", return_value="key"), patch.object(fe, "text_tool", side_effect=lambda it: it):
        gone, edits = fe.hook_captions(None, TL2(), 26, 47)
        assert gone == [g1], ("caption with a pending style change under the hook must be hidden", gone)
        assert not edits, edits
print("hook caption ownership and partial words ok")

# the hook ends with the picked words (+0.6 s), not the preset's own length: "Thank you, sir." must not hide the next line
w = [["Thank", 1000, 1005], ["you,", 1006, 1012], ["sir.", 1012, 1020]]
assert fe.hook_end(w, 30) == max(1020 + 18, 1012 + 30), fe.hook_end(w, 30)
print("hook ends with its words ok")
# ...and it never runs into the next spoken word ("who this is," then "bro? God bless." right after)
assert fe.hook_end(w, 30, next_start=1025) == 1025
assert fe.hook_end(w, 30, next_start=1018) == 1020, "never ends before the picked words do"
print("hook stops at the next word ok")

# a caption that only touches the hook by its 2 lead-in frames (its word starts after the hook) is left alone
class T2:
    def GetTrackCount(self, kind): return 2
    def GetItemListInTrack(self, kind, track): return [inside, lead] if track == 2 else []
inside = Item("Glow Pop Up", 100, 113, "is?")
lead = Item("Glow Pop Up", 113, 120, "This")
with tempfile.TemporaryDirectory() as root:
    os.mkdir(os.path.join(root, "k"))
    json.dump({"captions": [{"start": 100, "end": 113, "style": "Glow Pop Up", "text": "is?", "words": [["is?", 100, 113]]},
                            {"start": 113, "end": 120, "style": "Glow Pop Up", "text": "This", "words": [["This", 115, 118]]}]},
              open(os.path.join(root, "k", "plan.json"), "w"))
    with patch.object(fe, "CACHE", root), patch.object(fe, "flow_base", return_value=None), \
         patch.object(fe, "text_tool", side_effect=lambda it: it):
        gone, edits = fe.hook_captions(None, T2(), 100, 115, "k")
        assert gone == [inside] and edits == [], (gone, edits)
print("lead-in caption left alone ok")

# E2E P2-4 (live 2026-11-19): hook "who would your dream guest" hid "guest be?"; "be?" had no caption touching it and
# vanished without a word. Now it is reported (hook_captions.lost -> hook_applied.words_lost + a log line)
class T3:
    def GetTrackCount(self, kind): return 2
    def GetItemListInTrack(self, kind, track): return [gb, later] if track == 2 else []
gb = Item("Glow Pop Up", 87, 101, "guest be?")
later = Item("Glow Pop Up", 142, 151, "know.")
with tempfile.TemporaryDirectory() as root:
    os.mkdir(os.path.join(root, "k"))
    json.dump({"captions": [{"start": 87, "end": 101, "style": "Glow Pop Up", "text": "guest be?",
                             "words": [["guest", 87, 97], ["be?", 97, 101]]},
                            {"start": 142, "end": 151, "style": "Glow Pop Up", "text": "know.", "words": [["know.", 142, 151]]}]},
              open(os.path.join(root, "k", "plan.json"), "w"))
    with patch.object(fe, "CACHE", root), patch.object(fe, "flow_base", return_value=None), \
         patch.object(fe, "text_tool", side_effect=lambda it: it):
        gone, edits = fe.hook_captions(None, T3(), 60, 97, "k")
        assert gone == [gb] and edits == [], (gone, edits)
        assert fe.hook_captions.lost == ["be?"], fe.hook_captions.lost
src = open(os.path.join(os.path.dirname(__file__), "..", "engine", "flow_engine.py")).read()
assert "words_lost=lost" in src
assert "r2.words_lost" in open(os.path.join(os.path.dirname(__file__), "..", "plugin", "index.html")).read()
print("lost hook word reported ok")
