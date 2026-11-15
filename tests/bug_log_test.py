"""Engine problems land in FlowTools/bugs.jsonl; a Python crash saves a dump folder (trace, args, steps) and its path
reaches the panel; a nearly full SSD stops heavy jobs before they start."""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ENG = os.path.join(HERE, "..", "engine", "flow_engine.py")
tools = tempfile.mkdtemp()
env = dict(os.environ, FLOW_TOOLS=tools)
def run(cmd, arg, **e):
    a = os.path.join(tools, "a.json"); json.dump(arg, open(a, "w"))
    r = subprocess.run([sys.executable, ENG, cmd, a], capture_output=True, text=True, timeout=60, env=dict(env, **e))
    return [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")], r.returncode
bugs = lambda: [json.loads(l) for l in open(os.path.join(tools, "bugs.jsonl"))]
# crash: story with junk args raises inside the command (offline, no Resolve needed)
evs, rc = run("story", {"nonsense": 1})
err = evs[-1]
assert rc == 1 and err["type"] == "error", evs
d = err["crash_dir"]
assert "Details saved" in err["msg"] and "KeyError" in err["msg"] and os.path.exists(os.path.join(d, "trace.txt")), err
assert json.load(open(os.path.join(d, "args.json"))) == {"nonsense": 1}
assert bugs()[-1]["kind"] == "crash" and bugs()[-1]["cmd"] == "story", bugs()
# full disk: heavy job refused, logged
evs, rc = run("build", {}, FLOW_MIN_FREE_GB="1e9")
assert rc == 1 and "almost full" in evs[-1]["msg"], evs
assert bugs()[-1]["kind"] == "fail" and bugs()[-1]["cmd"] == "build"
assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", bugs()[-1]["at"]), bugs()[-1]
print("bug log ok")
