"""Plan once: a build saves the plan it was given (his edits); plan with reuse returns it; without reuse it re-plans."""
import contextlib, io, json, os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E

d = os.path.join(E.CACHE, "k1"); os.makedirs(d)
json.dump({"fps": 30.0, "start": 108000, "end": 108300, "cuts": [],
           "words": [["hey", 108000, 108010], ["there.", 108012, 108030], ["okay", 108040, 108060]]}, open(os.path.join(d, "words.json"), "w"))


def run(fn, arg):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fn(arg)
    return [json.loads(l) for l in out.getvalue().splitlines() if l.startswith("{")][-1]


fresh = run(E.cmd_plan, {"key": "k1", "look": "viral"})
assert fresh["type"] == "planned" and not fresh.get("saved")
fresh["captions"][0]["text"] = "MY EDIT"
E.save_plan(dict(fresh))                        # what cmd_build does first
again = run(E.cmd_plan, {"key": "k1", "look": "viral", "reuse": True})
assert again["saved"] and again["captions"][0]["text"] == "MY EDIT", again
assert "type" not in json.load(open(os.path.join(d, "plan.json")))
over = run(E.cmd_plan, {"key": "k1", "look": "viral"})   # Start over
assert over["captions"][0]["text"] != "MY EDIT" and not over.get("saved")
print("plan once engine ok")
# panel reopening asks only for a saved plan: none -> no_plan (never a fresh plan behind his back)
os.remove(os.path.join(d, "plan.json"))
assert run(E.cmd_plan, {"key": "k1", "reuse": True, "only_saved": True})["type"] == "no_plan"
assert not os.path.exists(os.path.join(d, "plan.json"))
print("panel reopen plan ok")
# panel opened on the FLOW build itself (another key): it finds the plan whose build is this timeline
E.save_plan(dict(fresh, built="Clip FLOW v2"))
os.makedirs(os.path.join(E.CACHE, "k2"))
json.dump(json.load(open(os.path.join(d, "words.json"))), open(os.path.join(E.CACHE, "k2", "words.json"), "w"))
got = run(E.cmd_plan, {"key": "k2", "reuse": True, "only_saved": True, "timeline": "Clip FLOW v2"})
assert got["type"] == "planned" and got["key"] == "k2" and got["captions"][0]["text"] == "MY EDIT" and got["adopted_from"] == "k1", got
assert run(E.cmd_plan, {"key": "k2", "reuse": True, "only_saved": True, "timeline": "Other FLOW v1"})["key"] == "k2"
print("plan adopted on the build ok")
