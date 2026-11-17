"""Runs cmd_scratch against a fake Resolve. No Resolve needed."""
import sys, os, json, io, contextlib, importlib.util
os.environ["FLOW_TOOLS"] = "/tmp/flow_test_tools"
spec = importlib.util.spec_from_file_location("fe", os.path.join(os.path.dirname(__file__), "..", "engine", "flow_engine.py")
    if os.path.exists(os.path.join(os.path.dirname(__file__), "..", "engine", "flow_engine.py")) else os.path.join(os.path.dirname(__file__), "..", "flow_engine.py"))
fe = importlib.util.module_from_spec(spec); spec.loader.exec_module(fe)

class Item:
    def __init__(s, n): s.n = n
class TL:
    def __init__(s, n): s.n = n
    def GetName(s): return s.n
    def GetMediaPoolItem(s): return Item(s.n)
class Folder:
    def __init__(s, n): s.n, s.moved = n, []
    def GetName(s): return s.n
    def GetSubFolderList(s): return []
class MP:
    def __init__(s): s.root = Folder("Master"); s.made = []; s.moves = []
    def GetRootFolder(s): return s.root
    def AddSubFolder(s, parent, name): f = Folder(name); s.made.append(name); return f
    def MoveClips(s, items, folder): s.moves.append(([i.n for i in items], folder.n)); return True
class Proj:
    def __init__(s, names, cur): s.tls = [TL(n) for n in names]; s.cur = [t for t in s.tls if t.n == cur][0]; s.mp = MP()
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, k): return s.tls[k-1]
    def GetCurrentTimeline(s): return s.cur
    def GetMediaPool(s): return s.mp

names = ["Ep1", "Ep1 FLOW v1", "Ep1 FLOW v2", "Ep1 TIGHT v1", "Ep1 ORDD v1", "Ep1 ORDER v3", "My FLOW notes", "Clip FLOWv1"]
P = Proj(names, "Ep1 FLOW v2")
fe.project = lambda: P
fe.save = lambda: None
def run(args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): fe.cmd_scratch(args)
    return json.loads(buf.getvalue().strip().splitlines()[-1])

r = run({"apply": False})
assert r["names"] == ["Ep1 FLOW v1", "Ep1 TIGHT v1", "Ep1 ORDD v1", "Ep1 ORDER v3"], r   # open timeline + normal names untouched
r = run({"apply": True})
assert r["moved"] == 4 and P.mp.made == ["FLOW", "Extras", "Temp"] and P.mp.moves[0][1] == "Temp", (r, P.mp.moves)
assert "Ep1 FLOW v2" not in P.mp.moves[0][0] and "Ep1" not in P.mp.moves[0][0]
print("engine scratch test ok:", r["names"])
