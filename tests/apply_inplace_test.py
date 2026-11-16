"""Apply in place: text/size/colour/height/hide go onto the built title clips; timing and kind-of-style changes are reported."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E


class Tool:
    def __init__(self, text): self.v = {"StyledText": text, "Size": 0.1}
    def SetInput(self, k, v): self.v[k] = v          # returns None like Resolve
    def GetInput(self, k): return self.v.get(k)


class Item:
    def __init__(self, name, a, b, text, mark=True):
        self.name, self.a, self.b, self.tool = name, a, b, Tool(text)
        self.m = {0: {"customData": "flow:caption"}} if mark else {}
    def GetName(self): return self.name
    def GetStart(self): return self.a
    def GetEnd(self): return self.b
    def GetClipEnabled(self): return getattr(self, 'on', True)
    def SetClipEnabled(self, v): self.on = v; return True
    def GetMarkers(self): return self.m
    def AddMarker(self, *a): self.m[0] = {"customData": a[-1]}; return True
    def GetFusionCompByIndex(self, i): return Comp()


class Comp:
    locks = 0
    def Lock(self): Comp.locks += 1
    def Unlock(self): Comp.locks -= 1


class TL:
    def __init__(self, items): self.items, self.deleted = items, []
    def GetName(self): return "Clip FLOW v1"
    def GetTrackCount(self, k): return 2
    def GetItemListInTrack(self, k, n): return [i for i in self.items if i not in self.deleted] if n == 2 else []
    def DeleteClips(self, its): self.deleted += its; return True


E.text_tool = lambda it: it.tool
W = "FLOW Viral White"
old = {"key": "k", "base_size": {W: 0.1, "FLOW Viral Glow": 0.1}, "captions": [
    {"start": 0, "end": 10, "style": W, "text": "HEY"}, {"start": 10, "end": 20, "style": W, "text": "THERE"},
    {"start": 20, "end": 30, "style": W, "text": "GONE"}, {"start": 30, "end": 40, "style": W, "text": "LATE"},
    {"start": 40, "end": 50, "style": W, "text": "GLOW"}]}
items = [Item(W, c["start"], c["end"], c["text"]) for c in old["captions"]]
t = TL(items)
new = {"key": "k", "size": "medium", "scale": 1, "y": None, "captions": [
    {"start": 0, "end": 10, "style": W, "text": "HEY YOU"},                 # text
    {"start": 10, "end": 20, "style": "FLOW Viral Yellow", "text": "THERE"},   # colour, same family
    {"start": 30, "end": 45, "style": W, "text": "LATE"},                    # timing -> rebuild
    {"start": 40, "end": 50, "style": "FLOW Viral Glow", "text": "GLOW"}]}     # other family -> rebuild ("GONE" hidden)
new["captions"][3]["start"] = 45; new["captions"][3]["end"] = 50
done, rebuild, removed = E.apply_changes(t, new, old)
assert items[0].tool.v["StyledText"].replace("\n", " ") == "HEY YOU", items[0].tool.v
assert (items[1].tool.v["Green1"], items[1].tool.v["Blue1"]) == (0.84, 0.0), items[1].tool.v
assert {r["why"] for r in rebuild} == {"timing"} and len(rebuild) == 2, rebuild
assert done == 2 and items[2].GetClipEnabled() is False and not t.deleted, (done, t.deleted)   # hidden = switched off
# un-hide: "GONE" comes back in the plan -> the switched-off clip is switched on again (nothing to rebuild)
back = dict(new, captions=new["captions"] + [{"start": 20, "end": 30, "style": W, "text": "GONE"}])
d5, r5, _ = E.apply_changes(t, back, dict(old, captions=[c for c in old["captions"] if c["start"] != 20]))
assert items[2].GetClipEnabled() is True and not any(x["start"] == 20 for x in r5), r5
assert Comp.locks == 0, "every comp unlocked again"
# an unchanged caption isn't touched at all
t4 = TL([Item(W, 0, 10, "HEY")])
same = {"captions": [{"start": 0, "end": 10, "style": W, "text": "HEY"}]}
assert E.apply_changes(t4, dict(same, key="k"), same)[0] == 0 and "Green1" not in t4.items[0].tool.v
# kind-of-style change on an unchanged slot is reported, not faked
t2 = TL([Item(W, 0, 10, "HEY")])
d2, r2, _ = E.apply_changes(t2, {"key": "k", "captions": [{"start": 0, "end": 10, "style": "FLOW Viral Glow", "text": "HEY"}]},
                            {"captions": [{"start": 0, "end": 10, "style": W, "text": "HEY"}]})
assert d2 == 0 and r2 == [{"start": 0, "why": "style"}], r2
# older build without markers: found through the saved plan's layout, and gets marked
t3 = TL([Item(W, 0, 10, "HEY", mark=False)])
d3, _, _ = E.apply_changes(t3, {"key": "k", "captions": [{"start": 0, "end": 10, "style": W, "text": "YO"}]},
                           {"captions": [{"start": 0, "end": 10, "style": W, "text": "HEY"}]})
assert d3 == 1 and t3.items[0].m, t3.items[0].m
# "+ One caption": merged caption needs Rebuild (new timing): the captions it replaces stay ON until then, so its
# words don't vanish from the screen (live 2026-11-16). A really hidden caption elsewhere is still switched off.
mo = {"key": "k", "base_size": {W: 0.1}, "captions": [
    {"start": 0, "end": 20, "style": W, "text": "MAKES A LOT OF"}, {"start": 20, "end": 38, "style": W, "text": "VIEWS"},
    {"start": 38, "end": 49, "style": W, "text": "EVERY WEEK."}, {"start": 60, "end": 70, "style": W, "text": "BYE"}]}
mi = [Item(W, c["start"], c["end"], c["text"]) for c in mo["captions"]]
mn = dict(new, captions=[{"start": 0, "end": 46, "style": W, "text": "MAKES A LOT OF VIEWS EVERY"},
                         {"start": 46, "end": 49, "style": W, "text": "WEEK."}])          # BYE hidden
_, mr, mrem = E.apply_changes(TL(mi), mn, mo)
assert {r["start"] for r in mr} == {0, 46}, mr
assert all(i.GetClipEnabled() for i in mi[:3]), [(i.name, i.GetClipEnabled()) for i in mi[:3]]
assert mi[3].GetClipEnabled() is False and mrem == 1, (mi[3].GetClipEnabled(), mrem)
print("apply in place ok")
