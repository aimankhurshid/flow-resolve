"""Rebuild keeps the hooks (bug 2026-11-16: Rebuild dropped Hook #6 and the words under it). Build takes the saved
hooks off the plan (their captions come back), builds, then puts each hook back; a hook that can't go back is
reported and never fails the build."""
import json, os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


hook = {"id": "FLOW hook 6 - people", "preset": 6, "words": [["People", 33, 40], ["pays,", 61, 71]],
        "caps": [{"start": 31, "end": 52, "text": "People being mad"}, {"start": 52, "end": 76, "text": "at you, pays,"}],
        "texts": [{"start": 76, "old": "makes a lot of", "new": "makes a lot"}]}
caps = [{"start": 2, "end": 22, "text": "But guess what?"}, {"start": 76, "end": 96, "text": "makes a lot"}]
back = E.unhook_captions(caps, hook)
ok([c["text"] for c in back] == ["But guess what?", "People being mad", "at you, pays,", "makes a lot of"],
   "hook captions come back in order and moved words go home: %r" % [c["text"] for c in back])

# cmd_build hands the un-hooked plan and the hooks to _build
seen = {}
E.save_plan = lambda pl: seen.setdefault("saved", json.loads(json.dumps(pl)))
E.project = lambda: type("P", (), {"GetCurrentTimeline": lambda s: "src"})()
E.plan_timeline = lambda p, k: "src"
E.flow_base = lambda p, t: None
E.same_timeline = lambda a, b: True
E.R = lambda strict=True: type("A", (), {"GetCurrentPage": lambda s: None, "OpenPage": lambda s, x: True})()
E.freeze_guard = lambda s: None
E.stop_guard = lambda g: None
E.drop_temp = lambda *a: None
E._build = lambda p, src, plan, temps, hooks=(): seen.update(caps=[c["text"] for c in plan["captions"]], hooks=hooks)
E.cmd_build({"key": "k1", "captions": [dict(c) for c in caps], "hooks": [hook]})
ok(seen.get("hooks") == [hook], "the saved hooks are handed to the build to put back: %r" % seen.get("hooks"))
ok(seen.get("caps") == ["But guess what?", "People being mad", "at you, pays,", "makes a lot of"],
   "the build gets the hook's words as captions: %r" % seen.get("caps"))
ok(seen["saved"]["hooks"] == [], "the plan saved before building has no hooks (they are re-placed after)")

# replace_hooks: one goes back, one fails softly, fail() is restored, no SystemExit
calls = []


def fake_apply(args):
    calls.append(args)
    if args["preset"] == 9:
        E.fail("Hook style #9 is missing a layer.")
    return {"copy": "FLOW hook %d copy" % args["preset"]}


E._hook_apply = fake_apply
real = E.fail
placed, lost = E.replace_hooks("k1", "Clip FLOW v3", [hook, dict(hook, id="h9", preset=9)])
ok(placed == ["FLOW hook 6 copy"] and lost and lost[0]["id"] == "h9" and "missing a layer" in lost[0]["why"],
   "one placed, one reported: %r %r" % (placed, lost))
ok(calls[0]["timeline"] == "Clip FLOW v3" and calls[0]["words"] == hook["words"], "same words, on the new timeline")
ok(E.fail is real, "fail() must be restored after re-placing hooks")
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine", "flow_engine.py")).read()
tail = src[src.index("placed, lost = replace_hooks("):][:300]
ok("make_current(p, nt)" in tail, "after hooks go back on, the new build is opened again (a hook copy can leave another timeline open)")
print("rebuild hooks ok")
