"""Freeze catcher. Started next to a long Resolve call (build, apply, hook); if the call isn't done in time it records
WHY Resolve is stuck before anything is stopped: a sample of every Resolve thread, the FLOW steps up to the freeze and
what FLOW knew about Resolve at that moment. Then it prints the "Resolve froze" error on the engine's stdout and stops
the engine (the stuck scripting call holds Python's lock, so the engine can't do this itself).

usage: flow_freeze.py <engine pid> <seconds> <error event json> <steps file> <context file> <freezes dir>
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

# frames seen in the Resolve deadlock (thread samples 2026-11-15/16)
KNOWN = ["SyncProjectSettings", "LoadDocScriptVal", "MediaPropCache::QueryProps", "FuAction::Trigger",
         "ImportTimeline", "InsertFusionTitle", "libFusionPage", "psynch_mutexwait", "GetBlurSupport"]


def summarize(sample_txt):
    """Which known deadlock frames are in the sample, and the main thread's deepest named frames."""
    try:
        txt = open(sample_txt, errors="replace").read()
    except OSError:
        return {"error": "no sample"}
    found = {k: txt.count(k) for k in KNOWN if k in txt}
    main = ""
    m = re.search(r"com\.apple\.main-thread.*?\n(.*?)(?:\n\s*\d+ Thread_|\Z)", txt, re.S)
    if m:
        frames = re.findall(r"([A-Za-z_][\w:~<>]*\([^)]*\)|\?\?\? \(in [\w.]+\))", m.group(1))
        main = " > ".join(f.split("(")[0] if not f.startswith("???") else f for f in frames[-12:])
    return {"known_frames": found, "main_thread_tail": main}


def catch(pid, steps, ctx, base):
    out = os.path.join(base, time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out, exist_ok=True)
    rp = subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True).stdout.split()
    if rp:
        subprocess.run(["sample", rp[0], "3", "-file", os.path.join(out, "sample.txt")],
                       capture_output=True, timeout=30)
    for f, name in ((steps, "steps.log"), (ctx, "context.json")):
        try:
            shutil.copy(f, os.path.join(out, name))
        except OSError:
            pass
    last = ""
    try:
        last = open(steps).read().strip().splitlines()[-1]
    except (OSError, IndexError):
        pass
    info = {"engine_pid": pid, "resolve_pid": rp[0] if rp else None, "stuck_at": last,
            **summarize(os.path.join(out, "sample.txt"))}
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(info, f, indent=1)
    return out, info


def main():
    pid, secs, msg, steps, ctx, base = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
    time.sleep(secs)
    try:
        os.kill(pid, 0)
    except OSError:
        return          # the engine already finished
    ev = json.loads(msg)
    try:
        out, info = catch(pid, steps, ctx, base)
        ev["msg"] += " (Freeze details saved: %s)" % out
        ev["freeze_dir"], ev["stuck_at"] = out, info.get("stuck_at")
    except Exception as e:     # catching must never keep the error from reaching the panel
        ev["catch_error"] = str(e)
    print(json.dumps(ev), flush=True)
    os.kill(pid, signal.SIGKILL)


if __name__ == "__main__":
    main()
