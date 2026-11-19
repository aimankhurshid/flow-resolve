"""E2E run 2026-11-19: clips_make crashed ('str' object has no attribute 'get') when given clip ids from the CLI, and a
version that can't exist for a clip (With context with no setup line) vanished without a word. Now ids are looked up
in episode.json (setup taken from the found context, like the panel's fdSetup) and skipped versions come back as
`none` + a log line, shown in the panel as 'Not made: ...'."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(root, "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


by = {"C03": {"id": "C03", "start": 13.5, "end": 29.0, "hook": "To help the world flow.",
              "context": {"conf": "high", "setup": {"start": 13.0, "end": 13.5, "text": "You know?"}}},
      "C04": {"id": "C04", "start": 0.3, "end": 15.7, "hook": "If you were",
              "context": {"conf": "unclear", "setup": {"start": 0.0, "end": 0.3, "text": "x"}}},
      "C01": {"id": "C01", "start": 48.8, "end": 74.0, "hook": "As a president?", "context": None}}
c = E._clip_from_id(by, "C03")
ok(c["setup"] == {"start": 13.0, "end": 13.5, "text": "You know?"} and c["start"] == 13.5, "setup from context: %r" % c)
ok(by["C03"].get("setup") is None, "episode clip not changed in place")
ok(E._clip_from_id(by, "C04").get("setup") is None, "an unclear setup is not used (panel rule)")
ok(E._clip_from_id(by, "C01").get("setup") is None and E._clip_from_id(by, "C01")["title"], "no context: no setup")
ok("start" not in E._clip_from_id(by, "C99"), "unknown id has no start (cmd_clips_make fails on it)")
ok(E.VARIANT_NONE["context"] and E.VARIANT_LABEL["context"] == "With context", "skip reasons/labels")
src = open(os.path.join(root, "engine", "flow_engine.py")).read()
ok("none.append(" in src and "same=same, none=none)" in src, "clips_made reports skipped versions")
ui = open(os.path.join(root, "plugin", "index.html")).read()
ok("(r.none||[]).forEach" in ui and "' Not made: '" in ui, "panel shows 'Not made: ...'")
ok("bad_v = [v for v in variants if v not in FE.VARIANT_LABEL]" in src and src.index("bad_v = [") < src.index("p = project()", src.index("def cmd_clips_make")),
   "unknown version name fails before touching Resolve (E2E part 2: 'reordered' made a 2nd Spoken)")
import flow_episode as FE
ok("reordered" not in FE.VARIANT_LABEL and "reorder" in FE.VARIANT_LABEL, "version ids")
print("clips_make_ids_test OK")
