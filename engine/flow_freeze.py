"""Freeze catcher. Started next to a long Resolve call (build, apply, hook); if the call isn't done in time it records
WHY Resolve is stuck before anything is stopped: a sample of every Resolve thread, the FLOW steps up to the freeze and
what FLOW knew about Resolve at that moment. Then it prints the "Resolve froze" error on the engine's stdout and stops
the engine (the stuck scripting call holds Python's lock, so the engine can't do this itself).

usage: flow_freeze.py <engine pid> <seconds> <error event json> <steps file> <context file> <freezes dir>
       flow_freeze.py --calls <engine pid> <heartbeat file> <error event json> <steps file> <context file> <freezes dir>
The --calls mode watches the engine's heartbeat ("<start> <limit> <call>" while a Resolve call runs) for the whole
job and fires when one single call runs past its limit.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

# frames seen in the Resolve deadlock (thread samples 2026-11-15/16)
KNOWN = ["SyncProjectSettings", "LoadDocScriptVal", "MediaPropCache::QueryProps", "FuAction::Trigger",
         "ImportTimeline", "InsertFusionTitle", "libFusionPage", "psynch_mutexwait", "GetBlurSupport"]


def bug_timestamp():
    """Match the UTC ISO-8601 millisecond format used by the panel."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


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
    if rp and os.environ.get("FLOW_FREEZE_SAMPLE", "1") != "0":     # tests set 0: never sample the live Resolve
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


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_beat(path):
    """(start, limit, call) of the Resolve call running now, or None when idle."""
    try:
        parts = open(path).read().split()
        return float(parts[0]), float(parts[1]), parts[2]
    except (OSError, ValueError, IndexError):
        return None


def fire(pid, msg, steps, ctx, base, extra=None):
    ev = json.loads(msg)
    ev.update(extra or {})
    try:
        out, info = catch(pid, steps, ctx, base)
        if extra:
            info.update(extra)
            with open(os.path.join(out, "summary.json"), "w") as f:
                json.dump(info, f, indent=1)
        ev["msg"] += " (Freeze details saved: %s)" % out
        ev["freeze_dir"], ev["stuck_at"] = out, info.get("stuck_at")
    except Exception as e:     # catching must never keep the error from reaching the panel
        ev["catch_error"] = str(e)
    try:   # the bug log (FlowTools/bugs.jsonl, next to the freezes folder)
        with open(os.path.join(os.path.dirname(base), "bugs.jsonl"), "a") as f:
            f.write(json.dumps({"at": bug_timestamp(), "cmd": ev.get("cmd"), "kind": "freeze",
                                "msg": ev.get("msg", "")[:500], "dir": ev.get("freeze_dir"),
                                "stuck_call": ev.get("stuck_call"), "stuck_at": ev.get("stuck_at")}) + "\n")
    except OSError:
        pass
    print(json.dumps(ev), flush=True)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def watch_calls(pid, beat, msg, steps, ctx, base, poll=0.5):
    while alive(pid):
        b = read_beat(beat)
        if b and time.time() - b[0] > b[1]:
            if alive(pid) and read_beat(beat) == b:     # still the same call: not one that just returned
                fire(pid, msg, steps, ctx, base, {"stuck_call": b[2], "stuck_for": round(time.time() - b[0], 1)})
            return
        time.sleep(poll)


def main():
    if sys.argv[1] == "--calls":
        a = sys.argv[2:]
        return watch_calls(int(a[0]), a[1], a[2], a[3], a[4], a[5])
    pid, secs, msg, steps, ctx, base = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
    time.sleep(secs)
    if alive(pid):      # else the engine already finished
        fire(pid, msg, steps, ctx, base)


if __name__ == "__main__":
    main()
