"""Live check: with a FLOW build open, analyze must switch to the clean timeline, build once, and move older FLOW builds to the Old bin."""
import json, subprocess, tempfile
T = "/Volumes/AimanTB/Resolve_Work/FlowTools"; PY = "/Volumes/FlowEnv/venv/bin/python"
def run(cmd, args):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump(args, f); f.close()
    r = subprocess.run([PY, T + "/app/flow_engine.py", cmd, f.name], capture_output=True, text=True, timeout=150)
    evs = []
    for ln in r.stdout.splitlines():
        try: evs.append(json.loads(ln))
        except ValueError: pass
    return evs, r.stderr[-300:]
evs, err = run("analyze", {})
for e in evs:
    if e.get("type") == "log": print("log:", e["msg"][:160], flush=True)
an = next((e for e in evs if e.get("type") == "analyzed"), None)
print("analyzed:", an and (an["timeline"], an["key"], an.get("cached")), evs[-1] if not an else "", err, flush=True)
if an:
    evs, err = run("plan", {"key": an["key"], "look": "viral", "pacing": "balanced", "words": "auto", "size": "medium", "punch": [],
                            "hook": {"preset": int(__import__("sys").argv[1]), "mode": "adapt", "timing": "speech", "lines": []}, "disable_old_titles": True, "pill": ""})
    pl = next((e for e in evs if e.get("type") == "planned"), None)
    print("plan:", "ok" if pl else evs[-1:], flush=True)
    if pl:
        evs, err = run("build", pl)
        for e in evs:
            if e.get("type") == "log": print("log:", e["msg"][:160], flush=True)
            if e.get("type") in ("built", "error"): print(e["type"], json.dumps({k: e[k] for k in e if k != "type"}), flush=True)
