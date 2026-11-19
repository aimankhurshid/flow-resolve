"""Aiman 2026-11-19: 'mark it so that flow knows this source video has been cut up'. source_done keeps the list of
clips made from a source (survives deleting their timelines), the episode payload carries it, clips already used get
the 'used' tag, done:false clears it."""
import json, os, sys, tempfile

tools = tempfile.mkdtemp()
os.environ["FLOW_TOOLS"] = tools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


key = "m_test"
os.makedirs(os.path.join(E.EPI, key), exist_ok=True)
E.DONE_FILE = os.path.join(tools, "sources_done.json")
json.dump({"key": key, "file": "/v/George washington.mp4", "duration": 78,
           "clips": [{"id": "C01", "start": 48.8, "end": 74.0, "tags": ["reaction"]},
                     {"id": "C04", "start": 0.3, "end": 15.7, "tags": ["moment"]}]},
          open(os.path.join(E.EPI, key, "episode.json"), "w"))
json.dump([{"id": "S01", "variant": "spoken", "timeline": "GW-02 Spoken 56s", "start": 22, "end": 76.5, "status": "keep"}],
          open(os.path.join(E.EPI, key, "made.json"), "w"))
seen = []
E.emit = lambda kind, **kw: seen.append(dict(kw, type=kind))
E.log = lambda m: None
E.get_tag = lambda f: "GW"
E._smart = lambda k: []
E._alive_made = lambda m: m
E.cmd_source_done({"key": key})
info = seen[-1]["info"]
ok(seen[-1]["done"] and info["tag"] == "GW" and info["clips"][0]["timeline"] == "GW-02 Spoken 56s", "record: %r" % info)
# the made list is emptied (timelines deleted) -> marking again keeps the old clips
json.dump([], open(os.path.join(E.EPI, key, "made.json"), "w"))
E.cmd_source_done({"key": key})
ok(len(seen[-1]["info"]["clips"]) == 1, "clips survive deleting their timelines: %r" % seen[-1]["info"])
ep = E._episode_payload(key)
ok(ep["done"] and ep["done"]["clips"], "payload carries the record")
used = {c["id"]: c for c in ep["clips"]}
ok(used["C01"].get("used") and "used" in used["C01"]["tags"], "C01 (inside S01 22-76.5) is used: %r" % used["C01"])
ok(not used["C04"].get("used"), "C04 (0-15 s) is not used")
E.cmd_source_done({"key": key, "done": False})
ok(not seen[-1]["done"] and E.source_done_info(key) is None, "done:false clears it")
ok("source_done" in E.COMMANDS, "command registered")
ui = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin", "index.html")).read()
ok("runJob('source_done'" in ui and "fdDoneShow(list)" in ui, "panel button + line")
print("source_done_test OK")
