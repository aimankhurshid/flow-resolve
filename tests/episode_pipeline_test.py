"""cmd_episode end to end on a synthetic video (real ffmpeg, mocked whisper). Needs ffmpeg; skips without it."""
import sys, os, json, io, contextlib, tempfile, shutil, subprocess
if not shutil.which("ffmpeg"):
    print("episode pipeline skipped (no ffmpeg)"); sys.exit(0)
TOOLS = tempfile.mkdtemp(); os.environ["FLOW_TOOLS"] = TOOLS
os.environ["FLOW_FFMPEG"] = shutil.which("ffmpeg")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as fe
vid = os.path.join(TOOLS, "ep.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=40", "-f", "lavfi", "-i", "sine=frequency=300:duration=40",
                "-g", "25", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", vid], check=True)
key = fe.file_key(vid)
d = os.path.join(fe.CACHE, key); os.makedirs(d)
segs = [["So did you buy the Lamborghini?", 5, 8], ["Yeah it was a rental honestly, 40 grand a week.", 9, 14], ["Wow that is crazy.", 14.5, 16],
        ["Totally different topic here.", 25, 28], ["Anyway.", 28.5, 30]]
words = []
for t, a, b in segs:
    ws = t.split(); step = (b - a) / len(ws)
    words += [[w, round(a + i * step, 2), round(a + (i + 1) * step - 0.05, 2)] for i, w in enumerate(ws)]
json.dump({"file": vid, "duration": 40, "words": words, "segments": segs}, open(d + "/transcript.json", "w"))
json.dump([[i * 0.5, -30 if 20 <= i * 0.5 < 22 else -40] for i in range(80)], open(d + "/loud.json", "w"))
json.dump([{"start": 5.0, "end": 16.0, "dur": 11.0, "score": 7.0, "hook": "So did you buy", "last": "Wow", "why": ["numbers said out loud"], "parts": {}, "text": " ".join(s[0] for s in segs[:3])}], open(d + "/moments.json", "w"))
fe.cmd_mtranscribe = lambda a: None; fe.cmd_moments = lambda a: None
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    fe.cmd_episode({"file": vid, "info": {"title": "Test ep"}})
last = json.loads(buf.getvalue().strip().splitlines()[-1])
fails = []
def t(n, c):
    if not c: fails.append(n)
t("episode event", last["type"] == "episode" and len(last["clips"]) == 1)
c = last["clips"][0]
t("contact sheet made", c["sheet"] and os.path.getsize(c["sheet"]) > 500)
t("clip is tagged", "number" in c["tags"])
t("laugh found in the loud, wordless stretch", last["stats"]["laughs"] >= 1)
txt = open(os.path.join(TOOLS, "episodes", key, "episode.txt")).read()
t("pack has transcript, shortlist and info", "Test ep" in txt and "[00:00]" not in txt and "[0:05]" in txt and "C01" in txt and "[LAUGH/APPLAUSE" in txt)
t("episode.json saved", os.path.exists(os.path.join(TOOLS, "episodes", key, "episode.json")))
pv = io.StringIO()
with contextlib.redirect_stdout(pv):
    fe.cmd_clip_preview({"key": key, "id": "C01", "start": 5, "end": 9})
r = json.loads(pv.getvalue().strip().splitlines()[-1])
t("clip preview plays", r["type"] == "clip_preview" and os.path.getsize(r["path"]) > 1000)
print("episode pipeline ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
