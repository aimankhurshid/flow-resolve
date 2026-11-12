"""Checks the whisper.cpp token -> word parser used by Find moments (no Resolve needed)."""
import os, sys, tempfile
os.environ.setdefault("FLOW_TOOLS", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_engine as f

js = {"transcription": [{"text": " Hello there.", "offsets": {"from": 1000, "to": 2500}, "tokens": [
    {"text": "[_BEG_]", "offsets": {"from": 1000, "to": 1000}},
    {"text": " Hel", "offsets": {"from": 1000, "to": 1300}},
    {"text": "lo", "offsets": {"from": 1300, "to": 1600}},
    {"text": " there.", "offsets": {"from": 1700, "to": 2500}}]},
    {"text": "  ", "offsets": {"from": 2600, "to": 2700}, "tokens": []}]}
w, s = f.wcpp_words(js)
assert w == [["Hello", 1.0, 1.6], ["there.", 1.7, 2.5]], w
assert s == [["Hello there.", 1.0, 2.5]], s
print("mtranscribe parser ok")
