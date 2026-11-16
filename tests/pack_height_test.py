"""Captions from the user's own pack ("My pack") follow the height dragged in the preview (bug 2026-11-17: they stayed
mid-frame in Resolve while the preview showed them low). FLOW's own styles keep their rule; Auto leaves a pack alone."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E
PACK = "Minimal Word Slide Up"
assert PACK not in E.FLOW_Y
assert E.caption_center_y(PACK, 0.22) == 0.22, "pack caption must go where it was dragged"
assert E.caption_center_y(PACK, 0.05) == 0.14 and E.caption_center_y(PACK, 0.95) == 0.78, "clamped like the preview"
assert E.caption_center_y(PACK, None) is None, "Auto leaves the pack template where it is"
assert E.caption_center_y("FLOW Viral White", 0.22) == E.place_y("FLOW Viral White", 0.22)
assert E.caption_center_y("FLOW Viral White", None) == E.FLOW_Y["FLOW Viral White"]
print("pack height ok")
