#!/usr/bin/env python3
"""FLOW engine for DaVinci Resolve Studio.

Commands (JSON events are printed one per line on stdout):
  analyze                -> transcribe + align the current timeline (cached)
  plan   <params.json>   -> captions + roles + hook plan  (writes plan.json)
  build  <plan.json>     -> new timeline with real title clips, text, sizes
  preview <args.json>    -> fast low-res render of a frame range
  status                 -> environment check
"""
import sys, os, json, re, glob, zipfile, uuid, subprocess, hashlib, time, shutil, math, array, itertools
from datetime import datetime, timezone

TOOLS = os.environ.get("FLOW_TOOLS", "/Volumes/AimanTB/Resolve_Work/FlowTools")
ENV = os.environ.get("FLOW_ENV", "/Volumes/FlowEnv")
SPARSE = TOOLS + "/FlowEnv.sparseimage"
CACHE = TOOLS + "/cache"
COMPS = TOOLS + "/comps"
HOOKS_DRT = TOOLS + "/stylized_hooks.drt"
HOOKS_CAT = TOOLS + "/hooks_catalog.json"
FFMPEG = os.environ.get("FLOW_FFMPEG", "/opt/homebrew/bin/ffmpeg")
WHISPER = os.environ.get("FLOW_WHISPER", "/opt/homebrew/bin/whisper-cli")
WMODEL = TOOLS + "/models/ggml-large-v3-turbo-q5_0.bin"
# Whisper copies the style of the text it was given: started without punctuation, it writes a whole clip in lowercase
# with no full stops ("who this is george george", George 0m22, 2026-11-16). A plain spoken example keeps it in sentences.
# (A prompt with questions in it made it write dialogue dashes "- Who are you…".) Second one is the retry.
WHISPER_PROMPTS = ["Yeah, I think so. That's what I said.", "Okay. So, here's the thing, right?"]


def punctuated(texts):
    """Does a transcript read like sentences? False for long lowercase runs without full stops or commas."""
    ws = " ".join(texts).split()
    if len(ws) < 20:
        return True
    marks = sum(1 for w in ws if w[-1:] in ".?!,")
    caps = sum(1 for w in ws if w[:1].isupper())
    return marks / len(ws) > 0.03 or caps / len(ws) > 0.08


def clean_word(t):
    """A spoken word as a caption shows it: no dialogue dashes whisper sometimes puts in front ("- Who")."""
    return str(t).strip().lstrip("-\u2013\u2014").strip()
UUID_RE = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
CLIP_RE = r'<Element>\s*<Sm2TiVideoClip .*?</Sm2TiVideoClip>\s*</Element>'

for d in (CACHE, COMPS):
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass  # SSD not connected: main() reports it properly instead of a traceback here


# ---------------------------------------------------------------- events
_events = []   # this run's events, for the clip journal (flow_journal)


def emit(kind, **kw):
    print(json.dumps({"type": kind, **kw}), flush=True)
    if kind not in ("log", "progress") and len(_events) < 200:
        _events.append({"type": kind, **kw})


FREEZES = os.path.join(TOOLS, "freezes")
STEPS = os.path.join(FREEZES, "steps_%d.log" % os.getpid())
CTX = os.path.join(FREEZES, "ctx_%d.json" % os.getpid())
_ctx = {}


def log(msg):
    emit("log", msg=msg)
    try:   # the freeze catcher reads where we were (flow_freeze.py)
        os.makedirs(FREEZES, exist_ok=True)
        with open(STEPS, "a") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
    except OSError:
        pass


def note(**kw):
    """What FLOW knows about Resolve right before a risky call, for the freeze catcher."""
    _ctx.update(kw, at=time.strftime("%H:%M:%S"))
    try:
        os.makedirs(FREEZES, exist_ok=True)
        with open(CTX, "w") as f:
            json.dump(_ctx, f, indent=1)
    except OSError:
        pass


def archive_dead_artifacts(now=None):
    """Move old dead-process heartbeat and fault files aside without losing crash evidence."""
    import errno
    import uuid
    now = time.time() if now is None else now
    try:
        entries = list(os.scandir(FREEZES))
    except OSError:
        return
    for entry in entries:
        match = re.fullmatch(r"(?:beat_(\d+)|fault_(\d+)\.log)", entry.name)
        if not match:
            continue
        try:
            if not entry.is_file(follow_symlinks=False) or now - entry.stat(follow_symlinks=False).st_mtime < 60:
                continue
            pid = int(match.group(1) or match.group(2))
            if pid <= 0:
                continue
            try:
                os.kill(pid, 0)
            except OSError as error:
                if error.errno != errno.ESRCH:
                    continue
            else:
                continue
            archive = os.path.join(FREEZES, "dead_processes")
            os.makedirs(archive, exist_ok=True)
            os.rename(entry.path, os.path.join(archive, entry.name + "." + uuid.uuid4().hex))
        except OSError:
            continue


def _clean_steps():
    for f in (STEPS, CTX, os.path.join(FREEZES, "beat_%d" % os.getpid()), os.path.join(FREEZES, "fault_%d.log" % os.getpid())):
        try:
            os.remove(f)
        except OSError:
            pass


import atexit
atexit.register(_clean_steps)


BUGS = os.path.join(TOOLS, "bugs.jsonl")
CMD = sys.argv[1] if __name__ == "__main__" and len(sys.argv) > 1 else None


def bug(kind, msg, **kw):
    """One line per problem in FlowTools/bugs.jsonl (full runs leave a record even when nobody reads the panel)."""
    try:
        with open(BUGS, "a") as f:
            f.write(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"), cmd=CMD, kind=kind, msg=str(msg)[:500], **kw)) + "\n")
    except OSError:
        pass


def fail(msg):
    bug("fail", msg)
    emit("error", msg=msg)
    sys.exit(1)


def resolve_alive():
    try:
        return bool(subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception:
        return True       # can't tell: don't claim it died


def crash_report(since):
    """Newest macOS crash report for Resolve written after `since`, if any."""
    d = os.path.expanduser("~/Library/Logs/DiagnosticReports")
    try:
        fs = [os.path.join(d, f) for f in os.listdir(d) if f.startswith("Resolve")]
    except OSError:
        return None
    fs = [f for f in fs if os.path.getmtime(f) >= since]
    return max(fs, key=os.path.getmtime) if fs else None


def dump_crash(trace, arg_file=None):
    """Save what we know about an engine crash: traceback, the job's arguments, steps, context."""
    out = os.path.join(FREEZES, "crash_" + time.strftime("%Y%m%d_%H%M%S"))
    try:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "trace.txt"), "w") as f:
            f.write(trace)
        for src, name in ((STEPS, "steps.log"), (CTX, "context.json"), (arg_file, "args.json")):
            if src and os.path.exists(src):
                shutil.copy(src, os.path.join(out, name))
        return out
    except OSError:
        return None


HEAVY = {"build", "analyze", "pvsource", "preview", "export", "clips_make", "clip_preview", "tighten", "reorder",
         "episode", "scratch", "autocap_next"}
MIN_FREE = float(os.environ.get("FLOW_MIN_FREE_GB", "1"))


def check_disk(cmd):
    if cmd not in HEAVY:
        return
    try:
        free = shutil.disk_usage(TOOLS).free / 1e9
    except OSError:
        return
    if free < MIN_FREE:
        fail("The SSD is almost full (%.1f GB free). Free some space, then try again." % free)


# One engine talks to Resolve at a time, across processes (panel, terminal, a second panel, a leftover engine).
# Two engines calling Resolve at once deadlocked it on 2026-11-16 (a panel tl_video poll hit MediaPropCache during a
# build's timeline import). flock is dropped by the OS when the holder dies, even on SIGKILL: no stale lock.
POLLS = {"status", "tl_video", "shape_now"}      # background polls: skip when busy instead of waiting
LOCK_WAIT = float(os.environ.get("FLOW_LOCK_WAIT", "20"))
_lock_fd = None


# Quiet window: Resolve keeps working after a heavy job (it encoded in the background right after a build) and crashed
# in its own script-connect code (RemoteApp::Connect, SIGSEGV) when a panel poll connected then (2026-11-16 07:31).
# Heavy jobs mark "quiet until now + QUIET_S"; polls answer busy without connecting to Resolve until then.
QUIET_S = float(os.environ.get("FLOW_QUIET_S", "15"))
QUIET_FILE = os.path.join(TOOLS, "quiet_until")
QUIET_AFTER = HEAVY | {"apply", "hook_apply", "hook_remove", "clips_shape", "story_apply", "watermark", "tidy"}   # real Resolve work


def _mark_quiet():
    try:
        with open(QUIET_FILE, "w") as f:
            f.write("%.3f" % (time.time() + QUIET_S))
    except OSError:
        pass


def quiet_left():
    """Seconds left in the quiet window after a heavy job (0 when none)."""
    try:
        return max(0.0, float(open(QUIET_FILE).read().strip()) - time.time())
    except (OSError, ValueError):
        return 0.0


# Resolve's own busy moments (2026-11-17): it crashed in RemoteApp::Connect 12 s after making a timeline backup, and a
# check hung while it was starting up. Polls don't connect then; jobs (he pressed a button) still run.
RESOLVE_LOG = os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/logs/ResolveDebug.txt")
START_QUIET_S = float(os.environ.get("FLOW_START_QUIET_S", "90"))
SELF_QUIET_S = float(os.environ.get("FLOW_SELF_QUIET_S", "20"))
SELF_BUSY = re.compile(r"\| (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ \| .*(timeline backup is created|Start saving project|"
                       r"Saving project took|Template changes detected|Loading project|Entering sleep mode|Exiting sleep mode)")


def resolve_age():
    """Seconds since Resolve started (None when it isn't running or ps can't tell)."""
    try:
        pid = subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True, timeout=5).stdout.split()
        if not pid:
            return None
        out = subprocess.run(["ps", "-o", "etime=", "-p", pid[0]], capture_output=True, text=True, timeout=5).stdout.strip()
        parts = out.replace("-", ":").split(":")          # [[dd-]hh:]mm:ss
        n = [int(x) for x in parts]
        mul = [1, 60, 3600, 86400]
        return sum(v * mul[i] for i, v in enumerate(reversed(n)))
    except Exception:
        return None


def resolve_self_busy(log=RESOLVE_LOG, now=None, window=SELF_QUIET_S):
    """Seconds left of a quiet window after Resolve's own save/backup/template scan (read from its log), 0 if none."""
    now = time.time() if now is None else now
    try:
        if now - os.path.getmtime(log) > window:
            return 0.0                                     # log untouched lately: nothing recent in it
        with open(log, "rb") as f:
            f.seek(max(0, os.path.getsize(log) - 32768))
            tail = f.read().decode(errors="replace")
    except OSError:
        return 0.0
    last = 0.0
    for m in SELF_BUSY.finditer(tail):
        try:
            last = max(last, time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")))
        except ValueError:
            pass
    return max(0.0, last + window - now) if last else 0.0


def poll_quiet_reason():
    """Why a background poll should not connect right now ('' = go ahead)."""
    left = quiet_left()
    if left > 0:
        return "Resolve settling after the last job (%.0f s)" % left
    age = resolve_age()
    if age is not None and age < START_QUIET_S:
        return "Resolve settling: it started %d s ago" % age
    left = resolve_self_busy()
    if left > 0:
        return "Resolve settling: it is saving or backing up (%.0f s)" % left
    return ""


def resolve_lock(cmd, wait=None):
    """Take the Resolve lock. Polls emit {"type":"busy"} and exit 0 when another job holds it; jobs wait up to
    LOCK_WAIT seconds, then fail naming the job that holds it."""
    global _lock_fd
    import fcntl
    why = poll_quiet_reason() if cmd in POLLS else ""
    if why:                     # Resolve may be busy (after a job, starting up, saving): don't connect yet
        emit("busy", cmd=cmd, holder=why)
        sys.exit(0)
    path = os.path.join(TOOLS, "resolve.lock")
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError:
        return          # no FlowTools folder (status on a missing SSD): nothing to share it with
    end = time.time() + (0 if cmd in POLLS else (LOCK_WAIT if wait is None else wait))
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.time() >= end:
                try:
                    holder = os.pread(fd, 200, 0).decode(errors="replace").strip() or "another job"
                except OSError:
                    holder = "another job"
                os.close(fd)
                if cmd in POLLS:
                    emit("busy", cmd=cmd, holder=holder)
                    sys.exit(0)
                fail("Another FLOW job is using Resolve right now (%s). Wait for it to finish, then try again." % holder)
            time.sleep(0.25)
    os.ftruncate(fd, 0)
    os.pwrite(fd, ("%s pid %d" % (cmd, os.getpid())).encode(), 0)
    _lock_fd = fd       # held until this process exits
    if cmd in QUIET_AFTER:
        atexit.register(_mark_quiet)       # runs on every normal end (hard_exit runs atexit), success or fail


# ---------------------------------------------------------------- resolve
_R = None


def R(strict=True):
    """The (watched) Resolve app. strict=False returns None instead of failing the job when Resolve can't be reached."""
    global _R
    if _R:
        return _R
    sys.path.append("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules/")
    os.environ.setdefault("RESOLVE_SCRIPT_LIB",
                          "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so")
    try:
        import DaVinciResolveScript as d
    except ImportError:
        if not strict:
            return None
        fail("Resolve's scripting module wasn't found. Is DaVinci Resolve Studio installed in /Applications?")
    # the connect itself is watched too: a connect that never returns (Resolve crashed mid-connect, 2026-11-16) held
    # the Resolve lock and the panel's job queue for good, with no heartbeat for the call watcher to see
    beat("%.3f %g scriptapp" % (time.time(), CONNECT_LIMIT))
    try:
        raw = d.scriptapp("Resolve")
    finally:
        beat("")
    if not raw:
        if not strict:
            return None
        fail("Can't reach Resolve. Open Resolve Studio and set Preferences > General > External scripting to Local.")
    _R = watched(raw)
    return _R


# ---------------------------------------------------------------- call watcher
# Every Resolve call goes through Watched: it writes "<start> <limit> <call>" to a heartbeat file before the call and
# clears it after. flow_freeze.py --calls watches that file for the whole job, so a hang in ANY command (not only
# build) is caught at the call that hung, with a thread sample, instead of the panel spinning forever.
CALL_LIMIT = float(os.environ.get("FLOW_CALL_TIMEOUT", "90"))
CONNECT_LIMIT = float(os.environ.get("FLOW_CONNECT_TIMEOUT", "20"))
SLOW_CALLS = {"ImportTimelineFromFile": 300, "ImportMedia": 300, "SaveProject": 180, "DuplicateTimeline": 180,
              "CreateTimelineFromClips": 180, "AppendToTimeline": 180, "ExportTimeline": 180, "LoadProject": 300,
              "ImportFusionComp": 120, "CreateCompoundClip": 180, "DeleteTimelines": 120, "DeleteClips": 120}
BEAT = os.path.join(FREEZES, "beat_%d" % os.getpid())
_beat = None
_RT = None        # the type of Resolve's remote objects (PyRemoteObject); results of that type get wrapped too


def beat(text):
    global _beat
    try:
        if _beat is None:
            os.makedirs(FREEZES, exist_ok=True)
            _beat = open(BEAT, "w")
        _beat.seek(0)
        _beat.write(text[:200].ljust(200))   # fixed width: no truncate, the watcher never reads half a line
        _beat.flush()
    except OSError:
        pass


def _wrap(x):
    if _RT is not None and type(x) is _RT:
        return Watched(x)
    if isinstance(x, list):
        return [_wrap(v) for v in x]
    if isinstance(x, tuple):
        return tuple(_wrap(v) for v in x)
    if isinstance(x, dict):
        return {k: _wrap(v) for k, v in x.items()}
    return x


def _unwrap(x):
    if isinstance(x, Watched):
        return x._o
    if isinstance(x, list):
        return [_unwrap(v) for v in x]
    if isinstance(x, tuple):
        return tuple(_unwrap(v) for v in x)
    if isinstance(x, dict):
        return {k: _unwrap(v) for k, v in x.items()}
    return x


class Watched(object):
    __slots__ = ("_o",)

    def __init__(self, o):
        object.__setattr__(self, "_o", o)

    def __getattr__(self, name):
        a = getattr(self._o, name)
        if not callable(a):
            return _wrap(a)

        def call(*args, **kw):
            beat("%.3f %g %s" % (time.time(), SLOW_CALLS.get(name, CALL_LIMIT), name))
            try:
                return _wrap(a(*_unwrap(list(args)), **_unwrap(kw)))
            finally:
                beat("")
        return call

    def __setattr__(self, name, v):
        setattr(self._o, name, _unwrap(v))

    def __eq__(self, other):
        return self._o == (other._o if isinstance(other, Watched) else other)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self._o)

    def __bool__(self):
        return bool(self._o)

    def __repr__(self):
        return repr(self._o)


def watched(raw):
    global _RT
    _RT = type(raw)
    return Watched(raw)


def call_watch(cmd):
    """One watcher process per job (flow_freeze.py --calls). Never stops the job if it can't start."""
    catcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flow_freeze.py")
    if not os.path.exists(catcher):
        return None
    env = None
    if cmd in POLLS:
        # a background check that hangs is not a frozen Resolve (2026-11-17 05:20: it hung while Resolve was still
        # starting, Resolve itself was fine): no "force-quit" toast, the panel tries again later. No thread sample
        # either: attaching to Resolve every time a check is slow is extra load on it.
        ev = json.dumps({"type": "busy", "cmd": cmd, "froze": True,
                         "holder": "Resolve settling: it didn't answer the background check",
                         "msg": "Resolve didn't answer FLOW's background check (%s). FLOW tries again shortly." % cmd})
        env = dict(os.environ, FLOW_FREEZE_SAMPLE="0")
    else:
        ev = json.dumps({"type": "error", "froze": True, "cmd": cmd,
                         "msg": "Resolve stopped responding (%s). This is a Resolve bug. Force-quit Resolve "
                                "(Cmd+Option+Esc), open it again, then try again. Your original timeline is not changed."
                                % cmd.replace("_", " ")})
    try:
        beat("")
        sys.stdout.flush()
        w = subprocess.Popen([sys.executable, catcher, "--calls", str(os.getpid()), BEAT, ev, STEPS, CTX, FREEZES], env=env)
    except OSError:
        return None
    atexit.register(stop_guard, w)   # it holds our stdout: the panel's job ends only once it's gone too
    return w


def project():
    p = R().GetProjectManager().GetCurrentProject()
    if not p:
        fail("No project open.")
    return p


def timeline_by_name(p, name):
    for k in range(1, p.GetTimelineCount() + 1):
        t = p.GetTimelineByIndex(k)
        if t.GetName() == name:
            return t
    return None


def fps_of(t):
    return float(t.GetSetting("timelineFrameRate") or 30)


def tc(frame, fps):
    f = int(round(fps))
    return "%02d:%02d:%02d:%02d" % (frame // (3600 * f), (frame // (60 * f)) % 60, (frame // f) % 60, frame % f)


def text_tool(item):
    """Return the Fusion tool that holds the caption text (Template*, else any StyledText)."""
    try:
        comp = item.GetFusionCompByIndex(1)
    except Exception:
        return None
    if not comp:
        return None
    tools = list(comp.GetToolList().values())
    cand = [x for x in tools if x.Name.startswith("Template") and x.GetInput("StyledText") is not None]
    if not cand:
        cand = [x for x in tools if x.GetInput("StyledText") is not None]
    return cand[0] if cand else None


def save():
    R().GetProjectManager().SaveProject()


def timeline_names(p):
    return {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)}


def make_current(p, t):
    """Open t as the current timeline and read it back. Resolve ignores SetClipEnabled on a timeline that isn't current
    (returns False, clip stays on: seen live 2026-11-16 when Apply hid captions while the source clip was open)."""
    cur = p.GetCurrentTimeline()
    if not same_timeline(cur, t):
        p.SetCurrentTimeline(t)
    if not same_timeline(p.GetCurrentTimeline(), t):
        fail("Resolve wouldn't open %s. Open it yourself, then try again." % t.GetName())


def same_timeline(a, b):
    if a is None or b is None:
        return False
    try:
        ia, ib = a.GetUniqueId(), b.GetUniqueId()
        if ia and ib:
            return ia == ib
    except Exception:
        pass
    return a.GetName() == b.GetName()


def free_name(p, base):
    names = timeline_names(p)
    name, n = base, 1
    while name in names:
        n += 1
        name = "%s %d" % (base, n)
    return name


def temp_copy(p, src, label):
    """A working copy of `src` under a name nothing else uses. Stops if Resolve doesn't give a real copy:
    Resolve returns None when the name is taken, and then the 'current timeline' is still the user's edit."""
    name = free_name(p, "%s %s" % (src.GetName(), label))
    work = src.DuplicateTimeline(name)
    if not work or same_timeline(work, src) or work.GetName() != name:
        fail("Resolve couldn't make a working copy of %s. Nothing was changed." % src.GetName())
    p.SetCurrentTimeline(work)
    cur = p.GetCurrentTimeline()
    if not cur or cur.GetName() != name:
        drop_temp(p, [work], src)
        fail("Resolve didn't switch to the working copy. Nothing was changed.")
    return cur


def drop_temp(p, temps, keep):
    """Delete FLOW's own temp timelines. Never deletes `keep` (the user's timeline), whatever is passed in."""
    safe = [t for t in temps if t is not None and not same_timeline(t, keep)]
    try:
        if keep is not None:
            p.SetCurrentTimeline(keep)
        if safe:
            p.GetMediaPool().DeleteTimelines(safe)
    except Exception:
        pass


# ---------------------------------------------------------------- env
def ensure_env():
    if not os.path.isdir(ENV):
        log("Mounting FlowEnv disk image…")
        subprocess.run(["hdiutil", "attach", SPARSE, "-nobrowse"], capture_output=True)
    if not os.path.exists(ENV + "/venv/bin/python"):
        fail("FlowEnv not found. Check that the SSD is connected.")


def cmd_status(_):
    ok = {"ssd": os.path.isdir(TOOLS), "env": os.path.isdir(ENV), "whisper": os.path.exists(WHISPER),
          "model": os.path.exists(WMODEL), "hooks": os.path.exists(HOOKS_DRT)}
    import io, contextlib
    try:
        with contextlib.redirect_stdout(io.StringIO()):   # "Resolve not reachable" is a status here, not an error event
            p = project()
        t = p.GetCurrentTimeline()
        ok.update(resolve=True, project=p.GetName(), timeline=t.GetName() if t else None)
        if t:
            b = flow_base(p, t) or t        # on a FLOW build, everything works from the clean timeline it came from
            k = tl_key(p, b)
            ok.update(key=k, cached=os.path.exists(os.path.join(CACHE, k, "words.json")), base=b.GetName())
        ok.update(open_timeline(p, t))
    except (SystemExit, Exception):
        ok["resolve"] = False
    emit("status", **ok)


HOOK_LIB = re.compile(r"^(?:FLOW hook\b|[A-Z0-9]{2,4} hook \d+)")   # old "FLOW hook 6 - words" and short "GW hook 6"


def open_timeline(p, t):
    """Which clip the open timeline belongs to, decided once here for the panel's follow logic (docs/FOLLOW_TIMELINE.md):
    open_kind none | clip | build (a FLOW build: its clean source's key) | orphan (FLOW build, source gone: don't analyse
    it, its captions would stack) | hook_lib (a hook style copy, not a clip). open_key is None when there's nothing to follow."""
    if not t:
        return {"open_kind": "none", "open_key": None}
    name = t.GetName()
    if HOOK_LIB.search(name):
        return {"open_kind": "hook_lib", "open_key": None}
    if FLOW_SUFFIX.search(name):
        b = flow_base(p, t)
        return {"open_kind": "build", "open_key": tl_key(p, b)} if b else {"open_kind": "orphan", "open_key": None}
    out = {"open_kind": "clip", "open_key": tl_key(p, t)}
    try:   # the clean clip is open but its captions live on a build: name it so the panel can offer to open it
        pl = _jload(os.path.join(CACHE, out["open_key"], "plan.json"), {}) or {}
        bs = clip_builds(p, t)
        if bs:
            out["open_build"] = pl["built"] if pl.get("built") in bs else bs[-1]
    except Exception:
        pass
    return out


# ---------------------------------------------------------------- analyze
def tl_key(p, t):
    sig = [p.GetName(), t.GetName(), t.GetStartFrame(), t.GetEndFrame()]
    for it in t.GetItemListInTrack("video", 1) or []:
        sig.append([it.GetName(), it.GetStart(), it.GetEnd()])
    return hashlib.sha1(json.dumps(sig).encode()).hexdigest()[:12]


RENDER_MARK = os.path.join(CACHE, ".last_render")
SETTLE_S = float(os.environ.get("FLOW_SETTLE_S", "8"))


def mark_render():
    """Note when Resolve last rendered (renders switch to the Deliver page and back)."""
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(RENDER_MARK, "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def settle_after_render():
    """Builds that started seconds after a render froze Resolve (03:32 and 03:55 on 2026-11-16, main thread stuck in
    libFusionPage on a mutex); the build with no render before it went through. Wait until the last render is
    SETTLE_S seconds old before touching Fusion titles."""
    try:
        age = time.time() - float(open(RENDER_MARK).read().strip() or 0)
    except (OSError, ValueError):
        return 0.0
    wait = max(0.0, SETTLE_S - age)
    if wait > 0:
        log("Letting Resolve settle after the preview render (%d s)…" % math.ceil(wait))
        time.sleep(wait)
    return wait


def _render_once(p, t, out_dir, name, mark=None, w=270, h=480, audio=True, video=True, limit=900):
    """Render with FLOW's settings, then go back to the page the user was on.
    Saving/loading a render preset to restore the Deliver settings was tried (2026-11-12) and dropped:
    on Resolve 21.1 it switched the codec to APV and made the next renders audio-only."""
    page = None
    try:
        page = R().GetCurrentPage()
    except Exception:
        pass
    try:
        return _render_job(p, t, out_dir, name, mark, w, h, audio, video, limit)
    finally:
        try:   # rendering throws Resolve onto the Deliver page: go back to where the user was
            if page and R().GetCurrentPage() != page:
                R().OpenPage(page)
        except Exception:
            pass
        mark_render()   # a build waits SETTLE_S after this (settle_after_render)


def _start_render(p, job, wait=60):
    """Start the job and wait until Resolve really starts it. The first render of a session can sit on 'Ready'
    for a while (seen live on the 8 GB Mac), so the start is sent again instead of giving up after 10 s."""
    t0, tries = time.time(), 0
    while time.time() - t0 < wait:
        if tries < 3 and time.time() - t0 >= tries * 12:
            p.StartRendering([job], False)
            tries += 1
        st = p.GetRenderJobStatus(job).get("JobStatus")
        if p.IsRenderingInProgress() or st not in ("Ready", "Queued", None):
            return True
        time.sleep(0.2)
    return False


def _render_job(p, t, out_dir, name, mark, w, h, audio, video, limit):
    p.SetCurrentTimeline(t)
    if not p.SetCurrentRenderFormatAndCodec("mp4", "H264"):
        fail("Resolve wouldn't switch the render format to MP4 / H.264.")
    s = {"TargetDir": out_dir, "CustomName": name, "FormatWidth": w, "FormatHeight": h,
         "FrameRate": fps_of(t), "ExportVideo": video, "ExportAudio": audio, "AudioCodec": "aac",
         "AudioSampleRate": 48000}
    if mark:
        s.update(SelectAllFrames=False, MarkIn=mark[0], MarkOut=mark[1])
    else:
        s["SelectAllFrames"] = True
    # Resolve 21.1 ignores ExportVideo inside a bigger settings dict right after an audio-only render (Analyze),
    # so every render came out audio-only (checked live 2026-11-12). Set the two flags on their own first.
    p.SetRenderSettings({"ExportVideo": video, "ExportAudio": audio})
    if not p.SetRenderSettings(s):
        fail("Resolve refused the render settings.")
    job = p.AddRenderJob()
    if not job:
        fail("Couldn't add a render job.")
    if not _start_render(p, job):
        p.DeleteRenderJob(job)
        fail("Resolve didn't start the render (the job stayed on 'Ready'). Open the Deliver page once, then try again.")
    t0 = time.time()
    while p.IsRenderingInProgress():
        st = p.GetRenderJobStatus(job)
        emit("progress", stage="render", pct=st.get("CompletionPercentage", 0))
        time.sleep(0.5)
        if time.time() - t0 > limit:
            try:
                p.StopRendering()
            except Exception:
                pass
            p.DeleteRenderJob(job)
            fail("The render took longer than %d minutes, so I stopped it." % (limit // 60))
    st = p.GetRenderJobStatus(job)
    p.DeleteRenderJob(job)
    if st.get("JobStatus") != "Complete":
        err = st.get("Error", "")
        if "media not found" in err.lower():
            fail("Render failed: the original footage is offline (%s). Relink it in the Media Pool, "
                 "or turn on 'Use proxy media' in Deliver > Advanced settings." % err)
        fail("Render failed: %s" % st)
    return os.path.join(out_dir, name + ".mp4")


def has_video(path):
    try:
        r = subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=codec_name", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=20)
        return bool(r.stdout.strip())
    except Exception:
        return True  # can't check, so don't block


def render_range(p, t, out_dir, name, mark=None, w=270, h=480, audio=True, video=True, limit=900):
    """Resolve sometimes finishes its first render of a fresh timeline with no picture at all (audio only).
    Check the file and render again, up to three times."""
    path = None
    for attempt in range(3):
        path = _render_once(p, t, out_dir, name, mark, w, h, audio, video, limit)
        if not video or has_video(path):
            return path
        emit("log", msg="Render came out without a picture, trying again…")
        time.sleep(1.0)
    return path


VAD_THRESHOLD = "0.3"      # the default .5 still dropped the quiet first sentence of the GW clip


def whisper_clip_cmd(wav, prompt, out):
    """whisper.cpp call for a clip timeline's audio. With the silero VAD (threshold .3; the default .5 also lost it) and
    max context 64, like the whole-video transcribe: without it
    whisper dropped a short first sentence ("As a president?" in the first second of the GW clip, E2E 2026-11-19) and
    WhisperX then pinned the next words at the wrong time, so the first captions were wrong on the hook second."""
    cmd = [WHISPER, "-m", WMODEL, "-f", wav, "-l", "en", "-bs", "5", "-mc", "64", "--prompt", prompt, "-ojf", "-of", out]
    if os.path.exists(VADMODEL):
        cmd += ["--vad", "-vm", VADMODEL, "-vt", VAD_THRESHOLD]
    return cmd


def fallback_words(js, t0, fps):
    """whisper.cpp words as timeline frames when WhisperX can't align. With --vad, whisper.cpp gives word times on a
    clock with the silences cut out (segment times stay real), so they drift earlier through the clip: on SLP-03 the
    last word sat at 87.9 s of a 125 s clip and captions came in seconds early. wcpp_words puts them back first."""
    ws, _ = wcpp_words(js)
    return [[w, t0 + round(a * fps), t0 + max(round(a * fps) + 1, round(b * fps))] for w, a, b in ws]


def cmd_analyze(args):
    p = project()
    t = p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    b = flow_base(p, t)
    if b:
        log("%s is a FLOW build, so I'm working from the clean timeline it was made from: %s." % (t.GetName(), b.GetName()))
        p.SetCurrentTimeline(b)
        t = b
    elif FLOW_SUFFIX.search(t.GetName()):
        log("The clean timeline for %s is gone. Its own captions will be switched off in new builds, but the live preview "
            "needs a clean copy: open one (FLOW > Clips) and press Analyze." % t.GetName())
    key = tl_key(p, t)
    d = os.path.join(CACHE, key)
    os.makedirs(d, exist_ok=True)
    wf = os.path.join(d, "words.json")
    fps, t0 = fps_of(t), t.GetStartFrame()
    if os.path.exists(wf) and not args.get("force"):
        log("Using saved transcript.")
        emit("analyzed", key=key, timeline=t.GetName(), cached=True, **json.load(open(wf)))
        return
    ensure_env()
    w, h = (270, 480) if int(t.GetSetting("timelineResolutionHeight")) >= int(t.GetSetting("timelineResolutionWidth")) else (480, 270)
    log("Rendering the audio of %s…" % t.GetName())
    proxy = render_range(p, t, d, "proxy", w=w, h=h, video=False)
    wav = os.path.join(d, "audio.wav")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", proxy, "-ar", "16000", "-ac", "1", wav], check=True)
    vol = subprocess.run([FFMPEG, "-i", wav, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"mean_volume: (-?[\d.]+)", vol)
    if m and float(m.group(1)) < -45:
        fail("The rendered audio is almost silent. Check that the audio tracks are on and not muted.")
    log("Transcribing (whisper.cpp, GPU)…")
    emit("progress", stage="transcribe", pct=0)
    for k, prompt in enumerate(WHISPER_PROMPTS):
        subprocess.run(whisper_clip_cmd(wav, prompt, os.path.join(d, "wcpp")), capture_output=True, check=True)
        segs = [x.get("text", "") for x in json.load(open(os.path.join(d, "wcpp.json"), encoding="utf-8",
                                                          errors="replace")).get("transcription", [])]
        if punctuated(segs):
            break
        if k + 1 < len(WHISPER_PROMPTS):
            log("The transcript came back without punctuation, transcribing once more…")
        else:
            log("The transcript still has no punctuation. Captions will be lowercase; check them before posting.")
    log("Aligning words (WhisperX)…")
    emit("progress", stage="align", pct=50)
    envv = dict(os.environ, HF_HOME=ENV + "/cache/hf", TORCH_HOME=ENV + "/cache/torch",
                XDG_CACHE_HOME=ENV + "/cache", MPLCONFIGDIR=ENV + "/cache/mpl")
    for _try in range(2):     # one retry: a failed align left raw whisper times (captions up to seconds early)
        r = subprocess.run([ENV + "/venv/bin/python", ENV + "/flow_align.py", wav, os.path.join(d, "wcpp.json"),
                            os.path.join(d, "aligned.json")], capture_output=True, text=True, env=envv)
        if r.returncode == 0:
            break
    words = []
    timing = "whisperx" if r.returncode == 0 else "whisper"
    if r.returncode == 0:
        for x in json.load(open(os.path.join(d, "aligned.json")))["words"]:
            if x[1] is None or not clean_word(x[0]):
                continue
            words.append([clean_word(x[0]), t0 + round(x[1] * fps), t0 + round(x[2] * fps)])
    else:
        why = ((r.stderr or r.stdout or "").strip().splitlines() or ["no output"])[-1][:160]
        log("Word alignment (WhisperX) failed: %s. Using whisper.cpp timing, put back on the real clock." % why)
        try:
            open(os.path.join(d, "align_err.txt"), "w").write((r.stderr or "") + (r.stdout or ""))
        except OSError:
            pass
        words = fallback_words(json.load(open(os.path.join(d, "wcpp.json"), encoding="utf-8", errors="replace")), t0, fps)
    cuts = sorted(set(it.GetStart() for it in t.GetItemListInTrack("video", 1) or []))[1:]
    data = {"fps": fps, "start": t0, "end": t.GetEndFrame(), "cuts": cuts, "words": words, "proxy": proxy, "timing": timing}
    json.dump(data, open(wf, "w"))
    emit("analyzed", key=key, timeline=t.GetName(), cached=False, **data)
    audio_sig(d, start=True)
    vision_sig(d, start=True)
    text_sig(d, start=True)


# ---------------------------------------------------------------- plan
def group_words(W, cuts, MIN=16, LEAD=2, MAXW=3, MAXC=18, fps=30.0, lo=None, hi=None, strict=False, slack=2):
    """Words -> captions. MIN/LEAD and the gaps below are in frames at 30 fps and are scaled to `fps`.
    lo/hi = timeline start/end: captions never start before the timeline or run past it."""
    k = (fps or 30.0) / 30.0
    MIN, LEAD = max(1, int(round(MIN * k))), int(round(LEAD * k))
    JOIN, CLOSE = max(1, int(round(6 * k))), max(1, int(round(8 * k)))
    cb = lambda a, b: any(a < c <= b for c in cuts)
    g = []
    W = [[t, a, max(b, a + 1)] for t, a, b in W if str(t).strip()]   # whisper gives some words no length at all
    for t, a, b in W:
        if g:
            lw = g[-1]
            txt = " ".join(x[0] for x in lw) + " " + t
            joinable = a - lw[-1][2] <= JOIN and lw[-1][0][-1] not in ".?!" and not cb(lw[-1][1], a)
            dur = lw[-1][2] - lw[0][1]
            short_tail = len(t.strip(".,?!")) <= 4 and t[-1] in ".?!"
            more = 0 if strict else slack  # strict = the user picked 1/2/3 words: never go over it
            if joinable and ((len(lw) < MAXW and len(txt) <= MAXC) or
                             (dur < MIN and len(lw) < MAXW + more and len(txt) <= MAXC + 8) or
                             (short_tail and len(lw) < MAXW + more and len(txt) <= MAXC + 6)):
                lw.append([t, a, b])
                continue
        g.append([[t, a, b]])
    out = []
    for lw in g:
        a = lw[0][1] - LEAD
        if out:
            a = max(a, out[-1]["end"])
        out.append({"text": " ".join(y[0] for y in lw), "start": a, "end": lw[-1][2],
                    "w0": lw[0][1], "words": [[y[0], y[1], y[2]] for y in lw]})
    for k in range(len(out)):
        nxt = out[k + 1]["start"] if k + 1 < len(out) else out[k]["end"] + MIN
        if out[k]["end"] - out[k]["start"] < MIN:
            out[k]["end"] = min(out[k]["start"] + MIN, nxt)
        if 0 < nxt - out[k]["end"] < CLOSE:
            out[k]["end"] = nxt
    # last pass: inside the timeline, at least one frame long, never two captions on the same frame
    prev = lo
    for c in out:
        if prev is not None and c["start"] < prev:
            c["start"] = prev
        if c["end"] <= c["start"]:
            c["end"] = c["start"] + 1
        prev = c["end"]
    if hi is not None:
        out = [c for c in out if c["start"] < hi]
        for c in out:
            c["end"] = min(c["end"], hi)
    return out


PACE = {"smooth": (16, 3, 18), "balanced": (12, 3, 18), "snappy": (8, 2, 12)}
HOOK_MAX_WORDS = 7      # an adapted hook is the opening line, kept short enough to read at a glance


# FLOW's own look, made from the viral Shorts in data/reference/viral_examples (installed by scripts/install.sh)
VIRAL_RULES = {"Normal": "FLOW Viral White", "Punch": "FLOW Viral Yellow", "Number": "FLOW Viral Red",
               "Question": "FLOW Viral White", "Hook": "FLOW Hook Big"}
LOOKS = {   # one pick in the panel = a whole rulebook
    "viral": VIRAL_RULES,
    "viral_red": {"Normal": "FLOW Viral White", "Punch": "FLOW Viral Red", "Number": "FLOW Viral Yellow",
                  "Question": "FLOW Viral White", "Hook": "FLOW Hook Big"},
    "glow": {"Normal": "FLOW Viral Glow", "Punch": "FLOW Viral Glow Red", "Number": "FLOW Viral Glow Red",
             "Question": "FLOW Viral Glow", "Hook": "FLOW Hook Glow"},
    "clean": {"Normal": "FLOW Viral White", "Punch": "FLOW Viral White", "Number": "FLOW Viral White",
              "Question": "FLOW Viral White", "Hook": "FLOW Hook Big"},
}
# Look -> Glow (Aiman 2026-11-17): the WHOLE NeoEditFX glow set from the Caption Creator Pack (03 Glow), not FLOW Viral
# Glow. Every preset is one Fusion group with a Text+ called "Template" (StyledText, Size, Center, Red1/Green1/Blue1 are
# its inputs) and a "NeoGlow" group that glows the text image, so the glow takes the text colour. Text, size, height,
# hide and the white/red colour therefore stay Live in place; another preset (other animation) is another title = Rebuild.
NEO_GLOW = ["Glow Pop Up", "Glow Scale Up", "Glow Pop Slide", "Glow Fade", "Glow Flicker", "Glow Tracking",
            "Glow Slide Up", "Glow Slide Down", "Glow Slide Left", "Glow Slide Right",
            "Glow Word Slide Up", "Glow Word Slide Down", "Glow Word Slide Left", "Glow Word Fade", "Glow Word Typewriter",
            "Glow Letter Slide Up", "Glow Letter Slide Down", "Glow Letter Slide Left", "Glow Letter Slide Right",
            "Glow Letter Fade", "Glow Letter Typewriter", "Glow No Animation"]
NEO_RGB = {"white": (1, 1, 1), "red": (1, 0.18, 0.18)}     # same red as FLOW Viral Glow Red
NEO_PACK = "Caption Creator Pack.drfx"
NEO_DIRS = [os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates"),
            "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates"]


def neo_glow_installed():
    """The NeoEditFX glow presets Resolve has (read from the installed Caption Creator Pack .drfx). [] = not installed:
    the Glow look falls back to FLOW Viral Glow."""
    for d in NEO_DIRS:
        f = os.path.join(d, NEO_PACK)
        try:
            names = zipfile.ZipFile(f).namelist()
        except (OSError, zipfile.BadZipFile):
            continue
        have = {os.path.splitext(os.path.basename(n))[0] for n in names
                if "/03 Glow/" in n and n.endswith(".setting") and "__MACOSX" not in n}
        return [n for n in NEO_GLOW if n in have]
    return []


def pick_neo_glow(caps, fps, have, marks=None):
    """One glow preset per caption from the whole set: the best timing/length fit for its words (suggest_caption_styles),
    spread over the set (a preset used often loses a little), never the same preset twice in a row."""
    import flow_hold
    styles = [{"name": n} for n in have]
    used, prev = {}, None
    for c in caps:
        ws = c.get("words") or [[c["text"], c["start"], c["end"]]]
        ctx = flow_hold.context_at(marks, ws) if marks else None    # punch styles on the best line / slow spots
        ranked = rank_caption_styles(ws, fps, styles, "", ctx) if styles else []
        full = {r["name"]: r["fit"] + r.get("bonus", 0) for r in ranked}
        order = sorted(full, key=lambda n: (-(full[n] - 6 * used.get(n, 0)), have.index(n)))
        pick = next((n for n in order if n != prev), order[0] if order else "Glow Pop Up")
        c["style"] = pick
        used[pick] = used.get(pick, 0) + 1
        prev = pick
    return caps


PILL_STYLE = "FLOW Title Pill"
# vertical position (0 = bottom, 1 = top) of FLOW's styles. Set on every build, because Resolve keeps an old copy of
# an edited .setting until it restarts (seen live 2026-11-13). Keep in sync with scripts/make_titles.py.
FLOW_Y = {"FLOW Viral White": 0.32, "FLOW Viral Yellow": 0.32, "FLOW Viral Red": 0.32, "FLOW Viral Green": 0.32,
          "FLOW Viral Glow": 0.36, "FLOW Viral Glow Red": 0.36, "FLOW Hook Big": 0.70, "FLOW Hook Glow": 0.70, PILL_STYLE: 0.865}
def caption_center_y(style, y):
    """Vertical Center for a caption title, or None to leave the template's own. FLOW styles use place_y; styles from the
    user's own pack (not in FLOW_Y) used to ignore the height they dragged in the preview (bug 2026-11-17: pack captions
    stayed mid-frame while the preview showed them low). Auto (y None) leaves a pack template where it is."""
    if style in FLOW_Y:
        return place_y(style, y)
    return clamp_y(y)


def place_y(style, y):
    """Where a FLOW style sits. y (0 bottom .. 1 top) moves the caption styles; glow sits a little higher. The hook sits
    at the same height as the captions (it switches them off while it plays), so a drag moves both. It used to flip to
    the other half at y .55, which looked like the two swapping places (Aiman 2026-11-17)."""
    base = FLOW_Y[style]
    if y is None or style == PILL_STYLE:
        return base
    if style.startswith("FLOW Hook"):
        return round(min(0.8, max(0.1, y)), 3)
    return round(min(0.8, y + (base - 0.32)), 3)


def _center_xy(v):
    """Fusion Center input as (x, y); Resolve hands back {1.0: x, 2.0: y, 3.0: 0} (keys may be ints or floats)."""
    if isinstance(v, dict):
        x = v.get(1, v.get(1.0))
        y = v.get(2, v.get(2.0))
    elif isinstance(v, (list, tuple)) and len(v) >= 2:
        x, y = v[0], v[1]
    else:
        return None
    try:
        return float(x), float(y)
    except (TypeError, ValueError):
        return None


def move_hook_tools(tools, y):
    """Shift a hook's line tools so the block of lines is centred at y (same height as the captions), keeping the
    spacing between lines. y None = the template's own place. Skips when already there (rule 5), reads back.
    Returns the number of tools moved, or None when a tool wouldn't take it."""
    if y is None:
        return 0
    pts = [(x, _center_xy(x.GetInput("Center"))) for x in tools if x]
    pts = [(x, c) for x, c in pts if c]
    if not pts:
        return 0
    ys = [c[1] for _, c in pts]
    d = round(clamp_y(y) - (max(ys) + min(ys)) / 2.0, 4)
    if abs(d) < 0.002:
        return 0
    for x, (cx, cy) in pts:
        try:
            x.Comp.Lock()
        except Exception:
            pass
        x.SetInput("Center", {1: cx, 2: round(cy + d, 4)})
        try:
            x.Comp.Unlock()
        except Exception:
            pass
        got = _center_xy(x.GetInput("Center"))
        if not got or abs(got[1] - (cy + d)) > 0.002:
            return None
    return len(pts)


NUM_RE = re.compile(r"(\$\s?\d|\d+\s?(k|m|x|%)\b|\b\d{2,}\b|\b(million|billion|thousand|hundred)\b)", re.I)
STRONG_WORDS = set("""never always worst best craziest crazy insane wild biggest huge literally fake scam broke rich
millionaire billionaire lost won fired quit hate love secret truth wrong impossible larp cap bro what why""".split())


def caps_style(style):
    """FLOW's viral styles are all caps, like the viral refs. The title pill stays as typed."""
    return style.startswith("FLOW ") and style != PILL_STYLE


def adopt_built_plan(key, name, pf):
    """The open timeline is a FLOW build: its key (name + V1 cuts) differs from the clip it was built from, but its
    captions and his edits live in that clip's plan (marked built=<this name>). Copy it under this key so the panel
    shows his edits and Apply works here. Same V1 media and cuts, so the frames match."""
    best = None
    for f in glob.glob(os.path.join(CACHE, "*", "plan.json")):
        try:
            d = json.load(open(f))
        except (ValueError, OSError):
            continue
        if d.get("built") == name and (not best or os.path.getmtime(f) > best[0]):
            best = (os.path.getmtime(f), d)
    if best:
        d = dict(best[1], key=key, built=name, adopted_from=best[1].get("key"))
        save_plan(d)
        log("Found the captions you made for %s (built from another copy of this clip)." % name)


def cmd_plan(params):
    key = params["key"]
    wf = os.path.join(CACHE, key, "words.json")
    if not os.path.exists(wf):
        fail("No transcript for this timeline yet. Press Analyze first.")
    pf = os.path.join(CACHE, key, "plan.json")
    if params.get("reuse") and not os.path.exists(pf) and params.get("timeline"):
        adopt_built_plan(key, params["timeline"], pf)
    if params.get("reuse") and os.path.exists(pf):   # plan once per clip: the saved plan holds his edits; Start over re-plans
        try:
            saved = json.load(open(pf))
        except ValueError:
            saved = None
        if saved and saved.get("key") == key and saved.get("captions"):
            saved["saved"] = True
            emit("planned", **saved)
            return
    if params.get("only_saved"):        # panel (re)opening: show the saved plan if there is one, never make a new one
        emit("no_plan", key=key)
        return
    import flow_hold
    data = json.load(open(wf))
    W = data["words"]
    fixes = params.get("fixes", {})  # {"old": "new"} text fixes
    MIN, MAXW, MAXC = PACE.get(params.get("pacing", "smooth"), PACE["smooth"])
    if params.get("words") == "1":
        MAXW, MAXC = 1, 14
    elif params.get("words") == "2":
        MAXW, MAXC = 2, 14
    if params.get("words") == "3":
        MAXW, MAXC = 3, 18
    auto = params.get("words") in (None, "", "auto")
    if auto:     # refs baseline: winners show 2 words per caption (plan step 5); like them, never more (median was 3)
        MAXW = min(MAXW, flow_hold.REFS["cap_words"])
    caps = group_words(W, data["cuts"], MIN=MIN, MAXW=MAXW, MAXC=MAXC, fps=data.get("fps", 30.0),
                       lo=data.get("start"), hi=data.get("end"), strict=params.get("words") in ("1", "2", "3"),
                       slack=0 if auto else 2)
    for c in caps:
        for a, b in fixes.items():
            c["text"] = c["text"].replace(a, b)
    caps = [c for c in caps if c["text"].strip()]
    if not caps:
        fail("No words to caption on this timeline.")
    look = params.get("look", "pack")
    rb = dict(LOOKS[look]) if look in LOOKS else params.get("rulebook", {})
    punch = [k.lower() for k in params.get("punch", [])]
    for i, c in enumerate(caps):
        t = c["text"]
        role = "Normal"
        if t.endswith("?"):
            role = "Question"
        if any(k in t.lower() for k in punch) or "!" in t:
            role = "Punch"
        if look in LOOKS:   # FLOW's looks colour numbers and strong words on their own
            if NUM_RE.search(t):
                role = "Number"
            elif role == "Normal" and any(w.strip(".,!?'").lower() in STRONG_WORDS for w in t.split()):
                role = "Punch"
        c["role"] = role
        c["style"] = rb.get(role, rb.get("Punch" if role == "Number" else "Normal", rb.get("Normal", "Minimal Word Slide Up")))
    hook = params.get("hook")
    if hook and hook.get("preset"):
        # "Neo original" with no lines typed would paste the preset's own sample words ("Stop wasting Hours") over every
        # clip. A hook has to say what the clip says, so with nothing typed it adapts to the speech instead.
        if hook.get("mode", "neo") == "neo" and not any(str(x or "").strip() for x in (hook.get("lines") or [])):
            hook["mode"] = "adapt"
            hook["auto_adapt"] = True
        # hook covers the first sentence (an adapted hook: the opening few words) unless a range is given
        if not hook.get("range"):
            end_i, nw = 0, 0
            for i, c in enumerate(caps):
                end_i = i
                nw += len(c.get("words") or [1])
                if c["text"][-1] in ".?!" or (hook["mode"] != "neo" and nw >= HOOK_MAX_WORDS):
                    break
            hook["range"] = [caps[0]["start"], caps[end_i]["end"]]
            hook["text"] = " ".join(c["text"] for c in caps[:end_i + 1])
            hook["words"] = [w for c in caps[:end_i + 1] for w in c["words"]]
        a, b = hook["range"]
        caps = [c for c in caps if c["end"] <= a or c["start"] >= b]
    if look == "glow":
        have = neo_glow_installed()
        if have:
            import flow_hold
            pick_neo_glow(caps, data.get("fps", 30.0), have, flow_hold.curve_marks(data["words"], data.get("fps", 30.0), data.get("start")))
            for c in caps:      # punch words and numbers glow red, like FLOW Viral Glow Red did
                c["color"] = "red" if c["role"] in ("Punch", "Number") else "white"
        else:
            log("NeoEditFX glow captions aren't installed (Caption Creator Pack), so Glow uses FLOW Viral Glow.")
    # no automatic big-text hook on the first caption: hooks are the animated NeoEdit styles, put on with Hook ↑
    for c in caps:
        if caps_style(c["style"]):
            c["text"] = c["text"].upper()
    pill = None
    if (params.get("pill") or "").strip():
        pill = {"text": params["pill"].strip(), "style": PILL_STYLE, "start": data["start"], "end": data.get("end") or caps[-1]["end"]}
    plan = {"key": key, "fps": data["fps"], "start": data["start"], "captions": caps, "hook": hook, "pill": pill, "look": look,
            "y": clamp_y(params.get("y")) if params.get("y") not in (None, "") or look == "pack" else flow_hold.REFS["cap_y"],
            "scale": clamp_scale(params.get("scale")),
            "size": params.get("size", "medium"), "disable_old_titles": params.get("disable_old_titles", True),
            "reveal": reveal_mode(params)}
    json.dump(plan, open(os.path.join(CACHE, key, "plan.json"), "w"))
    emit("planned", **plan)


# ---------------------------------------------------------------- build helpers
def clone(el, old_start, start, dur):
    ids = {}
    el = re.sub(UUID_RE, lambda m: ids.setdefault(m.group(0), str(uuid.uuid4())), el)
    el = el.replace("<Start>%d</Start>" % old_start, "<Start>%d</Start>" % start, 1)
    return re.sub(r"<Duration>\d+</Duration>", "<Duration>%d</Duration>" % dur, el, count=1)


def clip_elements(xml):
    return [m.group(0) for m in re.finditer(CLIP_RE, xml, re.S)]


def el_at(els, start, name=None):
    """The clip element that starts at `start`. Several clips can start on one frame (a V1 clip and a title),
    so when a name is given the element carrying that name wins."""
    hits = [e for e in els if "<Start>%d</Start>" % start in e]
    if name:
        tag = "<Name>%s</Name>" % name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        for e in hits:
            if tag in e:
                return e
    return hits[0] if hits else None


def drt_seq(path):
    z = zipfile.ZipFile(path)
    seq = [n for n in z.namelist() if n.startswith("SeqContainer")][0]
    return z, seq, z.read(seq).decode("utf8")


def split_lines(txt, maxc=14):
    if len(txt) <= maxc or "\n" in txt:
        return txt
    w = txt.split()
    best = None
    for i in range(1, len(w)):
        a, b = " ".join(w[:i]), " ".join(w[i:])
        sc = max(len(a), len(b))
        if best is None or sc < best[0]:
            best = (sc, a + "\n" + b)
    return best[1] if best else txt


def clamp_y(v):
    """Caption height as 0 (bottom) to 1 (top). None = each style's own default. Kept out of the very top (pill) and bottom."""
    try:
        return None if v in (None, "") else round(min(0.78, max(0.14, float(v))), 3)
    except (TypeError, ValueError):
        return None


def clamp_scale(v):
    try:
        return round(min(1.6, max(0.01, float(v))), 3) if v not in (None, "") else 1.0
    except (TypeError, ValueError):
        return 1.0


def clamp_mul(v):
    """Per-caption size multiplier from the word editor (A- / A+): 0.01 to 2 (Aiman 2026-11-17: the 50% floor was too high)."""
    try:
        return round(min(2.0, max(0.01, float(v))), 3) if v not in (None, "") else 1.0
    except (TypeError, ValueError):
        return 1.0


def fix_caption_times(caps):
    """Captions go on ONE track and are found again by their start frame, so they must be in order, at least a frame
    long, never overlap and never share a start. The word editor splits captions by word times; this is the safety net
    for any plan (edited, split, old) before it reaches Resolve. Returns a new list, empty text dropped."""
    out, prev = [], None
    for c in sorted((x for x in caps if str(x.get("text", "")).strip()), key=lambda x: (x["start"], x["end"])):
        c = dict(c)
        if prev is not None and c["start"] < prev:
            c["start"] = prev
        if c["end"] <= c["start"]:
            c["end"] = c["start"] + 1
        prev = c["end"]
        out.append(c)
    return out


# Poppins Black caps are not monospace: W and M are wide, I and J narrow. Widths relative to an average capital,
# so a line of W's no longer runs off the frame while a line of I's isn't shrunk for nothing.
_W = {"I": .55, "J": .8, "1": .65, "L": .9, "T": .95, "F": .93, "E": .95, "!": .55, "?": .85, ".": .45, ",": .45,
      "'": .4, ":": .45, " ": .5, "W": 1.45, "M": 1.3, "Q": 1.1, "O": 1.1, "D": 1.08, "G": 1.08, "C": 1.02, "U": 1.04,
      "N": 1.06, "H": 1.06, "A": 1.05, "B": 1.02, "R": 1.0, "S": 0.95, "$": 1.0, "%": 1.3, "&": 1.15}


def width_units(line):
    """Estimated width of one caption line in 'average capital' units (about len(line) for ordinary text)."""
    return sum(_W.get(ch, 1.0) for ch in line.upper())


SIZE_MUL = {"small": 0.85, "medium": 1.0, "bold": 1.2}
CAP = 2.0  # size * longest-line-chars that still fits a 9:16 frame
CAP_FLOW = 3.3  # same for FLOW's Poppins caps styles (measured on a 1080x1920 render: width ~= chars * size * 0.23)


def versioned(p, base, label):
    """'<base> <LABEL> v<n>' with the first free n. A base that already ends in the same ' <LABEL> v<k>' is
    stripped first, so building from 'X FLOW v1' gives 'X FLOW v2', not 'X FLOW v1 FLOW v1'."""
    base = re.sub(r"\s+%s v\d+$" % re.escape(label), "", base)
    names = {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)}
    n = 1
    while "%s %s v%d" % (base, label, n) in names:
        n += 1
    return "%s %s v%d" % (base, label, n)


def next_name(p, base):
    if SHORT_CLIP.match(base):     # short clip 'GW-01 Reordered' -> 'GW-01 Reordered v2'
        names = [p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)]
        return short_build_name(names, base)
    return versioned(p, base, "FLOW")


SHORT_CLIP = re.compile(r"^([A-Z0-9]{2,4})-\d{2,} \S")     # 'GW-01 Reordered'
_V_END = re.compile(r"\s+v\d+$")
SCRATCH_COPY = re.compile(r"\s(?:ORD[A-Z]?|ORDER|TIGHT) v\d+$")   # cmd_reorder / cmd_tighten names


class _BuildSuffix:
    """Recognises a FLOW build name: old 'X FLOW v2' or short 'GW-01 Reordered v2'. A plain 'Edit v2' is NOT a build.
    search()/sub() behave like the old compiled regex so every caller keeps working."""
    def search(self, name):
        name = str(name or "")
        m = re.search(r"\s+FLOW v\d+$", name)
        if m:
            return m
        if SCRATCH_COPY.search(name):   # reorder / tighten copies are clean (live 2026-11-18: ORDC v1 read as a build)
            return _V_END.search(name) if name in _built_names() else None   # unless a saved plan built it (old 'ORDC v2' build)
        return _V_END.search(name) if SHORT_CLIP.match(name) else None

    def sub(self, repl, name):
        m = self.search(name)
        return str(name)[:m.start()] + repl + str(name)[m.end():] if m else str(name)


def _built_names():
    """Names FLOW built (saved plans' `built`), re-read at most every 2 s."""
    if time.time() - _built_names.at > 2:
        names = set()
        for f in glob.glob(os.path.join(CACHE, "*", "plan.json")):
            d = _jload(f, {})
            if isinstance(d, dict) and isinstance(d.get("built"), str):
                names.add(d["built"])
        _built_names.names, _built_names.at = names, time.time()
    return _built_names.names


_built_names.at, _built_names.names = 0, set()
FLOW_SUFFIX = _BuildSuffix()
OLD_BIN = "Temp"      # old builds, scratch and import landing: one bin, under FLOW


def timeline_id(t):
    """Stable Resolve timeline ID; older API versions/mocks may not expose it."""
    try:
        return t.GetUniqueId() or None
    except (AttributeError, TypeError):
        return None


def flow_base(p, t):
    """Find a build's clean source by saved IDs, even after either timeline is renamed.
    Name lookup remains for old builds without a saved link. Never mutate either timeline."""
    if not t:
        return None
    uid = timeline_id(t)
    links = []
    for f in glob.glob(os.path.join(CACHE, "*", "plan.json")):
        try:
            with open(f) as stream:
                d = json.load(stream)
            if not isinstance(d, dict) or not d.get("source_id"):
                continue
            # An ID-bearing record must never match a different build merely by name.
            if (uid and d.get("built_id") == uid) or (not d.get("built_id") and d.get("built") == t.GetName()):
                links.append((os.path.getmtime(f), d["source_id"]))
        except (ValueError, OSError):
            continue
    if links:
        source_id = max(links, key=lambda link: link[0])[1]
        for k in range(1, p.GetTimelineCount() + 1):
            source = p.GetTimelineByIndex(k)
            if timeline_id(source) == source_id and source_id != uid:
                return source
        return None  # source gone: don't substitute another timeline with its old name
    if not FLOW_SUFFIX.search(t.GetName()):
        return None
    return timeline_by_name(p, FLOW_SUFFIX.sub("", t.GetName()))


def built_done(plan, built_key=None):
    """A build put every edit on the new timeline: nothing is waiting for a rebuild any more (bug 2026-11-17: the saved
    plan kept `edited` and the panel's draft.json kept "2 unapplied edits", so after reload it said Rebuild 2 changes again)."""
    for c in plan.get("captions") or []:
        c.pop("edited", None)
    for k in {plan.get("key"), built_key} - {None}:
        try:
            os.remove(os.path.join(CACHE, k, "draft.json"))
        except OSError:
            pass


def remember_build_source(plan, src, built, built_key):
    """Persist the link per build as well as on the source plan (later builds replace that plan)."""
    plan["source_id"] = timeline_id(src)
    plan["built_id"] = timeline_id(built)
    save_plan(plan)
    if built_key != plan["key"]:
        os.makedirs(os.path.join(CACHE, built_key), exist_ok=True)
        save_plan(dict(plan, key=built_key))


def archive_old_builds(p, new_name):
    """Rebuilding replaces: older 'X FLOW v<k>' builds of the same base go to 'FLOW / Temp'. Moved, never
    deleted. Returns the names moved."""
    pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(FLOW_SUFFIX.sub("", new_name)))
    old = []
    for k in range(1, p.GetTimelineCount() + 1):
        t = p.GetTimelineByIndex(k)
        if t.GetName() != new_name and pat.match(t.GetName()):
            old.append(t)
    items = [t.GetMediaPoolItem() for t in old]
    items = [i for i in items if i]
    if not items:
        return []
    mp = p.GetMediaPool()
    if not mp.MoveClips(items, _clips_bin(mp, OLD_BIN)):
        log("Couldn't move the older FLOW versions to '%s'; they stay where they are." % OLD_BIN)
        return []
    return [t.GetName() for t in old]


def replace_old_builds(p, nt, name, last=None):
    """Rebuild edits in place (tidy timeline): Resolve can't refill a timeline, so the new build was imported, and now
    it takes the older build's name ('GW-01 Spoken v3' stays 'GW-01 Spoken v3', no v4) and the older builds of this
    clip are deleted. Only called after the new build read back OK. Returns (name, deleted names)."""
    pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(FLOW_SUFFIX.sub("", name)))
    old = [p.GetTimelineByIndex(k) for k in range(1, p.GetTimelineCount() + 1)]
    old = [t for t in old if t and not same_timeline(t, nt) and pat.match(t.GetName() or "")]
    replace_old_builds.watermark = None
    if not old:
        return name, []
    names = [t.GetName() for t in old]
    keep = last if last in names else max(names, key=lambda x: int(re.search(r"v(\d+)$", x).group(1)))
    for t in sorted(old, key=lambda t: t.GetName() != keep):   # the watermark goes onto the new build (E2E P2-5)
        try:    # reading the watermark must never stop a Rebuild
            replace_old_builds.watermark = watermark_args(t)
        except Exception:
            replace_old_builds.watermark = None
        if replace_old_builds.watermark:
            break
    copies = set()
    for t in old:
        for n in range(1, t.GetTrackCount("video") + 1):
            copies |= hook_copy_names(t.GetItemListInTrack("video", n))
    if not p.GetMediaPool().DeleteTimelines(old):
        log("Couldn't delete the older build(s); the new one is %s." % name)
        return name, []
    gone = [x for x in names if not timeline_by_name(p, x)]
    drop_unused_hook_copies(p, copies)        # the new build has fresh copies; the old build's ones are unused now
    if keep in gone and nt.SetName(keep) is not False and nt.GetName() == keep:
        name = keep
    return name, gone


def carry_watermark(p, nt, wm):
    """Put the old build's watermark (its saved settings) on the rebuilt one, on top of the hooks. Returns True / False
    (couldn't, logged) / None (there was none)."""
    if not wm:
        return None
    try:
        place_watermark(p, nt, wm)
        log("Watermark carried over to the new build.")
        return True
    except (WatermarkError, KeyError) as e:
        log("Watermark not carried (%s). Add it again." % e)
        return False


def rename_source_clip(item, tag):
    """The source video's media pool label becomes '<TAG> source' (only the label; the file on disk is untouched, FLOW finds
    the clip by file path). Skipped when it already has that name or the call fails."""
    try:
        want = "%s source" % tag
        if item and item.GetName() != want:
            item.SetClipProperty("Clip Name", want)
    except Exception:
        pass


def archive_old_makes(p, base, new_name):
    """Making the same clip again replaces it: earlier '<base>' / '<base> 2' / '<base> 3' timelines go to
    'FLOW / Temp'. Moved, never deleted. Returns the names moved."""
    pat = re.compile(r"^%s( \d+s)?( \d+)?$" % re.escape(base))     # 'GW-01 Spoken' / 'GW-01 Spoken 55s' / '... 2'
    old = []
    for k in range(1, p.GetTimelineCount() + 1):
        t = p.GetTimelineByIndex(k)
        if t.GetName() != new_name and pat.match(t.GetName()):
            old.append(t)
    items = [i for i in (t.GetMediaPoolItem() for t in old) if i]
    if not items:
        return []
    mp = p.GetMediaPool()
    if not mp.MoveClips(items, _clips_bin(mp, OLD_BIN)):
        log("Couldn't move the older versions to '%s'; they stay where they are." % OLD_BIN)
        return []
    return [t.GetName() for t in old]


HOOK_FUNC_WORDS = set("""the a an of to your my our their his her its and or but for in on at by with from into
about as than that if so is are was were be been just very""".split())
HOOK_PUNCH_SIZE = 0.3     # a hook layer drawn this big is a punch line for one strong word ('30', 'EDITOR', 'wasting')


def hook_decor(text):
    """A decor layer ('$$$') has no letters or digits: it takes no words and keeps its own text."""
    return not re.search(r"[A-Za-z0-9]", text or "")


def _bare(w):
    return re.sub(r"[^A-Za-z0-9']+", "", w).lower()


def _chunk_value(ch, sample, punch, last):
    """0..1: how well one chunk of words suits one hook layer."""
    txt = " ".join(w[0] for w in ch)
    r = max(1, len(txt.strip())) / float(max(1, len(sample.strip())))
    close = max(0.0, 1 - abs(math.log(r)) / math.log(3))     # about as much text as the layer was drawn for
    shape = 1.0
    if punch:                                                 # one short strong word
        if len(ch) == 1:
            b = _bare(ch[0][0])
            strong = NUM_RE.search(ch[0][0]) or b in STRONG_WORDS or (len(b) >= 5 and b not in HOOK_FUNC_WORDS)
            shape = 1.0 if strong else 0.55
            if b in HOOK_FUNC_WORDS:
                shape = 0.1
        else:
            shape = max(0.0, 0.45 - 0.2 * (len(ch) - 2))
    v = 0.6 * close + 0.4 * shape
    if not last:
        if _bare(ch[-1][0]) in HOOK_FUNC_WORDS:               # 'the secret to' / 'growing': never leave a line hanging
            v -= 1.0
        if re.search(r"[,.!?;:]$", ch[-1][0]):
            v += 0.2
    if any(re.search(r"[,.!?;:]$", w[0]) for w in ch[:-1]):  # a sentence break inside a line reads badly
        v -= 0.2
    return max(0.0, min(1.0, v))


def split_hook_words(words, layers):
    """Split the words across a hook's layers (sorted by start): chunks keep word order and every word layer gets at
    least one word. Brute force over the split points (<= 10 words, <= 4 layers) and keep the best score. Decor layers
    get []. Returns (chunks, fit 0..1)."""
    slots = [k for k, l in enumerate(layers) if not hook_decor(l[4])]
    chunks = [[] for _ in layers]
    m, n = len(slots), len(words)
    if not m or not n:
        return chunks, 0.0
    if n < m:                                                 # too few words: one each, the rest stay empty
        for k, w in zip(slots, words):
            chunks[k] = [w]
        return chunks, 0.0
    best, best_v = None, -1.0
    for cuts in itertools.combinations(range(1, n), m - 1):
        b = (0,) + cuts + (n,)
        v = 0.0
        for j, k in enumerate(slots):
            l = layers[k]
            v += _chunk_value(words[b[j]:b[j + 1]], l[4] or "", float(l[5] or 0) >= HOOK_PUNCH_SIZE, j == m - 1)
        if v > best_v + 1e-9:
            best, best_v = b, v
    for j, k in enumerate(slots):
        chunks[k] = words[best[j]:best[j + 1]]
    return chunks, best_v / m


def hook_layer_texts(words, layers):
    """(chunks, texts) for a hook's layers sorted by start. Decor layers keep their own text. The engine decides the
    split; the panel only shows the texts."""
    chunks, _ = split_hook_words(words, layers)
    texts = [(l[4] or "") if hook_decor(l[4]) else " ".join(w[0] for w in ch) for ch, l in zip(chunks, layers)]
    return chunks, texts


def write_hook_lines(tools, layers, chunks):
    """Write the chunks into a placed hook copy's text tools (in start order). Decor tools ('$$$', read from the tool
    itself because two layers can start on one frame) are left alone: no Fusion edit. Word tools get the word layers'
    chunks in order and shrink when the text is longer than the sample."""
    word_layers = [(l, ch) for l, ch in zip(layers, chunks) if not hook_decor(l[4])]
    k = 0
    for x in tools:
        if hook_decor(x.GetInput("StyledText") or ""):
            continue
        if k >= len(word_layers):
            break
        l, ch = word_layers[k]
        k += 1
        text = " ".join(w[0] for w in ch)
        sz = float(x.GetInput("Size") or l[5] or 0.15)
        sz *= min(1.0, max(1, len((l[4] or "").strip())) / max(1, len(text)) * 1.15)
        x.SetInput("StyledText", text)
        x.SetInput("Size", round(sz, 4))
    return k


def hook_layer_el(hxml, l):
    """The hook library element for one layer, found on the layer's own track (two layers can start on one frame)."""
    vt = [t for t in re.findall(r"<Sm2TiTrack DbId=.*?</Sm2TiTrack>", hxml, re.S) if "<Type>0</Type>" in t]
    if 0 < l[2] <= len(vt):
        hit = el_at(clip_elements(vt[l[2] - 1]), 108000 + l[0])
        if hit:
            return hit
    return el_at(clip_elements(hxml), 108000 + l[0])


# ---------------------------------------------------------------- build
def plan_timeline(p, key):
    """The timeline a plan was made for. The open one if it matches, else any timeline in the project that does."""
    cur = p.GetCurrentTimeline()
    if cur and tl_key(p, cur) == key:
        return cur
    for k in range(1, p.GetTimelineCount() + 1):
        t = p.GetTimelineByIndex(k)
        try:
            if tl_key(p, t) == key:
                return t
        except Exception:
            continue
    return None


def cap_text_size(c, base, plan):
    """Caption text (split into lines) and its title size: the style's own size x size setting x his scale x the line's
    own bigger/smaller, capped so the longest line fits a 9:16 frame. Same numbers for a build and an in-place apply."""
    st = c["style"]
    txt = split_lines(c["text"])
    L = max(len(s) for s in txt.split("\n"))
    if caps_style(st):
        L = max(width_units(s) for s in txt.split("\n"))
    cap = CAP_FLOW if caps_style(st) else CAP
    mul = SIZE_MUL.get(plan.get("size", "medium"), 1.0)
    return txt, round(min(base * mul * clamp_scale(plan.get("scale")) * clamp_mul(c.get("mul")), cap / max(L, 1)), 4)


# Word-by-word reveal (Aiman 2026-11-21: "base should be word by word"). A 2-3 word caption showed all its words at its
# first word, so later words came up to 0.8 s before they were said. Every style is one Text+ with Write On (Start/End,
# a fraction of the characters): End gets a step expression, so each word turns on at its own frame. One title per
# caption stays (hooks, Apply, Rebuild, sync_check unchanged), the layout doesn't move, the in-animation plays once.
# plan "reveal": "word" (default) | "all" (old look: the whole caption at its first word).
def reveal_mode(plan):
    return "all" if (plan or {}).get("reveal") == "all" else "word"


def _rtok(s):
    return re.sub(r"[^\w']", "", str(s).lower())


def reveal_steps(words, txt, start, dur):
    """[(frame in the title, End before that frame)] so each word of txt shows from the frame it is said. The first word
    is on from the title's first frame (as before). words = [[text, start, end]] in timeline frames; when txt has fewer
    words (a hook took some), the run of words that spells txt is used. [] = show it all at once (one word, text that
    doesn't match the words, or a word said after the title ends: a hook moved it onto a neighbour)."""
    toks = list(re.finditer(r"\S+", txt or ""))
    n = len(toks)
    if n < 2 or not words:
        return []
    ws = list(words)
    if len(ws) != n:
        key = [_rtok(m.group()) for m in toks]
        ws = next((ws[i:i + n] for i in range(len(ws) - n + 1) if [_rtok(w[0]) for w in ws[i:i + n]] == key), None)
        if not ws:
            return []
    L = float(len(txt))
    steps = []
    for k in range(1, n):
        f = int(ws[k][1]) - int(start)
        if f >= dur:
            return []
        if f <= 0 or (steps and f <= steps[-1][0]):
            continue    # said before the title starts / with the word before: on together
        # halfway between word k-1's last letter and word k's first: Write On counts characters, keep off the edge
        steps.append((f, round((toks[k - 1].end() + toks[k].start()) / 2.0 / L, 4)))
    return steps


def reveal_expr(steps):
    """Fusion expression for Write On End: 'iif(time < 8, 0.6111, iif(time < 14, 0.8, 1))'. '1' = all on (also how a
    reveal is switched off: clearing an expression leaves End at 0 = no text, seen live 2026-11-21)."""
    e = "1"
    for f, v in reversed(steps):
        e = "iif(time < %d, %s, %s)" % (f, ("%.4f" % v).rstrip("0").rstrip("."), e)
    return e


def caption_reveal(c, txt, dur, plan, words=None):
    """The End expression for one caption title, or None = leave the title alone (all at once and nothing written)."""
    if reveal_mode(plan) == "all":
        return "1"
    steps = reveal_steps(c.get("words") if words is None else words, txt, c["start"], dur)
    return reveal_expr(steps) if steps else "1"


def set_reveal(x, expr, fresh=False):
    """Write the reveal onto the caption's Text+ (Write On End) and read it back. fresh=True (a new build: no expression
    yet) skips writing '1' (fewer Fusion edits, rule 5). Returns True written + read back / "same" nothing to write /
    False Resolve didn't take it / None no Write On (not a Text+)."""
    try:
        e = next((v for v in (x.GetInputList() or {}).values() if v.GetAttrs().get("INPS_ID") == "End"), None)
    except Exception:
        e = None
    if e is None:
        return None
    cur = e.GetExpression() or ""
    if cur == expr or (expr == "1" and not cur and (fresh or float(x.GetInput("End") or 0) >= 1)):
        return "same"
    e.SetExpression(expr)
    return (e.GetExpression() or "") == expr


def save_plan(plan):
    """The plan he built (with his edits) becomes the clip's saved plan, so the next Build and the panel reopening keep it."""
    d = os.path.join(CACHE, plan["key"])
    if not os.path.isdir(d):
        return
    keep = {k: v for k, v in plan.items() if k not in ("type", "saved")}
    tmp = os.path.join(d, "plan.json.tmp")
    with open(tmp, "w") as f:
        json.dump(keep, f)
    os.replace(tmp, os.path.join(d, "plan.json"))    # never leave a half-written plan


def cmd_build(plan):
    # Rebuild keeps the hooks (bug 2026-11-16: a rebuild dropped Hook #6 and the words under it). The saved hooks come
    # off the plan first, so their words are built as captions, and go back on the new timeline after the build.
    hooks = [h for h in (plan.get("hooks") or []) if h.get("preset") and h.get("words")]
    for h in reversed(hooks):
        plan["captions"] = unhook_captions(plan.get("captions", []), h)
    plan["hooks"] = []
    save_plan(plan)
    p = project()
    src = plan_timeline(p, plan["key"])
    if not src:
        fail("The timeline changed since this caption plan was made (edited, renamed or deleted). "
             "Open the timeline you want and press Start over.")
    b = flow_base(p, src)
    if b:   # a plan made on a FLOW build (an old plan): same cuts and frames, so build from the clean timeline instead
        log("%s is a FLOW build, so building from the clean timeline %s instead." % (src.GetName(), b.GetName()))
        src = b
    cur = p.GetCurrentTimeline()
    if not same_timeline(cur, src):
        log("Building from %s (the timeline this plan was made for), not the one that is open." % src.GetName())
        p.SetCurrentTimeline(src)
    temps = []
    settle_after_render()
    try:
        page = R().GetCurrentPage()
    except Exception:
        page = None
    guard = freeze_guard(BUILD_TIMEOUT)
    try:
        if page:
            R().OpenPage(BUILD_PAGE)  # no viewers / bin thumbnails drawing the timeline while its titles load
        try:
            _build(p, src, plan, temps, hooks)
        except NeoMissing as e:     # a NeoEditFX glow preset Resolve can't insert/read: those captions go FLOW Viral Glow
            drop_temp(p, temps, src)
            temps[:] = []
            neo_fallback(plan, e.styles)
            _build(p, src, plan, temps, hooks)
    except BaseException:
        drop_temp(p, temps, src)   # a failed build leaves no temp timelines behind and your timeline open
        raise
    finally:
        stop_guard(guard)
        try:
            if page and R().GetCurrentPage() != page:
                R().OpenPage(page)
        except Exception:
            pass


BUILD_TIMEOUT = float(os.environ.get("FLOW_BUILD_TIMEOUT", "120"))
IMPORT_BIN = "Temp"
# Fairlight shows no video viewers and no media pool thumbnails by default: nothing for Resolve to draw from the
# timeline while its titles load (the Media page showed the landing bin at the 04:03 freeze)
BUILD_PAGE = os.environ.get("FLOW_BUILD_PAGE", "fairlight")
FROZE_MSG = ("Resolve stopped responding during the build. This is a Resolve bug (it happens now and then). "
             "Force-quit Resolve (Cmd+Option+Esc), open it again, then press Build again. Your original timeline is not changed.")


def freeze_guard(seconds):
    """Resolve sometimes deadlocks during a build (seen in thread samples: a Fusion title load vs. its media cache).
    Every scripting call then blocks forever and holds Python's lock, so a thread can't watch it: a separate watcher
    process does. If the build isn't done in time it prints the 'Resolve froze' error on our stdout and kills us."""
    sys.stdout.flush()
    catcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flow_freeze.py")
    ev = json.dumps({"type": "error", "msg": FROZE_MSG, "froze": True})
    if os.path.exists(catcher):   # records why Resolve is stuck (thread sample, last step, context) before stopping us
        return subprocess.Popen([sys.executable, catcher, str(os.getpid()), str(seconds), ev, STEPS, CTX, FREEZES])
    return subprocess.Popen([sys.executable, "-c", _WATCH, str(os.getpid()), str(seconds), ev])


def stop_guard(w):
    try:
        w.kill()
        w.wait(2)
    except Exception:
        pass


_WATCH = ("import sys, time, os, signal\n"
          "pid, t, msg = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]\n"
          "time.sleep(t)\n"
          "print(msg, flush=True)\n"
          "os.kill(pid, signal.SIGKILL)\n")


def cached_styles(key, names):
    """Caption style elements saved by earlier builds (styles.drt of this clip first, then of any clip, newest first),
    so a build doesn't insert Fusion titles through the API: that insert is where Resolve's build deadlock hits
    (thread samples 2026-11-15/16: SyncProjectSettings vs LoadDocScriptVal vs MediaPropCache::QueryProps).
    {name: (start, element)} for the ones found."""
    own = os.path.join(CACHE, key, "styles.drt")
    files = ([own] if os.path.exists(own) else []) + sorted(
        (f for f in glob.glob(os.path.join(CACHE, "*", "styles.drt")) if f != own), key=os.path.getmtime, reverse=True)
    out = {}
    for f in files:
        if all(n in out for n in names):
            break
        try:
            _, _, sx = drt_seq(f)
        except Exception:
            continue
        for e in clip_elements(sx):
            low = e.lower()
            for n in names:
                tag = "<Name>%s</Name>" % n.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                m = re.search(r"<Start>(\d+)</Start>", e)
                if m and n not in out and (tag in e or style_blob_tag(n) in low):
                    out[n] = (int(m.group(1)), e)
    return out


def style_blob_tag(name):
    """Inserted titles are all called "Fusion Title" in a .drt; the style's own name sits in the clip's FieldsBlob as a
    length-prefixed field (0x22, length, UTF-8 name). Matching that exact field keeps "Slide Up" from matching
    "Minimal Word Slide Up"."""
    b = name.encode("utf-8")
    return ("22%02x" % len(b) + b.hex()) if len(b) < 128 else b.hex()


def delete_stray_hooks(nt, tracks):
    """FLOW hook copies (GW hook 15, FLOW hook 6 - ...) that came along from the clean clip (an old bug put a hook on it)
    are deleted from the new build (tidy timeline, Aiman 2026-11-17: no switched-off clutter). The hooks in the plan
    are placed on top again. Returns how many are gone (read back)."""
    found = []
    for tr in tracks:
        found += [(tr, it) for it in nt.GetItemListInTrack("video", tr) or [] if HOOK_LIB.match(it.GetName() or "")]
    if not found or not nt.DeleteClips([it for _, it in found]):
        return 0
    left = {id(it) for tr in {tr for tr, _ in found} for it in nt.GetItemListInTrack("video", tr) or []}
    return sum(1 for _, it in found if id(it) not in left)


def drop_top_empty_tracks(t, floor=1):
    """Empty video tracks at the very top go; empty ones lower down stay (deleting them shifts the track numbers the
    hook records use). Returns how many were dropped."""
    n = 0
    while t.GetTrackCount("video") > floor and not (t.GetItemListInTrack("video", t.GetTrackCount("video")) or []):
        if not t.DeleteTrack("video", t.GetTrackCount("video")):
            break
        n += 1
    return n


HOOK_TEMPLATE = re.compile(r"^FLOW hook #\d+$")     # the library's own templates: never deleted


def hook_copy_names(items):
    """Names of the FLOW hook copies these timeline items come from (the media pool timeline each one plays)."""
    out = set()
    for it in items or []:
        try:
            m = it.GetMediaPoolItem()
            nm = (m.GetName() if m else "") or ""
        except Exception:
            nm = ""
        if HOOK_LIB.search(nm) and not HOOK_TEMPLATE.match(nm):
            out.add(nm)
    return out


def drop_unused_hook_copies(p, names):
    """Delete FLOW's own hook copies (GW hook 15 #3 ...) that no timeline uses any more (Resolve's Usage = 0, which
    matched every real placement when checked 2026-11-19). Each Hook up / Rebuild makes a fresh copy, so without this
    every Remove hook and every Rebuild left one behind (39 orphans found). Templates (FLOW hook #N) are never touched.
    Returns the names deleted (read back)."""
    gone = []
    for nm in sorted(set(names or [])):
        if not HOOK_LIB.search(nm) or HOOK_TEMPLATE.match(nm):
            continue
        t = timeline_by_name(p, nm)
        m = t.GetMediaPoolItem() if t else None
        if not m or str(m.GetClipProperty("Usage")).strip() != "0":
            continue
        try:
            p.GetMediaPool().DeleteTimelines([t])
        except Exception:
            continue
        if not timeline_by_name(p, nm):
            gone.append(nm)
    return gone


def is_watermark_track(items):
    """A track FLOW's watermark put there (its first piece has the flow:watermark marker)."""
    return bool(items) and any(m.get("customData") == "flow:watermark"
                               for it in items for m in (it.GetMarkers() or {}).values())


def hook_tracks_for(t, n, a, b):
    """The first n tracks in a row above the captions/footage that are free from a to b: hooks share those tracks
    (one place for the hook) instead of adding new ones per placement. Tracks only get added past the top."""
    top = t.GetTrackCount("video")
    base = 1
    for k in range(1, top + 1):
        items = t.GetItemListInTrack("video", k) or []
        if is_watermark_track(items):   # a watermark on top doesn't push hooks above it (E2E P2-6: V6/V7, V3/V4 empty)
            continue
        if any(not HOOK_LIB.search(it.GetName() or "") for it in items):
            base = k

    def free(k):
        return k > top or not any(it.GetStart() < b and a < it.GetEnd() for it in t.GetItemListInTrack("video", k) or [])
    k = base + 1
    while not all(free(k + j) for j in range(n)):
        k += 1
    return list(range(k, k + n))


def built_in_hook(hook, hooks):
    """The old-style plan.hook built into the timeline, or None when a placed hook (plan.hooks record, re-placed after
    the build) already covers it. Both were built on top of each other (bug 2026-11-17, GW-01 Spoken v3/v4: the panel's
    draft brought plan.hook back next to the record, so Rebuild drew hook #15 twice)."""
    if not hook or not hook.get("preset"):
        return hook
    r = hook.get("range") or [0, 0]
    for h in hooks or ():
        hr = h.get("range") or [0, 0]
        if hr[0] < r[1] and r[0] < hr[1]:
            return None
    return hook


class NeoMissing(Exception):
    def __init__(self, styles):
        super().__init__(", ".join(styles))
        self.styles = list(styles)


def neo_fallback(plan, styles=None):
    """Captions in a NeoEditFX glow preset Resolve doesn't have (or can't read) go back to FLOW Viral Glow (red ones
    to Glow Red). styles None = check what is installed. Returns how many changed; the plan keeps the new styles."""
    bad = set(styles) if styles is not None else set(NEO_GLOW) - set(neo_glow_installed())
    n = 0
    for c in plan.get("captions", []):
        if c.get("style") in bad:
            c["style"] = "FLOW Viral Glow Red" if c.get("color") == "red" else "FLOW Viral Glow"
            c.pop("color", None)
            n += 1
    if n:
        log("%d caption(s) used a NeoEditFX glow style Resolve couldn't use (%s), so they are FLOW Viral Glow now."
            % (n, ", ".join(sorted(bad & set(NEO_GLOW)))))
    return n


def _build(p, src, plan, temps, hooks=()):
    if any(c.get("style") in NEO_GLOW for c in plan.get("captions", [])):
        neo_fallback(plan)
    caps, hook = fix_caption_times(plan["captions"]), built_in_hook(plan.get("hook"), hooks)
    if plan.get("hook") and not hook:
        log("Hook #%s is already placed on this clip, so it isn't built in a second time." % plan["hook"].get("preset"))
    if not caps:
        fail("The plan has no captions.")
    fps = plan["fps"]
    mul = SIZE_MUL.get(plan.get("size", "medium"), 1.0)
    plan_scale = clamp_scale(plan.get("scale"))
    pill = plan.get("pill")
    styles = sorted(set(c["style"] for c in caps) | ({pill["style"]} if pill else set()))
    hook_meta = None
    if hook and hook.get("preset"):
        found = [h for h in json.load(open(HOOKS_CAT)) if h["id"] == int(hook["preset"])]
        if not found:
            fail("Hook style #%s isn't in the hook catalog any more. Pick another hook style." % hook["preset"])
        hook_meta = found[0]

    log("Preparing a working copy…")
    work = temp_copy(p, src, "FLOW tmp")
    temps.append(work)
    n_orig = work.GetTrackCount("video")
    n_hook = len(hook_meta["layers"]) if hook_meta else 0
    for _ in range(1 + n_hook + (1 if pill else 0)):
        work.AddTrack("video")
    cap_track = n_orig + 1
    hook_tracks = list(range(n_orig + 2, n_orig + 2 + n_hook))
    pill_track = n_orig + 2 + n_hook if pill else None

    # style sources: reuse an existing title of that style, else insert one at the very end
    log("Collecting %d caption styles…" % len(styles))
    src_start = {}
    for i in range(1, n_orig + 1):
        for it in work.GetItemListInTrack("video", i) or []:
            if it.GetName() in styles and it.GetName() not in src_start and text_tool(it):
                src_start[it.GetName()] = it.GetStart()
    os.makedirs(os.path.join(CACHE, plan["key"]), exist_ok=True)
    tmp = os.path.join(CACHE, plan["key"], "work.drt")
    if os.path.exists(tmp):
        os.remove(tmp)
    ok_exp = work.Export(tmp, R().EXPORT_DRT)
    drop_temp(p, [work], src)
    temps[:] = [x for x in temps if x is not work]
    if not ok_exp or not os.path.exists(tmp):
        fail("Resolve couldn't export the working copy. Nothing was changed.")
    z, seq, xml = drt_seq(tmp)
    els = clip_elements(xml)
    style_el = {s: (st, el_at(els, st, s)) for s, st in src_start.items()}

    # styles not on the timeline yet: insert them into an empty scratch timeline (never touches the edit)
    missing = [s for s in styles if s not in src_start]
    if missing and os.environ.get("FLOW_REUSE_STYLES", "1") != "0":   # default on: no title inserts when a saved copy exists
        got = cached_styles(plan["key"], missing)
        if got:
            log("Reusing %d saved caption style(s), no title inserts." % len(got))
            style_el.update(got)
            missing = [s for s in missing if s not in got]
    if missing:
        mp = p.GetMediaPool()
        sname = free_name(p, "FLOW styles tmp %d" % int(time.time()))
        scr0 = mp.CreateEmptyTimeline(sname)
        if not scr0 or same_timeline(scr0, src):
            fail("Resolve couldn't make a scratch timeline for the caption styles. Nothing was changed.")
        temps.append(scr0)
        p.SetCurrentTimeline(scr0)
        scr = p.GetCurrentTimeline()
        if not scr or scr.GetName() != sname:      # never insert titles into the user's timeline
            fail("Resolve didn't switch to the scratch timeline. Nothing was changed.")
        starts = {}
        for s in missing:
            scr.SetCurrentTimecode(tc(scr.GetEndFrame(), fps))
            it = scr.InsertFusionTitleIntoTimeline(s)
            if not it and s in NEO_GLOW:
                continue          # handled below: falls back to FLOW Viral Glow
            if not it:
                fail("Style not installed: %s" % s)
            starts[s] = it.GetStart()
        stmp = os.path.join(CACHE, plan["key"], "styles.drt")
        if os.path.exists(stmp):
            os.remove(stmp)
        ok_exp = scr.Export(stmp, R().EXPORT_DRT)
        drop_temp(p, [scr0], src)
        temps[:] = [x for x in temps if x is not scr0]
        if not ok_exp or not os.path.exists(stmp):
            fail("Resolve couldn't export the caption styles. Nothing was changed.")
        _, _, sxml = drt_seq(stmp)
        sels = clip_elements(sxml)
        for s, st in starts.items():
            style_el[s] = (st, el_at(sels, st, s))
    lost = [s for s in styles if not style_el.get(s) or not style_el[s][1]]
    if lost and all(s in NEO_GLOW for s in lost):
        raise NeoMissing(lost)
    if lost:
        fail("Couldn't read these caption styles back from Resolve: %s" % ", ".join(lost))
    tracks = [m.group(0) for m in re.finditer(r"<Sm2TiTrack DbId=.*?</Sm2TiTrack>", xml, re.S)]
    vtracks = [t for t in tracks if "<Type>0</Type>" in t]

    def fill(track_xml, inner):
        if "<Items/>" in track_xml:
            return track_xml.replace("<Items/>", "<Items>" + inner + "</Items>", 1)
        return track_xml.replace("</Items>", inner + "</Items>", 1)

    inner = "".join(clone(style_el[c["style"]][1], style_el[c["style"]][0], c["start"], c["end"] - c["start"]) for c in caps)
    xml = xml.replace(vtracks[cap_track - 1], fill(vtracks[cap_track - 1], inner), 1)

    hook_items = []
    if hook_meta:
        hz, hseq, hxml = drt_seq(HOOKS_DRT)
        a, b = hook["range"]
        layers = sorted(hook_meta["layers"], key=lambda l: l[0])
        h0 = hook_meta["start"]
        plen = hook_meta["end"] - h0
        if hook.get("mode") == "neo":
            texts = hook.get("lines") or [l[4] for l in layers]
            texts = (texts + [""] * len(layers))[:len(layers)]
            chunks = None
        else:
            chunks, texts = hook_layer_texts(hook.get("words", []), layers)
        hend = (hook_end(hook["words"], fps, next_word_start(plan["key"], int(hook["words"][-1][1])))
                if hook.get("words") and hook.get("mode") != "neo" else max(b, a + plen))
        for k, l in enumerate(layers):
            if not texts[k].strip():
                continue
            if hook.get("timing") == "speech" and chunks and chunks[k]:
                st = chunks[k][0][1] - 2
            elif hook.get("timing") == "speech" and hook.get("mode") == "neo":
                st = a + int((l[0] - h0) * (b - a) / max(plen, 1))
            else:
                st = a + (l[0] - h0)
            e = hook_layer_el(hxml, l)
            if not e:
                fail("Hook style #%s is missing a layer in the hook library file." % hook["preset"])
            tr = hook_tracks[k]
            xml = xml.replace(vtracks[tr - 1], fill(vtracks[tr - 1], clone(e, 108000 + l[0], st, hend - st)), 1)
            vtracks[tr - 1] = [t for t in re.findall(r"<Sm2TiTrack DbId=.*?</Sm2TiTrack>", xml, re.S) if "<Type>0</Type>" in t][tr - 1]
            hook_items.append({"track": tr, "start": st, "text": texts[k], "orig": l[4] or "", "orig_size": l[5],
                               "decor": hook_decor(l[4])})

    if pill:   # title pill across the whole clip, on its own track above everything
        pe = clone(style_el[pill["style"]][1], style_el[pill["style"]][0], pill["start"], max(1, pill["end"] - pill["start"]))
        xml = xml.replace(vtracks[pill_track - 1], fill(vtracks[pill_track - 1], pe), 1)

    out = os.path.join(CACHE, plan["key"], "built.drt")
    o = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
    for n in z.namelist():
        o.writestr(n, xml if n == seq else z.read(n))
    o.close()

    try:
        mp0 = p.GetMediaPool()
        note(step="import", page=R().GetCurrentPage(), bin=(mp0.GetCurrentFolder().GetName() if mp0.GetCurrentFolder() else None),
             captions=len(caps), styles=styles,
             hook_layers=len(hook_items), timelines=p.GetTimelineCount(), drt_kb=os.path.getsize(out) // 1024)
    except Exception as e:
        note(step="import", note_error=str(e))
    log("Importing the new timeline…")
    name = next_name(p, src.GetName())
    # Import into an empty bin of its own: the deadlock samples always have MediaPropCache::QueryProps (the media pool
    # fetching a clip's props/thumbnail) racing the import's Fusion title loads; at the 04:03 freeze the bin on screen
    # was the one the new timeline lands in. Moved back to the bin he had afterwards.
    mp = p.GetMediaPool()
    was = mp.GetCurrentFolder()
    root = mp.GetRootFolder()
    ib = _clips_bin(mp, IMPORT_BIN)
    if ib:
        mp.SetCurrentFolder(ib)
    try:
        nt = mp.ImportTimelineFromFile(out, {"importSourceClips": False})
    finally:
        if was:
            mp.SetCurrentFolder(was)
    if not nt or same_timeline(nt, src):
        fail("Resolve couldn't import the built timeline. Nothing was changed.")
    place_next_to(mp, nt, src)
    if not nt.SetName(name):
        log("Couldn't rename the new timeline, it is called %s." % nt.GetName())
        name = nt.GetName()
    p.SetCurrentTimeline(nt)
    if plan.get("disable_old_titles", True):
        for i in range(2, n_orig + 1):
            its = nt.GetItemListInTrack("video", i) or []
            if its and all(text_tool(x) for x in its):
                nt.SetTrackEnable("video", i, False)
    stray = delete_stray_hooks(nt, range(2, n_orig + 1))
    if stray:
        log("Deleted %d old hook clip(s) that sat on %s itself (FLOW puts the hook back on top)." % (stray, src.GetName()))

    log("Writing caption text…")
    bystart = {c["start"]: c for c in caps}
    fonts = {}
    base_size = {}
    bad = []
    rv_ok, rv_bad = 0, []
    for it in nt.GetItemListInTrack("video", cap_track) or []:
        c = bystart.get(it.GetStart())
        x = text_tool(it)
        if not c or not x:
            bad.append(it.GetStart())
            continue
        st = c["style"]
        if st not in base_size:
            base_size[st] = float(x.GetInput("Size") or 0.12)
            try:        # the template's real font, so the panel's live preview draws the same letters
                fonts[st] = [str(x.GetInput("Font") or ""), str(x.GetInput("Style") or "")]
            except Exception:
                pass
        txt, size = cap_text_size(c, base_size[st], plan)
        it.AddMarker(0, "Blue", "FLOW caption", "", 1, "flow:caption")
        x.SetInput("StyledText", txt)
        x.SetInput("Size", size)
        set_neo_color(x, c)
        cy = caption_center_y(st, plan.get("y"))
        if cy is not None:
            x.SetInput("Center", {1: 0.5, 2: cy})
        rv = set_reveal(x, caption_reveal(c, txt, c["end"] - c["start"], plan), fresh=True)
        if rv is False:
            rv_bad.append(c["start"])
        elif rv is True:
            rv_ok += 1
    if rv_bad:
        log("%d caption(s) show all their words at once (Resolve didn't take the word-by-word timing)." % len(rv_bad))
    for hi in hook_items:
        its = [i for i in nt.GetItemListInTrack("video", hi["track"]) or [] if i.GetStart() == hi["start"]]
        x = text_tool(its[0]) if its else None
        if not x:
            bad.append(hi["start"])
            continue
        hi["tool"] = x
        if hi.get("decor"):                    # '$$$' keeps its own text and size: no Fusion edit
            continue
        sz = float(x.GetInput("Size") or 0.15)
        o_len = max(1, len(hi["orig"].strip()))
        n_len = max(1, len(hi["text"].strip()))
        if hook.get("mode") != "neo" or n_len > o_len:
            sz = sz * min(1.0, o_len / n_len * 1.15)
        x.SetInput("StyledText", hi["text"])
        x.SetInput("Size", round(sz, 4))
        hi["tool"] = x
    if hook_items and move_hook_tools([hi.get("tool") for hi in hook_items], plan.get("y")) is None:
        log("The hook didn't move to the caption height; it stays where its template puts it.")
    for hi in hook_items:
        hi.pop("tool", None)

    pill_ok = None
    if pill:
        its = nt.GetItemListInTrack("video", pill_track) or []
        x = text_tool(its[0]) if its else None
        pill_ok = bool(x)
        if x:
            x.SetInput("StyledText", pill["text"])
            x.SetInput("Center", {1: 0.5, 2: FLOW_Y[PILL_STYLE]})
            L = max(len(s) for s in pill["text"].split("\n"))
            if L > 26:   # long titles shrink to stay inside the frame
                x.SetInput("Size", round(float(x.GetInput("Size") or 0.075) * 26.0 / L, 4))
        else:
            bad.append(pill["start"])

    # verify
    ok = 0
    for it in nt.GetItemListInTrack("video", cap_track) or []:
        c = bystart.get(it.GetStart())
        x = text_tool(it)
        if c and x and (x.GetInput("StyledText") or "").replace("\n", " ") == c["text"]:
            ok += 1
    archived = []
    if not bad:   # a good rebuild replaces the older build: it takes its name and the old one is deleted (Aiman 2026-11-17)
        try:
            name, archived = replace_old_builds(p, nt, name, plan.get("built"))
        except Exception as e:
            log("Couldn't replace the older build: %s" % e)
        if archived:
            log("Replaced %s (deleted, the new build has its name)." % ", ".join(archived))
    try:  # same media and cuts on V1, so the words are still right: no second transcription for the built timeline
        nk = tl_key(p, nt)
        if nk != plan["key"] and not os.path.exists(os.path.join(CACHE, nk, "words.json")):
            os.makedirs(os.path.join(CACHE, nk), exist_ok=True)
            shutil.copy(os.path.join(CACHE, plan["key"], "words.json"), os.path.join(CACHE, nk, "words.json"))
    except Exception:
        pass
    save()
    plan["base_size"] = dict(plan.get("base_size") or {}, **base_size)   # lets Apply resize lines in place later
    plan["fonts"] = dict(plan.get("fonts") or {}, **{k: v for k, v in fonts.items() if v[0]})
    plan["built"] = name
    plan["reveal_built"] = reveal_mode(plan)    # what's on the timeline: Apply rewrites End when the setting changes
    plan["hook_lines"] = [{"track": hi["track"], "start": hi["start"]} for hi in hook_items]   # Apply moves them with y
    built_done(plan, tl_key(p, nt))
    remember_build_source(plan, src, nt, tl_key(p, nt))
    placed, lost = replace_hooks(plan["key"], name, hooks)
    mirror_hooks_to_build(plan["key"], tl_key(p, nt))
    watermark = carry_watermark(p, nt, getattr(replace_old_builds, "watermark", None) if archived else None)
    if hooks:
        make_current(p, nt)     # copying a hook style from the library can leave another timeline open: show the build
    sp = _jload(os.path.join(CACHE, plan["key"], "plan.json"), {}) or {}
    emit("built", timeline=name, key=plan["key"], captions=len(caps), verified=ok, hook_layers=len(hook_items), problems=bad,
         caption_track=cap_track, hook_tracks=hook_tracks, pill=pill_ok, archived=archived,
         hooks_placed=placed, hooks_lost=lost, watermark=watermark, reveal=reveal_mode(plan), reveal_bad=rv_bad, plan_captions=sp.get("captions"), hooks=sp.get("hooks", []),
         fonts=plan.get("fonts"), base_size=plan.get("base_size"))


def sync_twin_plans(sp):
    """A build has two saved plans (the clip's and the build's own, same `built_id`). A hook placed or removed updates
    one; copy hooks + captions to the other, or a panel opened on the other one shows a hook that is gone (found live
    2026-11-17 after Remove hook) or misses one that is there."""
    bid = sp.get("built_id")
    if not bid:
        return
    for f in glob.glob(os.path.join(CACHE, "*", "plan.json")):
        try:
            d = json.load(open(f))
        except (ValueError, OSError):
            continue
        if d.get("built_id") == bid and d.get("key") and d["key"] != sp.get("key"):
            d["hooks"] = sp.get("hooks", [])
            d["captions"] = sp.get("captions", d.get("captions", []))
            save_plan(d)


def mirror_hooks_to_build(key, built_key):
    """The hooks put back after a build are recorded in the clip's plan (`key`), but the build's own plan.json was copied
    BEFORE that (hooks: []). The panel opened on the build reads the build's plan, so Remove hook found nothing (bug
    2026-11-17). Copy the clip plan's hooks + captions (hidden ones are gone from the list) into the build's plan."""
    if not built_key or built_key == key:
        return
    try:
        sp = _jload(os.path.join(CACHE, key, "plan.json"), {}) or {}
        bp = _jload(os.path.join(CACHE, built_key, "plan.json"), {}) or {}
        if not sp or not bp:
            return
        bp["hooks"] = sp.get("hooks", [])
        bp["captions"] = sp.get("captions", bp.get("captions", []))
        save_plan(dict(bp, key=built_key))
    except Exception as e:
        log("Couldn't copy the hooks to the build's saved plan: %s" % e)


def replace_hooks(key, timeline, hooks):
    """Put the saved hooks back on a freshly built timeline (same style, same words, same code path as Hook ↑).
    A hook that can't go back is reported, never fails the build: the build itself is good and its words are captions."""
    placed, lost = [], []
    if not hooks:
        return placed, lost
    real_fail = globals()["fail"]

    def soft_fail(msg):
        raise RuntimeError(msg)
    globals()["fail"] = soft_fail          # _hook_apply's checks raise here instead of ending the build job
    try:
        for h in hooks:
            try:
                ev = _hook_apply({"preset": h["preset"], "key": key, "words": h["words"], "timeline": timeline})
                placed.append(ev["copy"])
            except Exception as e:
                lost.append({"id": h.get("id"), "why": str(e)[:200]})
                log("Couldn't put hook %s back: %s. Its words are plain captions now." % (h.get("id"), str(e).rstrip(".")))
    finally:
        globals()["fail"] = real_fail
    if placed:
        log("Put %d hook(s) back on the new timeline." % len(placed))
    return placed, lost


# ---------------------------------------------------------------- apply edits in place (no rebuild, no import)
# FLOW's own Viral styles are one template in different colours, so a colour change is three inputs on the Text+ tool.
STYLE_RGB = {"FLOW Viral White": (1, 1, 1), "FLOW Viral Yellow": (1, 0.84, 0.0), "FLOW Viral Red": (1, 0.18, 0.18),
             "FLOW Viral Green": (0.25, 1, 0.35), "FLOW Viral Glow": (1, 1, 1), "FLOW Viral Glow Red": (1, 0.18, 0.18)}
STYLE_FAMILY = {"FLOW Viral White": "flat", "FLOW Viral Yellow": "flat", "FLOW Viral Red": "flat", "FLOW Viral Green": "flat",
                "FLOW Viral Glow": "glow", "FLOW Viral Glow Red": "glow"}


def caption_items(t, old):
    """{start: item} for FLOW's captions on a built timeline: marked flow:caption, or (older builds) the track whose
    clips line up exactly with the saved plan."""
    marked, track = {}, None
    for n in range(2, t.GetTrackCount("video") + 1):
        for it in t.GetItemListInTrack("video", n) or []:
            if not it.GetClipEnabled():
                continue    # switched off under a hook: Remove hook brings it back, Apply leaves it alone
            if any(m.get("customData") == "flow:caption" for m in (it.GetMarkers() or {}).values()):
                marked[it.GetStart()] = it
    if marked:
        return marked
    by = {c["start"]: c for c in (old or {}).get("captions", [])}
    for n in range(2, t.GetTrackCount("video") + 1):
        items = [it for it in t.GetItemListInTrack("video", n) or [] if it.GetClipEnabled()]
        if items and all(it.GetStart() in by and it.GetEnd() == by[it.GetStart()]["end"] for it in items):
            track = n
            break
    return {it.GetStart(): it for it in t.GetItemListInTrack("video", track) or [] if it.GetClipEnabled()} if track else {}


def apply_changes(t, new, old):
    """Write the plan's caption edits onto the built timeline's own title clips. Returns (done, need_rebuild, removed)."""
    items = caption_items(t, old)
    if not items:
        fail("Can't find FLOW's captions on %s. Press Rebuild with my edits once." % t.GetName())
    off = {}    # captions he hid earlier (switched off, never deleted): un-hiding switches them back on
    for n in range(2, t.GetTrackCount("video") + 1):
        for it in t.GetItemListInTrack("video", n) or []:
            if not it.GetClipEnabled() and any(m.get("customData") == "flow:caption" for m in (it.GetMarkers() or {}).values()):
                off.setdefault(it.GetStart(), it)
    hook_off = {s0 for h in (new.get("hooks") or (old or {}).get("hooks") or []) for s0 in h.get("off", [])}
    olds = {c["start"]: c for c in (old or {}).get("captions", [])}
    base = dict((old or {}).get("base_size") or {})
    for st0, it in items.items():   # older builds didn't save the style sizes: work them back out from an uncapped line
        o = olds.get(st0)
        x = text_tool(it) if o and o["style"] not in base else None
        if x:
            cur = float(x.GetInput("Size") or 0)
            k = SIZE_MUL.get((old or {}).get("size", "medium"), 1.0) * clamp_scale((old or {}).get("scale")) * clamp_mul(o.get("mul"))
            _, capped = cap_text_size(o, 99.0, old or {})
            if cur and k and cur < capped * 0.98:
                base[o["style"]] = round(cur / k, 4)
    caps = fix_caption_times(new["captions"])
    want = {c["start"] for c in caps}
    done, rebuild, writes = 0, [], []
    reveal_changed = (old or {}).get("reveal_built") != reveal_mode(new)
    for c in caps:
        it = items.get(c["start"])
        if not it and c["start"] in off and c["start"] not in hook_off and off[c["start"]].GetEnd() == c["end"]:
            it = off[c["start"]]
            it.SetClipEnabled(True)
            items[c["start"]] = it
            done += 1
        x = text_tool(it) if it else None
        if not x or it.GetEnd() != c["end"]:
            rebuild.append({"start": c["start"], "why": "timing"})
            continue
        o = olds.get(c["start"]) or {}
        ost = o.get("style") or it.GetName()
        if c["style"] != ost and not (STYLE_FAMILY.get(c["style"]) and STYLE_FAMILY.get(c["style"]) == STYLE_FAMILY.get(ost)):
            rebuild.append({"start": c["start"], "why": "style"})
            continue
        if o and all(o.get(k) == c.get(k) for k in ("text", "style", "mul", "color")) and (old or {}).get("y") == new.get("y") \
                and (old or {}).get("size") == new.get("size") and (old or {}).get("scale") == new.get("scale"):
            if reveal_changed:   # only the word-by-word setting changed (or a build from before it): just End
                writes.append((it, x, c, None, ost))
            continue    # unchanged: don't touch it (every Fusion edit is a chance for Resolve's render threads to trip)
        writes.append((it, x, c, o, ost))
    for it, x, c, o, ost in writes:
        comp = it.GetFusionCompByIndex(1)
        if comp:
            comp.Lock()     # batch the edits: Fusion re-renders once on Unlock instead of mid-change
        try:
            if o is not None:
                write_one(it, x, c, o, ost, base, new)
            rv = set_reveal(x, caption_reveal(c, x.GetInput("StyledText") or "", it.GetEnd() - it.GetStart(), new))
            if rv is False:
                log("Resolve didn't take the word-by-word timing at %s: that caption shows all its words at once." % c["start"])
        finally:
            if comp:
                comp.Unlock()
        if o is not None or rv is True:
            done += 1
    # a caption waiting for Rebuild (new timing, e.g. "+ One caption") isn't on the timeline yet: the old captions it
    # replaces stay on until then, else its words vanish from the screen (seen live 2026-11-16: "views every week." went
    # dark after a merge). Only captions really taken out (Hide) are switched off now.
    waiting = [(c["start"], c["end"]) for c in caps if any(r["start"] == c["start"] and r["why"] == "timing" for r in rebuild)]
    gone = [it for st0, it in items.items() if st0 not in want
            and not any(it.GetStart() < e and it.GetEnd() > s for s, e in waiting)]
    for it in gone:     # hidden = switched off (marked first, so it's found again to un-hide), never deleted
        if not any(m.get("customData") == "flow:caption" for m in (it.GetMarkers() or {}).values()):
            it.AddMarker(0, "Blue", "FLOW caption", "", 1, "flow:caption")
        it.SetClipEnabled(False)
    if any(it.GetClipEnabled() for it in gone):
        fail("Resolve couldn't switch off the hidden captions.")
    return done, rebuild, len(gone)


def set_neo_color(x, c, force=False):
    """A NeoEditFX glow caption's colour: Red1/Green1/Blue1 on its Template Text+ (the glow follows the text). White is
    the template's own colour, so a build writes only the red ones (fewer Fusion edits, rule 5); Apply writes a change."""
    col = c.get("color")
    if c.get("style") not in NEO_GLOW or col not in NEO_RGB or (col == "white" and not force):
        return False
    r, g, bl = NEO_RGB[col]
    x.SetInput("Red1", r)
    x.SetInput("Green1", g)
    x.SetInput("Blue1", bl)
    return True


def write_one(it, x, c, o, ost, base, new):
    """One caption onto its own title clip: text, size, colour (FLOW styles), height, ownership marker."""
    st = c["style"]
    b = base.get(st) or base.get(ost)
    if b:
        txt, size = cap_text_size(c, b, new)
    else:   # build older than the saved sizes: keep its size, shrink only if the line got longer
        txt = split_lines(c["text"])
        size = float(x.GetInput("Size") or 0.12)
        lo = max([len(s) for s in split_lines(o.get("text") or c["text"]).split("\n")] or [1])
        ln = max(len(s) for s in txt.split("\n"))
        if ln > lo:
            size = round(size * lo / ln, 4)
    x.SetInput("StyledText", txt)
    x.SetInput("Size", size)
    if st in STYLE_RGB:
        r, g, bl = STYLE_RGB[st]
        x.SetInput("Red1", r)
        x.SetInput("Green1", g)
        x.SetInput("Blue1", bl)
    elif (c.get("color") or "white") != (o.get("color") or "white"):
        set_neo_color(x, c, force=True)
    cy = caption_center_y(st, new.get("y"))
    if cy is not None:
        x.SetInput("Center", {1: 0.5, 2: cy})
    if not any(m.get("customData") == "flow:caption" for m in (it.GetMarkers() or {}).values()):
        it.AddMarker(0, "Blue", "FLOW caption", "", 1, "flow:caption")
    if (x.GetInput("StyledText") or "") != txt:     # SetInput returns None even when it works: read back
        fail("Resolve didn't take the new text at %s. Nothing else was changed after it." % c["start"])


def speech_onsets(wav, t0, fps, times, gap_ok=None):
    """{word time: frame the speech really starts} for words that come out of a pause, read from audio.wav: the first
    frame (from 6 before to 8 after the word time) that is 8 dB over the quiet just before it and stays there. Words with
    no clear rise (steady speech, music) are left out. Reads only the few frames around each word."""
    import wave
    out = {}
    try:
        f = wave.open(wav)
    except (OSError, EOFError, wave.Error):
        return out
    sr, n, sw = f.getframerate(), f.getnframes(), f.getsampwidth()
    if sw != 2 or f.getnchannels() != 1:
        return out
    spf = sr / float(fps or 30.0)

    def db(j):
        if j < 0 or (j + 1) * spf > n:
            return None
        f.setpos(int(j * spf))
        s = array.array("h", f.readframes(int(spf)))
        if not s:
            return None
        r = math.sqrt(sum(x * x for x in s) / float(len(s)))
        return 20 * math.log10(r / 32768.0) if r > 0 else -90.0
    for a in times:
        i = int(a - t0)
        quiet = [v for v in (db(j) for j in range(i - 12, i - 6)) if v is not None]
        if len(quiet) < 3:
            continue
        base = sorted(quiet)[len(quiet) // 2]
        lv = {j: db(j) for j in range(i - 6, i + 10)}
        for j in range(i - 6, i + 9):
            if lv[j] is not None and lv[j + 1] is not None and lv[j] >= base + 8 and lv[j + 1] >= base + 8:
                out[a] = j + int(t0)
                break
    f.close()
    return out


def sync_report(caps, fps, words=None, shown=None, heard=None):
    """Captions vs their words. shown = {plan start: start of its item on the built timeline} (None/missing = the plan's
    own start), heard = {word time: speech onset}. A caption is late when it shows up more than 2 frames after its first
    word is heard, early when over half a second before (FLOW starts captions 2 frames early on purpose). The fix (only
    in the returned copy: the panel puts it in the plan, Apply / Rebuild put it on the timeline) moves a flagged caption to
    2 frames before its word and trims the caption before it so they don't overlap."""
    k = (fps or 30.0) / 30.0
    tol, far, lead = max(1, int(round(2 * k))), max(2, int(round(15 * k))), int(round(2 * k))
    by_text = {}
    for w in words or []:
        by_text.setdefault(str(w[0]).strip(".,?!").lower(), []).append(w[1])
    rows = []
    for c in caps:
        ws = c.get("words") or []
        w = ws[0][1] if ws else c.get("w0", c["start"])
        if ws and by_text:     # the transcript's own time for that word (a plan made before a re-analyze can be stale)
            near = [x for x in by_text.get(str(ws[0][0]).strip(".,?!").lower(), []) if abs(x - w) <= 30 * k]
            if near:
                w = min(near, key=lambda x: abs(x - w))
        h = (heard or {}).get(w, w)
        s = (shown or {}).get(c["start"], c["start"])
        rows.append({"id": c.get("id"), "text": c.get("text", ""), "start": s, "plan_start": c["start"], "word": h,
                     "frames": s - h, "sec": round((s - h) / (fps or 30.0), 2)})
    late = [r for r in rows if r["frames"] > tol]
    early = [r for r in rows if r["frames"] < -far]
    ds = sorted(r["frames"] for r in rows)
    g = None
    if len(rows) >= 3 and len(late) >= 0.6 * len(rows):
        g = ds[len(ds) // 2]
        if g <= tol or sum(1 for d in ds if abs(d - g) <= tol) < 0.6 * len(ds):
            g = None
    fixed = [dict(c) for c in caps]
    ids = set()
    want = {r["plan_start"]: r["word"] - lead for r in late + early}
    for i, c in enumerate(fixed):
        if c["start"] not in want:
            continue
        ns = want[c["start"]]
        if i and ns <= fixed[i - 1]["start"]:
            ns = fixed[i - 1]["start"] + 1
        if ns == c["start"]:
            continue
        c["start"] = ns
        if c["end"] <= ns:
            c["end"] = max(ns + 1, (c.get("words") or [[0, 0, ns + 1]])[-1][2])
        ids.add(c.get("id"))
        if i and fixed[i - 1]["end"] > ns:
            fixed[i - 1]["end"] = ns
            ids.add(fixed[i - 1].get("id"))
        if i + 1 < len(fixed) and c["end"] > fixed[i + 1]["start"] and fixed[i + 1]["start"] not in want:
            c["end"] = fixed[i + 1]["start"]
    n = len(rows)
    worst = max((r["frames"] for r in late), default=0)
    if g:
        msg = ("All %d captions come in about %d frames (%.2f s) late: the word times are off by that much, not single "
               "captions. Fix moves them all." % (n, g, g / (fps or 30.0)))
    elif late or early:
        msg = "%d of %d captions come in late (up to %d frames, %.2f s)" % (len(late), n, worst, worst / (fps or 30.0)) if late else ""
        if early:
            msg += ("; " if msg else "") + "%d show up well before their words" % len(early)
        msg += ". Fix moves them to 2 frames before the word."
    else:
        msg = ("All %d captions start on their words (up to 2 frames early, on purpose). If one still looks late, it's "
               "the style's pop-in animation taking a few frames." % n)
    return {"checked": n, "late": late, "early": early, "global": g, "tol": tol, "captions": fixed,
            "fixed_ids": sorted(ids, key=lambda x: (x is None, x)), "msg": msg,
            "source": "timeline" if shown else "plan"}


def cmd_sync_check(args):
    """Check sync: are captions late (or early) against the words? Reads the saved plan, the transcript, audio.wav when
    there is one, and the built timeline's caption items (read only). Never changes the plan or the timeline: the panel
    offers the fix as a normal caption edit."""
    key = args.get("key") or ""
    pf, wf = os.path.join(CACHE, key, "plan.json"), os.path.join(CACHE, key, "words.json")
    sp = _jload(pf, {}) or {}
    if not sp.get("captions"):
        fail("No captions to check yet. Press Build captioned timeline first.")
    data = _jload(wf, {}) or {}
    fps = sp.get("fps") or data.get("fps") or 30.0
    caps = sorted(sp["captions"], key=lambda c: c["start"])
    shown, tl = None, None
    name = args.get("timeline", sp.get("built"))
    if name:
        r = R(strict=False)
        p = r.GetProjectManager().GetCurrentProject() if r else None
        t = timeline_by_name(p, name) if p else None
        items = caption_items(t, sp) if t else {}
        if items:
            tl, have = t.GetName(), sorted(items)
            shown = {}
            for c in caps:
                if c["start"] in items:
                    shown[c["start"]] = c["start"]
                    continue
                near = [s for s in have if abs(s - c["start"]) <= fps / 2]
                if near:
                    shown[c["start"]] = min(near, key=lambda s: abs(s - c["start"]))
    heard, wav = {}, None
    for d in (os.path.join(CACHE, key), os.path.dirname(data.get("proxy") or "") or None):
        if d and os.path.exists(os.path.join(d, "audio.wav")):
            wav = os.path.join(d, "audio.wav")
            break
    if wav:
        W = data.get("words") or []
        first = {(c.get("words") or [[0, c.get("w0", c["start"])]])[0][1] for c in caps}
        out_of_pause = [w[1] for k2, w in enumerate(W) if w[1] in first and (k2 == 0 or w[1] - W[k2 - 1][2] >= 5)]
        heard = speech_onsets(wav, data.get("start", sp.get("start", 0)), fps, out_of_pause)
    rep = sync_report(caps, fps, data.get("words"), shown, heard)
    emit("sync_checked", key=key, timeline=tl, audio=bool(heard), heard=len(heard), reveal=reveal_mode(sp), **rep)


def cmd_apply(args):
    """Put caption edits (text, size, colour within FLOW's styles, height, hide) straight onto the built timeline.
    No new timeline, no import, no title inserts: the steps that set off Resolve's build freeze are never run.
    Timing changes and switches to another kind of style are reported: those still need Rebuild."""
    plan = args["plan"]
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if args.get("timeline") and not t:
        emit("apply_missing", timeline=args["timeline"])   # its build is gone (deleted/renamed): the panel builds instead
        return
    if not t or not FLOW_SUFFIX.search(t.GetName()):
        fail("Open the captioned timeline (the one called … FLOW vN) first, or press Build.")
    b = flow_base(p, t)
    if b and tl_key(p, b) != plan["key"]:
        fail("%s was built from another clip. Open this clip's FLOW timeline." % t.GetName())
    pf = os.path.join(CACHE, plan["key"], "plan.json")
    old = json.load(open(pf)) if os.path.exists(pf) else None
    if old and old.get("built") and old["built"] != t.GetName():
        log("Applying to %s (last build was %s)." % (t.GetName(), old["built"]))
    make_current(p, t)      # edits (SetClipEnabled) on a timeline that isn't open are silently ignored
    guard = freeze_guard(BUILD_TIMEOUT)
    page = R().GetCurrentPage()
    try:
        R().OpenPage("media")      # the viewer stops drawing titles while they change (crash seen mid-render otherwise)
        done, rebuild, removed = apply_changes(t, plan, old)
        hooks_moved = 0
        if clamp_y(plan.get("y")) != clamp_y((old or {}).get("y")):   # the caption height moved: hooks go with it
            hooks_moved = move_placed_hooks(p, t, dict(plan, hook_lines=(old or {}).get("hook_lines") or plan.get("hook_lines"),
                                                       hooks=plan.get("hooks") or (old or {}).get("hooks")))
            make_current(p, t)
    finally:
        stop_guard(guard)
        if page and R().GetCurrentPage() != page:
            R().OpenPage(page)
    keep = dict(plan, base_size=(old or {}).get("base_size") or plan.get("base_size"), built=t.GetName(), reveal_built=reveal_mode(plan),
                hook_lines=plan.get("hook_lines") or (old or {}).get("hook_lines") or [])
    save_plan(keep)
    save()
    emit("applied", timeline=t.GetName(), key=plan["key"], done=done, removed=removed, rebuild=rebuild, hooks_moved=hooks_moved)


# ---------------------------------------------------------------- live preview source
def cmd_pvsource(args):
    """Low-res video of the clean (uncaptioned) timeline, cached. The panel draws the captions on top of it live,
    so every edit shows at once without a Resolve render."""
    p = project()
    key = args.get("key")
    t = plan_timeline(p, key) if key else p.GetCurrentTimeline()
    if not t:
        fail("Can't find the timeline for the live preview. Press Analyze on it first.")
    b = flow_base(p, t)
    if b:   # a FLOW build shares the clip's key but has captions burned in: the preview must come from the clean timeline
        t = b
    elif FLOW_SUFFIX.search(t.GetName()):
        fail("%s already has captions, and the clean timeline it was made from is gone, so the preview would show them twice. "
             "Open a clean copy of this clip (FLOW > Clips) and press Analyze." % t.GetName())
    key = key or tl_key(p, t)
    d = os.path.join(CACHE, key)
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "pv_src.mp4")
    side = os.path.join(d, "pv_src.json")   # which timeline the cached video was made from
    try:
        made_from = json.load(open(side)).get("timeline")
    except Exception:
        made_from = None
    fps = fps_of(t)
    lo, hi = t.GetStartFrame(), t.GetEndFrame()
    if made_from != t.GetName():
        args = dict(args, force=True)       # old cache (maybe made from a captioned build): make it again, once
    if os.path.exists(out) and os.path.getsize(out) > 1000 and not args.get("force"):
        emit("pvsource", key=key, path=out, cached=True, fps=fps, start=lo, end=hi)
        return
    if args.get("cached_only"):   # panel reopened: bring the saved preview back, never render just for that
        emit("pvsource", key=key, path=None, cached=False, none=True, fps=fps, start=lo, end=hi)
        return
    if (hi - lo) / fps > float(args.get("max_s", 240)):
        fail("The live preview is for clips up to 4 minutes. Cut the clip first.")
    log("Making the live preview video (once per clip)…")
    path = render_range(p, t, d, "pv_src", w=360, h=640, audio=True, video=True, limit=600)
    if path != out and os.path.exists(path):
        shutil.move(path, out)
    json.dump({"timeline": t.GetName()}, open(side, "w"))
    emit("pvsource", key=key, path=out, cached=False, fps=fps, start=lo, end=hi)
    if os.path.exists(os.path.join(d, "vision_sig.json")):   # new picture: old vision signals are stale
        os.remove(os.path.join(d, "vision_sig.json"))
    vision_sig(d, start=True)   # the timeline's picture now exists: vision signals (B3) in the background


# ---------------------------------------------------------------- preview
def cmd_preview(args):
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Can't find the timeline to preview%s. Build it again." % (" (%s)" % args["timeline"] if args.get("timeline") else ""))
    lo, hi = t.GetStartFrame(), t.GetEndFrame()
    a, b = max(lo, int(args["in"])), min(hi, int(args["out"]))
    if b - a < 2:
        fail("That preview range is outside the timeline.")
    args = dict(args, **{"in": a, "out": b})
    d = os.path.join(CACHE, "previews")
    os.makedirs(d, exist_ok=True)
    try:  # keep the newest 20 previews (video + poster each), old ones only fill the SSD
        old = sorted((f for f in os.listdir(d) if f.startswith("pv_")), key=lambda f: os.path.getmtime(os.path.join(d, f)))
        for f in old[:-40]:
            os.remove(os.path.join(d, f))
    except Exception:
        pass
    name = "pv_%d" % int(time.time())
    page = None
    try:
        page = R().GetCurrentPage()
    except Exception:
        pass
    try:
        path = render_range(p, t, d, name, mark=(args["in"], args["out"]), audio=True)
    finally:
        try:
            if page:
                R().OpenPage(page)
        except Exception:
            pass
    # a poster frame from the middle, and a black check: Chromium shows a failed or empty video as plain black
    poster, luma = None, None
    try:
        poster = os.path.join(d, name + ".jpg")
        dur = float(subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries", "format=duration",
                                    "-of", "default=nw=1:nk=1", path], capture_output=True, text=True).stdout.strip() or 0)
        subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "%.2f" % (dur / 2), "-i", path, "-frames:v", "1", "-q:v", "3", poster], check=True)
        r = subprocess.run([FFMPEG, "-v", "info", "-i", poster, "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.search(r"YAVG=([\d.]+)", r.stderr)
        luma = float(m.group(1)) if m else None
    except Exception:
        poster = poster if poster and os.path.exists(poster) else None
    emit("preview", path=path, poster=poster, luma=luma, black=(luma is None or luma < 6))


# ---------------------------------------------------------------- campaigns / preflight
def cmd_selftest(args):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib, flow_preflight as PF
    importlib.reload(PF)
    r = PF.selftest()
    # live recall: can the watermark check actually see the files registered for this campaign?
    live = []
    for f in (args.get("watermark") or []):
        live.append(dict(file=f, exists=os.path.exists(f)))
    emit("selftest", live=live, **r)


def cmd_preflight(args):
    """Collect what is really on the timeline, then run the campaign's checks. Never edits anything."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib, flow_preflight as PF
    importlib.reload(PF)
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    fps = fps_of(t)
    lo, hi = t.GetStartFrame(), t.GetEndFrame()
    items, extra = [], []
    notes = []
    try:
        for k in range(1, int(t.GetTrackCount("video")) + 1):
            for it in t.GetItemListInTrack("video", k) or []:
                mp = it.GetMediaPoolItem()
                path = ""
                try:
                    path = (mp.GetClipProperty("File Path") or "") if mp else ""
                except Exception:
                    pass
                try:
                    en = bool(it.GetClipEnabled())
                except Exception:
                    en = True
                try:
                    op = it.GetProperty("Opacity")
                except Exception:
                    op = None
                items.append(dict(name=it.GetName(), path=path, start=it.GetStart(), end=it.GetStart() + it.GetDuration(),
                                  enabled=en, opacity=op, track=k))
        for k in range(2, int(t.GetTrackCount("audio")) + 1):
            for it in t.GetItemListInTrack("audio", k) or []:
                extra.append(it.GetName())
    except Exception as e:
        notes.append("Couldn't read the timeline fully: %s" % e)
    transcript = ""
    try:
        wf = os.path.join(CACHE, tl_key(p, t), "words.json")
        if os.path.exists(wf):
            transcript = " ".join(w[0] for w in json.load(open(wf))["words"])
    except Exception:
        pass
    ctx = dict(dur_s=(hi - lo) / fps, lo=lo, hi=hi, items=items, extra_audio=extra, caption=args.get("caption", ""),
               transcript=transcript, ticks=args.get("ticks", {}))
    res = PF.run(args["campaign"], ctx)
    emit("preflight", timeline=t.GetName(), dur_s=round(ctx["dur_s"], 1), notes=notes, has_transcript=bool(transcript), **res)


def cmd_camp_import(args):
    """Import a dropped video into the Resolve media pool and start a timeline from it."""
    p = project()
    path = args["path"]
    if not os.path.exists(path):
        fail("File not found: %s" % path)
    mp = p.GetMediaPool()
    name = args.get("name") or os.path.splitext(os.path.basename(path))[0]
    old = timeline_by_name(p, name) if args.get("timeline", True) else None
    if old:  # opened before: go back to it instead of failing on the taken name
        p.SetCurrentTimeline(old)
        emit("camp_imported", clip=name, timeline=old.GetName(), reused=True, fps_note=None)
        return
    clips = mp.ImportMedia([path])
    if not clips:
        fail("Resolve couldn't import that file.")
    note = None
    try:
        cfps = float(clips[0].GetClipProperty("FPS"))
        pfps = float(p.GetSetting("timelineFrameRate"))
        if abs(cfps - pfps) > 0.01:
            if p.GetTimelineCount() == 0 and p.SetSetting("timelineFrameRate", str(int(cfps) if cfps == int(cfps) else cfps)):
                note = "Project frame rate set to %g fps to match the video. Set Playback frame rate to %g too (File > Project Settings)." % (cfps, cfps)
            else:
                note = "This video is %g fps but the project is %g fps. Resolve locks the project frame rate once it has a timeline, so use a fresh project for it." % (cfps, pfps)
    except Exception:
        pass
    t = mp.CreateTimelineFromClips(name, clips) if args.get("timeline", True) else None
    if args.get("timeline", True) and not t:
        fail("Resolve imported the video but couldn't make a timeline from it.")
    if t:
        p.SetCurrentTimeline(t)
    save()
    emit("camp_imported", clip=clips[0].GetName(), timeline=t.GetName() if t else None, reused=False, fps_note=note)



# ---------------------------------------------------------------- watermark
WM_CORNERS = {"tl": (-1, 1), "tr": (1, 1), "bl": (-1, -1), "br": (1, -1), "tc": (0, 1), "bc": (0, -1)}


class WatermarkError(Exception):
    pass


WM_KEYS = ("file", "pos", "size", "margin", "opacity", "top")


def cmd_watermark(args):
    """Put the watermark on a new top video track for the whole timeline. Size is a % of frame width.
    Shorts/Reels hide the bottom ~20% and the right edge under buttons, so the default is top-left."""
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    try:
        emit("watermarked", **place_watermark(p, t, args))
    except WatermarkError as e:
        fail(str(e))


def watermark_args(t):
    """The watermark settings saved on a timeline's watermark (flow:watermark marker on its first piece), or None.
    Rebuild reads them off the old build and puts the same watermark on the new one (E2E P2-5)."""
    for n in range(1, t.GetTrackCount("video") + 1):
        for it in t.GetItemListInTrack("video", n) or []:
            for m in (it.GetMarkers() or {}).values():
                if m.get("customData") == "flow:watermark":
                    try:
                        return json.loads(m.get("note") or "")
                    except ValueError:
                        return None
    return None


def place_watermark(p, t, args):
    f = args["file"]
    if not os.path.exists(f):
        raise WatermarkError("Watermark file not found: %s" % f)
    mp = p.GetMediaPool()
    p.SetCurrentTimeline(t)
    stem = os.path.splitext(os.path.basename(f))[0].lower()
    clip = None
    root = mp.GetRootFolder()
    for c in root.GetClipList() or []:
        if os.path.splitext(os.path.basename(c.GetClipProperty("File Path") or c.GetName()))[0].lower() == stem:
            clip = c
            break
    if not clip:
        got = mp.ImportMedia([f])
        if not got:
            raise WatermarkError("Resolve couldn't import the watermark.")
        clip = got[0]
    m = re.match(r"(\d+)x(\d+)", (clip.GetClipProperty("Resolution") or "").replace(" ", ""))
    if not m:
        raise WatermarkError("Couldn't read the watermark's size.")
    w, h = int(m.group(1)), int(m.group(2))
    tw, th = int(t.GetSetting("timelineResolutionWidth")), int(t.GetSetting("timelineResolutionHeight"))
    lo, hi = t.GetStartFrame(), t.GetEndFrame()
    total = hi - lo
    n = int(t.GetTrackCount("video")) + 1
    if not t.AddTrack("video"):
        raise WatermarkError("Couldn't add a video track.")
    try:
        frames = int(float(clip.GetClipProperty("Frames") or 1))
    except Exception:
        frames = 1
    fps = fps_of(t)
    placed, pos, tries = [], lo, 0
    while pos < hi and tries < 200:
        tries += 1
        want = hi - pos
        use = min(want, frames) if frames > 1 else want
        info = {"mediaPoolItem": clip, "startFrame": 0, "endFrame": max(1, use), "trackIndex": n, "recordFrame": pos, "mediaType": 1}
        got = mp.AppendToTimeline([info])
        if not got:
            if use > 24:  # a still may refuse long ranges: try a shorter piece
                frames = max(24, use // 2)
                continue
            break
        placed += got
        pos = got[-1].GetStart() + got[-1].GetDuration()
    cov = sum(min(it.GetStart() + it.GetDuration(), hi) - max(it.GetStart(), lo) for it in placed)
    if not placed or cov < total * 0.97:
        raise WatermarkError("Placed the watermark on only %d%% of the timeline." % (100 * cov // max(1, total)))
    pct = float(args.get("size", 20)) / 100.0
    margin = float(args.get("margin", 40))
    cx, cy = WM_CORNERS.get(args.get("pos", "tl"), (-1, 1))
    base_w = w * min(tw / w, th / h)
    target_w = tw * pct
    zoom = target_w / base_w
    target_h = h * min(tw / w, th / h) * zoom
    top_extra = float(args.get("top", 120))  # keep clear of the phone's status bar area
    pan = cx * (tw / 2 - margin - target_w / 2)
    tilt = cy * (th / 2 - (margin + (top_extra if cy > 0 else 0)) - target_h / 2)
    for it in placed:
        it.SetProperty("ZoomX", zoom)
        it.SetProperty("ZoomY", zoom)
        it.SetProperty("Pan", pan)
        it.SetProperty("Tilt", tilt)
        it.SetProperty("Opacity", float(args.get("opacity", 100)))
    keep = {k: args[k] for k in WM_KEYS if k in args}     # read back by watermark_args on the next Rebuild
    placed[0].AddMarker(0, "Cream", "FLOW watermark", json.dumps(keep), 1, "flow:watermark")
    save()
    return dict(timeline=t.GetName(), track=n, pieces=len(placed), coverage=round(100 * cov / total),
                size=[round(target_w), round(target_h)], carried=watermark_args(t) is not None)



# ---------------------------------------------------------------- tighten
XFORM = ["Pan", "Tilt", "ZoomX", "ZoomY", "ZoomGang", "Pitch", "Yaw", "RotationAngle", "AnchorPointX", "AnchorPointY",
         "CropLeft", "CropRight", "CropTop", "CropBottom", "CropSoftness", "CropRetain", "Opacity", "Distortion",
         "FlipX", "FlipY", "CompositeMode"]


def cmd_tighten(args):
    """Cut dead air (and optionally trim to a range) into a NEW timeline. Words are shifted by the exact amount
    removed, so no re-transcribing. Titles and music tracks are not carried over: run this before Story and Captions."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib, flow_tighten as FT
    importlib.reload(FT)
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    key = args["key"]
    d = os.path.join(CACHE, key)
    if not os.path.exists(os.path.join(d, "words.json")):
        fail("No transcript for this timeline yet. Press Analyze first.")
    if tl_key(p, t) != key:
        fail("The open timeline isn't the one that was analyzed (it was edited or switched). Press Analyze, then try again.")
    data = json.load(open(os.path.join(d, "words.json")))
    fps, t0 = data["fps"], data["start"]
    thr, pad = float(args.get("thr", .35)), float(args.get("pad", .10))
    rng = args.get("range")
    lo, hi = (rng[0], rng[1]) if rng else (t.GetStartFrame(), t.GetEndFrame())
    silent = None
    wav = os.path.join(d, "audio.wav")
    if os.path.exists(wav) and not args.get("words_only"):
        r = subprocess.run([FFMPEG, "-v", "info", "-i", wav, "-af",
                            "silencedetect=noise=%ddB:d=%.2f" % (int(args.get("noise", -35)), max(.2, thr - .1)),
                            "-f", "null", "-"], capture_output=True, text=True)
        silent = FT.silent_intervals(r.stderr, t0, fps)
    protect = None
    sj = os.path.join(d, "story.json")
    if args.get("keep_payoff", True) and os.path.exists(sj):
        try:
            for ln in json.load(open(sj))["lines"]:
                if ln["role"] == "payoff":
                    protect = ln["a"]
        except Exception:
            pass
    pl = FT.plan(data["words"], fps, lo, hi, thr=thr, pad=pad, silent=silent, protect=protect)
    if not pl or not pl["keep"]:
        fail("No speech in that range.")
    old = (hi - lo) / fps
    new = sum(b - a for a, b in pl["keep"]) / fps
    info = dict(cuts=len(pl["cuts"]), old_s=round(old, 1), new_s=round(new, 1), removed_s=round(old - new, 1),
                audio_checked=silent is not None, protected=protect is not None,
                list=[[round((a - t0) / fps, 2), round((b - t0) / fps, 2)] for a, b in pl["cuts"]][:80])
    if args.get("dry"):
        emit("tightened", dry=True, **info)
        return
    items = t.GetItemListInTrack("video", 1) or []
    if not items:
        fail("No clips on V1.")
    segs = []
    for a, b in pl["keep"]:
        for it in items:
            s0, e0 = it.GetStart(), it.GetStart() + it.GetDuration()
            x0, x1 = max(a, s0), min(b, e0)
            if x1 - x0 < 2:
                continue
            try:
                sf0 = it.GetSourceStartFrame()
            except Exception:
                sf0 = it.GetLeftOffset()
            try:
                ratio = float(it.GetMediaPoolItem().GetClipProperty("FPS")) / fps
            except Exception:
                ratio = 1.0
            sf = int(sf0) + int(round((x0 - s0) * ratio))
            segs.append(dict(item=it, sf=sf, ef=sf + max(1, int(round((x1 - x0) * ratio))), a=x0, b=x1))
    name = versioned(p, t.GetName(), "TIGHT")
    mp = p.GetMediaPool()
    nt = t.DuplicateTimeline(name)
    if not nt or same_timeline(nt, t):
        fail("Couldn't duplicate the timeline.")
    place_next_to(mp, nt, t)
    p.SetCurrentTimeline(nt)
    cur = p.GetCurrentTimeline()
    if not cur or cur.GetName() != name:   # never clear the user's own timeline
        drop_temp(p, [nt], t)
        fail("Resolve didn't switch to the new copy. Nothing was changed.")
    try:
        kill = []
        for kind in ("video", "audio", "subtitle"):
            for k in range(1, int(nt.GetTrackCount(kind)) + 1):
                kill += nt.GetItemListInTrack(kind, k) or []
        if kill:
            nt.DeleteClips(kill, False)
        infos = [{"mediaPoolItem": sg["item"].GetMediaPoolItem(), "startFrame": sg["sf"], "endFrame": sg["ef"]} for sg in segs]
        added = mp.AppendToTimeline(infos)
    except BaseException:
        drop_temp(p, [nt], t)
        raise
    if not added or len(added) < len(segs):
        mp.DeleteTimelines([nt])
        fail("Resolve couldn't append the kept pieces (%s of %d)." % (len(added or []), len(segs)))
    vitems = nt.GetItemListInTrack("video", 1) or []
    # carry framing and grade over
    byitem = {}
    for sg, ni in zip(segs, vitems):
        for k in XFORM:
            try:
                v = sg["item"].GetProperty(k)
                if v is not None:
                    ni.SetProperty(k, v)
            except Exception:
                pass
        byitem.setdefault(id(sg["item"]), (sg["item"], []))[1].append(ni)
    for src, news in byitem.values():
        try:
            src.CopyGrades(news)
        except Exception:
            pass
    ns = nt.GetStartFrame()
    got = (nt.GetEndFrame() - ns) / fps
    want_f = sum(sg["b"] - sg["a"] for sg in segs)
    drift = (nt.GetEndFrame() - ns) - want_f     # not 0 when the source and timeline frame rates differ
    if abs(drift) > 2:
        log("Heads up: the new timeline is %d frames %s than planned, so late captions can be slightly off. "
            "Press Re-analyze on it if they are." % (abs(drift), "longer" if drift > 0 else "shorter"))
    cuts = sorted(it.GetStart() for it in vitems)[1:]
    words = FT.remap_words(data["words"], pl["keep"], ns)
    nd = {"fps": fps, "start": ns, "end": nt.GetEndFrame(), "cuts": cuts, "words": words, "proxy": None}
    nkey = tl_key(p, nt)
    os.makedirs(os.path.join(CACHE, nkey), exist_ok=True)
    json.dump(nd, open(os.path.join(CACHE, nkey, "words.json"), "w"))
    save()
    emit("tightened", timeline=name, key=nkey, got_s=round(got, 1), words=len(words), **info)



# ---------------------------------------------------------------- export
EXPORT_DIR = TOOLS + "/exports"
PRESETS = {"9x16": (1080, 1920, "9:16 Shorts / Reels"), "4x5": (1080, 1350, "4:5 feed")}


ORDER_DROP = ("built", "built_id", "source_id", "hook_lines", "adopted_from", "saved", "type")


def order_plan(sp, spans, dups, new_start, nkey):
    """The clip's saved plan (his edits + hooks) for a reordered timeline (Aiman 2026-11-18: a new Story order lost
    them). spans = [(a, b), ...] in play order, same as remap_words_multi; dups[i] = span i is a teaser copy.
    Captions follow their words into every span (a teaser copy gets the style too); words outside every span drop.
    Hooks go only to their original place (never a teaser copy) as unplaced records: cmd_build puts them on."""
    caps = list(sp.get("captions") or [])
    for h in reversed(sp.get("hooks") or []):        # hooked captions come back first, so their words get mapped too
        caps = unhook_captions(caps, h)
    offs, acc = [], 0
    for a, b in spans:
        offs.append(new_start + acc - a)
        acc += b - a

    def inside(w, a, b):
        return a <= (w[1] + w[2]) / 2.0 < b

    out = []
    for k, (a, b) in enumerate(spans):
        o = offs[k]
        for c in caps:
            ws = c.get("words") or []
            keep = [i for i, w in enumerate(ws) if inside(w, a, b)]
            if not keep:
                continue
            nw = [[w[0], max(w[1], a) + o, min(w[2], b) + o] + list(w[3:]) for w in (ws[i] for i in keep)]
            toks = str(c.get("text", "")).split()
            if len(keep) == len(ws):
                text = c.get("text", "")
            elif len(toks) == len(ws):                   # keeps his text fixes / capitals word by word
                text = " ".join(toks[i] for i in keep)
            else:
                text = " ".join(str(w[0]) for w in nw)
            st = (max(c["start"], a) if len(keep) == len(ws) or keep[0] == 0 else ws[keep[0]][1]) + o
            en = (min(c["end"], b) if keep[-1] == len(ws) - 1 else ws[keep[-1]][2]) + o
            out.append(dict(c, text=text, start=st, end=max(en, st + 1), w0=nw[0][1], words=nw))
    out.sort(key=lambda c: c["start"])
    for i, c in enumerate(out):
        c["id"] = i

    def place(words):
        """offset of the one non-teaser span holding all these words, else None"""
        for k, (a, b) in enumerate(spans):
            if not (dups[k] if k < len(dups) else False) and words and all(inside(w, a, b) for w in words):
                return k
        return None

    hooks = []
    for h in sp.get("hooks") or []:
        k = place(h.get("words") or [])
        if k is None:
            log("Hook %s's words aren't in this order, so it's left off." % h.get("id"))
            continue
        a, b, o = spans[k][0], spans[k][1], offs[k]
        r = h.get("range") or [h["words"][0][1], h["words"][-1][2]]
        hooks.append({"preset": h.get("preset"), "words": [[w[0], w[1] + o, w[2] + o] for w in h["words"]],
                      "range": [max(r[0], a) + o, min(r[1], b) + o]})
    m = {k: v for k, v in sp.items() if k not in ORDER_DROP}
    m.update(key=nkey, start=new_start, captions=out, hooks=hooks)
    oh = sp.get("hook")
    if oh:
        k = place(oh.get("words") or [])
        if k is None:
            m["hook"] = None
        else:
            o, (a, b) = offs[k], spans[k]
            r = oh.get("range") or [oh["words"][0][1], oh["words"][-1][2]]
            m["hook"] = dict(oh, words=[[w[0], w[1] + o, w[2] + o] for w in oh["words"]], range=[max(r[0], a) + o, min(r[1], b) + o],
                             placed=False)
            if oh.get("editorWords"):
                import flow_tighten as FT
                m["hook"]["editorWords"] = FT.remap_words_multi(oh["editorWords"], spans, new_start)
    return m


def cmd_reorder(args):
    """Build the chosen Story order into a NEW timeline. args: key, segments=[[a,b],...] in play order (absolute frames;
    a span may repeat, e.g. a hook fragment copied to the front), optional timeline, label. Words are remapped, so no
    re-transcribing. Titles and music are not carried over: run before Captions."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib, flow_tighten as FT
    importlib.reload(FT)
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    key = args["key"]
    d = os.path.join(CACHE, key)
    if not os.path.exists(os.path.join(d, "words.json")):
        fail("No transcript for this timeline yet. Press Analyze first.")
    if tl_key(p, t) != key:
        fail("The open timeline isn't the one that was analyzed (it was edited or switched). Press Analyze, then try again.")
    data = json.load(open(os.path.join(d, "words.json")))
    fps, t0 = data["fps"], data["start"]
    W = data["words"]
    lo, hi = t.GetStartFrame(), t.GetEndFrame()
    pad = int(args.get("pad", 3))
    spans, dups = [], []
    dl = args.get("dups") or []
    for i, (a, b) in enumerate(args["segments"]):
        a, b = max(int(a), lo), min(int(b), hi)
        # give the last word a few frames of tail, but never run into the next word
        nxt = min([w[1] for w in W if w[1] >= b] or [b + pad])
        b = min(hi, max(b, min(b + pad, nxt - 1)))
        if b - a >= 2:
            spans.append((a, b))
            dups.append(bool(dl[i]) if i < len(dl) else False)
    if not spans:
        fail("No usable segments.")
    items = t.GetItemListInTrack("video", 1) or []
    if not items:
        fail("No clips on V1.")
    segs = []
    for a, b in spans:
        for it in items:
            s0, e0 = it.GetStart(), it.GetStart() + it.GetDuration()
            x0, x1 = max(a, s0), min(b, e0)
            if x1 - x0 < 2:
                continue
            try:
                sf0 = it.GetSourceStartFrame()
            except Exception:
                sf0 = it.GetLeftOffset()
            try:
                ratio = float(it.GetMediaPoolItem().GetClipProperty("FPS")) / fps
            except Exception:
                ratio = 1.0
            sf = int(sf0) + int(round((x0 - s0) * ratio))
            segs.append(dict(item=it, sf=sf, ef=sf + max(1, int(round((x1 - x0) * ratio))), a=x0, b=x1))
    name = versioned(p, t.GetName(), args.get("label", "ORDER"))
    mp = p.GetMediaPool()
    nt = t.DuplicateTimeline(name)
    if not nt or same_timeline(nt, t):
        fail("Couldn't duplicate the timeline.")
    place_next_to(mp, nt, t)
    p.SetCurrentTimeline(nt)
    cur = p.GetCurrentTimeline()
    if not cur or cur.GetName() != name:   # never clear the user's own timeline
        drop_temp(p, [nt], t)
        fail("Resolve didn't switch to the new copy. Nothing was changed.")
    try:
        kill = []
        for kind in ("video", "audio", "subtitle"):
            for k in range(1, int(nt.GetTrackCount(kind)) + 1):
                kill += nt.GetItemListInTrack(kind, k) or []
        if kill:
            nt.DeleteClips(kill, False)
        infos = [{"mediaPoolItem": sg["item"].GetMediaPoolItem(), "startFrame": sg["sf"], "endFrame": sg["ef"]} for sg in segs]
        added = mp.AppendToTimeline(infos)
    except BaseException:
        drop_temp(p, [nt], t)
        raise
    if not added or len(added) < len(segs):
        mp.DeleteTimelines([nt])
        fail("Resolve couldn't append the pieces (%s of %d)." % (len(added or []), len(segs)))
    vitems = nt.GetItemListInTrack("video", 1) or []
    for sg, ni in zip(segs, vitems):
        for k in XFORM:
            try:
                v = sg["item"].GetProperty(k)
                if v is not None:
                    ni.SetProperty(k, v)
            except Exception:
                pass
        try:
            sg["item"].CopyGrades([ni])
        except Exception:
            pass
    ns = nt.GetStartFrame()
    drift = (nt.GetEndFrame() - ns) - sum(sg["b"] - sg["a"] for sg in segs)
    if abs(drift) > 2:
        log("Heads up: the new timeline is %d frames %s than planned, so late captions can be slightly off. "
            "Press Re-analyze on it if they are." % (abs(drift), "longer" if drift > 0 else "shorter"))
    words = FT.remap_words_multi(W, spans, ns)
    cuts = sorted(it.GetStart() for it in vitems)[1:]
    nd = {"fps": fps, "start": ns, "end": nt.GetEndFrame(), "cuts": cuts, "words": words, "proxy": None}
    nkey = tl_key(p, nt)
    os.makedirs(os.path.join(CACHE, nkey), exist_ok=True)
    json.dump(nd, open(os.path.join(CACHE, nkey, "words.json"), "w"))
    # his caption edits + hooks follow the words (Aiman 2026-11-18): the panel's plan(only_saved) finds this plan
    carried = 0
    sp = _jload(os.path.join(d, "plan.json"), {}) or {}
    if sp.get("captions"):
        op = order_plan(sp, spans, dups, ns, nkey)
        op["fps"] = fps
        save_plan(op)
        carried = len(op["hooks"])
        log("Kept your caption edits on the new order (%d captions, %d hook%s go back on when you build it)."
            % (len(op["captions"]), carried, "" if carried == 1 else "s"))
    save()
    emit("reordered", timeline=name, key=nkey, hooks=carried, got_s=round((nt.GetEndFrame() - ns) / fps, 1), words=len(words), pieces=len(spans))


def src_size(t):
    """Resolution of the first video clip's source media, or None."""
    for it in t.GetItemListInTrack("video", 1) or []:
        mp = it.GetMediaPoolItem()
        if mp:
            r = (mp.GetClipProperty("Resolution") or "").lower().replace(" ", "")
            m = re.match(r"(\d+)x(\d+)", r)
            if m:
                return int(m.group(1)), int(m.group(2))
    return None


def fit_even(w, h, long_side=1920):
    k = min(1.0, long_side / max(w, h))
    return int(round(w * k / 2) * 2), int(round(h * k / 2) * 2)


def cmd_export_info(args):
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    tw, th = int(t.GetSetting("timelineResolutionWidth")), int(t.GetSetting("timelineResolutionHeight"))
    sz = src_size(t)
    emit("export_info", timeline=t.GetName(), tw=tw, th=th, fps=fps_of(t), src=sz,
         orig=list(fit_even(*sz)) if sz else None, dir=EXPORT_DIR)


def cmd_export(args):
    """Render the timeline at a preset size. A different aspect than the timeline is rendered from a duplicate
    whose resolution is changed, so your edit is never touched."""
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    pr = args.get("preset", "9x16")
    if pr in PRESETS:
        w, h = PRESETS[pr][:2]
    elif pr == "orig":
        sz = src_size(t)
        if not sz:
            fail("Couldn't read the source size. Pick 9:16 or 4:5, or enter a custom size.")
        w, h = fit_even(*sz)
    else:
        w, h = int(args["w"]), int(args["h"])
    tw, th = int(t.GetSetting("timelineResolutionWidth")), int(t.GetSetting("timelineResolutionHeight"))
    work = t
    dup = None
    if (w, h) != (tw, th):
        mp = p.GetMediaPool()
        dup = t.DuplicateTimeline(free_name(p, t.GetName() + " export %dx%d" % (w, h)))
        if not dup or same_timeline(dup, t):
            fail("Couldn't duplicate the timeline for export.")
        ok = [dup.SetSetting("timelineResolutionWidth", str(w)), dup.SetSetting("timelineResolutionHeight", str(h))]
        if not all(ok):
            drop_temp(p, [dup], t)
            fail("Resolve wouldn't change the export timeline size. Open Timeline > Settings and untick 'Use project settings' once.")
        work = dup
        log("Exporting from a copy at %dx%d. Check framing and captions in it." % (w, h))
    name = args.get("name") or (t.GetName().replace(" ", "_") + "_%dx%d" % (w, h))
    d = args.get("dir") or EXPORT_DIR
    os.makedirs(d, exist_ok=True)
    if args.get("dry"):
        res = [int(work.GetSetting("timelineResolutionWidth")), int(work.GetSetting("timelineResolutionHeight"))]
        if dup:
            drop_temp(p, [dup], t)
        emit("exported", dry=True, size=res, path=os.path.join(d, name + ".mp4"))
        return
    try:
        path = render_range(p, work, d, name, w=w, h=h, limit=3600)
    finally:
        if dup and not args.get("keep"):
            drop_temp(p, [dup], t)
        try:
            p.SetCurrentTimeline(t)
        except Exception:
            pass
    emit("exported", path=path, size=[w, h])




# ---------------------------------------------------------------- scratch cleanup
SCRATCH_BIN = "Temp"
SCRATCH_RE = re.compile(r"(\s(FLOW|TIGHT|ORDER|ORD[A-E]) v\d+$)|(\sFLOW tmp( \d+)?$)|(^FLOW styles tmp \d+( \d+)?$)|(\sexport \d+x\d+$)")


def find_folder(parent, name):
    for f in parent.GetSubFolderList() or []:
        if f.GetName() == name:
            return f
    return None


def folder_of(mp, tl):
    """The media pool folder holding timeline tl (by the media pool item's unique id), or None."""
    mpi = tl.GetMediaPoolItem() if tl else None
    uid = mpi.GetUniqueId() if mpi else None
    if not uid:
        return None
    stack = [mp.GetRootFolder()]
    while stack:
        f = stack.pop()
        for c in f.GetClipList() or []:
            if c.GetUniqueId() == uid:
                return f
        stack.extend(f.GetSubFolderList() or [])
    return None


def place_next_to(mp, nt, src):
    """Put a new FLOW timeline in its source's bin, never in whatever folder happens to be current (bug 2026-11-16: a
    build landed in 'Temp', another in 'Hooks'). A source in the Temp bin sends it to Clips.
    Read back: returns the bin name it is in."""
    dest = folder_of(mp, src)
    if not dest or dest.GetName() in (OLD_BIN, SOURCES_BIN, HOOK_BIN):
        dest = _clips_bin(mp, "To review")
    mpi = nt.GetMediaPoolItem()
    if mpi:
        mp.MoveClips([mpi], dest)      # a move into the bin it is already in is a no-op
    got = folder_of(mp, nt)
    if not got or got.GetName() != dest.GetName():
        log("Couldn't move %s into the '%s' bin; it is in '%s'." % (nt.GetName(), dest.GetName(), got.GetName() if got else "?"))
    return got.GetName() if got else None


def cmd_scratch(args):
    """List (apply=false) or tidy (apply=true) the scratch timelines FLOW makes: '<base> FLOW|TIGHT|ORDER|ORDA-E v<n>',
    plus temp timelines a crashed job left behind ('... FLOW tmp', 'FLOW styles tmp N', '... export WxH').
    Nothing is deleted: they are moved into a 'FLOW / Temp' bin in the media pool, so they can be dragged back.
    The timeline that is open right now is never touched."""
    p = project()
    cur = p.GetCurrentTimeline()
    cur_name = cur.GetName() if cur else None
    found = []
    for k in range(1, p.GetTimelineCount() + 1):
        t = p.GetTimelineByIndex(k)
        n = t.GetName()
        if SCRATCH_RE.search(n) and n != cur_name:
            found.append(t)
    names = [t.GetName() for t in found]
    if not args.get("apply") or not found:
        emit("scratch", names=names, moved=0, current=cur_name)
        return
    mp = p.GetMediaPool()
    root = mp.GetRootFolder()
    folder = _clips_bin(mp, SCRATCH_BIN)
    if not folder:
        fail("Couldn't make the '%s' bin in the media pool." % SCRATCH_BIN)
    items = [t.GetMediaPoolItem() for t in found]
    items = [i for i in items if i]
    if not items:
        fail("Resolve didn't give me the timelines as media pool items, nothing moved.")
    ok = mp.MoveClips(items, folder)
    if not ok:
        fail("Resolve refused to move the timelines. Nothing was changed.")
    save()
    emit("scratch", names=names, moved=len(items), current=cur_name, folder=SCRATCH_BIN)


# ---------------------------------------------------------------- story
def audio_sig(d, start=False):
    """audio_sig.json of a cache dir (signals plan B2), or None. start=True launches flow_audio.py in the FlowEnv
    venv in the background (detached, offline) when audio.wav exists and the json doesn't; never waits."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import flow_audio
    sig = flow_audio.load(d)
    wav = os.path.join(d, "audio.wav")
    lg = os.path.join(d, "audio_sig.log")
    busy = os.path.exists(lg) and time.time() - os.path.getmtime(lg) < 1800   # one run at a time
    if start and sig is None and not busy and os.path.exists(wav) and os.path.exists(ENV + "/venv/bin/python"):
        try:
            subprocess.Popen([ENV + "/venv/bin/python", os.path.abspath(flow_audio.__file__), wav],
                             stdout=subprocess.DEVNULL, stderr=open(lg, "w"),
                             start_new_session=True, env=dict(os.environ, HF_HOME=TOOLS + "/models/hf"))
        except OSError:
            pass
    return sig


def vision_src(d):
    """Picture for vision_sig: pv_src.mp4 of a timeline cache (proxy.mp4 is audio only), else an episode cache's
    source file (transcript.json "file"). None when there is none yet."""
    pv = os.path.join(d, "pv_src.mp4")
    if os.path.exists(pv) and os.path.getsize(pv) > 1000:
        return pv
    try:
        f = json.load(open(os.path.join(d, "transcript.json"))).get("file")
    except (OSError, ValueError):
        f = None
    return f if f and os.path.exists(f) else None


def vision_sig(d, start=False):
    """vision_sig.json of a cache dir (signals plan B3), or None. start=True launches flow_vision.py in the FlowEnv
    venv in the background (detached, offline) when there is a picture and no json; never waits."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import flow_vision
    sig = flow_vision.load(d)
    lg = os.path.join(d, "vision_sig.log")
    busy = os.path.exists(lg) and time.time() - os.path.getmtime(lg) < 1800   # one run at a time
    src = vision_src(d) if start and sig is None and not busy else None
    if src and os.path.exists(ENV + "/venv/bin/python"):
        try:
            subprocess.Popen([ENV + "/venv/bin/python", os.path.abspath(flow_vision.__file__), src,
                              os.path.join(d, "vision_sig.json")],
                             stdout=subprocess.DEVNULL, stderr=open(lg, "w"), start_new_session=True,
                             env=dict(os.environ, FLOW_FFMPEG=FFMPEG))
        except OSError:
            pass
    return sig


def text_sig(d, start=False):
    """text_sig.json of a cache dir (signals plan B4), or None (also when the transcript is newer than it).
    start=True launches flow_text.py in the FlowEnv venv in the background (detached) when there is a transcript
    and no fresh json; never waits."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import flow_text
    sig = flow_text.load(d)
    src = [f for f in (os.path.join(d, "words.json"), os.path.join(d, "transcript.json")) if os.path.exists(f)]
    if sig is not None and src and os.path.getmtime(src[0]) > os.path.getmtime(os.path.join(d, "text_sig.json")):
        sig = None   # transcript redone after the json: stale
    lg = os.path.join(d, "text_sig.log")
    busy = os.path.exists(lg) and time.time() - os.path.getmtime(lg) < 600   # one run at a time
    if start and sig is None and not busy and src and os.path.exists(ENV + "/venv/bin/python"):
        try:
            subprocess.Popen([ENV + "/venv/bin/python", os.path.abspath(flow_text.__file__), d],
                             stdout=subprocess.DEVNULL, stderr=open(lg, "w"), start_new_session=True,
                             env=dict(os.environ, HF_HOME=TOOLS + "/models/hf", TOKENIZERS_PARALLELISM="false"))
        except OSError:
            pass
    return sig


def cmd_story(params):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib, flow_story
    importlib.reload(flow_story)
    key = params["key"]
    wf = os.path.join(CACHE, key, "words.json")
    if not os.path.exists(wf):
        fail("No transcript for this timeline yet. Press Analyze first.")
    data = json.load(open(wf))
    data["audio_sig"] = audio_sig(os.path.join(CACHE, key), start=True)   # first story run starts it, later runs use it
    data["vision_sig"] = vision_sig(os.path.join(CACHE, key), start=True)
    data["text_sig"] = text_sig(os.path.join(CACHE, key), start=True)
    out = flow_story.run(data, params)
    if out.get("error"):
        fail(out["error"])
    json.dump(out, open(os.path.join(CACHE, key, "story.json"), "w"))
    emit("story", key=key, **out)


def put_story_markers(t, markers, tag="flow-story"):
    """Replace the story markers on timeline t. Returns how many were added."""
    for _ in range(60):
        if not t.DeleteMarkerByCustomData(tag):
            break
    t0 = t.GetStartFrame()
    n = 0
    for m in markers:
        fr = int(m["frame"]) - t0
        for off in range(0, 12):  # Resolve keeps one marker per frame, so nudge a clash by a frame
            if t.AddMarker(fr + off, m["color"], m["name"], m.get("note", ""), max(1, int(m.get("dur", 1))), tag):
                n += 1
                break
    return n


def cmd_story_apply(params):
    """Add the story markers to the timeline. Replaces markers from an earlier run. Never cuts anything.
    On a clean clip that has a captioned build the build gets them too (E2E 2026-11-19: Aiman works on the build)."""
    p = project()
    t = timeline_by_name(p, params["timeline"]) if params.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline first.")
    mk = params.get("markers", [])
    n = put_story_markers(t, mk)
    also = []
    if not FLOW_SUFFIX.search(t.GetName() or ""):
        try:
            for nm in clip_builds(p, t):
                b = timeline_by_name(p, nm)
                if b and not same_timeline(b, t) and b.GetStartFrame() == t.GetStartFrame():
                    put_story_markers(b, mk)
                    also.append(nm)
        except Exception as e:
            log("Markers on the captioned build skipped (%s)." % e)
    save()
    emit("story_applied", added=n, total=len(mk), timeline=t.GetName(), also=also)


# ---------------------------------------------------------------- find moments, step 1: transcribe a long video
VADMODEL = TOOLS + "/models/ggml-silero-v5.1.2.bin"


def file_key(path):
    st = os.stat(path)
    return "m_" + hashlib.sha1(json.dumps([os.path.abspath(path), st.st_size, int(st.st_mtime)]).encode()).hexdigest()[:12]


def source_from_timeline():
    """The source file of the first clip on V1 of the open timeline."""
    p = project()
    t = p.GetCurrentTimeline()
    if not t:
        fail("Open a timeline with the long video on it, or pick a file.")
    for it in t.GetItemListInTrack("video", 1) or []:
        mp = it.GetMediaPoolItem()
        f = mp and mp.GetClipProperty("File Path")
        if f and os.path.exists(f):
            return f
    fail("Couldn't find the source file of the clip on V1.")


def wcpp_words(js):
    """whisper.cpp -ojf tokens -> words [[text, start_s, end_s]] and segments [[text, start_s, end_s]]."""
    import flow_signals as FS
    FS.unshift_vad(js)
    words, segs = [], []
    for s in js.get("transcription", []):
        segs.append([s.get("text", "").strip(), s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000])
        for tk in s.get("tokens", []):
            txt = tk.get("text", "")
            if txt.startswith("[_") or "SPEAKER_TURN" in txt or not txt.strip():
                continue
            a, b = tk["offsets"]["from"] / 1000, tk["offsets"]["to"] / 1000
            if txt.startswith(" ") or not words:
                words.append([txt.strip(), a, b])
            else:
                words[-1][0] += txt.strip()
                words[-1][2] = b
    words = [[clean_word(w[0])] + w[1:] for w in words if clean_word(w[0])]
    return words, [x for x in segs if x[0]]


def cmd_mtranscribe(args):
    path = args.get("file") or source_from_timeline()
    if not os.path.exists(path):
        fail("File not found: %s" % path)
    key = file_key(path)
    d = os.path.join(CACHE, key)
    os.makedirs(d, exist_ok=True)
    tf = os.path.join(d, "transcript.json")
    if os.path.exists(tf) and not args.get("force"):
        data = json.load(open(tf))
        log("Using saved transcript.")
        emit("transcribed", key=key, cached=True, file=path, duration=data["duration"],
             words=len(data["words"]), segments=len(data["segments"]))
        return
    probe = subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", path], capture_output=True, text=True)
    dur = float(probe.stdout.strip() or 0)
    log("Extracting audio (%d min)…" % round(dur / 60))
    wav = os.path.join(d, "audio.wav")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", path, "-vn", "-ar", "16000", "-ac", "1", wav], check=True)
    log("Transcribing the whole video (whisper.cpp). This takes a few minutes…")
    cmd = [WHISPER, "-m", WMODEL, "-f", wav, "-l", "en", "-bs", "5", "-mc", "64", "-pp", "--prompt", WHISPER_PROMPTS[0],
           "-ojf", "-of", os.path.join(d, "wcpp")]
    if os.path.exists(VADMODEL):
        cmd += ["--vad", "-vm", VADMODEL]
    pr = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    last = -1
    for line in pr.stderr:
        m = re.search(r"progress\s*=\s*(\d+)%", line)
        if m and int(m.group(1)) != last:
            last = int(m.group(1))
            emit("progress", stage="transcribe", pct=last)
    if pr.wait() != 0 or not os.path.exists(os.path.join(d, "wcpp.json")):
        fail("Transcription failed.")
    words, segs = wcpp_words(json.load(open(os.path.join(d, "wcpp.json"), encoding="utf-8", errors="replace")))
    if not words:
        fail("No speech found in this video.")
    data = {"file": path, "duration": dur, "words": words, "segments": segs, "made": time.time()}
    json.dump(data, open(tf, "w"))
    emit("transcribed", key=key, cached=False, file=path, duration=dur, words=len(words), segments=len(segs))
    audio_sig(d, start=True)
    vision_sig(d, start=True)
    text_sig(d, start=True)


def loudness(wav, step=0.5, sr=16000):
    """[[t_s, rms_db]] every `step` seconds, via ffmpeg (no extra libraries)."""
    r = subprocess.run([FFMPEG, "-v", "error", "-i", wav, "-af",
                        "asetnsamples=%d,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-"
                        % int(sr * step), "-f", "null", "-"], capture_output=True, text=True)
    out, t = [], None
    for line in r.stdout.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
            continue
        m = re.search(r"RMS_level=(-?[\d.]+|-inf)", line)
        if m and t is not None:
            out.append([t, -90.0 if m.group(1) == "-inf" else float(m.group(1))])
    return out


def cmd_moments(args):
    """Find moments, step 2: rank the best clip windows in a transcribed long video."""
    import flow_moments
    key = args.get("key")
    if not key:
        path = args.get("file") or source_from_timeline()
        key = file_key(path)
    d = os.path.join(CACHE, key)
    tf = os.path.join(d, "transcript.json")
    if not os.path.exists(tf):
        fail("Transcribe this video first.")
    data = json.load(open(tf))
    lf = os.path.join(d, "loud.json")
    loud = None
    if os.path.exists(lf):
        loud = json.load(open(lf))
    elif os.path.exists(os.path.join(d, "audio.wav")):
        log("Measuring loudness…")
        loud = loudness(os.path.join(d, "audio.wav"))
        json.dump(loud, open(lf, "w"))
    log("Scoring moments…")
    found = flow_moments.find_moments(data["segments"], loud=loud,
                                      min_len=float(args.get("min_len", 12)), max_len=float(args.get("max_len", 60)),
                                      top=int(args.get("top", 15)), extra=args.get("keywords") or None)
    json.dump(found, open(os.path.join(d, "moments.json"), "w"))
    emit("moments", key=key, file=data["file"], duration=data["duration"], count=len(found),
         moments=[{k: v for k, v in m.items() if k != "parts"} for m in found])

# ---------------------------------------------------------------- find clips (episode pack, timelines per clip, review)
EPI = TOOLS + "/episodes"
REVIEWS = TOOLS + "/data/reference/notes/clip_reviews.jsonl"
CLIPS_BIN = "FLOW"       # one top bin: FLOW / 1 Sources, 2 Review, 3 Editing, Extras (Hooks, Temp)  (Aiman 2026-11-18)
SOURCES_BIN, REVIEW_BIN = "1 Sources", "2 Review"
_BIN_MAP = {"To review": REVIEW_BIN, "Fix": REVIEW_BIN, "Skip": REVIEW_BIN, "Keep": "3 Editing",   # status lives in made.json, only Keep moves
            "Clips": REVIEW_BIN, "Done": "3 Editing", "Sources": SOURCES_BIN}
_BIN_PARENT = {"Temp": "Extras", "Hooks": "Extras"}      # FLOW's own stuff, out of the way
_bins_migrated = set()
YTDLP = os.environ.get("FLOW_YTDLP", "/opt/homebrew/bin/yt-dlp")


def _jload(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


# ---- short names (part 2, step 1): a tag per source video -> "GW-01 Reordered", "GW-01 Reordered v2", "GW hook 6".
TAGS_FILE = TOOLS + "/tags.json"   # {"tags": {source key: "GW"}, "counts": {"GW": 3}}


def clean_tag(raw):
    """2-4 letters/digits, upper-case, or None (so a typo never becomes a clip name)."""
    t = re.sub(r"[^A-Za-z0-9]", "", str(raw or "")).upper()
    return t if 2 <= len(t) <= 4 else None


def _tags_load():
    d = _jload(TAGS_FILE, {})
    d = d if isinstance(d, dict) else {}
    d.setdefault("tags", {})
    d.setdefault("counts", {})
    return d


def _tags_save(d):
    os.makedirs(os.path.dirname(TAGS_FILE), exist_ok=True)
    tmp = TAGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, TAGS_FILE)


def get_tag(source):
    return _tags_load()["tags"].get(str(source))


def set_tag(source, raw):
    """Save the tag for a source video. Returns the clean tag, or None when it isn't valid (nothing saved)."""
    t = clean_tag(raw)
    if not t:
        return None
    d = _tags_load()
    d["tags"][str(source)] = t
    d["counts"].setdefault(t, 0)
    _tags_save(d)
    return t


def next_clip_number(tag):
    """Next clip number for a tag (1, 2, 3 ...), saved so it never repeats."""
    d = _tags_load()
    d["counts"][tag] = int(d["counts"].get(tag, 0)) + 1
    _tags_save(d)
    return d["counts"][tag]


def clip_number(source, tag, clip_id):
    """Same clip of the same source always gets the same number (making it again keeps 'GW-01'); new clips count up."""
    d = _tags_load()
    d.setdefault("clips", {})
    k = "%s|%s" % (source, clip_id)
    if k not in d["clips"]:
        d["counts"][tag] = int(d["counts"].get(tag, 0)) + 1
        d["clips"][k] = d["counts"][tag]
        _tags_save(d)
    return d["clips"][k]


def set_long_name(t, long_name):
    """Keep the long original name in the clip's Comments (Notes) and read it back. Returns True when it stuck."""
    try:
        mpi = t.GetMediaPoolItem()
        if not mpi:
            return False
        mpi.SetClipProperty("Comments", long_name)
        return (mpi.GetClipProperty("Comments") or "") == long_name
    except Exception:
        return False


def clip_short_name(tag, n, label):
    return "%s-%02d %s" % (tag, n, label)


def short_build_name(names, clip_name):
    """'GW-01 Reordered' -> 'GW-01 Reordered v<n>' (first free n). A trailing ' v<k>' on clip_name is stripped first."""
    base = clip_name if SCRATCH_COPY.search(clip_name) else re.sub(r"\s+v\d+$", "", clip_name)   # 'X ORDC v1' -> 'X ORDC v1 v1'
    n = 1
    while "%s v%d" % (base, n) in set(names):
        n += 1
    return "%s v%d" % (base, n)


def short_hook_name(tag, hook_id):
    return "%s hook %d" % (tag, hook_id)


def _campaign_dir(path):
    """<...>/Campaigns/<Name>/... -> (<...>/Campaigns/<Name>, Name), else ('', '')."""
    parts = str(path or "").split(os.sep)
    if "Campaigns" in parts:
        i = parts.index("Campaigns")
        if i + 1 < len(parts) - 1:
            return os.sep.join(parts[:i + 2]), parts[i + 1]
    return "", ""


def _campaign_rules(path):
    d, name = _campaign_dir(path)
    try:
        return name, open(os.path.join(d, "rules.md"), encoding="utf-8").read() if d else ""
    except OSError:
        return name, ""


def _read_reviews():
    """One verdict per timeline: the latest one wins. (Pressing a button twice, or changing your mind, must not count the
    same clip several times: every Skip with 'boring' moves the cut threshold.)"""
    latest = {}
    try:
        for line in open(REVIEWS, encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            k = (r.get("key"), r.get("timeline"))
            latest.pop(k, None)
            latest[k] = r
    except OSError:
        pass
    return list(latest.values())


def _contact_sheet(path, a, b, out):
    """5 frames across the clip tiled into one jpg (Claude reads these in the smart pass)."""
    dur = max(1.0, b - a)
    try:
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "%.2f" % a, "-t", "%.2f" % dur, "-i", path, "-vf",
                            "fps=%.4f,scale=240:-2,tile=5x1" % (5.0 / dur), "-frames:v", "1", "-q:v", "4", out],
                           capture_output=True, timeout=180)
        return r.returncode == 0 and os.path.exists(out)
    except Exception:
        return False


def _scene_cuts(path, cache):
    f = os.path.join(cache, "scenes.json")
    got = _jload(f, None)
    if got is not None:
        return got
    import flow_signals
    try:
        r = subprocess.run([FFMPEG, "-v", "info", "-skip_frame", "nokey", "-i", path, "-vf",
                            "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=900)
        cuts = flow_signals.scene_cuts(r.stderr)
    except Exception:
        return []
    json.dump(cuts, open(f, "w"))
    return cuts


def _smart(key):
    """Picks Claude wrote after reading the pack (episodes/<key>/smart.json). Shown first, marked smart."""
    sm = _jload(os.path.join(EPI, key, "smart.json"), {})
    out = []
    for i, c in enumerate(sm.get("clips", []), 1):
        try:
            a, b = float(c["start"]), float(c["end"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append({"id": c.get("id") or "S%02d" % i, "start": round(a, 2), "end": round(b, 2), "dur": round(b - a, 1),
                    "score": float(c.get("score", 9)), "adj": float(c.get("score", 9)) + 5, "smart": True,
                    "hook": c.get("title", ""), "last": "", "why": [c["why"]] if c.get("why") else [],
                    "tags": c.get("tags", []), "title": c.get("title", ""),
                    "context": None, "setup": c.get("setup"), "order": c.get("order"), "cuts": c.get("cuts"), "note": c.get("note", "")})
    return out


def _alive_made(made):
    """Only the made timelines that still exist in the open project (the user deletes or moves them in Resolve; the
    Review list showed deleted ones, 2026-11-16). Only the list sent to the panel is filtered: made.json keeps every
    record, so going back to the project brings them back. Resolve unreachable: nothing is filtered."""
    if not made:
        return made
    try:        # never fail() here: a missing Resolve must not break loading the list
        r = R(strict=False) if (_R or resolve_alive()) else None
        p = r and r.GetProjectManager().GetCurrentProject()
        if not p:
            return made
        names = {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)}
    except Exception:
        return made
    return [m for m in made if m.get("timeline") in names]


DONE_FILE = os.path.join(TOOLS, "sources_done.json")   # {source key: {file, at, tag, clips: [...], note}}


def source_done_info(key):
    """The 'cut up' record of a source video (Aiman marked it done: its clips were made and posted), or None."""
    return (_jload(DONE_FILE, {}) or {}).get(key)


def mark_used(clips, done):
    """Clips of a source that's cut up get the 'used' tag when more than half of one overlaps a clip made from it, so
    Find clips shows what is left (filter chip 'used')."""
    spans = [(float(c["start"]), float(c["end"])) for c in (done or {}).get("clips", []) if "start" in c and "end" in c]
    for c in clips:
        a, b = float(c.get("start", 0)), float(c.get("end", 0))
        if b > a and any(min(b, y) - max(a, x) > .5 * (b - a) for x, y in spans):
            c["tags"] = sorted(set(c.get("tags") or []) | {"used"})
            c["used"] = True
    return clips


def cmd_source_done(args):
    """Mark a source video as cut up (done=False clears it). Keeps the list of clips made from it, so FLOW still knows
    after their timelines are deleted in Resolve (Aiman 2026-11-19: 'mark it so that flow knows this source has been
    cut up')."""
    key = args.get("key") or (file_key(args["file"]) if args.get("file") else None)
    if not key:
        fail("Which video? Send key or file.")
    ep = _jload(os.path.join(EPI, key, "episode.json"), None) or {}
    d = _jload(DONE_FILE, {}) or {}
    if args.get("done", True) is False:
        d.pop(key, None)
    else:
        made = _jload(os.path.join(EPI, key, "made.json"), []) or []
        old = d.get(key) or {}
        clips = [{k: m.get(k) for k in ("id", "variant", "timeline", "start", "end", "status", "dur")} for m in made]
        seen = {(c["id"], c["variant"]) for c in clips}
        clips += [c for c in old.get("clips", []) if (c.get("id"), c.get("variant")) not in seen]
        f = ep.get("file") or args.get("file") or old.get("file", "")
        d[key] = {"file": f, "at": time.time(), "tag": get_tag(f) or old.get("tag", ""), "clips": clips,
                  "note": str(args.get("note") or old.get("note") or "")[:300]}
    json.dump(d, open(DONE_FILE, "w"), indent=1)
    info = d.get(key)
    log(("Marked cut up: %s (%d clips made)." % (os.path.basename(info["file"]), len(info["clips"]))) if info
        else "No longer marked cut up.")
    emit("source_done", key=key, done=bool(info), info=info)


def _episode_payload(key):
    ep = _jload(os.path.join(EPI, key, "episode.json"), None)
    if not ep:
        fail("No episode pack yet. Press Analyze episode first.")
    ep["done"] = source_done_info(key)
    ep["clips"] = mark_used(_smart(key) + ep["clips"], ep["done"])
    ep["made"] = _alive_made(_jload(os.path.join(EPI, key, "made.json"), []))
    ep["smart"] = len([c for c in ep["clips"] if c.get("smart")])
    ep["tag"] = get_tag(ep.get("file", "")) or ""   # short tag for this source (panel asks when empty)
    return ep


def cmd_episode(args):
    """Find clips, step 1: transcribe (saved), rank, tag, flag missing context, measure laughs/pauses/low-confidence
    words/scene cuts, make contact sheets, and write the pack (episode.txt) that Claude reads in the smart pass."""
    import flow_moments, flow_signals as FS, flow_episode as FE
    path = args.get("file") or source_from_timeline()
    dn = source_done_info(file_key(path))
    if dn:
        log("Heads-up: %s is marked cut up (%s, %d clips made). Clips already used are tagged 'used'."
            % (os.path.basename(path), time.strftime("%Y-%m-%d", time.localtime(dn.get("at", 0))), len(dn.get("clips", []))))
    cmd_mtranscribe({"file": path, "force": args.get("force")})
    key = file_key(path)
    cmd_moments({"key": key, "top": int(args.get("top", 12)), "keywords": args.get("keywords")})
    d = os.path.join(CACHE, key)
    out = os.path.join(EPI, key)
    os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
    data = _jload(os.path.join(d, "transcript.json"), None)
    if not data:
        fail("The transcript went missing. Run Analyze again.")
    words, segs = data["words"], data["segments"]
    emit("progress", stage="signals", pct=5)
    log("Finding laughs, pauses and shaky words…")
    loud = _jload(os.path.join(d, "loud.json"), [])
    laughs = FS.laughs(loud, words) if loud else []
    pauses = FS.pauses(words)
    wj = _jload(os.path.join(d, "wcpp.json"), None)
    if wj:
        FS.unshift_vad(wj)
    lowconf = FS.words_conf(wj) if wj else []
    turns = FS.speaker_turns(wj) if wj else []
    log("Looking for scene changes…")
    scenes = _scene_cuts(path, d)
    emit("progress", stage="signals", pct=40)
    info = _jload(os.path.join(out, "info.json"), {})
    if isinstance(args.get("info"), dict):
        info.update({k: v for k, v in args["info"].items() if v})
        json.dump(info, open(os.path.join(out, "info.json"), "w"))
    found = _jload(os.path.join(d, "moments.json"), [])
    bias = FE.review_bias(_read_reviews())
    clips = []
    for m in found:
        inside = [x for x in segs if x[1] >= m["start"] - 0.05 and x[2] <= m["end"] + 0.05]
        c = {k: m[k] for k in ("start", "end", "dur", "score", "hook", "last", "why", "text", "parts")}
        c["tags"] = FS.tags(c, inside, laughs)
        c["context"] = FS.context_flag(segs, m["start"], m["end"])
        c["replay"] = FE.heat_for(info.get("heatmap"), m["start"], m["end"])
        c["adj"] = FE.adjust(c, bias, c["replay"])
        clips.append(c)
    # Most Replayed peaks become clips of their own (real viewer data beats any rule): a peak that a found clip
    # already covers marks that clip; otherwise it's added and ranked at the top.
    top_adj = max([c["adj"] for c in clips] or [5.0])
    for k, pk in enumerate(FE.replay_peaks(info.get("heatmap"), segs)):
        hit = next((c for c in clips if min(c["end"], pk["end"]) - max(c["start"], pk["start"]) > .5 * pk["dur"]), None)
        if hit:
            hit["why"] = ["most replayed (%d%%)" % round(pk["peak"] * 100)] + [w for w in hit.get("why", []) if not w.startswith("most replayed")]
            hit["tags"] = sorted(set(hit.get("tags", []) + ["replayed"]))
            hit["adj"] = round(max(hit["adj"], top_adj + pk["peak"] - .01 * k), 2)
            continue
        inside = [x for x in segs if x[1] >= pk["start"] - 0.05 and x[2] <= pk["end"] + 0.05]
        c = dict(pk, score=round(top_adj, 2), why=["most replayed (%d%%)" % round(pk["peak"] * 100)], parts={})
        c["tags"] = sorted(set(FS.tags(c, inside, laughs) + ["replayed"]))
        c["context"] = FS.context_flag(segs, pk["start"], pk["end"])
        c["replay"] = FE.heat_for(info.get("heatmap"), pk["start"], pk["end"])
        c["adj"] = round(top_adj + pk["peak"] - .01 * k, 2)
        clips.append(c)
    if info.get("heatmap"):
        log("Most Replayed: %d peak(s) used." % sum(1 for c in clips if "replayed" in c.get("tags", [])))
    clips.sort(key=lambda c: -c["adj"])
    for n, c in enumerate(clips, 1):
        c["id"] = "C%02d" % n
    for n, c in enumerate(clips, 1):
        emit("progress", stage="signals", pct=40 + int(55 * n / max(1, len(clips))))
        sh = os.path.join(out, "sheets", c["id"] + ".jpg")
        c["sheet"] = sh if (args.get("sheets", True) and _contact_sheet(path, c["start"], c["end"], sh)) else None
    meta = {"file": path, "duration": data["duration"], "info": info}
    txt = FE.build_text(meta, clips, segs, laughs, pauses, lowconf, scenes, turns, taste=FE.taste_notes(_read_reviews(), campaign=_campaign_rules(path)[0], campaign_rules=_campaign_rules(path)[1]))
    open(os.path.join(out, "episode.txt"), "w", encoding="utf-8").write(txt)
    ep = {"key": key, "file": path, "duration": data["duration"], "info": {k: v for k, v in info.items() if k != "heatmap"},
          "pack": os.path.join(out, "episode.txt"), "made_at": time.time(),
          "stats": {"laughs": len(laughs), "pauses": len([x for x in pauses if x["len"] >= 1.0]), "unsure_words": len(lowconf),
                    "scene_cuts": len(scenes), "speaker_turns": len(turns), "bias": bias},
          "clips": clips, "laughs": laughs}
    json.dump(ep, open(os.path.join(out, "episode.json"), "w"))
    payload = _episode_payload(key)
    emit("episode", **payload)


def cmd_episode_load(args):
    emit("episode", **_episode_payload(args["key"]))


def cmd_episode_info(args):
    """Title / description / chapters / Most Replayed for a YouTube link, through yt-dlp when it is installed."""
    url = (args.get("url") or "").strip()
    key = args.get("key")
    if not url:
        fail("Paste a YouTube link first.")
    exe = YTDLP if os.path.exists(YTDLP) else shutil.which("yt-dlp")
    if not exe:
        fail("yt-dlp isn't installed (brew install yt-dlp). You can paste the title and description by hand instead.")
    r = subprocess.run([exe, "--dump-json", "--skip-download", "--no-warnings", url], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not r.stdout.strip():
        fail("Couldn't read that link: %s" % (r.stderr.strip().splitlines() or ["no answer"])[-1][:200])
    j = json.loads(r.stdout.splitlines()[0])
    info = {"title": j.get("title"), "description": (j.get("description") or "")[:1500], "url": url,
            "chapters": [{"start_time": c["start_time"], "title": c["title"]} for c in (j.get("chapters") or [])],
            "heatmap": [{"start_time": h["start_time"], "end_time": h["end_time"], "value": h["value"]} for h in (j.get("heatmap") or [])],
            "channel": j.get("uploader")}
    if key:
        os.makedirs(os.path.join(EPI, key), exist_ok=True)
        old = _jload(os.path.join(EPI, key, "info.json"), {})
        old.update({k: v for k, v in info.items() if v})
        json.dump(old, open(os.path.join(EPI, key, "info.json"), "w"))
    emit("episode_info", **{k: v for k, v in info.items() if k != "heatmap"}, heat=bool(info["heatmap"]))


def cmd_clip_preview(args):
    """Small playable copy of one clip window (the source may be a big HEVC file the panel can't play)."""
    key, cid = args["key"], re.sub(r"\W", "", str(args.get("id", "x")))
    ep = _jload(os.path.join(EPI, key, "episode.json"), None)
    if not ep:
        fail("No episode pack yet.")
    a, b = float(args["start"]), float(args["end"])
    out = os.path.join(EPI, key, "pv")
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, "%s_%d_%d.mp4" % (cid, int(a * 10), int(b * 10)))
    if not (os.path.exists(f) and os.path.getsize(f) > 1000):
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", "%.2f" % a, "-t", "%.2f" % (b - a), "-i", ep["file"], "-vf",
                            "scale=-2:360", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k", f],
                           capture_output=True, timeout=300)
        if r.returncode != 0 or not os.path.exists(f):
            fail("Couldn't make the preview for %s." % cid)
    emit("clip_preview", id=cid, path=f)


def pool_item_for(mp, path):
    want = os.path.realpath(path)
    def walk(folder):
        for c in folder.GetClipList() or []:
            fp = c.GetClipProperty("File Path") or ""
            if fp and os.path.realpath(fp) == want:
                return c
        for sf in folder.GetSubFolderList() or []:
            r = walk(sf)
            if r:
                return r
        return None
    return walk(mp.GetRootFolder())


def _sub_bin(mp, parent, name):
    f = find_folder(parent, name) or mp.AddSubFolder(parent, name)
    if not f:
        fail("Couldn't make the '%s' bin." % name)
    return f


def _migrate_bins(mp, top):
    """Old layout (FLOW / Clips, Done, Hooks, Temp) -> the new one. Bins can't be renamed by script: clips and sub-bins
    move, the emptied old bin goes. Read back; never fails a job (worst case the old bin stays)."""
    try:
        for old, new in (("Clips", REVIEW_BIN), ("Done", "3 Editing")):
            o = find_folder(top, old)
            if not o:
                continue
            n = _sub_bin(mp, top, new)
            if o.GetClipList():
                mp.MoveClips(o.GetClipList(), n)
            if o.GetSubFolderList():
                mp.MoveFolders(o.GetSubFolderList(), n)
            if not o.GetClipList() and not o.GetSubFolderList():
                mp.DeleteFolders([o])
        for name, parent in _BIN_PARENT.items():
            o = find_folder(top, name)
            if not o:
                continue
            ex = _sub_bin(mp, top, parent)
            have = find_folder(ex, name)
            if not have:
                mp.MoveFolders([o], ex)
            else:
                if o.GetClipList():
                    mp.MoveClips(o.GetClipList(), have)
                if o.GetSubFolderList():
                    mp.MoveFolders(o.GetSubFolderList(), have)
                if not o.GetClipList() and not o.GetSubFolderList():
                    mp.DeleteFolders([o])
    except Exception as e:
        log("Couldn't tidy the old FLOW bins (%s); they stay as they are." % str(e)[:120])


def _clips_bin(mp, sub):
    root = mp.GetRootFolder()
    top = find_folder(root, CLIPS_BIN) or mp.AddSubFolder(root, CLIPS_BIN)
    if not top:
        fail("Couldn't make the '%s' bin in the media pool." % CLIPS_BIN)
    if id(mp) not in _bins_migrated:
        _bins_migrated.add(id(mp))
        _migrate_bins(mp, top)
    sub = _BIN_MAP.get(sub, sub)
    if sub in _BIN_PARENT:
        top = _sub_bin(mp, top, _BIN_PARENT[sub])
    return _sub_bin(mp, top, sub)


def move_to_sources(mp, item):
    """The source video goes to FLOW / 1 Sources (Make clips). Label-only change elsewhere; FLOW finds it by path."""
    if not item:
        return
    try:
        mp.MoveClips([item], _clips_bin(mp, "Sources"))
    except Exception as e:
        log("Couldn't move the source video to FLOW / %s (%s)." % (SOURCES_BIN, str(e)[:120]))


SHAPES = {"9x16": (1080, 1920), "4x5": (1080, 1350), "1x1": (1080, 1080), "16x9": (1920, 1080)}


def _set_shape(t, shape):
    """Give this timeline its own size (9:16, 4:5, 1:1, 16:9). False if Resolve refuses."""
    w, h = SHAPES[shape]
    try:
        t.SetSetting("useCustomSettings", "1")
        return bool(t.SetSetting("timelineResolutionWidth", str(w)) and t.SetSetting("timelineResolutionHeight", str(h)))
    except Exception:
        return False


SCALE_VALUES = {"project": 0, "fit": 2, "fill": 3}    # TimelineItem "Scaling": Resolve has no named constants for these (read live: Fit = 2)


def same_scaling(a, b):
    """Resolve hands the SCALE_* constants as floats (2.0) but reads a clip's Scaling back as an int (2): compare as numbers
    (live 2026-11-17: comparing the text '3' with '3.0' reported every successful Fill/Fit write as refused)."""
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def scale_const(mode):
    """Scaling value for 'fill' / 'fit' / anything else = project default: Resolve's own SCALE_* constant, else 0 / 2 / 3."""
    key = mode if mode in ("fill", "fit") else "project"
    got = getattr(R(), "SCALE_" + ("USE_PROJECT" if key == "project" else key.upper()), None)
    return SCALE_VALUES[key] if got is None else got


def _set_fit(items, mode):
    """fill = crop to fill the frame, fit = whole picture with bars. False if Resolve refuses."""
    const = scale_const(mode)
    ok = False
    for it in items:
        try:
            ok = bool(it.SetProperty("Scaling", const)) or ok
        except Exception:
            pass
    return ok


MODEL = TOOLS + "/data/model/cut_model.json"


def _cut_model():
    """Retrain FLOW's cut model from everything it has seen so far: the cuts chosen in every smart.json (clips with no
    cuts count as 'nothing boring here'), cuts on clips marked Keep, and the reasons typed on Skip / Fix. Saved to disk."""
    import flow_learn as FL
    import flow_episode as FE
    samples, seen, groups = [], {"smart": 0, "keep": 0}, []
    for ed in sorted(glob.glob(os.path.join(EPI, "*"))):
        key = os.path.basename(ed)
        sm = _jload(os.path.join(ed, "smart.json"), {})
        tr = _jload(os.path.join(CACHE, key, "transcript.json"), None)
        ep = _jload(os.path.join(ed, "episode.json"), None)
        if not tr or not ep:
            continue
        words = tr["words"]
        vt = FL.video_type(words, (ep.get("stats") or {}).get("speaker_turns", 0), ep.get("duration"))
        prot = FL.protect_words(_campaign_rules(ep.get("file"))[1])
        words = FE.ensure_punct(words)
        grp = []
        for c in sm.get("clips", []):
            try:
                got = FL.samples_from_clip(words, c, vt, c.get("cuts") or [], prot)
            except (KeyError, TypeError, ValueError):
                continue
            if len(got) >= 3:
                samples += got
                grp += got
                seen["smart"] += 1
        for m in _jload(os.path.join(ed, "made.json"), []):
            if m.get("status") == "keep" and m.get("auto") and m.get("applied") and m.get("cuts") is not None:
                try:
                    got = FL.samples_from_clip(words, m, vt, m["cuts"], prot)
                except (KeyError, TypeError, ValueError):
                    continue
                samples += got
                grp += got
                seen["keep"] += 1
        if grp:
            groups.append(grp)
    model = FL.train(samples)
    # the operating point comes from out-of-fold scores (every video scored by a model that never saw it); only redone
    # when the amount of training data changed
    old = _jload(MODEL, {})
    if old.get("n") == model["n"] and "thr_auto" in old:
        model["thr_auto"], model["oof"] = old["thr_auto"], old.get("oof", {})
    else:
        thr_auto, info = FL.pick_threshold(FL.oof_scores(groups)) if len(groups) >= 3 else (0.6, {"auto": False})
        model["thr_auto"], model["oof"] = thr_auto, info
    model["thr"] = FL.threshold_from_reviews(_read_reviews(), base=model["thr_auto"])
    model["seen"] = seen
    model["at"] = int(time.time())
    try:
        os.makedirs(os.path.dirname(MODEL), exist_ok=True)
        json.dump(model, open(MODEL, "w"))
    except OSError:
        pass
    return model


PUNCH = 1.10     # zoom on every other piece, so a jump cut reads as a deliberate cut
FADE_FRAMES = 1  # Resolve fades are whole frames (about 35 ms): enough to stop a click, short enough not to eat speech


def _punch_flags(segs, cfps, scenes):
    """Which pieces get the zoom: alternate on every real jump cut (same shot, stretch removed), start again from
    'no zoom' wherever a scene change falls in the removed stretch, because that cut already changes the picture."""
    flags, state = [False], False
    for i in range(1, len(segs)):
        a, b = segs[i - 1][1] / cfps, segs[i][0] / cfps
        if any(a - 0.1 <= x <= b + 0.1 for x in (scenes or [])):
            state = False
        else:
            state = not state
        flags.append(state)
    return flags


def _punch_in(items, flags, zoom=PUNCH):
    """Pieces flagged get a slight zoom. Only Zoom changes: no grade, no position."""
    ok = False
    for it, f in zip(items, flags):
        if not f:
            continue
        try:
            ok = bool(it.SetProperty("ZoomX", zoom) and it.SetProperty("ZoomY", zoom)) or ok
        except Exception:
            pass
    return ok


def _suggest_markers(tl, segs, cuts, fillers, cfps):
    """Write FLOW's proposals on the timeline as markers (nothing is cut): red 'Cut?' over a boring stretch that is still
    in, yellow 'Filler' over an um / uh. Marker position = frames from the timeline start. Returns how many were added."""
    tf = float(fps_of(tl) or cfps)
    todo, pos = [], 0
    for a, b in segs:
        for kind, spans in (("cut", cuts), ("filler", fillers)):
            for x, y in spans:
                lo, hi = max(a, int(round(x * cfps))), min(b, int(round(y * cfps)))
                if hi - lo >= 2:
                    todo.append((kind, int(round((pos + lo - a) / cfps * tf)), max(1, int(round((hi - lo) / cfps * tf)))))
        pos += b - a
    n = 0
    for kind, off, dur in todo:
        name, color, note = (("Cut?", "Red", "FLOW suggests removing this stretch (boring)") if kind == "cut"
                             else ("Filler", "Yellow", "um / uh: FLOW suggests removing it"))
        try:
            ok = bool(tl.AddMarker(off, color, name, note, dur, "flow:" + kind))
            if not ok:
                ok = bool(tl.AddMarker(tl.GetStartFrame() + off, color, name, note, dur, "flow:" + kind))
            n += ok
        except Exception:
            pass
    return n


def _fade_audio(tl, n, frames=FADE_FRAMES):
    """Short fade in/out on the audio of every piece. The first piece fades in only, the last fades out only."""
    try:
        aud = tl.GetItemListInTrack("audio", 1) or []
    except Exception:
        return False
    ok = False
    for i, it in enumerate(aud):
        try:
            ok = bool(it.SetFades({"FadeIn": 0 if i == 0 else frames, "FadeOut": 0 if i == len(aud) - 1 else frames})) or ok
        except Exception:
            pass
    return ok


def make_sig(segs, shape, fit, args, mode):
    """What a made timeline is made of: same cuts + same settings = the same timeline."""
    raw = json.dumps([[list(map(int, s)) for s in segs], shape, fit, bool(args.get("punch")), bool(args.get("fade")), mode])
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def existing_make(made, tl_names, cid, variant):
    """The newest made record of this clip+version whose timeline still exists (any bin: To review, Keep, Skip, Fix)."""
    for m in reversed(made or []):
        if m.get("id") == cid and m.get("variant") == variant and m.get("timeline") in tl_names:
            return m
    return None


VARIANT_LABEL = {"spoken": "As spoken", "context": "With context", "reorder": "Reordered"}
VARIANT_NONE = {"context": "no setup line before it", "reorder": "no better order found"}


def _clip_from_id(by_id, cid):
    """An episode clip picked by id (CLI), shaped like the panel sends it: its setup is the found one unless unclear
    (same rule as the panel's fdSetup)."""
    c = dict(by_id.get(cid) or {"id": cid})
    cx = c.get("context") if isinstance(c.get("context"), dict) else {}
    if not c.get("setup") and cx.get("setup") and cx.get("conf") != "unclear":
        c["setup"] = cx["setup"]
    c.setdefault("title", c.get("hook", "")[:40] if "start" in c else "")
    return c


def cmd_clips_make(args):
    """Find clips, step 3: one timeline per clip (and per variant) in the 'FLOW / Clips' bin. They only
    reference the footage already in the media pool, so they use its proxies and cost no render."""
    import flow_episode as FE
    key = args["key"]
    ep = _jload(os.path.join(EPI, key, "episode.json"), None)
    tr = _jload(os.path.join(CACHE, key, "transcript.json"), None)
    if not ep or not tr:
        fail("Analyze the episode first.")
    wanted = args.get("clips") or []
    by_id = {c.get("id"): c for c in ep.get("clips") or []}
    wanted = [_clip_from_id(by_id, c) if isinstance(c, str) else c for c in wanted]   # CLI: plain ids ok
    if any("start" not in c for c in wanted):
        fail("Unknown clip id(s): %s." % ", ".join(str(c.get("id")) for c in wanted if "start" not in c))
    variants = args.get("variants") or ["spoken"]
    bad_v = [v for v in variants if v not in FE.VARIANT_LABEL]   # 'reordered' made a 2nd Spoken + archived the 1st
    if bad_v:
        fail("Unknown version(s): %s (use %s)." % (", ".join(map(str, bad_v)), ", ".join(FE.VARIANT_LABEL)))
    if not wanted:
        fail("No clips ticked.")
    p = project()
    mp = p.GetMediaPool()
    orig = p.GetCurrentTimeline()
    prev_folder = mp.GetCurrentFolder()
    item = pool_item_for(mp, ep["file"])
    if not item:
        log("The video isn't in the media pool yet, importing it…")
        got = mp.ImportMedia([ep["file"]])
        item = got[0] if got else None
    if not item:
        fail("Couldn't get the video into the media pool.")
    try:
        cfps = float(item.GetClipProperty("FPS"))
    except (TypeError, ValueError):
        fail("Couldn't read the video's frame rate.")
    review = _clips_bin(mp, "To review")
    made, bad, archived = [], [], []
    shape = args.get("shape")
    fitmode = args.get("fit")
    warn = set()
    # cuts: ones chosen by hand in smart.json win; otherwise FLOW's learned model suggests them
    import flow_learn as FL
    smart_by = {c["id"]: c for c in _smart(key)}
    learn = {"type": FL.video_type(tr["words"], (ep.get("stats") or {}).get("speaker_turns", 0), ep.get("duration")),
             "cuts": {}, "n": 0, "thr": None}
    model = None
    mode = args.get("cut_mode") or ("suggest" if args.get("auto_cuts", True) else "off")
    if mode not in ("off", "suggest", "cut"):
        mode = "suggest"
    learn["mode"] = mode
    if mode != "off":
        try:
            model = _cut_model()
            learn["n"], learn["thr"] = model.get("n", 0), model.get("thr")
        except Exception as e:
            log("Learned cuts skipped: %s" % e)
    prot = FL.protect_words(_campaign_rules(ep.get("file"))[1])
    words = FE.ensure_punct(tr["words"])
    laughs = [(l["start"], l["end"]) for l in (ep.get("laughs") or []) if "start" in l and "end" in l]
    scenes = _jload(os.path.join(CACHE, key, "scenes.json"), [])
    auto_ids = set()
    import flow_hold as FH
    asig = audio_sig(os.path.join(CACHE, key), start=True)   # audio signals feed the watch estimate (signals B2)
    vsig = vision_sig(os.path.join(CACHE, key), start=True)   # and vision signals (B3)
    tsig = text_sig(os.path.join(CACHE, key), start=True)     # and text meaning (B4)
    for c in wanted:
        try:   # end on the high point, outro dropped (retention plan step 11)
            ne = FH.end_trim(words, c)
            if ne and ne - float(c["start"]) >= 10:
                c["end"] = ne
        except Exception as e:
            log("Ending trim skipped: %s" % e)
        hand = c.get("cuts") or (smart_by.get(c["id"]) or {}).get("cuts")
        if hand:
            c["cuts"] = hand
        else:   # learned cuts + tangents / slow spots from the hold curve (retention plan step 10)
            learned = FL.suggest_cuts(words, c, model, learn["type"], model.get("thr", 0.6), prot) if model else []
            try:
                tang = FH.tangent_cuts(words, c, prot)
            except Exception as e:
                tang = []
                log("Tangent cuts skipped: %s" % e)
            c["cuts"] = FH.merge_cuts(learned, tang, total=float(c["end"]) - float(c["start"]))
            if c["cuts"]:
                auto_ids.add(c["id"])
        if c.get("cuts"):
            learn["cuts"][c["id"]] = c["cuts"]
    todo = [(c, v) for c in wanted for v in variants]
    only = {(o[0], o[1]) for o in (args.get("only") or [])}
    if only:            # "make again anyway" for the ones skipped below: just those, not the whole ticked list
        todo = [(c, v) for c, v in todo if (c["id"], v) in only]
    # fail-safe (2026-11-17): a clip+version whose timeline still exists and was made with the same settings is not made
    # again (it made a copy and moved the first one to Old). remake:true (he said "make again anyway") skips the check.
    prev_made = _jload(os.path.join(EPI, key, "made.json"), []) or []
    tl_names = {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)}
    same, none = [], []
    mp.SetCurrentFolder(review)
    _t0 = clean_tag(args.get("tag")) or get_tag(ep["file"])
    if _t0:      # new clips are numbered in pick order (S01 first), not in the order the loop reaches them
        for _id in sorted({c["id"] for c, _v in todo}):
            clip_number(ep["file"], _t0, _id)
    try:
        for n, (c, v) in enumerate(todo, 1):
            emit("progress", stage="timelines", pct=int(100 * (n - 1) / len(todo)))
            cc = c if mode == "cut" else {k: x for k, x in c.items() if k != "cuts"}   # suggest / off: footage stays whole
            segs = FE.plan_segments(v, cc, words, cfps, tighten=args.get("tighten", True), pace=args.get("pace"), laughs=laughs)
            if not segs:    # this variant doesn't exist for this clip (no setup / no order): say so, don't just vanish
                none.append({"id": c["id"], "variant": v, "why": VARIANT_NONE.get(v, "nothing to make")})
                continue
            sig = make_sig(segs, shape, fitmode, args, mode)
            prev = existing_make(prev_made, tl_names, c["id"], v)
            if prev and not args.get("remake") and prev.get("sig") in (None, sig):
                same.append({"id": c["id"], "variant": v, "timeline": prev["timeline"], "status": prev.get("status"),
                             "changed": False})
                continue
            long_name = FE.clip_name(c["id"], c["start"], c.get("title") or c.get("hook") or "", v, os.path.basename(ep.get("file", "")))
            tag = clean_tag(args.get("tag")) or get_tag(ep["file"])
            if tag:
                set_tag(ep["file"], tag)
                stem_name = clip_short_name(tag, clip_number(ep["file"], tag, c["id"]), FE.VARIANT_LABEL.get(v, "Spoken"))
                secs = int(round(sum(b - a for a, b in segs) / float(cfps or 25)))
                base_name = "%s %ds" % (stem_name, secs)      # 'GW-01 Spoken 55s': tag, number, kind, length
                rename_source_clip(item, tag)
                move_to_sources(mp, item)
            else:
                base_name = stem_name = long_name      # no tag asked yet: old long names
            name = free_name(p, base_name)
            nt = mp.CreateEmptyTimeline(name)
            if not nt:
                bad.append(name)
                continue
            p.SetCurrentTimeline(nt)
            cur = p.GetCurrentTimeline()
            if not cur or cur.GetName() != name:
                bad.append(name)
                continue
            if shape in SHAPES and not _set_shape(cur, shape):
                warn.add("Resolve wouldn't change the timeline size. Open Timeline > Settings once and untick 'Use project settings'.")
            infos = [{"mediaPoolItem": item, "startFrame": a, "endFrame": b} for a, b in segs]
            added = mp.AppendToTimeline(infos)
            if not added or len(added) < len(segs):
                try:
                    mp.DeleteTimelines([nt])
                except Exception:
                    pass
                bad.append(name)
                continue
            if fitmode in ("fill", "fit") and not _set_fit(added, fitmode):
                warn.add("Resolve wouldn't set Fill/Fit. Set it in Timeline > Settings > Image Scaling.")
            if args.get("punch", False) and len(added) > 1 and not _punch_in(added, _punch_flags(segs, cfps, scenes)):
                warn.add("Resolve wouldn't set the punch-in zoom.")
            if args.get("fade", False) and len(added) > 1 and not _fade_audio(cur, len(added)):
                warn.add("Resolve wouldn't set the audio fades.")
            nmark = 0
            if mode != "off":
                a_, b_ = float(c["start"]), float(c["end"])
                nmark = _suggest_markers(cur, segs, (c.get("cuts") or []) if mode == "suggest" else [],
                                         FE.filler_spans(words, a_, b_), cfps)
                if (c.get("cuts") or FE.filler_spans(words, a_, b_)) and not nmark and mode == "suggest":
                    warn.add("Resolve wouldn't add the suggestion markers.")
            dur = (nt.GetEndFrame() - nt.GetStartFrame()) / float(fps_of(nt) or 25)
            if base_name != long_name:
                set_long_name(nt, long_name)
            gone = archive_old_makes(p, stem_name, name)
            if gone:
                archived.extend(gone)
                log("Replaced %d older version(s) of this clip (moved to '%s')." % (len(gone), OLD_BIN))
            made.append({"id": c["id"], "variant": v, "timeline": name, "long": long_name, "dur": round(dur, 1), "status": "review",
                         "tags": c.get("tags", []), "why": c.get("why", []), "start": c["start"], "end": c["end"],
                         "cuts": c.get("cuts") or [], "auto": c["id"] in auto_ids, "mode": mode,
                         "applied": mode == "cut" and bool(c.get("cuts")), "markers": nmark, "sig": sig})
            try:   # predicted watch for this cut (retention plan step 12): the panel marks the version to post
                hh = FH.hold_for_segments(words, segs, cfps, sig=asig, vsig=vsig, tsig=tsig)
                if hh:
                    made[-1].update(watch=hh["avg_pct"], kept10=hh["kept10"])
            except Exception as e:
                log("Watch estimate skipped: %s" % e)
    finally:
        try:
            mp.SetCurrentFolder(prev_folder)
        except Exception:
            pass
        if orig:
            try:
                p.SetCurrentTimeline(orig)
            except Exception:
                pass
    FH.mark_best(made)
    save()
    old = _jload(os.path.join(EPI, key, "made.json"), [])
    names = {m["timeline"] for m in made}
    json.dump([m for m in old if m["timeline"] not in names] + made, open(os.path.join(EPI, key, "made.json"), "w"))
    if same:
        log("Already made (still in the project, same settings): %s. Not made again." % ", ".join(m["timeline"] for m in same))
    if none:
        log("Not made: %s." % "; ".join("%s %s (%s)" % (x["id"], VARIANT_LABEL.get(x["variant"], x["variant"]), x["why"]) for x in none))
    emit("clips_made", key=key, made=made, failed=bad, folder=CLIPS_BIN + " / " + REVIEW_BIN, warn=sorted(warn), learn=learn,
         archived=archived, same=same, none=none)


def cmd_clip_review(args):
    """Keep / Skip / Fix: moves each timeline to its bin (nothing is deleted) and logs the choice so the ranking learns."""
    key = args["key"]
    items = args.get("items") or []
    if not items:
        fail("Nothing to review.")
    p = project()
    mp = p.GetMediaPool()
    made = _jload(os.path.join(EPI, key, "made.json"), [])
    ep = _jload(os.path.join(EPI, key, "episode.json"), {}) or {}
    byid = {c["id"]: c for c in ep.get("clips", [])}
    folders = {"keep": "Keep", "skip": "Skip", "fix": "Fix", "review": "To review"}
    os.makedirs(os.path.dirname(REVIEWS), exist_ok=True)
    moved, missed = [], []
    ac = {"queued": [], "skipped": [], "left": 0, "off": False}
    for it in items:
        st = it.get("status")
        if st not in folders:
            continue
        t = timeline_by_name(p, it["timeline"])
        mpi = t.GetMediaPoolItem() if t else None
        if not mpi:
            missed.append(it["timeline"])
            continue
        if not mp.MoveClips([mpi], _clips_bin(mp, folders[st])):
            missed.append(it["timeline"])
            continue
        moved.append(it["timeline"])
        if st == "keep":                                  # Keep also builds its captions (queued, one at a time)
            r = autocap_add(p, t)
            if r:
                ac["queued"] += r["queued"]; ac["skipped"] += r["skipped"]; ac["left"] = r["left"]; ac["off"] = r.get("off", False)
        else:
            try:
                autocap_drop(it["timeline"])
            except Exception:
                pass
        for m in made:
            if m["timeline"] == it["timeline"]:
                m["status"] = st
        c = byid.get(it.get("id")) or next((m for m in made if m["timeline"] == it["timeline"]), {})
        prev = next((r for r in _read_reviews() if r.get("key") == key and r.get("timeline") == it["timeline"]), None)
        if prev and prev.get("status") == st and prev.get("reason", "") == it.get("reason", ""):
            continue                                        # same verdict again: moved, but not logged twice
        with open(REVIEWS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": int(time.time()), "key": key, "id": it.get("id"), "timeline": it["timeline"], "status": st,
                                "reason": it.get("reason", ""), "campaign": _campaign_dir(ep.get("file"))[1], "tags": c.get("tags", []), "why": c.get("why", []),
                                "start": c.get("start"), "end": c.get("end")}) + "\n")
    json.dump(made, open(os.path.join(EPI, key, "made.json"), "w"))
    save()
    emit("reviewed", moved=moved, failed=missed, autocap=ac)


KEEP_BIN = "3 Editing"


def keep_together(p, mp, t):
    """'Keep this one': the clean clip and its live FLOW builds go to 'FLOW / Done', the one place for what he
    works on. Builds land next to their source (place_next_to), so every later rebuild lands in Keep too and older
    versions still go to Old. Moved, never deleted; read back. Returns (kept names, failed names)."""
    name = t.GetName()
    if HOOK_LIB.search(name):
        fail("%s is a hook style copy, not a clip. Open the clip or its FLOW build." % name)
    base = flow_base(p, t) if FLOW_SUFFIX.search(name) else t
    group = [base] if base else []
    stem = base.GetName() if base else FLOW_SUFFIX.sub("", name)
    pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(stem))
    for k in range(1, p.GetTimelineCount() + 1):
        b = p.GetTimelineByIndex(k)
        if pat.match(b.GetName()):
            f = folder_of(mp, b)
            if not f or f.GetName() != OLD_BIN:
                group.append(b)
    if name not in [g.GetName() for g in group]:     # Resolve returns new proxy objects: compare names, not objects
        group.append(t)
    dest = _clips_bin(mp, KEEP_BIN)
    items = [g.GetMediaPoolItem() for g in group if g.GetMediaPoolItem()]
    if items:
        mp.MoveClips(items, dest)
    kept, failed = [], []
    for g in group:
        f = folder_of(mp, g)
        (kept if f and f.GetName() == KEEP_BIN else failed).append(g.GetName())
    return kept, failed, group


CUR_EDIT = "Current edit - "


def current_edit_name(name, taken=()):
    """'George washington 0m22 - Mike Majlak meets George - Spoken' -> 'Current edit - 0m22 Mike Majlak meets George'.
    Taken by another timeline (two versions of one clip kept) -> the version goes on the end: '... (Reordered)'."""
    if name.startswith(CUR_EDIT):
        return name
    parts = name.split(" - ")
    tm = re.search(r"\b\d+m\d+\b", parts[0])
    if len(parts) >= 2:
        stem = CUR_EDIT + ((tm.group(0) + " ") if tm else "") + parts[1]
        variant = " - ".join(parts[2:])
    else:
        stem, variant = CUR_EDIT + name, ""
    if stem in taken and variant:
        stem += " (%s)" % variant
    n, out = 2, stem
    while out in taken:
        out, n = "%s %d" % (stem, n), n + 1
    return out


def _swap_names(obj, names):
    """Same JSON with every timeline name in names {old: new} swapped (whole strings only)."""
    if isinstance(obj, str):
        return names.get(obj, obj)
    if isinstance(obj, list):
        return [_swap_names(x, names) for x in obj]
    if isinstance(obj, dict):
        return {k: _swap_names(v, names) for k, v in obj.items()}
    return obj


def rename_kept(p, group):
    """Kept timelines get readable names. FLOW finds a clip by its key (hash incl. the name), so the clip's cache folder
    (transcript, plan, draft) moves to the new key and plan/draft/made.json get the new names: nothing is re-analysed.
    group[0] is the clean clip, the rest its FLOW builds. Returns (names {old: new}, old_key, new_key)."""
    base = group[0]
    if FLOW_SUFFIX.search(base.GetName()) or SHORT_CLIP.match(base.GetName()):   # clean clip gone, or already a short name: leave alone
        return {}, None, None
    taken = {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)} - {g.GetName() for g in group}
    stem = current_edit_name(base.GetName(), taken)
    if stem == base.GetName():
        return {}, None, None
    return rename_group(p, group, stem)


def rename_group(p, group, stem):
    """Rename group[0] (the clean clip) to stem and each build to stem + its ' v<n>' / ' FLOW v<n>' ending. The clip's cache
    folder, plan/draft and made.json move with the names. Returns (names {old: new}, old_key, new_key)."""
    base = group[0]
    old_key = tl_key(p, base)
    names = {}
    for g in group:
        old = g.GetName()
        m = FLOW_SUFFIX.search(old)
        new = stem + (m.group(0) if m else "")
        if g.SetName(new) and g.GetName() == new:   # read back
            names[old] = new
        else:
            log("Couldn't rename %s." % old)
    if base.GetName() != stem:
        return names, None, None
    new_key = tl_key(p, base)
    src, dst = os.path.join(CACHE, old_key), os.path.join(CACHE, new_key)
    if os.path.isdir(src) and not os.path.exists(dst):
        os.rename(src, dst)
    for f in ("plan.json", "draft.json", "pv_src.json"):
        fp = os.path.join(dst, f)
        o = _jload(fp, None)
        if isinstance(o, dict):
            o = _swap_names(o, names)
            if o.get("key") == old_key:
                o["key"] = new_key
            json.dump(o, open(fp, "w"))
    for fp in glob.glob(os.path.join(EPI, "*", "made.json")):
        o = _jload(fp, None)
        if o and json.dumps(o) != json.dumps(_swap_names(o, names)):
            json.dump(_swap_names(o, names), open(fp, "w"))
    return names, old_key, new_key


def cmd_rename_family(args):
    """One rename for a clip and all its builds: 'GW-01 Reordered' + 'GW-01 Reordered v1/v2' -> '<new>' + '<new> v1/v2'.
    args: timeline (the clip or any of its builds), name (the new clip name). Nothing is renamed if the name is empty or taken."""
    new = re.sub(r"\s+", " ", str(args.get("name") or "")).strip()
    if not new or FLOW_SUFFIX.search(new) or HOOK_LIB.search(new):
        fail("Pick a name for the clip (it can't end in 'v2' or look like a hook name).")
    p = project()
    mp = p.GetMediaPool()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("Can't find that timeline (it may have been renamed).")
    base = flow_base(p, t) if FLOW_SUFFIX.search(t.GetName()) else t
    if not base:
        fail("The clean clip for %s is gone, so I can't rename its family." % t.GetName())
    stem = base.GetName()
    pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(stem))
    group = [base]
    for k in range(1, p.GetTimelineCount() + 1):
        b = p.GetTimelineByIndex(k)
        if pat.match(b.GetName()):
            group.append(b)
    if new == stem:
        emit("renamed", renamed={}, old_key=None, new_key=None, family=[g.GetName() for g in group])
        return
    mine = {g.GetName() for g in group}
    taken = {p.GetTimelineByIndex(k).GetName() for k in range(1, p.GetTimelineCount() + 1)} - mine
    clash = [n for n in taken if n == new or re.match(r"^%s (?:FLOW )?v\d+$" % re.escape(new), n)]
    if clash:
        fail("'%s' is already used by %s. Nothing was renamed." % (new, clash[0]))
    names, old_key, new_key = rename_group(p, group, new)
    save()
    emit("renamed", renamed=names, old_key=old_key, new_key=new_key, family=list(names.values()))


def swap_hook_ids(names):
    """Hook copies were renamed ('GW hook 6' -> 'XY hook 6'): every saved plan's hook record follows (its id is the copy's
    name; hook_edit / hook_remove / Rebuild find the copy by it). E2E part 2: after rename_tag, Fix word failed with
    'Can't find the hook copy SL hook 15'."""
    if not names:
        return 0
    n = 0
    for fp in glob.glob(os.path.join(CACHE, "*", "plan.json")):
        o = _jload(fp, None)
        hooks = o.get("hooks") if isinstance(o, dict) else None
        if not hooks or not any(isinstance(h, dict) and h.get("id") in names for h in hooks):
            continue
        o["hooks"] = [dict(h, id=names[h["id"]]) if isinstance(h, dict) and h.get("id") in names else h for h in hooks]
        json.dump(o, open(fp, "w"))
        n += 1
    return n


def post_file_stem(timeline):
    """Posts/<this>.txt for a timeline (clips_post)."""
    return re.sub(r"[^\w .&'()-]", "", timeline).strip()[:120] or "clip"


def follow_tag_files(p, paths, old, new, done):
    """After a tag rename (E2E P2-8): the source clip's pool label 'SL source' -> 'SLP source' and the campaign's
    Posts/<old timeline>.txt -> Posts/<new timeline>.txt. A label the user changed and a file already there are left alone."""
    for path in paths:
        try:
            item = pool_item_for(p.GetMediaPool(), path)
            if item and item.GetName() == "%s source" % old:
                rename_source_clip(item, new)
        except Exception:
            pass
        d, _ = _campaign_dir(path)
        folder = os.path.join(d, "Posts") if d else ""
        for o, n in done.items():
            a, b = os.path.join(folder, post_file_stem(o) + ".txt"), os.path.join(folder, post_file_stem(n) + ".txt")
            if folder and os.path.exists(a) and not os.path.exists(b):
                try:
                    os.rename(a, b)
                except OSError:
                    log("Couldn't rename %s." % a)


def cmd_rename_tag(args):
    """Change a tag everywhere: 'GW-01 Reordered' (+ its builds) -> 'XY-01 Reordered', 'GW hook 6' -> 'XY hook 6', and tags.json.
    args: old, new (2-4 letters/digits). Nothing is renamed if the new tag is invalid, unknown old, in use, or any new name is taken."""
    old, new = clean_tag(args.get("old")), clean_tag(args.get("new"))
    if not old or not new:
        fail("A tag is 2 to 4 letters or numbers (like GW).")
    if old == new:
        emit("tag_renamed", old=old, new=new, renamed={})
        return
    d = _tags_load()
    if new in d["counts"] or new in d["tags"].values():
        fail("The tag %s is already used by another video. Nothing was renamed." % new)
    p = project()
    tls = [p.GetTimelineByIndex(k) for k in range(1, p.GetTimelineCount() + 1)]
    pre, hpre = old + "-", old + " hook "
    mine = [t for t in tls if t.GetName().startswith(pre) and SHORT_CLIP.match(t.GetName()) or t.GetName().startswith(hpre)]
    if not mine:
        fail("No timelines use the tag %s." % old)
    swap = lambda n: new + n[len(old):]
    taken = {t.GetName() for t in tls} - {t.GetName() for t in mine}
    clash = [t.GetName() for t in mine if swap(t.GetName()) in taken]
    if clash:
        fail("%s would clash with an existing timeline. Nothing was renamed." % swap(clash[0]))
    done, handled, keys = {}, set(), {}
    bases = [t for t in mine if SHORT_CLIP.match(t.GetName()) and not FLOW_SUFFIX.search(t.GetName())]
    for b in bases:
        stem = b.GetName()
        pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(stem))
        group = [b] + [t for t in mine if t is not b and pat.match(t.GetName())]
        names, ok_, nk = rename_group(p, group, swap(stem))
        done.update(names)
        handled.update(g.GetName() for g in group)
        if ok_:
            keys[ok_] = nk
    for t in mine:                                   # hook copies and builds whose clean clip is gone
        n = t.GetName()
        if n in handled or n in done.values():
            continue
        if t.SetName(swap(n)) and t.GetName() == swap(n):
            done[n] = swap(n)
        else:
            log("Couldn't rename %s." % n)
    swap_hook_ids({o: n for o, n in done.items() if o.startswith(hpre)})
    follow_tag_files(p, [k for k, v in d["tags"].items() if v == old], old, new, done)
    d["tags"] = {k: (new if v == old else v) for k, v in d["tags"].items()}
    if old in d["counts"]:
        d["counts"][new] = d["counts"].pop(old)
    _tags_save(d)
    save()
    emit("tag_renamed", old=old, new=new, renamed=done, keys=keys)


def cmd_keep(args):
    p = project()
    t = timeline_by_name(p, args["timeline"]) if args.get("timeline") else p.GetCurrentTimeline()
    if not t:
        fail("No timeline to keep. Open the clip in Resolve first.")
    kept, failed, group = keep_together(p, p.GetMediaPool(), t)
    if failed:
        log("Couldn't move %s into Keep; it stays where it is." % ", ".join(failed))
    names, old_key, new_key = rename_kept(p, group) if group else ({}, None, None)
    save()
    base = group[0] if group and not FLOW_SUFFIX.search(group[0].GetName()) else None
    ac = autocap_add(p, timeline_by_name(p, names.get(base.GetName(), base.GetName())) if base else None)
    emit("kept", kept=[names.get(k, k) for k in kept], failed=failed, bin=CLIPS_BIN + " / " + KEEP_BIN,
         renamed=names, old_key=old_key, new_key=new_key, autocap=ac)


# ---------------------------------------------------------------- auto captions on Keep (2026-11-17)
# Keep also builds the clip's captioned timeline with his saved panel defaults (prefs.json: Look, Words, Size...).
# The queue lives on disk (autocap.json), not in the panel: the panel reloads on every install and can be closed, and
# disk is the truth (design rule 3). Keep only queues; `autocap_next` builds ONE clip per engine run under the Resolve
# lock, so several Keeps never build at once (two imports together froze Resolve), in the order Keep was pressed.
AUTOCAP_FILE = os.path.join(TOOLS, "autocap.json")
PREFS_FILE = os.path.join(TOOLS, "app", "prefs.json")
AUTOCAP_LIVE = ("queued", "building")


def _ac_load():
    d = _jload(AUTOCAP_FILE, None)
    return d if isinstance(d, dict) and isinstance(d.get("items"), list) else {"items": [], "batch": 0}


def _ac_save(d):
    done = [i for i in d["items"] if i.get("state") not in AUTOCAP_LIVE]
    if len(done) > 20:                                     # keep the last 20 results, every queued one
        drop = set(id(i) for i in done[:-20])
        d["items"] = [i for i in d["items"] if id(i) not in drop]
    tmp = AUTOCAP_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, AUTOCAP_FILE)


def panel_prefs():
    d = _jload(PREFS_FILE, {})
    return d if isinstance(d, dict) else {}


def clip_builds(p, t):
    """Captioned builds of clean clip t that still exist (vN / FLOW vN / linked by id, or the one its saved plan names)."""
    out = [x.GetName() for x in shape_family(p, t) if not same_timeline(x, t)]
    pl = _jload(os.path.join(CACHE, tl_key(p, t), "plan.json"), {}) or {}
    if pl.get("built") and pl["built"] not in out and timeline_by_name(p, pl["built"]):
        out.append(pl["built"])
    return out


def autocap_add(p, t):
    """Queue clean clip t for its captioned build (a problem here never fails the Keep itself: logged, None)."""
    try:
        return _autocap_add(p, t)
    except Exception as e:
        log("Couldn't queue the captions build for this clip (%s: %s). Build it in the Captions tab." % (type(e).__name__, e))
        return None


def _autocap_add(p, t):
    """Never twice: a clip that has a build, or is queued/building, is skipped. Off when the panel switch
    prefs.autoCap is off. Returns what happened, for the panel."""
    if t is None:
        return None
    if panel_prefs().get("autoCap") is False:
        return {"off": True, "queued": [], "skipped": [], "left": len(_ac_live(_ac_load()))}
    d = _ac_load()
    live = _ac_live(d)
    name, key = t.GetName(), tl_key(p, t)
    why = None
    if any(i["key"] == key or i["timeline"] == name for i in live):
        why = "already in the queue"
    elif clip_builds(p, t):
        why = "already has a captioned timeline (%s)" % clip_builds(p, t)[0]
    if why:
        return {"queued": [], "skipped": [{"timeline": name, "why": why}], "left": len(live)}
    if not live:                                             # a new run of Keeps: "Building 1 of N" counts from here
        d["batch"] = int(d.get("batch") or 0) + 1
    d["items"].append({"timeline": name, "key": key, "state": "queued", "at": time.time(), "batch": d["batch"], "tries": 0})
    _ac_save(d)
    log("Captions for %s: queued (%d waiting)." % (name, len(live) + 1))
    return {"queued": [name], "skipped": [], "left": len(live) + 1}


def _ac_live(d):
    return [i for i in d["items"] if i.get("state") in AUTOCAP_LIVE]


def autocap_drop(name):
    """Skip / un-Keep before its build started: take it out of the queue (a running build is left to finish)."""
    d = _ac_load()
    n = len(d["items"])
    d["items"] = [i for i in d["items"] if not (i["timeline"] == name and i.get("state") == "queued")]
    if len(d["items"]) != n:
        _ac_save(d)
        log("Captions for %s: taken out of the queue." % name)


def _inner(fn, args):
    """Run one engine command inside this job. Its logs and progress go to the panel as usual; its result (or the
    error a fail() raised) comes back here instead of ending the job, so one failed build doesn't stop the queue."""
    global emit
    real, got = emit, []

    def cap(kind, **kw):
        if kind in ("log", "progress"):
            real(kind, **kw)
        else:
            got.append(dict(kw, type=kind))
    emit = cap
    try:
        fn(args)
    except SystemExit:
        pass
    finally:
        emit = real
    return got[-1] if got else {"type": "error", "msg": "%s gave no answer." % fn.__name__}


def autocap_params(key, timeline, prefs):
    """The same plan the Captions tab's blue button makes (makePlan) from his saved defaults; nothing typed in the panel."""
    place = (prefs.get("place") or {}).get(key) or {}
    return {"key": key, "reuse": True, "timeline": timeline, "pacing": prefs.get("pacing", "smooth"),
            "words": prefs.get("words", "auto"), "size": prefs.get("size", "medium"), "rulebook": prefs.get("rulebook") or {},
            "punch": [], "hook": None, "disable_old_titles": True, "look": prefs.get("look") or "viral",
            "y": place.get("y"), "scale": place.get("scale") or 1, "pill": "", "reveal": prefs.get("reveal") or "word"}


def audio_all_off(t):
    """True when the timeline has audio tracks and every one is switched off (unknown = False)."""
    try:
        n = int(t.GetTrackCount("audio") or 0)
        return n > 0 and not any(t.GetIsTrackEnabled("audio", i) for i in range(1, n + 1))
    except Exception:
        return False


def _ac_one(p, it):
    """Build one queued clip. Returns (state, message, built timeline)."""
    t = timeline_by_name(p, it["timeline"])
    if not t:
        return "failed", "%s is gone (renamed or deleted in Resolve)." % it["timeline"], None
    have = clip_builds(p, t)
    if have:
        return "skipped", "already has a captioned timeline (%s)." % have[0], have[0]
    key = tl_key(p, t)
    prefs = panel_prefs()
    if not os.path.exists(os.path.join(CACHE, key, "words.json")):
        make_current(p, t)                                   # analyze works on the open timeline
        if audio_all_off(t):    # seen live 2026-11-17: A1 off = a silent render, then a fail. Read only once t is open:
            return "failed", ("every audio track on %s is switched off in Resolve, so there is nothing to transcribe. "   # Resolve
                              "Turn A1 on, then press Keep again." % t.GetName()), None     # reads False on a closed one
        r = _inner(cmd_analyze, {})
        if r.get("type") != "analyzed":
            return "failed", "transcript: %s" % (r.get("msg") or "failed"), None
        key = r.get("key") or key
    params = autocap_params(key, t.GetName(), prefs)
    if params["y"] is None:                                  # same as the blue button: keep clear of text in the footage
        r = _inner(cmd_textscan, {"key": key})
        if r.get("type") == "textscan" and not r.get("busy") and r.get("y") is not None:
            params["y"] = r["y"]
    r = _inner(cmd_plan, params)
    if r.get("type") != "planned":
        return "failed", "captions plan: %s" % (r.get("msg") or "failed"), None
    if r.get("built") and timeline_by_name(p, r["built"]):
        return "skipped", "already has a captioned timeline (%s)." % r["built"], r["built"]
    r = _inner(cmd_build, r)
    if r.get("type") != "built":
        return "failed", "build: %s" % (r.get("msg") or "failed"), None
    return "done", "%d/%d captions" % (r.get("verified", 0), r.get("captions", 0)), r.get("timeline")


def cmd_autocap_next(_args):
    """Build the first clip in the Keep queue (one per run). Emits autocap: what was built, how many are left."""
    d = _ac_load()
    for i in d["items"]:                    # we hold the Resolve lock: a 'building' one is left from a job that died
        if i.get("state") == "building":
            i["tries"] = int(i.get("tries") or 0) + 1
            i["state"] = "queued" if i["tries"] < 2 else "failed"
            if i["state"] == "failed":
                i["msg"] = "stopped twice in the middle of its build (Resolve closed or crashed?)."
    live = _ac_live(d)
    if not live:
        _ac_save(d)
        emit("autocap", idle=True, left=0)
        return
    it = live[0]
    batch = [i for i in d["items"] if i.get("batch") == it.get("batch")]
    n, of = batch.index(it) + 1, len(batch)
    it["state"], it["pid"] = "building", os.getpid()
    _ac_save(d)
    emit("autocap_state", timeline=it["timeline"], key=it["key"], n=n, of=of)
    log("Building captions %d of %d: %s…" % (n, of, it["timeline"]))
    wait = min(quiet_left(), QUIET_S)
    if wait > 0:                             # Resolve is still busy after the last heavy job: let it settle first
        time.sleep(wait)
    p = project()
    before = p.GetCurrentTimeline()
    bname = before.GetName() if before else None
    try:
        state, msg, out = _ac_one(p, it)
    except Exception as e:                   # a FLOW bug in one clip must not stop the next one
        state, msg, out = "failed", "FLOW bug: %s: %s" % (type(e).__name__, e), None
        bug("crash", "auto captions: %s: %s" % (it["timeline"], msg))   # a fail() inside already wrote its own line
    if bname and bname != out:               # put back what he had open (the build doesn't yank him to another clip)
        try:
            b = timeline_by_name(p, bname)
            if b and not same_timeline(p.GetCurrentTimeline(), b):
                p.SetCurrentTimeline(b)
        except Exception:
            pass
    d = _ac_load()
    for i in d["items"]:
        if i.get("state") == "building" and i["timeline"] == it["timeline"]:
            i.update(state=state, msg=msg, built=out, ended=time.time())
            i.pop("pid", None)
    _ac_save(d)
    left = len(_ac_live(d))
    log("Captions %d of %d, %s: %s%s" % (n, of, it["timeline"], {"done": "built " + str(out) + ", ", "skipped": "skipped, ",
                                                                  "failed": "FAILED, "}[state], msg))
    emit("autocap", timeline=it["timeline"], key=it["key"], state=state, msg=msg, built=out, n=n, of=of, left=left)


LOGO_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".tif", ".tiff", ".psd")


def timeline_has_logo(name):
    """True when the timeline has FLOW's watermark (flow:watermark) or a still picture on a track above V1, False when it
    has none, None when Resolve / the timeline can't be read (then the post check says it can't tell)."""
    try:
        r = R(strict=False)
        p = r.GetProjectManager().GetCurrentProject() if r else None
        t = timeline_by_name(p, name) if p else None
        if not t:
            return None
        for k in range(2, int(t.GetTrackCount("video")) + 1):
            items = [it for it in t.GetItemListInTrack("video", k) or [] if it.GetClipEnabled()]
            if is_watermark_track(items):
                return True
            for it in items:
                mp = it.GetMediaPoolItem()
                path = (mp.GetClipProperty("File Path") or "") if mp else ""
                if path.lower().endswith(LOGO_EXT):
                    return True
        return False
    except Exception:
        return None


def cmd_clips_post(args):
    """Post text + pre-flight for the clips in the review list. Reads the campaign's rules.md (hashtags, mentions,
    description, disclosure, duration window: see flow_rules.py), writes <campaign>/Posts/<timeline>.txt and reports what a
    brief would reject. Nothing here is specific to any campaign."""
    import flow_rules as FR
    items = args.get("items") or []
    if not items:
        fail("Nothing in the review list yet.")
    res, wrote = [], 0
    for it in items:
        ep = _jload(os.path.join(EPI, it.get("key", ""), "episode.json"), {}) or {}
        d, name = _campaign_dir(ep.get("file"))
        rules = FR.parse(_campaign_rules(ep.get("file"))[1])
        if not rules["structured"]:
            res.append({"timeline": it["timeline"], "file": None, "issues": [], "text": "",
                        "note": "No checkable rules in rules.md yet (add lines like hashtags: #tag, description: ..., duration: 15-60)."})
            continue
        text = FR.post_text(rules, it.get("title", ""))
        issues = FR.preflight(rules, text, it.get("dur"), timeline_has_logo(it["timeline"]) if rules.get("logo") else None)
        folder = os.path.join(d, "Posts") if d else os.path.join(TOOLS, "data", "posts", it.get("key", "x"))
        safe = post_file_stem(it["timeline"])
        fn = None
        try:
            os.makedirs(folder, exist_ok=True)
            fn = os.path.join(folder, safe + ".txt")
            open(fn, "w", encoding="utf-8").write(text + "\n")
            wrote += 1
        except OSError:
            fn = None
        res.append({"timeline": it["timeline"], "file": fn, "issues": issues, "text": text})
    emit("clips_posted", results=res, wrote=wrote, campaign=_campaign_dir(
        (_jload(os.path.join(EPI, items[0].get("key", ""), "episode.json"), {}) or {}).get("file"))[1])


def cmd_clip_open(args):
    p = project()
    t = timeline_by_name(p, args.get("timeline", ""))
    if not t:
        fail("Can't find that timeline (it may have been renamed).")
    asked = t.GetName()
    if not args.get("clean") and not FLOW_SUFFIX.search(asked):   # a clean clip with a captioned build: open the build
        try:
            pl = _jload(os.path.join(CACHE, tl_key(p, t), "plan.json"), {}) or {}
            bs = clip_builds(p, t)
            if bs:
                t = timeline_by_name(p, pl["built"] if pl.get("built") in bs else bs[-1]) or t
        except Exception:
            pass
    p.SetCurrentTimeline(t)
    emit("clip_opened", timeline=t.GetName(), asked=asked, build=t.GetName() != asked)


def shape_family(p, t):
    """The timelines that belong to one clip: its clean timeline and every captioned build of it (any name FLOW linked
    by id, plus 'X vN' / 'X FLOW vN'). t may be the clean clip or any build. Order: clean first."""
    base = flow_base(p, t) if FLOW_SUFFIX.search(t.GetName() or "") else t
    if base is None and FLOW_SUFFIX.search(t.GetName() or ""):
        base = timeline_by_name(p, FLOW_SUFFIX.sub("", t.GetName()))
    out = [base] if base else []
    base_name = (base or t).GetName()
    pat = re.compile(r"^%s (?:FLOW )?v\d+$" % re.escape(base_name))
    linked = set()
    bid = timeline_id(base) if base else None
    if bid:
        for f in glob.glob(os.path.join(CACHE, "*", "plan.json")):
            try:
                d = json.load(open(f))
            except (ValueError, OSError):
                continue
            if isinstance(d, dict) and d.get("source_id") == bid and d.get("built"):
                linked.add(d["built"])
    for k in range(1, p.GetTimelineCount() + 1):
        x = p.GetTimelineByIndex(k)
        if x and (pat.match(x.GetName() or "") or x.GetName() in linked or same_timeline(x, t)) and not any(same_timeline(x, y) for y in out):
            out.append(x)
    return out


def footage_items(t):
    """Only the footage on V1. Captions, hooks and a watermark sit on the tracks above (FLOW builds on top of the clean
    timeline's V1), and Scaling must never be written to those."""
    try:
        return list(t.GetItemListInTrack("video", 1) or [])
    except Exception:
        return []


def reshape_timeline(p, t, shape, fit, warn):
    """Give ONE timeline (clean clip or captioned build) the shape / Fill-Fit, in place. Only the timeline's size and the
    V1 footage's Scaling are written: no title, caption, hook or Fusion tool is touched (rule 5), and what is already right is
    skipped. Reads everything back (rule 4). Returns "changed", "same" or "failed"."""
    do_size, do_scal = shape != "keep", fit != "keep"     # "keep" = leave that part as it is
    const = scale_const(fit)
    want_wh = SHAPES.get(shape)

    def size():
        try:
            return int(t.GetSetting("timelineResolutionWidth")), int(t.GetSetting("timelineResolutionHeight"))
        except Exception:
            return None

    def scal_todo():
        todo = []
        for it in footage_items(t):
            try:
                have = it.GetProperty("Scaling")
            except Exception:
                have = None
            if const is None or have is None or not same_scaling(have, const):
                todo.append(it)
        return todo

    need_size = do_size and bool(want_wh) and size() != want_wh
    if do_size and not want_wh:
        try:
            need_size = str(t.GetSetting("useCustomSettings")) == "1"
        except Exception:
            need_size = False
    need_scal = scal_todo() if do_scal and const is not None else []
    if not need_size and not need_scal:
        return "same"
    make_current(p, t)      # Resolve ignores item edits on a timeline that isn't open
    if need_size:
        if want_wh:
            if not _set_shape(t, shape) or size() != want_wh:
                warn.add("Resolve wouldn't change a timeline's size. Open Timeline > Settings once and untick 'Use project settings'.")
                return "failed"
        else:
            t.SetSetting("useCustomSettings", "0")
    if need_scal:
        for it in need_scal:
            try:
                it.SetProperty("Scaling", const)
            except Exception:
                pass
        left = scal_todo()
        if left and fit in ("fill", "fit"):
            warn.add("Resolve wouldn't set Fill/Fit on %s." % t.GetName())
            return "failed"
    return "changed"


def cmd_clips_shape(args):
    """Change the shape (9:16, 4:5, 1:1, 16:9) and/or Fill/Fit of timelines that already exist, IN PLACE: no new timelines,
    no layers. Each item brings its whole family along: the clean clip AND every captioned build (captions, placement,
    hooks and their hidden captions stay exactly as they are: Fusion titles are placed in 0-1 frame coordinates, and a build
    never scales its sizes by the shape, so a Rebuild at the new shape would put them in the same spots).
    shape/fit empty = back to the project's own setting; "keep" = leave that part alone."""
    p = project()
    shape, fit = args.get("shape") or "", args.get("fit") or ""
    done, bad, warn, builds, same = [], [], set(), [], []
    cur0 = p.GetCurrentTimeline()
    page = None
    seen = []
    items = [i.get("timeline") if isinstance(i, dict) else i for i in (args.get("items") or [])]
    try:
        page = R().GetCurrentPage()
    except Exception:
        pass
    try:
        if page:
            R().OpenPage("media")      # no viewer drawing the captions while the timeline changes size
    except Exception:
        pass
    try:
        for n in items:
            t = timeline_by_name(p, n)
            if not t:
                bad.append(n)
                continue
            try:
                fam = shape_family(p, t)
            except Exception as e:
                fam = [t]
                warn.add(str(e)[:80])
            for x in fam:
                nm = x.GetName()
                if nm in seen:
                    continue
                seen.append(nm)
                try:
                    r = reshape_timeline(p, x, shape, fit, warn)
                except SystemExit:
                    raise
                except Exception as e:
                    warn.add(str(e)[:80])
                    r = "failed"
                if r == "failed":
                    bad.append(nm)
                    continue
                (same if r == "same" else done).append(nm)
                if FLOW_SUFFIX.search(nm):
                    builds.append(nm)
    finally:
        try:
            if cur0 and not same_timeline(p.GetCurrentTimeline(), cur0):
                p.SetCurrentTimeline(cur0)
        except Exception:
            pass
        try:
            if page:
                R().OpenPage(page)
        except Exception:
            pass
    reshaped_made(done, shape, fit)
    emit("clips_shaped", done=done, failed=bad, warn=sorted(warn), same=same, builds=builds)


def cmd_shape_now(args):
    """What shape / picture is this clip right now? Read only (two settings + the V1 footage's Scaling), no writes: the panel
    shows it next to the Shape / Picture dropdowns so you can see what 'Keep as is' means. Reads the timeline `timeline`."""
    p = project()
    t = timeline_by_name(p, args.get("timeline", ""))
    if not t:
        emit("shape_now", timeline=args.get("timeline"), shape=None, fit=None, w=None, h=None)
        return
    try:
        w, h = int(t.GetSetting("timelineResolutionWidth")), int(t.GetSetting("timelineResolutionHeight"))
    except Exception:
        w = h = None
    shape = next((k for k, v in SHAPES.items() if v == (w, h)), None)
    vals = set()
    for it in footage_items(t):
        try:
            vals.add(int(float(it.GetProperty("Scaling"))))
        except Exception:
            vals.add("?")
    names = {v: k for k, v in SCALE_VALUES.items()}
    fit = names.get(next(iter(vals))) if len(vals) == 1 else ("mixed" if vals else None)
    emit("shape_now", timeline=t.GetName(), shape=shape, fit=fit, w=w, h=h)


def reshaped_made(names, shape, fit):
    """After a reshape: made.json records of these timelines no longer match the settings they were made with (their `sig`),
    so the 'already made, same settings' guard must not treat them as old-shape; and the cached live-preview video (rendered at
    the old picture) is marked stale so the next Load preview redraws it."""
    if not names:
        return
    names = set(names)
    for fp in glob.glob(os.path.join(EPI, "*", "made.json")):
        made = _jload(fp, None)
        if not isinstance(made, list):
            continue
        hit = False
        for m in made:
            if isinstance(m, dict) and m.get("timeline") in names and m.get("sig") is not None:
                m["sig"] = None
                hit = True
        if hit:
            json.dump(made, open(fp, "w"))
    for f in glob.glob(os.path.join(CACHE, "*", "pv_src.json")):
        try:
            if json.load(open(f)).get("timeline") in names:
                os.remove(f)
        except (ValueError, OSError):
            pass


def cmd_clip_delete(args):
    """Delete timelines FLOW made (the panel asks twice first). Resolve has no undo for this. If one of them is the open
    timeline, another one is opened first, and an empty one is made if nothing else is left."""
    p = project()
    mp = p.GetMediaPool()
    names = [i.get("timeline") if isinstance(i, dict) else i for i in (args.get("items") or [])]
    targets, missed = [], []
    for n in names:
        t = timeline_by_name(p, n)
        (targets if t else missed).append(t or n)
    if not targets:
        emit("clip_deleted", deleted=[], failed=missed)
        return
    tn = {t.GetName() for t in targets}
    others = [p.GetTimelineByIndex(k) for k in range(1, p.GetTimelineCount() + 1)]
    others = [t for t in others if t.GetName() not in tn]
    cur = p.GetCurrentTimeline()
    if cur and cur.GetName() in tn:
        nxt = others[0] if others else mp.CreateEmptyTimeline(free_name(p, "%s Main" % p.GetName()))
        if not nxt or not p.SetCurrentTimeline(nxt):
            fail("Couldn't move off the open timeline, so nothing was deleted.")
    elif not others and not cur:
        pass
    done = [t.GetName() for t in targets]
    copies = set()      # hook copies the deleted builds played: gone with them once nothing else uses them (E2E part 2)
    for t in targets:
        for k in range(1, t.GetTrackCount("video") + 1):
            copies |= hook_copy_names(t.GetItemListInTrack("video", k))
    if not mp.DeleteTimelines(targets):
        fail("Resolve wouldn't delete them.")
    drop_unused_hook_copies(p, copies - tn)
    for f in glob.glob(os.path.join(EPI, "*", "made.json")):
        m = _jload(f, [])
        k = [x for x in m if x.get("timeline") not in tn]
        if len(k) != len(m):
            json.dump(k, open(f, "w"))
    save()
    emit("clip_deleted", deleted=done, failed=missed)


def cmd_proxy_check(args):
    """Does the source clip have proxy media linked? Reports what Resolve says so a wrong guess is visible."""
    p = project()
    mp = p.GetMediaPool()
    path = args.get("file") or source_from_timeline()
    it = pool_item_for(mp, path)
    mode = p.GetSetting("perfProxyMediaMode") if hasattr(p, "GetSetting") else None
    if not it:
        emit("proxy", ok=None, reason="not in the media pool", mode=mode, props={}, file=path)
        return
    props = {k: v for k, v in (it.GetClipProperty() or {}).items() if "proxy" in str(k).lower()}
    has = any(str(v).strip() not in ("", "None", "0", "Offline", "False", "No") for k, v in props.items())
    emit("proxy", ok=has, mode=mode, props=props, file=path)



def cmd_textscan(args):
    """Find where the footage already has text, and suggest a caption height that avoids it. Uses the cached
    live-preview video (made first if needed)."""
    import flow_textscan
    key = args.get("key")
    p = project()
    t = plan_timeline(p, key) if key else p.GetCurrentTimeline()
    if not t:
        fail("Can't find the timeline to scan.")
    key = key or tl_key(p, t)
    src = os.path.join(CACHE, key, "pv_src.mp4")
    if not os.path.exists(src) or os.path.getsize(src) < 1000:
        cmd_pvsource({"key": key})   # makes the video (its own event is superseded by ours below)
    if not os.path.exists(src):
        fail("No preview video to scan. Try Load preview first.")
    w, h, n = 90, 160, 8
    dur = (t.GetEndFrame() - t.GetStartFrame()) / float(fps_of(t) or 25)
    if dur <= 0:
        fail("The preview video looks empty.")
    frames = []
    for i in range(n):
        ts = dur * (i + 0.5) / n
        r = subprocess.run([FFMPEG, "-v", "error", "-ss", "%.3f" % ts, "-i", src, "-frames:v", "1", "-vf",
                            "scale=%d:%d,format=gray" % (w, h), "-f", "rawvideo", "-"], capture_output=True)
        if len(r.stdout) == w * h:
            frames.append(r.stdout)
    if len(frames) < 3:
        fail("Couldn't read frames from the preview video.")
    res = flow_textscan.analyze(frames, w, h, default=FLOW_Y["FLOW Viral White"])
    emit("textscan", key=key, **res)


HOOK_PICK_MAX = HOOK_MAX_WORDS + 3     # most words an animated hook can carry and still be read


def suggest_hooks(words, fps, cat, limit=4, ctx=None):
    """Rank the hook styles for the words someone selected. words = [[text, startFrame, endFrame], ...].
    The fit is the score of the best split of the words across the style's layers (split_hook_words: punch layers get
    one strong word, lines break at punctuation, never end on 'the/to/your', each line about as long as the sample).
    Decor layers ($$$) keep their own text. Calls to action (Comment "text") are left out: they can't say the clip's words.
    ctx = flow_hold.context_at (plan step 5): rank by fit + predicted stayed gain (extra viewers at 3 s when the hook
    text is on screen from 0 s, flow_hold.hook_gain). A hook that isn't in the first second gains nothing and says so."""
    import flow_hold
    n = len(words)
    if not n:
        return []
    a, b = words[0][1], max(w[2] for w in words)
    span = max(1, b - a)
    fps = float(fps or 30)
    out = []
    for h in cat:
        layers = sorted(h["layers"], key=lambda l: l[0])
        texts = [(l[4] or "") for l in layers]
        need = sum(1 for t in texts if not hook_decor(t))
        if any('"text"' in t for t in texts) or not need or n < need:
            continue
        chunks, fit = split_hook_words(words, layers)
        ct = [t if hook_decor(t) else " ".join(w[0] for w in ch) for ch, t in zip(chunks, texts)]
        plen = hook_end(words, fps) - words[0][1]                # the hook ends with the picked words now
        hidden = 0.0    # it never runs over the next spoken word any more (hook_end stops there), so it hides nothing
        score = fit - 0.18 * hidden + 0.02 * (need - 2)          # same fit: the richer 3/4-line look wins
        secs = round(max(plen, span) / fps, 1)
        gain = flow_hold.hook_gain(ctx, ct, secs) if ctx else 0.0
        score += .01 * gain
        note = ("+%.0f viewers at 3 s" % gain if gain >= .5 else "") if not ctx or ctx.get("at0") else \
            "not at 0 s (it starts at %.1f s): viewers decide in the first second" % ctx["at"]
        out.append({"gain": gain, "note": note,"id": h["id"], "family": h.get("family", ""), "layers": len(layers), "texts": ct, "plen": plen,
                    "secs": round(max(plen, span) / fps, 1), "hidden": round(hidden, 1), "fit": int(round(100 * fit)),
                    "score": round(score, 3)})
    out.sort(key=lambda o: (-o["score"], o["id"]))
    pick, per = [], {}
    for o in out:                                               # a mix of looks, not four of the same family
        if per.get(o["family"], 0) < 2:
            pick.append(o)
            per[o["family"]] = per.get(o["family"], 0) + 1
        if len(pick) >= limit:
            break
    return pick


def clip_marks(key, fps=None):
    """flow_hold.curve_marks for an analysed clip (its words.json), or None."""
    import flow_hold
    try:
        d = json.load(open(os.path.join(CACHE, key or "", "words.json")))
        return flow_hold.curve_marks(d["words"], fps or d.get("fps"), d.get("start"))
    except Exception:
        return None


def clip_context(key, fps, words):
    """Where these words sit on the clip's hold curve (plan step 5), or None when the clip isn't analysed."""
    import flow_hold
    return flow_hold.context_at(clip_marks(key, fps), words) if key else None


def cmd_hook_suggest(args):
    words = [[str(w[0]), int(w[1]), int(w[2])] for w in (args.get("words") or []) if len(w) >= 3]
    if not words:
        fail("Select some words first.")
    if len(words) > HOOK_PICK_MAX:
        fail("Select up to %d words for an animated hook (you picked %d)." % (HOOK_PICK_MAX, len(words)))
    if not os.path.exists(HOOKS_CAT):
        fail("The hook library file is missing (%s). Run scripts/install.sh." % HOOKS_CAT)
    cat = json.load(open(HOOKS_CAT))
    # the engine owns the hook's time span (hook_apply uses the same function): the panel shows it, never recomputes it
    nxt = next_word_start(args["key"], words[-1][1]) if args.get("key") else None
    ctx = clip_context(args.get("key"), args.get("fps"), words)
    emit("hook_suggest", options=suggest_hooks(words, args.get("fps"), cat, ctx=ctx), n=len(words), where=ctx,
         range=[words[0][1], hook_end(words, args.get("fps"), nxt)])


# How long each kind of caption animation takes to show its text, and which word counts it suits. Estimates for
# ranking, not a quality score: a caption must be on screen long enough to animate in AND be read.
ANIM_IN = {"typewriter": ("char", .06), "letter": ("char", .045), "word": ("word", .12), "pop": ("fixed", .18),
           "slide": ("fixed", .25), "fade": ("fixed", .3), "flicker": ("fixed", .35), "tracking": ("fixed", .4)}
READ_CPS = 30.0      # characters per second when the viewer also hears the words (silent reading is ~15-17)
HOLD_S = .25         # a caption stays up a moment after its last word
LINE_CHARS = 32      # about 2 lines of ~16 characters at caption size


def _style_motion(low):
    return next((m for m in ("typewriter", "letter", "word", "pop", "slide", "fade", "flicker", "tracking") if m in low), "other")


def _word_suit(motion, n, chars):
    """How well this kind of animation suits n words (1.0 best)."""
    if motion == "pop":
        return 1.0 if n <= 3 else .85 if n <= 5 else .7
    if motion == "word":
        return 1.0 if 3 <= n <= 6 else .8 if n < 3 else .85
    if motion in ("letter", "typewriter"):
        return 1.0 if chars <= 20 else .75
    if motion in ("flicker", "tracking"):
        return .95 if n <= 3 else .8
    return .95


def suggest_caption_styles(words, fps, styles, current="", limit=4, ctx=None):
    """Rank the installed caption styles for exactly these words: time needed (animate in + read) against the time
    they're said, length on screen, and the word count each kind of animation suits. An estimate, not a quality score."""
    if not words:
        return []
    out = rank_caption_styles(words, fps, styles, current, ctx)
    n = len(words)
    said = max(0.01, (max(int(w[2]) for w in words) - int(words[0][1])) / float(fps or 30))
    return _pick_suggestions(out, n, said, limit)   # where it sits (ctx.why) is shown once, from effect_suggest.where


FAST_MOTION = ("word", "letter", "typewriter")      # word-by-word reveals keep a slow stretch moving


def _punchy(low):
    """A style that hits: pops / scales in, or glows."""
    return any(k in low for k in ("pop", "scale up", "punch")) or low.split(" ")[0] in ("glow", "shine")


def rank_caption_styles(words, fps, styles, current="", ctx=None):
    """Every style scored for these words, best first (no family/motion de-duplication).
    ctx = flow_hold.context_at (where the caption sits on the hold curve, plan step 5): in a slow spot or slow talk a
    word-by-word style ranks up; on the best line / punchline or a slow spot a punch style (pop / scale / glow) does."""
    text = " ".join(str(w[0]) for w in words)
    n, chars = len(words), len(text)
    said = max(0.01, (max(int(w[2]) for w in words) - int(words[0][1])) / float(fps or 30))
    have = said + HOLD_S
    family_now = (current or "").split(" ")[0]
    out = []
    for item in styles:
        name = str(item.get("name") or "")
        if not name or "no animation" in name.lower():
            continue
        low = name.lower()
        motion = _style_motion(low)
        unit, per = ANIM_IN.get(motion, ("fixed", .25))
        anim = per * (chars if unit == "char" else n if unit == "word" else 1)
        need = anim + max(.3, chars / READ_CPS)
        timing = min(1.0, have / need)
        layout = min(1.0, LINE_CHARS / max(1, chars))
        suit = _word_suit(motion, n, chars)
        fit = round(100 * timing * layout * suit)
        rebuild = bool(current and current != name and not (
            STYLE_FAMILY.get(current) and STYLE_FAMILY.get(current) == STYLE_FAMILY.get(name)))
        # near-equal fits: prefer what applies straight away (no Rebuild) and stays in the captions' own family
        score = fit + (0 if rebuild else 8) + (4 if name.startswith(family_now + " ") else 0)
        why, s0 = [], score
        if ctx:
            if (ctx.get("slow") or ctx.get("pace_low")) and motion in FAST_MOTION:
                score += 10
                why.append("word by word keeps the %s moving" % ("slow spot" if ctx.get("slow") else "slow talk"))
            if (ctx.get("punch") or ctx.get("slow")) and _punchy(low):
                score += 12
                why.append("punch style on the %s" % ("best line" if "best line" in ctx.get("why", []) else
                                                      "punchline" if ctx.get("punch") else "slow spot"))
        if timing < .9:
            why.append("needs %.1f s, said in %.1f s" % (need, said))
        if layout < .9:
            why.append("long for the screen")
        if suit < .9:
            why.append({"pop": "best for 1-3 words", "word": "best for 3-6 words", "letter": "best for short lines",
                        "typewriter": "best for short lines"}.get(motion, "better for fewer words"))
        out.append(dict(name=name, file=item.get("file"), text=text, fit=fit, score=score, rebuild=rebuild, motion=motion,
                        reason=" · ".join(why) if why else "fits: animates in and reads in time", bonus=score - s0))
    out.sort(key=lambda x: (-x["score"], x["name"]))
    return out


def _pick_suggestions(out, n, said, limit):
    chosen, families, motions = [], set(), set()
    for item in out:
        family = item["name"].split(" ")[0]
        if family not in families and item["motion"] not in motions:
            chosen.append(item)
            families.add(family)
            motions.add(item["motion"])
        if len(chosen) >= limit:
            break
    for item in out:
        if len(chosen) >= limit:
            break
        if item["name"].split(" ")[0] not in families:
            chosen.append(item)
            families.add(item["name"].split(" ")[0])
    if chosen:      # one clear pick, with the reason it won
        top = chosen[0]
        top["best"] = True
        top["why_best"] = "Best fit for %d word%s said in %.1f s (%d%%)" % (n, "" if n == 1 else "s", said, top["fit"]) + \
            ("" if top["rebuild"] else " · applies now, no Rebuild")
    return chosen


def cmd_effect_suggest(args):
    words = [[str(w[0]), int(w[1]), int(w[2])] for w in (args.get("words") or []) if len(w) >= 3]
    if not words:
        fail("Select some words first.")
    if len(words) > HOOK_PICK_MAX:
        fail("Select up to %d words." % HOOK_PICK_MAX)
    styles_file = os.path.join(TOOLS, "previews", "styles_index.json")
    styles = json.load(open(styles_file)) if os.path.exists(styles_file) else []
    if not styles:      # no preview index (never built): rank every style in the installed packs' catalog
        try:
            cat = json.load(open(os.path.join(TOOLS, "style_catalog.json")))
            styles = [{"name": n} for names in cat.values() for n in names]
        except (OSError, ValueError, AttributeError):
            styles = []
    hooks = json.load(open(HOOKS_CAT)) if os.path.exists(HOOKS_CAT) else []
    nxt = next_word_start(args["key"], words[-1][1]) if args.get("key") else None
    ctx = clip_context(args.get("key"), args.get("fps"), words)
    hk = suggest_hooks(words, args.get("fps"), hooks, ctx=ctx)
    if hk:
        hk[0]["best"] = True
        hk[0]["why_best"] = "Best hook: its %d line%s fit these words %d%%" % (hk[0]["layers"], "" if hk[0]["layers"] == 1 else "s", hk[0]["fit"])
        if hk[0].get("note"):
            hk[0]["why_best"] += " · " + hk[0]["note"]
    emit("effect_suggest", captions=suggest_caption_styles(words, args.get("fps"), styles, args.get("current_style", ""),
                                                           ctx=ctx),
         hooks=hk, n=len(words), where=ctx,
         range=[words[0][1], hook_end(words, args.get("fps"), nxt)])


# ---------------------------------------------------------------- hooks placed straight onto a timeline
HOOK_BIN = "Hooks"
HOOK_SLOT = 900      # frames between the layers stored in a hook library timeline
HOOK_HOLD = 450      # each stored layer runs this much longer than drawn, so a line can stay up until the hook ends


def _hook_bin(mp, sub=None):
    root = mp.GetRootFolder()
    top = _clips_bin(mp, HOOK_BIN)       # FLOW / Extras / Hooks
    if not sub:
        return top
    f = find_folder(top, sub) or mp.AddSubFolder(top, sub)
    if not f:
        fail("Couldn't make the '%s' bin." % sub)
    return f


def hook_meta_of(pid):
    if not os.path.exists(HOOKS_CAT):
        fail("The hook library file is missing (%s)." % HOOKS_CAT)
    found = [h for h in json.load(open(HOOKS_CAT)) if h["id"] == int(pid)]
    if not found:
        fail("Hook style #%s isn't in the hook library." % pid)
    return found[0]


def hook_lib_drt(meta, out):
    """A small timeline file holding one hook style's layers, each alone in its own slot on V1, so any one layer can
    later be dropped into a timeline as a nested clip at its own time."""
    z, seq, x = drt_seq(HOOKS_DRT)
    vt = [t for t in re.findall(r"<Sm2TiTrack DbId=.*?</Sm2TiTrack>", x, re.S) if "<Type>0</Type>" in t]
    picks = []
    for l in sorted(meta["layers"], key=lambda l: l[0]):
        tr = vt[l[2] - 1] if 0 < l[2] <= len(vt) else ""
        e = el_at(clip_elements(tr), 108000 + l[0]) or el_at(clip_elements(x), 108000 + l[0])
        if not e:
            fail("Hook style #%s is missing a layer in the hook library file." % meta["id"])
        picks.append((l, e))
    for e in clip_elements(x):
        x = x.replace(e, "", 1)
    vt = [t for t in re.findall(r"<Sm2TiTrack DbId=.*?</Sm2TiTrack>", x, re.S) if "<Type>0</Type>" in t]
    inner = "".join(clone(e, 108000 + l[0], 108000 + k * HOOK_SLOT, (l[1] - l[0]) + HOOK_HOLD) for k, (l, e) in enumerate(picks))
    t1 = vt[0]
    new = t1.replace("<Items/>", "<Items>" + inner + "</Items>", 1) if "<Items/>" in t1 else t1.replace("</Items>", inner + "</Items>", 1)
    x = x.replace(t1, new, 1)
    o = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
    for n in z.namelist():
        o.writestr(n, x if n == seq else z.read(n))
    o.close()


def hook_library(p, meta):
    """The library timeline for this hook style ('FLOW hook #13'), made once by importing a small file."""
    name = "FLOW hook #%d" % meta["id"]
    t = timeline_by_name(p, name)
    if t:
        return t
    log("Adding hook style #%d to the '%s' bin (once)…" % (meta["id"], HOOK_BIN))
    d = os.path.join(CACHE, "hooks")
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "hook_%d.drt" % meta["id"])
    hook_lib_drt(meta, f)
    cur = p.GetCurrentTimeline()
    mp = p.GetMediaPool()
    mp.SetCurrentFolder(_hook_bin(mp))
    t = mp.ImportTimelineFromFile(f, {"importSourceClips": False})
    if not t:
        fail("Resolve couldn't add hook style #%d. Nothing was changed." % meta["id"])
    t.SetName(name)
    if cur:
        p.SetCurrentTimeline(cur)
    return t


HOOK_HOLD_S, HOOK_LAST_S = 0.6, 1.0


def hook_end(words, fps, next_start=None):
    """A hook stays up only around the words picked for it: until 0.6 s after the last word, and at least 1 s after the
    last word starts (so its line can animate in). Not the preset's own length: that hid the next sentence's captions.
    It never runs into the next spoken word (that word would vanish under it): it ends when that word starts."""
    fps = fps or 30.0
    b = max(int(w[2]) for w in words)
    e = max(b + int(round(HOOK_HOLD_S * fps)), int(words[-1][1]) + int(round(HOOK_LAST_S * fps)))
    if next_start is not None:
        e = min(e, max(int(next_start), b))
    return max(e, b)


def next_word_start(key, after):
    """Start frame of the first transcript word that starts after frame `after` (the last picked word's start)."""
    try:
        W = json.load(open(os.path.join(CACHE, key, "words.json")))["words"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    nxt = [int(w[1]) for w in W if int(w[1]) > after]
    return min(nxt) if nxt else None


def hook_captions(p, t, a, b, key=None):
    """Identify owned captions, retaining words outside the hook selection. Old builds have no flow:caption markers: their
    captions are matched against the saved plan, found through the clean timeline or, if that one is gone, the clip key."""
    base = flow_base(p, t)
    legacy = {}
    track = None
    keys = [k for k in ((tl_key(p, base) if base else None), key) if k]
    for k in keys:
        path = os.path.join(CACHE, k, "plan.json")
        if os.path.exists(path):
            with open(path) as f:
                lp = json.load(f)
            legacy = {c["start"]: c for c in lp.get("captions", [])}
            hook_captions.reveal = reveal_mode(lp)
            break
    if legacy:
        for n in range(2, t.GetTrackCount("video") + 1):
            items = [it for it in t.GetItemListInTrack("video", n) or [] if it.GetClipEnabled()]
            if len(items) != len(legacy):
                continue
            if all(it.GetStart() in legacy
                   and it.GetEnd() == legacy[it.GetStart()]["end"]
                   and it.GetName() == legacy[it.GetStart()]["style"]
                   for it in items):
                track = n
                break
    def owned(it, n):
        # FLOW's own caption (flow:caption marker) is found by its place: the plan may hold a style/text change that
        # waits for Rebuild (live 2026-11-18: word-bar Glow on "George Washington." -> plan Glow Pop Up, Resolve still
        # Inverted Pop Slide, so hook #10 didn't hide it). Unmarked old titles still need the exact style + text.
        mk = any(m.get("customData") == "flow:caption" for m in (it.GetMarkers() or {}).values())
        c = legacy.get(it.GetStart()) if (n == track or mk) else None
        x = text_tool(it) if c else None
        ok = (c and x and it.GetEnd() == c["end"] and (mk or (it.GetName() == c["style"]
              and (x.GetInput("StyledText") or "").replace("\n", " ") == c["text"])))
        return (c, x) if ok else (None, None)

    found, edits = [], []
    if not legacy:
        hook_captions.reveal = "word"
    hook_captions.lost = []      # words outside the hook with no touching caption to carry them (E2E P2-4: "be?")
    for n in range(2, t.GetTrackCount("video") + 1):
        items = sorted([it for it in t.GetItemListInTrack("video", n) or [] if it.GetClipEnabled()], key=lambda i: i.GetStart())
        for i, it in enumerate(items):
            if it.GetStart() >= b or it.GetEnd() <= a:
                continue
            marked = any(m.get("customData") == "flow:caption"
                         for m in (it.GetMarkers() or {}).values())
            c, x = owned(it, n)
            if it.GetStart() >= a and it.GetEnd() <= b:
                if marked or c:
                    found.append(it)
            elif c and c.get("words"):
                if not any(w[1] < b and w[2] > a for w in c["words"]):
                    continue    # it only touches the hook by its lead-in frames: none of its words are under the hook
                # A caption can't be shortened through the API, so one that runs into the hook would show on top of it.
                # It goes; its words outside the hook move onto the touching caption before/after (else they're dropped).
                found.append(it)
                for side, keepw in ((-1, [w for w in c["words"] if w[2] <= a]),
                                    (1, [w for w in c["words"] if w[1] >= b])):
                    keep = [w[0] for w in keepw]
                    j = i + side
                    if not keep:
                        continue
                    nb = items[j] if 0 <= j < len(items) else None
                    if nb is not None and (nb.GetEnd() if side < 0 else nb.GetStart()) != (it.GetStart() if side < 0 else it.GetEnd()):
                        nb = None
                    nc, nx = owned(nb, n) if nb is not None else (None, None)
                    if not nc or nb in found:
                        hook_captions.lost.extend(keep)
                        continue
                    extra = " ".join(keep)
                    if nc["text"].isupper():
                        extra = extra.upper()
                    nw = nc.get("words") or []     # the moved words keep their own frames (word-by-word reveal)
                    edits.append((nx, nc["text"] + " " + extra if side < 0 else extra + " " + nc["text"], nb.GetStart(),
                                  nw + keepw if side < 0 else keepw + nw, nb.GetEnd() - nb.GetStart(), nw))
    return found, edits


def cmd_hook_apply(args):
    emit("hook_applied", **_hook_apply(args))


def hook_copy_name(p, tag, hook_id):
    """'GW hook 6', or 'GW hook 6 #2' when taken (a bare 'GW hook 6 2' reads like hook number 62)."""
    base, names, n, name = short_hook_name(tag, hook_id), timeline_names(p), 1, None
    name = base
    while name in names:
        n += 1
        name = "%s #%d" % (base, n)
    return name


def hook_y(args):
    """Caption height for a hook being placed: the panel's y if sent, else the clip's saved plan (Rebuild re-places)."""
    if "y" in args:
        return clamp_y(args.get("y"))
    sp = _jload(os.path.join(CACHE, args.get("key") or "", "plan.json"), {}) if args.get("key") else {}
    return clamp_y((sp or {}).get("y"))


def hook_fix_words(words, wi, text):
    """Words of a hook with word wi replaced by text (two words typed share the old word's time)."""
    nw = str(text or "").split()
    if not nw or not (0 <= wi < len(words)):
        return None
    w, a, b = words[wi][0], int(words[wi][1]), int(words[wi][2])
    d = max(1, b - a)
    parts = [[t, int(round(a + k * d / len(nw))), b if k == len(nw) - 1 else int(round(a + (k + 1) * d / len(nw)))]
             for k, t in enumerate(nw)]
    return [list(x) for x in words[:wi]] + parts + [list(x) for x in words[wi + 1:]]


def hook_fix_chunks(new_words, layers, counts, wi, added):
    """Chunks for a hook after a word fix. counts = words now on each word line (read off the placed hook), so every
    line keeps its words and its timing; the line holding word wi takes the extra words typed. Falls back to a fresh
    split when the counts don't match the words."""
    slots = [k for k, l in enumerate(layers) if not hook_decor(l[4])]
    if len(counts) != len(slots) or sum(counts) + added != len(new_words) or min(counts or [0]) < 1:
        return hook_layer_texts(new_words, layers)
    counts = list(counts)
    acc = 0
    for j, c in enumerate(counts):
        if wi < acc + c:
            counts[j] += added
            break
        acc += c
    chunks, i = [[] for _ in layers], 0
    for j, k in enumerate(slots):
        chunks[k] = new_words[i:i + counts[j]]
        i += counts[j]
    texts = [(l[4] or "") if hook_decor(l[4]) else " ".join(w[0] for w in ch) for ch, l in zip(chunks, layers)]
    return chunks, texts


def cmd_hook_edit(args):
    """Fix a word in a hook FLOW placed (double-click it on the word strip). Text only: the hook copy's lines are
    rewritten in place (the placed clips show the copy), each line keeps its words and timing, the record is saved."""
    key = args.get("key") or ""
    pf = os.path.join(CACHE, key, "plan.json")
    sp = _jload(pf, {}) or {}
    sp.setdefault("key", key)
    rec = next((h for h in sp.get("hooks", []) if h.get("id") == args.get("id")), None)
    if not rec:
        fail("That hook isn't in the saved plan any more. Reload the captions.")
    wi = int(args.get("wi", -1))
    new_words = hook_fix_words(rec.get("words") or [], wi, args.get("text"))
    if not new_words:
        fail("Type a word.")
    meta = hook_meta_of(rec["preset"])
    layers = sorted(meta["layers"], key=lambda l: l[0])
    p = project()
    cp = timeline_by_name(p, rec["id"])
    if not cp:
        fail("Can't find the hook copy %s in the project." % rec["id"])
    items = sorted(cp.GetItemListInTrack("video", 1) or [], key=lambda i: i.GetStart())
    tools = [text_tool(it) for it in items[:len(layers)]]
    if len(tools) < len(layers) or not all(tools):
        fail("Hook %s: couldn't read its lines. Nothing was changed." % rec["id"])
    word_tools = [x for x in tools if not hook_decor(x.GetInput("StyledText") or "")]
    counts = [len((x.GetInput("StyledText") or "").split()) for x in word_tools]
    chunks, texts = hook_fix_chunks(new_words, layers, counts, wi, len(new_words) - len(rec["words"]))
    want = [" ".join(w[0] for w in ch) for ch, l in zip(chunks, layers) if not hook_decor(l[4])]
    guard = freeze_guard(BUILD_TIMEOUT)
    try:
        for x, text in zip(word_tools, want):
            if (x.GetInput("StyledText") or "") == text:     # unchanged line: no Fusion edit
                continue
            x.SetInput("StyledText", text)
            if (x.GetInput("StyledText") or "") != text:      # setters return None even when they work: read back
                fail("Resolve didn't take the new hook text.")
    finally:
        stop_guard(guard)
    rec["words"] = [[str(w[0]), int(w[1]), int(w[2])] for w in new_words]
    save_plan(sp)
    sync_twin_plans(sp)
    save()
    emit("hook_edited", id=rec["id"], texts=texts, hooks=sp.get("hooks", []))


def move_placed_hooks(p, t, plan):
    """Apply / Live changed the caption height: move every hook on t with it. Built-in hooks are direct clips
    (plan.hook_lines); hooks placed by hook_apply are copies of a library timeline (rec id), edited there."""
    y = clamp_y(plan.get("y"))
    moved = 0
    if plan.get("hook_lines"):
        tools = []
        for hl in plan["hook_lines"]:
            its = [i for i in t.GetItemListInTrack("video", hl["track"]) or [] if i.GetStart() == hl["start"]]
            tools.append(text_tool(its[0]) if its else None)
        moved += move_hook_tools(tools, y) or 0
    for rec in plan.get("hooks") or []:
        if rec.get("timeline") and rec["timeline"] != t.GetName():
            continue
        cp = timeline_by_name(p, rec.get("id")) if rec.get("id") else None
        if not cp:
            continue
        items = sorted(cp.GetItemListInTrack("video", 1) or [], key=lambda i: i.GetStart())
        moved += move_hook_tools([text_tool(it) for it in items[:max(1, len(rec.get("lines") or []))]], y) or 0
    return moved


def _hook_apply(args):
    """Put an animated hook straight onto the open (captioned) timeline: each line at the moment its words are said,
    on its own top track, with the selected words written in, and the captions under it switched off. Nothing is rebuilt.
    Undo with hook_remove (Resolve's Cmd+Z doesn't undo script edits)."""
    p = project()
    t = p.GetCurrentTimeline()
    if args.get("timeline") and (not t or t.GetName() != args["timeline"]):
        tt = timeline_by_name(p, args["timeline"])
        if not tt:
            fail("Can't find the timeline %s. Build it first." % args["timeline"])
        p.SetCurrentTimeline(tt)
        t = tt
    if not t:
        fail("Open the captioned timeline first.")
    if args.get("key") and not args.get("timeline"):    # the word times belong to the analysed clip: refuse a different one
        b = flow_base(p, t) or t
        if tl_key(p, b) != args["key"] and tl_key(p, t) != args["key"]:
            fail("The timeline open in Resolve (%s) isn't the clip these words come from. Open that clip, then try again." % t.GetName())
    words = [w for w in (args.get("words") or []) if str(w[0]).strip()]
    meta = hook_meta_of(args.get("preset") or 0)
    layers = sorted(meta["layers"], key=lambda l: l[0])
    need = sum(1 for l in layers if not hook_decor(l[4]))
    if len(words) < need:
        fail("Hook style #%d has %d lines. Select at least %d words." % (meta["id"], need, need))
    chunks, texts = hook_layer_texts(words, layers)
    a, b = int(words[0][1]), int(words[-1][2])
    hend = hook_end(words, fps_of(t), next_word_start(args.get("key"), int(words[-1][1])) if args.get("key") else None)
    pf = os.path.join(CACHE, args.get("key") or "", "plan.json")
    carry = []    # captions an older hook here deleted: they stay with the new hook record so Remove can bring them back
    if args.get("key") and os.path.exists(pf):
        sp0 = _jload(pf, {}) or {}
        for h in list(sp0.get("hooks", [])):
            r = h.get("range") or [0, 0]
            if h.get("timeline") == t.GetName() and r[0] < hend and a < r[1]:
                log("Replacing hook %s (its words overlap)." % h.get("id"))
                carry += take_off_hook(p, t, h, pf)
    guard = freeze_guard(BUILD_TIMEOUT)
    try:
        lib = hook_library(p, meta)
        mp = p.GetMediaPool()
        said = re.sub(r"[^A-Za-z0-9 ']+", "", " ".join(w[0] for w in words))[:40].strip()
        sm = SHORT_CLIP.match(FLOW_SUFFIX.sub("", t.GetName()))
        name = hook_copy_name(p, sm.group(1), meta["id"]) if sm else free_name(p, "FLOW hook %d - %s" % (meta["id"], said))
        copy = lib.DuplicateTimeline(name)
        if not copy or copy.GetName() != name:
            fail("Resolve couldn't copy hook style #%d. Nothing was changed." % meta["id"])
        p.SetCurrentTimeline(t)
        mpi = copy.GetMediaPoolItem()
        if mpi:
            mp.MoveClips([mpi], _hook_bin(mp, "used"))
        items = sorted(copy.GetItemListInTrack("video", 1) or [], key=lambda i: i.GetStart())
        tools = [text_tool(it) for it in items[:len(layers)]]
        for k in range(len(layers)):
            if k >= len(tools) or not tools[k]:
                fail("Hook style #%d: couldn't write line %d. Nothing was placed." % (meta["id"], k + 1))
        if write_hook_lines(tools, layers, chunks) < need:
            fail("Hook style #%d: couldn't write all its lines. Nothing was placed." % meta["id"])
        # same height as the captions: placed copies show no Fusion tools, so move the copy's own lines first
        if move_hook_tools([text_tool(it) for it in items[:len(layers)]], hook_y(args)) is None:
            log("The hook didn't move to the caption height; it stays where its template puts it.")
        gone, edits = hook_captions(p, t, a, hend, args.get("key"))
        lost = list(getattr(hook_captions, "lost", []))
        if lost:   # a caption can't be shortened through the API: say so instead of losing the word silently
            log("Hook hides \"%s\" too (no caption right next to it to carry it). Add it to the hook text or Remove hook."
                % " ".join(lost))
        gone_at = [it.GetStart() for it in gone]
        old_texts = []
        for tool, text, st0, ws, dur, ow in edits:  # SetInput returns None even when it works: read the text back
            old_texts.append({"start": st0, "old": tool.GetInput("StyledText") or "", "new": text, "words": ow})
            tool.SetInput("StyledText", text)
            if (tool.GetInput("StyledText") or "") != text:
                fail("Resolve couldn't preserve the caption words outside the hook.")
            set_reveal(tool, caption_reveal({"start": st0}, text, dur, {"reveal": hook_captions.reveal}, words=ws))
        # hidden (switched off), not deleted: Aiman chose instant undo over a Rebuild (2026-11-17). Remove hook switches
        # them back on in a second; Resolve's Cmd+Z doesn't undo script edits
        for it in gone:
            it.SetClipEnabled(False)
        if any(it.GetClipEnabled() for it in gone):
            fail("Resolve couldn't hide the captions under the hook. Nothing was placed.")
        ratio = (fps_of(lib) or 30.0) / (fps_of(t) or 30.0)   # the library runs at its own frame rate
        first = max(a - 2, min((ch[0][1] - 2) if ch else a for ch in chunks))
        tracks = hook_tracks_for(t, len(layers), first, hend + 1)   # one place for hooks: shared tracks, not new ones
        while t.GetTrackCount("video") < tracks[-1]:
            if not t.AddTrack("video"):
                fail("Resolve couldn't add a track for the hook.")
        placed = []
        for k, l in enumerate(layers):
            st = max(a - 2, (chunks[k][0][1] - 2) if chunks[k] else a)
            sdur = max(1, min(int(round((hend - st) * ratio)), (l[1] - l[0]) + HOOK_HOLD))
            dur = int(round(sdur / ratio))
            got = mp.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": k * HOOK_SLOT, "endFrame": k * HOOK_SLOT + sdur,
                                        "trackIndex": tracks[k], "recordFrame": st, "mediaType": 1}])
            if not got:
                fail("Resolve didn't place line %d of the hook. Press Cmd+Z in Resolve to undo the rest." % (k + 1))
            placed.append({"track": tracks[k], "start": st, "end": st + dur, "text": texts[k]})
    finally:
        stop_guard(guard)
    texts_at = {str(st0): e[1] for e in edits}
    rec = {"id": name, "timeline": t.GetName(), "preset": meta["id"], "words": [[str(w[0]), int(w[1]), int(w[2])] for w in words],
           "range": [a, hend], "lines": [{"track": x["track"], "start": x["start"]} for x in placed], "off": gone_at,
           "texts": old_texts, "caps": []}
    hooks = []
    if args.get("key") and os.path.exists(pf):   # the saved plan follows the timeline, so a later Apply matches it
        try:
            sp = json.load(open(pf))
            rec["caps"] = [c for c in sp.get("captions", []) if c["start"] in gone_at]
            rec["caps"] += [c for c in carry if c["start"] not in {x["start"] for x in rec["caps"]}]
            gone_at = gone_at + [c["start"] for c in carry if c["start"] not in gone_at]
            rec["off"] = gone_at
            sp["captions"] = [dict(c, text=texts_at.get(str(c["start"]), c["text"])) for c in sp.get("captions", [])
                              if c["start"] not in gone_at]
            sp["hooks"] = [h for h in sp.get("hooks", []) if h.get("id") != name] + [rec]
            hooks = sp["hooks"]
            save_plan(sp)
            sync_twin_plans(sp)
        except (ValueError, KeyError):
            pass
    return dict(timeline=t.GetName(), preset=meta["id"], copy=name, removed=len(gone), lines=placed, range=[a, hend],
                removed_at=gone_at, texts=texts_at, hooks=hooks or [rec], words_lost=lost)


def unhook_captions(captions, rec):
    """The plan's captions with hook rec taken back off: the captions it switched off return and words it moved go
    back to their own caption (same as hook_remove does to the saved plan)."""
    old = {str(x["start"]): x["old"] for x in rec.get("texts", [])}
    caps = [dict(c, text=old.get(str(c["start"]), c["text"]).replace("\n", " ")) for c in captions]
    have = {c["start"] for c in caps}
    return sorted(caps + [c for c in rec.get("caps", []) if c["start"] not in have], key=lambda c: c["start"])


def take_off_hook(p, t, rec, pf=None):
    """Delete a hook's clips from t, switch the captions it hid back on, put moved words back, drop empty tracks at the
    top, and give the saved plan its captions again. Returns caption dicts back in the plan but not on the timeline
    (only hooks placed while FLOW deleted captions, 2026-11-17: Rebuild brings those back)."""
    hook_items, back = [], []
    for n in range(1, t.GetTrackCount("video") + 1):
        for it in t.GetItemListInTrack("video", n) or []:
            nm = it.GetName() or ""
            if rec and any(l["track"] == n and l["start"] == it.GetStart() for l in rec["lines"]) and HOOK_LIB.search(nm):
                hook_items.append(it)
            elif not rec and HOOK_LIB.search(nm):     # an older hook with no record: take its clips off
                hook_items.append(it)
            elif rec and it.GetStart() in rec.get("off", []) and not it.GetClipEnabled():
                back.append(it)                     # captions the hook hid: back on
    copies = hook_copy_names(hook_items)
    if hook_items and not t.DeleteClips(hook_items):
        fail("Resolve couldn't remove the hook clips.")
    take_off_hook.dropped = drop_unused_hook_copies(p, copies)
    for it in back:
        it.SetClipEnabled(True)
    if rec:
        for tx in rec.get("texts", []):
            for n in range(2, t.GetTrackCount("video") + 1):
                for it in t.GetItemListInTrack("video", n) or []:
                    x = text_tool(it) if it.GetStart() == tx["start"] else None
                    if x and (x.GetInput("StyledText") or "") == tx["new"]:
                        x.SetInput("StyledText", tx["old"])
                        if "words" in tx:    # its own words' reveal back (hooks placed before word-by-word have none)
                            set_reveal(x, caption_reveal({"start": tx["start"]}, tx["old"], it.GetEnd() - it.GetStart(),
                                                         (_jload(pf, {}) or {}) if pf else {}, words=tx["words"]))
    drop_top_empty_tracks(t, 1)
    back_at = {it.GetStart() for it in back}
    missing = [c for c in (rec or {}).get("caps", []) if c["start"] not in back_at]
    if pf and rec and os.path.exists(pf):
        sp = _jload(pf, {}) or {}
        sp["captions"] = unhook_captions(sp.get("captions", []), rec)
        sp["hooks"] = [h for h in sp.get("hooks", []) if h.get("id") != rec.get("id")]
        save_plan(sp)
        sync_twin_plans(sp)
    take_off_hook.last = (len(hook_items), len(back))
    return missing


def cmd_hook_remove(args):
    """Take a hook FLOW placed back off: its clips go, words it moved go back, and the saved plan gets its captions
    again. Captions the hook deleted come back on the timeline with Rebuild (inserting titles is the freeze-prone step).
    Works after a panel reload (the record lives in the saved plan)."""
    key = args.get("key") or ""
    pf = os.path.join(CACHE, key, "plan.json")
    sp = json.load(open(pf)) if os.path.exists(pf) else {}
    hooks = sp.get("hooks", [])
    if args.get("words") and not args.get("id"):   # a hook carried to a new order, not placed yet: only the plan changes
        sp["hooks"] = [h for h in hooks if h.get("timeline") or h.get("words") != args["words"]]
        if len(sp["hooks"]) < len(hooks):
            save_plan(sp)
        emit("hook_removed", timeline=None, id=None, clips=0, restored=0, captions=sp.get("captions"),
             hooks=sp.get("hooks", []), lost=None, rebuild=[])
        return
    p = project()
    rec = next((h for h in hooks if h.get("id") == args.get("id")), None) if args.get("id") else (hooks[-1] if hooks else None)
    name = args.get("timeline") or (rec or {}).get("timeline")
    t = timeline_by_name(p, name) if name else p.GetCurrentTimeline()
    if not t:
        fail("Can't find the timeline %s." % name)
    p.SetCurrentTimeline(t)
    take_off_hook.last = (0, 0)
    guard = freeze_guard(BUILD_TIMEOUT)
    try:
        if not rec and not any(HOOK_LIB.search(it.GetName() or "") for n in range(1, t.GetTrackCount("video") + 1)
                               for it in t.GetItemListInTrack("video", n) or []):
            fail("There's no FLOW hook on %s to remove." % t.GetName())
        missing = take_off_hook(p, t, rec, pf if sp else None)
    finally:
        stop_guard(guard)
    sp = _jload(pf, {}) or {} if sp else {}
    save()
    clips, restored = take_off_hook.last
    if missing:
        log("%d caption(s) the hook covered are back in the plan; press Rebuild to put them on the timeline." % len(missing))
    emit("hook_removed", timeline=t.GetName(), id=(rec or {}).get("id"), clips=clips, restored=restored,
         captions=sp.get("captions"), hooks=sp.get("hooks", []), lost=0 if rec else None,
         rebuild=[{"start": c["start"]} for c in missing])


# ---------------------------------------------------------------- smart pass in one click (Claude Code on this Mac)
CLAUDE_BIN = os.environ.get("FLOW_CLAUDE") or next((c for c in (os.path.expanduser("~/.local/bin/claude"), "/opt/homebrew/bin/claude",
                                                                   "/usr/local/bin/claude") if os.path.exists(c)), "claude")
SMART_PROMPT = """You are the editor for short-form vertical clips (Shorts / Reels / TikTok, 20-60 s).
Below is FLOW's pack for ONE video: the whole transcript with time markers (seconds in the source video), signals
(laughs, pauses, scene cuts, Most Replayed if known), FLOW's own rule-based shortlist, and WHAT AIMAN WANTS
(his standing rules, campaign rules and his past Keep/Skip/Fix reasons). Read it all, then pick the best clips.

A good clip: hooks in the first 2 seconds, makes sense on its own, has a payoff (laugh, twist, strong line), keeps
people watching to the end, and follows WHAT AIMAN WANTS. Start and end on whole sentences. Prefer fewer, better clips
(1-6). Mark boring stretches inside a clip as cuts (whole sentences only). Add a setup range only if the clip needs
earlier context to make sense. Add an order only if moving the payoff line to the front makes a stronger hook.

Reply with ONLY this JSON, nothing before or after it:
{"clips": [{"id": "S01", "start": 0.0, "end": 0.0, "title": "short hook line for the clip", "why": "setup -> twist -> payoff",
 "tags": ["funny"], "score": 9, "setup": {"start": 0.0, "end": 0.0} or null, "order": [[a, b], [c, d]] or null,
 "cuts": [[a, b]] or null, "note": "one line for Aiman, e.g. what to check"}]}
Tags to use when they fit: funny, story, hot take, reaction, Q&A, number, moment, debate, podcast insight, rebel audio.
Do not use any tools. Do not ask questions.

PACK:
"""


def _json_from(text):
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1)
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        return json.loads(t[a:b + 1])
    except ValueError:
        return None


def clean_smart(sm, duration):
    """Keep only picks that make sense: start < end inside the video, 5-180 s long. Setup/order/cuts dropped if bad."""
    out = []
    for i, c in enumerate((sm or {}).get("clips") or [], 1):
        try:
            a, b = float(c["start"]), float(c["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= a < b <= (duration or 1e9) + 1 and 5 <= b - a <= 180):
            continue
        k = {"id": "S%02d" % (len(out) + 1), "start": round(a, 2), "end": round(b, 2), "title": str(c.get("title") or "")[:120],
             "why": str(c.get("why") or "")[:400], "tags": [str(x) for x in (c.get("tags") or [])][:6],
             "score": float(c.get("score") or 9), "note": str(c.get("note") or "")[:600]}
        su = c.get("setup")
        if isinstance(su, dict):
            try:
                sa, sb = float(su["start"]), float(su["end"])
                if 0 <= sa < sb <= a + 0.5:
                    k["setup"] = {"start": round(sa, 2), "end": round(sb, 2)}
            except (KeyError, TypeError, ValueError):
                pass
        for f in ("order", "cuts"):
            v = c.get(f)
            if isinstance(v, list):
                try:
                    pr = [[round(float(x), 2), round(float(y), 2)] for x, y in v if float(x) < float(y)]
                    if pr:
                        k[f] = pr
                except (TypeError, ValueError):
                    pass
        out.append(k)
    return {"clips": out}


def cmd_smart_pass(args):
    """One click: send this video's pack to Claude (Claude Code on this Mac, using Aiman's own Claude login), get the
    picks back as smart.json. The old smart.json is kept as smart.json.bak."""
    key = args.get("key")
    d = os.path.join(EPI, key or "")
    pack = os.path.join(d, "episode.txt")
    if not key or not os.path.exists(pack):
        fail("No episode pack for this video yet. Press Analyze episode first.")
    ep = _jload(os.path.join(d, "episode.json"), {}) or {}
    if not (os.path.exists(CLAUDE_BIN) or shutil.which(CLAUDE_BIN)):
        fail("Claude Code isn't installed on this Mac (the 'claude' command). Install it once, sign in, then try again.")
    log("Claude is reading the whole video (about 1-3 minutes)…")
    prompt = SMART_PROMPT + open(pack, encoding="utf-8").read()
    try:
        r = subprocess.run([CLAUDE_BIN, "-p", "--output-format", "text"], input=prompt, capture_output=True, text=True,
                           timeout=float(args.get("timeout", 420)), cwd=d)
    except subprocess.TimeoutExpired:
        fail("Claude took too long. Try Smart pass again.")
    if r.returncode != 0:
        fail("Claude couldn't do the smart pass: %s" % ((r.stderr or r.stdout or "no answer").strip()[-300:]))
    sm = clean_smart(_json_from(r.stdout), ep.get("duration"))
    if not sm["clips"]:
        open(os.path.join(d, "smart_raw.txt"), "w", encoding="utf-8").write(r.stdout or "")
        fail("Claude's answer had no usable clips (saved as smart_raw.txt). Try Smart pass again.")
    f = os.path.join(d, "smart.json")
    if os.path.exists(f):
        shutil.copy(f, f + ".bak")
    json.dump(sm, open(f, "w"), indent=1)
    emit("smart_done", key=key, n=len(sm["clips"]))


def flow_step(analysed, smart, made):
    """Guided Find clips step, computed from disk (episode.json, smart.json, made.json), never panel memory:
    video (find clips) -> make (tag + Make timelines) -> review (Keep/Skip/Fix) -> captions (open one, Build)."""
    if not (analysed and smart):
        return "video"
    if not made:
        return "make"
    if any((m.get("status") or "review") in ("review", "fix") for m in made):
        return "review"
    return "captions"


def cmd_tl_video(args):
    """Which video is on V1 of the open timeline, and has FLOW already analysed it? (cheap: no transcription)"""
    p = project()
    t = p.GetCurrentTimeline()
    f = None
    for it in (t.GetItemListInTrack("video", 1) or []) if t else []:
        mpi = it.GetMediaPoolItem()
        x = mpi and mpi.GetClipProperty("File Path")
        if x and os.path.exists(x):
            f = x
            break
    if not f:
        emit("tl_video", timeline=t.GetName() if t else None, file=None)
        return
    key = file_key(f)
    an = os.path.exists(os.path.join(EPI, key, "episode.json"))
    sm = os.path.exists(os.path.join(EPI, key, "smart.json"))
    made = _alive_made(_jload(os.path.join(EPI, key, "made.json"), [])) if an else []
    emit("tl_video", timeline=t.GetName(), file=f, key=key, analysed=an, smart=sm, flow_step=flow_step(an, sm, made))


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mxf", ".webm", ".mts", ".m2ts", ".mpg", ".mpeg", ".wmv", ".braw", ".r3d"}


def _is_video_clip(mpi):
    """A media pool item FLOW can analyse: a real video file on disk (not a timeline, bin, audio file, still, generator,
    compound clip or offline media)."""
    try:
        path = mpi.GetClipProperty("File Path") or ""
        typ = str(mpi.GetClipProperty("Type") or "")
        if not path or not os.path.exists(path) or "Audio" == typ.strip() or "Timeline" in typ or "Still" in typ:
            return False
        return os.path.splitext(path)[1].lower() in VIDEO_EXT
    except Exception:
        return False


def _v1_file(t):
    for it in (t.GetItemListInTrack("video", 1) or []):
        mpi = it.GetMediaPoolItem()
        x = mpi and mpi.GetClipProperty("File Path")
        if x:
            return x
    return None


def cmd_tl_from_source(args):
    """Make a timeline from a source video in the media pool, so Find clips has a video on V1. Uses the clip selected in
    the media pool; with nothing selected, the only video in the open bin. Never edits anything that exists: it opens an
    older timeline made from the same file instead of making a duplicate, and otherwise creates one new timeline."""
    p = project()
    mp = p.GetMediaPool()
    try:
        sel = mp.GetSelectedClips() or []
    except Exception:
        sel = []
    vids = [c for c in sel if _is_video_clip(c)]
    if len(vids) > 1:
        fail("%d videos are selected. Select just one video in the Media Pool." % len(vids))
    src = vids[0] if vids else None
    if not src:
        if sel:
            fail("The selected item isn't a video file (timeline, bin, audio, still or offline media). Select the source video.")
        folder = mp.GetCurrentFolder()
        in_bin = [c for c in ((folder.GetClipList() if folder else None) or []) if _is_video_clip(c)]
        if len(in_bin) == 1:
            src = in_bin[0]
        elif not in_bin:
            fail("No video selected and none in this bin. Click the source video in the Media Pool first.")
        else:
            fail("Click the source video in the Media Pool first (this bin has %d videos)." % len(in_bin))
    path = src.GetClipProperty("File Path")
    base = os.path.splitext(os.path.basename(path))[0]
    for k in range(1, p.GetTimelineCount() + 1):          # a timeline of this very file exists: go back to it
        t = p.GetTimelineByIndex(k)
        nm = t.GetName()
        if (nm == base or (nm.startswith(base + " ") and nm[len(base) + 1:].isdigit())) and _v1_file(t) == path:
            make_current(p, t)
            emit("tl_from_source", timeline=nm, file=path, reused=True, note=None)
            return
    note = None
    try:        # same frame-rate rule as camp_import: Resolve locks the project rate once it has a timeline
        cfps, pfps = float(src.GetClipProperty("FPS")), float(p.GetSetting("timelineFrameRate"))
        if abs(cfps - pfps) > 0.01:
            note = "This video is %g fps but the project is %g fps. Resolve locks the project frame rate once it has a timeline." % (cfps, pfps)
    except Exception:
        pass
    name = free_name(p, base)
    t = mp.CreateTimelineFromClips(name, [src])
    if not t:
        fail("Resolve couldn't make a timeline from %s." % os.path.basename(path))
    make_current(p, t)
    cur = p.GetCurrentTimeline()
    if not cur or cur.GetName() != name or _v1_file(cur) != path:     # read back (design rule 4)
        fail("Timeline %s was made but doesn't show the video on V1. Check it in Resolve." % name)
    save()
    emit("tl_from_source", timeline=name, file=path, reused=False, note=note)


def _short_text(yt_id):
    """Download a posted Short's audio (yt-dlp) and transcribe it (whisper.cpp). Cached per id."""
    import flow_journal
    d = os.path.join(flow_journal.jdir(TOOLS), "posted")
    os.makedirs(d, exist_ok=True)
    txt = os.path.join(d, yt_id + ".txt")
    if os.path.exists(txt):
        return open(txt).read()
    exe = YTDLP if os.path.exists(YTDLP) else shutil.which("yt-dlp")
    if not exe:
        fail("yt-dlp isn't installed (brew install yt-dlp).")
    base = os.path.join(d, yt_id)
    subprocess.run([exe, "-q", "--no-warnings", "-f", "bestaudio", "-o", base + ".%(ext)s",
                    "https://www.youtube.com/shorts/" + yt_id], check=True, timeout=180)
    src = next((os.path.join(d, f) for f in os.listdir(d) if f.startswith(yt_id + ".") and not f.endswith((".txt", ".wav", ".json"))), None)
    if not src:
        fail("Couldn't download the Short %s." % yt_id)
    wav = base + ".wav"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", src, "-ar", "16000", "-ac", "1", wav], check=True)
    subprocess.run([WHISPER, "-m", WMODEL, "-f", wav, "-l", "en", "-ojf", "-of", base], capture_output=True, check=True,
                   timeout=600)
    text = " ".join(x.get("text", "") for x in json.load(open(base + ".json", encoding="utf-8", errors="replace"))
                    .get("transcription", []))
    open(txt, "w").write(text)
    for f in (src, wav):
        try:
            os.remove(f)
        except OSError:
            pass
    return text


def cmd_journal_match(args):
    """Match posted Shorts to FLOW clips by what is said. args: {ids: [...]} or {id, confirm: "clip:<key>"}."""
    import flow_journal as J
    if args.get("confirm"):
        idx = J._load_index(J.jdir(TOOLS))
        old = idx["posted"].get(args["id"]) or {}
        ranked = [m for m in [old.get("match")] + (old.get("others") or []) if m]
        pick = [m for m in ranked if m["id"] == args["confirm"]] or [dict(id=args["confirm"], score=None, a=None, b=None)]
        rec = J.save_posted(TOOLS, args["id"], pick + [m for m in ranked if m["id"] != args["confirm"]], "confirmed")
        emit("journal_match", id=args["id"], how="confirmed", match=rec["match"])
        return
    cands = J.cache_candidates(TOOLS)
    for yt in args.get("ids") or [args.get("id")]:
        if not yt:
            continue
        log("Matching Short %s…" % yt)
        try:
            text = _short_text(yt)
        except (subprocess.SubprocessError, OSError) as e:
            emit("journal_match", id=yt, how="error", msg=str(e)[:200])
            continue
        ranked = J.match_words(text, cands)
        how = J.verdict(ranked, J._load_index(J.jdir(TOOLS)))
        rec = J.save_posted(TOOLS, yt, ranked, how, info=args.get("info", {}).get(yt) if args.get("info") else None)
        emit("journal_match", id=yt, how=how, match=rec["match"], others=rec["others"], text=text[:160])


def cmd_journal_results(args):
    """YouTube numbers for posted Shorts. args: {results: {yt_id: {views, stayed, avg_pct, avd, curve...}}}."""
    import flow_journal as J
    for yt, st in (args.get("results") or {}).items():
        emit("journal_results", id=yt, clip=J.save_results(TOOLS, yt, st))


def _refs_tools():
    import flow_refs as R
    ocr = os.path.join(TOOLS, "bin", "flow_ocr")
    return R, R.Tools(YTDLP if os.path.exists(YTDLP) else (shutil.which("yt-dlp") or YTDLP), FFMPEG, WHISPER, WMODEL,
                      ocr if os.path.exists(ocr) else None)


def cmd_refs_pull(args):
    """Reference library: {channels: ["@x", url, ...], per: 30, queries: ["podcast clips"], search_n: 20}.
    Each channel's Shorts are measured against that channel's median views (outlier). Already pulled Shorts are kept;
    their view counts are refreshed from the channel list."""
    R, T = _refs_tools()
    per = int(args.get("per") or 30)
    todo = []
    for ch in args.get("channels") or []:
        try:
            lst = R.list_channel(T, ch, per)
        except (RuntimeError, ValueError, subprocess.SubprocessError) as e:
            emit("refs_skip", channel=ch, msg=str(e)[:200])
            continue
        vs = sorted(x["views"] for x in lst if x.get("views"))
        med = vs[len(vs) // 2] if vs else None
        emit("refs_channel", channel=ch, shorts=len(lst), median=med)
        todo += [(x["id"], med) for x in lst]
    for q in args.get("queries") or []:
        for x in R.search(T, q, int(args.get("search_n") or 20)):
            todo.append((x["id"], None))
    seen, n = set(), 0
    for k, (yid, med) in enumerate(todo):
        if yid in seen:
            continue
        seen.add(yid)
        emit("progress", stage="refs", pct=round(100 * k / max(1, len(todo))))
        try:
            f = R.analyze_short(T, TOOLS, yid, med)
            n += 1
            emit("refs_short", id=yid, views=f["views"], outlier=f["outlier"], hook=f["hook_text"], first=f["first_line"])
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
            emit("refs_skip", id=yid, msg=str(e)[:200])
    emit("refs_pulled", n=n)


def cmd_refs_report(args):
    R, _ = _refs_tools()
    rep = R.report(R.load_rows(TOOLS), float(args.get("top") or .25))
    md = os.path.join(R.rdir(TOOLS), "report.md")
    os.makedirs(R.rdir(TOOLS), exist_ok=True)
    open(md, "w").write(R.report_md(rep))
    emit("refs_report", file=md, **rep)


def cmd_sounds_find(args):
    """Find sound effects and background beds reused across the reference Shorts -> FlowTools/sounds/."""
    import flow_refs as R
    import flow_sounds as SND
    fpcalc = shutil.which("fpcalc") or "/opt/homebrew/bin/fpcalc"
    d = R.rdir(TOOLS)
    ids = [k for k in sorted(os.listdir(d)) if os.path.exists(os.path.join(d, k, "low.mp4"))] if os.path.isdir(d) else []
    hits, beds = [], []
    for n, k in enumerate(ids):
        emit("progress", stage="sounds", pct=round(100 * n / max(1, len(ids))))
        try:
            meta = json.load(open(os.path.join(d, k, "meta.json")))
            bg = SND.separate(sys.executable, os.path.join(d, k, "low.mp4"), os.path.join(d, k))
            got = SND.short_sounds(bg, k, meta.get("channel") or "", fpcalc)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
            emit("sounds_skip", id=k, msg=str(e)[:200])
            continue
        hits += got["hits"]
        if got["bed"] and got["bed"]["fp"]:
            beds.append(got["bed"])
    sg = SND.cluster(hits, SND.same_sfx)
    bg_ = SND.cluster(beds, lambda x, y: SND.fp_match(x["fp"], y["fp"]) >= SND.BED_SIM)
    idx = SND.export(TOOLS, sg, bg_)
    emit("sounds_found", shorts=len(ids), hits=len(hits), sfx=len(idx["sfx"]), beds=len(idx["beds"]),
         folder=SND.sdir(TOOLS), top=[dict(file=x["file"], uses=x["uses"]) for x in idx["sfx"][:8] + idx["beds"][:4]])


COMMANDS = {"source_done": cmd_source_done, "sounds_find": cmd_sounds_find, "refs_pull": cmd_refs_pull, "refs_report": cmd_refs_report, "journal_match": cmd_journal_match, "journal_results": cmd_journal_results, "sync_check": cmd_sync_check, "tl_from_source": cmd_tl_from_source, "tl_video": cmd_tl_video, "smart_pass": cmd_smart_pass, "effect_suggest": cmd_effect_suggest, "hook_suggest": cmd_hook_suggest, "hook_apply": cmd_hook_apply, "hook_remove": cmd_hook_remove, "hook_edit": cmd_hook_edit, "episode": cmd_episode, "episode_load": cmd_episode_load, "episode_info": cmd_episode_info, "clip_preview": cmd_clip_preview, "clips_make": cmd_clips_make, "clip_review": cmd_clip_review, "keep": cmd_keep, "autocap_next": cmd_autocap_next, "rename_family": cmd_rename_family, "rename_tag": cmd_rename_tag, "proxy_check": cmd_proxy_check, "clip_open": cmd_clip_open, "clip_delete": cmd_clip_delete, "clips_shape": cmd_clips_shape, "shape_now": cmd_shape_now, "clips_post": cmd_clips_post, "textscan": cmd_textscan, "pvsource": cmd_pvsource, "mtranscribe": cmd_mtranscribe, "moments": cmd_moments, "status": cmd_status, "analyze": cmd_analyze, "plan": cmd_plan, "build": cmd_build, "apply": cmd_apply, "preview": cmd_preview, "story": cmd_story, "story_apply": cmd_story_apply, "export_info": cmd_export_info, "tighten": cmd_tighten, "reorder": cmd_reorder, "watermark": cmd_watermark, "preflight": cmd_preflight, "selftest": cmd_selftest, "camp_import": cmd_camp_import, "export": cmd_export, "scratch": cmd_scratch}

OFFLINE = {"selftest", "mtranscribe", "moments", "story", "journal_match", "journal_results", "refs_pull", "refs_report", "sounds_find"}   # never touch Resolve: no call watcher

def hard_exit(code):
    """Leave without Python's teardown. Resolve's fusionscript keeps a network thread that can still dispatch a packet
    while the interpreter frees objects, and then segfaults in RemoteApp::FindLocalObject (crash report 2026-11-16
    04:55, a macOS "Python quit unexpectedly" popup). So: flush, run the atexit cleanup ourselves, then os._exit."""
    import atexit
    for f in (sys.stdout, sys.stderr):
        try:
            f.flush()
        except Exception:
            pass
    try:
        atexit._run_exitfuncs()
    except Exception:
        pass
    os._exit(code)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    arg = {}
    if len(sys.argv) > 2:
        a = sys.argv[2]
        arg = json.load(open(a)) if os.path.exists(a) else json.loads(a)
    try:
        if cmd not in COMMANDS:
            fail("Unknown command '%s'. The panel and the engine are different versions: run scripts/install.sh." % cmd)
        if cmd != "status" and not os.path.isdir(TOOLS):
            fail("The FLOW folder isn't there (%s). Is the SSD connected?" % TOOLS)
        check_disk(cmd)
        archive_dead_artifacts()
        if cmd not in OFFLINE:
            resolve_lock(cmd)
        try:   # a segfault inside Resolve's scripting library kills us with no traceback: faulthandler writes one
            import faulthandler
            os.makedirs(FREEZES, exist_ok=True)
            _fault = open(os.path.join(FREEZES, "fault_%d.log" % os.getpid()), "w")
            faulthandler.enable(file=_fault)
        except OSError:
            pass
        _watch = call_watch(cmd) if cmd not in OFFLINE else None
        _began = time.time()
        try:   # clip journal: one line per changing command, written however the command ends
            import atexit
            import flow_journal
            atexit.register(lambda: flow_journal.record(TOOLS, cmd, arg, _events, time.time() - _began,
                                                        ok=not any(e.get("type") == "error" for e in _events)))
        except Exception:
            pass
        COMMANDS[cmd](arg)
    except SystemExit as e:
        hard_exit(e.code if isinstance(e.code, int) else (0 if e.code is None else 1))
    except Exception as e:
        import traceback
        tr = traceback.format_exc()
        d = dump_crash(tr, sys.argv[2] if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else None)
        msg = str(e) if type(e) in (RuntimeError, ValueError) and str(e) else "FLOW bug: %s: %s" % (type(e).__name__, e)
        gone = cmd not in OFFLINE and not resolve_alive()
        if gone:    # Resolve died under us: the Python error is only a symptom
            rep = crash_report(locals().get("_began", time.time()) - 60)
            msg = ("Resolve quit or crashed during %s. Open Resolve again, then try again. Your original timeline is "
                   "not changed." % cmd.replace("_", " ")) + (" (Resolve's crash report: %s)" % rep if rep else "")
        bug("resolve_gone" if gone else "crash", msg, dir=d, error=str(e)[:300])
        emit("error", msg=msg + (" (Details saved: %s)" % d if d else ""), trace=tr[-1500:], crash_dir=d,
             resolve_gone=gone)
        hard_exit(1)
    hard_exit(0)
