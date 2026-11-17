"""Fix a word inside a placed hook (Aiman 2026-11-18: hook words couldn't be edited like other words). hook_edit
rewrites only the changed line of the hook copy, keeps each line's words (so its timing), leaves $$$ alone, reads the
text back and saves the hook record."""
import os, sys, json, tempfile, io, contextlib
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E

fails = []
def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))

W = [["Haters", 100, 110], ["going", 110, 120], ["to", 120, 125], ["hate.", 125, 140]]
t("fix one word keeps time", E.hook_fix_words(W, 3, "hater.")[3] == ["hater.", 125, 140])
two = E.hook_fix_words(W, 1, "are going")
t("two words share the time", [w[0] for w in two] == ["Haters", "are", "going", "to", "hate."] and two[1][1] == 110 and two[2][2] == 120, two)
t("empty = None", E.hook_fix_words(W, 1, "  ") is None)

L3 = [[0, 40, 3, "x", "The secret ", .2], [8, 40, 4, "x", "nobody", .2], [14, 40, 5, "x", "shares", .2]]
ch, tx = E.hook_fix_chunks(two, L3, [1, 1, 2], 1, 1)
t("line keeps its words, extra word joins its line", tx == ["Haters", "are going", "to hate."], tx)
ch, tx = E.hook_fix_chunks(W, L3, [2, 2], 3, 0)      # counts don't match the layers: fresh split
t("fallback split", len(tx) == 3 and all(tx), tx)


class Tool:
    def __init__(self, text):
        self.v = {"StyledText": text}
        self.sets = 0

    def GetInput(self, k):
        return self.v.get(k)

    def SetInput(self, k, v):
        self.sets += 1
        self.v[k] = v


class Item:
    def __init__(self, s, tool):
        self.s, self.tool = s, tool

    def GetStart(self):
        return self.s


lines = [Tool("Haters going"), Tool("$$$"), Tool("to hate.")]
copy = type("TL", (), {"GetItemListInTrack": lambda self, k, n: [Item(k2 * 100, x) for k2, x in enumerate(lines)]})()
E.text_tool = lambda it: it.tool
E.project = lambda: object()
E.timeline_by_name = lambda p, n: copy if n == "GW hook 7" else None
E.save = lambda: None
E.freeze_guard = lambda *a: None
E.stop_guard = lambda g: None
cat = [{"id": 7, "family": "Shine", "start": 0, "end": 40, "layers": [[0, 40, 3, "x", "Double your", .13], [8, 40, 4, "x", "$$$", .6], [8, 40, 5, "x", "Income", .3]]}]
json.dump(cat, open(E.HOOKS_CAT, "w"))
key = "kh"
os.makedirs(os.path.join(E.CACHE, key), exist_ok=True)
json.dump({"key": key, "captions": [], "hooks": [{"id": "GW hook 7", "timeline": "T v1", "preset": 7, "words": W}]},
          open(os.path.join(E.CACHE, key, "plan.json"), "w"))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    E.cmd_hook_edit({"key": key, "id": "GW hook 7", "wi": 3, "text": "hater."})
ev = [json.loads(x) for x in buf.getvalue().splitlines() if x.startswith("{")][-1]
t("event", ev["type"] == "hook_edited" and ev["texts"] == ["Haters going", "$$$", "to hater."], ev)
t("only the changed line edited", lines[0].sets == 0 and lines[1].sets == 0 and lines[2].v["StyledText"] == "to hater.",
  [x.v for x in lines])
sp = json.load(open(os.path.join(E.CACHE, key, "plan.json")))
t("record saved", sp["hooks"][0]["words"][3][0] == "hater.", sp["hooks"])
with contextlib.redirect_stdout(io.StringIO()) as b2:
    try:
        E.cmd_hook_edit({"key": key, "id": "nope", "wi": 0, "text": "x"})
    except SystemExit:
        pass
t("unknown hook = error", '"error"' in b2.getvalue(), b2.getvalue())

print("hook edit ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
