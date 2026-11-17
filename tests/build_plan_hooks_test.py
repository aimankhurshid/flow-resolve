"""Bug 2026-11-17: after a build with hooks, the BUILD's own saved plan.json had hooks: [] (it was copied before the
hooks went back on, they were recorded only in the clip's plan), so the panel opened on the build couldn't find the
placed hook and Remove hook did nothing."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


for k in ("clip", "build"):
    os.makedirs(os.path.join(E.CACHE, k), exist_ok=True)
caps = [{"start": 1, "end": 9, "text": "a"}, {"start": 20, "end": 30, "text": "b"}]
hook = {"id": "GW hook 10", "preset": 10, "words": [["x", 10, 15]], "off": [10], "caps": [{"start": 10, "end": 18, "text": "x"}]}
# state after cmd_build: build plan copied with hooks [], clip plan then got the hook record from _hook_apply
E.save_plan({"key": "build", "built": "GW-01 Spoken v1", "hooks": [], "captions": caps + [{"start": 10, "end": 18, "text": "x"}], "size": "small"})
E.save_plan({"key": "clip", "built": "GW-01 Spoken v1", "hooks": [hook], "captions": caps})
E.mirror_hooks_to_build("clip", "build")
bp = json.load(open(os.path.join(E.CACHE, "build", "plan.json")))
ok([h["id"] for h in bp["hooks"]] == ["GW hook 10"], "build plan has the placed hook: %r" % bp["hooks"])
ok(bp["captions"] == caps, "build plan captions match the clip plan (hidden ones gone): %r" % bp["captions"])
ok(bp["key"] == "build" and bp["built"] == "GW-01 Spoken v1" and bp["size"] == "small", "key/built/other fields kept")
# same key or no build plan: nothing happens, no crash
E.mirror_hooks_to_build("clip", "clip")
E.mirror_hooks_to_build("clip", "nope")
ok(not os.path.exists(os.path.join(E.CACHE, "nope", "plan.json")), "no plan made for a missing build key")
src = open(os.path.join(ROOT, "engine", "flow_engine.py")).read()
tail = src[src.index("placed, lost = replace_hooks(plan"):][:200]
ok("mirror_hooks_to_build(plan[\"key\"], tl_key(p, nt))" in tail, "cmd_build copies the hooks to the build's plan after putting them back")
print("build plan hooks ok")
