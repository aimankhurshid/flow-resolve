"""Aiman 2026-11-18: captions sometimes come in a bit after the words are spoken. Check sync compares each caption's start
(on the built timeline if there is one, else the saved plan) with when its first word is heard (Whisper word time, or
the speech onset in audio.wav when it can be measured) and offers a fix that goes through the normal Rebuild path."""
import array, json, math, os, sys, tempfile, wave

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


def cap(i, s, e, words, text=None):
    return {"id": i, "text": text or " ".join(w[0] for w in words), "start": s, "end": e, "w0": words[0][1], "words": words}


caps = [cap(0, 98, 110, [["hi", 100, 110]]),                  # 2 frames early: on purpose (LEAD)
        cap(1, 116, 130, [["late", 110, 130]], "late"),        # 6 frames late
        cap(2, 130, 150, [["fine", 131, 150]]),
        cap(3, 200, 220, [["early", 230, 240]])]               # 30 frames early: flagged
r = E.sync_report(caps, 30.0)
ok(r["checked"] == 4, "all captions checked")
ok([x["id"] for x in r["late"]] == [1], "only caption 1 is late: %s" % r["late"])
ok(r["late"][0]["frames"] == 6 and r["late"][0]["word"] == 110, "late by 6 frames from the word at 110")
ok([x["id"] for x in r["early"]] == [3], "caption 3 is far too early")
ok(r["global"] is None, "no global offset when only one is late")
fx = {c["id"]: c for c in r["captions"]}
ok(fx[1]["start"] == 108, "fix: late caption starts 2 frames before its word (%s)" % fx[1]["start"])
ok(fx[0]["end"] == 108, "fix: caption before it ends where the fixed one starts, no overlap (%s)" % fx[0]["end"])
ok(fx[3]["start"] == 228 and fx[3]["end"] > fx[3]["start"], "fix: early caption moves to its word")
ok(fx[2] == caps[2], "untouched captions stay as they are")
ok(sorted(r["fixed_ids"]) == [0, 1, 3], "ids changed by the fix: %s" % r["fixed_ids"])
ok(caps[1]["start"] == 116, "the input plan isn't changed")
ok(r["msg"] and "late" in r["msg"], "engine writes the summary: %s" % r["msg"])

# real start on the timeline wins over the plan (shown = {plan start: item start})
r = E.sync_report(caps[:1], 30.0, shown={98: 105})
ok([x["id"] for x in r["late"]] == [0] and r["late"][0]["frames"] == 5 and r["source"] == "timeline", "timeline item 5 frames late")

# heard earlier than Whisper's word time (audio onset): caption on the word time is late
r = E.sync_report([cap(0, 98, 110, [["hi", 100, 110]])], 30.0, heard={100: 95})
ok(r["late"] and r["late"][0]["frames"] == 3 and r["late"][0]["word"] == 95, "speech heard at 95: 3 frames late")

# every caption late by the same amount: a global offset
many = [cap(i, 100 + 40 * i + 4, 100 + 40 * i + 30, [["w%d" % i, 100 + 40 * i, 100 + 40 * i + 30]]) for i in range(6)]
r = E.sync_report(many, 30.0)
ok(r["global"] == 4 and len(r["late"]) == 6, "all 4 frames late: global offset 4 (%s)" % r["global"])
ok("all" in r["msg"].lower(), "message says it's all of them: %s" % r["msg"])

# all on time: message says so and mentions the style's pop-in
r = E.sync_report(caps[:1] + caps[2:3], 30.0)
ok(not r["late"] and not r["early"] and not r["fixed_ids"], "nothing to fix")
ok("animation" in r["msg"], "on time: points at the style's animation: %s" % r["msg"])

# speech onset from audio.wav: silence, then speech starting at frame 12 (word time says 14)
d = tempfile.mkdtemp()
wav = os.path.join(d, "audio.wav")
sr, fps = 16000, 30.0
n = int(sr * 1.5)
smp = array.array("h", [int(8000 * math.sin(i * 0.3)) if i >= 12 * sr / fps else int(30 * math.sin(i * 0.7)) for i in range(n)])
f = wave.open(wav, "w")
f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes(smp.tobytes()); f.close()
on = E.speech_onsets(wav, 0, fps, [14])
ok(on.get(14) == 12, "onset found at frame 12: %s" % on)
ok(E.speech_onsets(wav, 0, fps, [40]) == {}, "no onset during steady speech")

# engine command, no Resolve (timeline ""), plan + words on disk
key = "k1"
cd = os.path.join(E.CACHE, key)
os.makedirs(cd)
json.dump({"key": key, "fps": 30, "start": 0, "captions": caps}, open(os.path.join(cd, "plan.json"), "w"))
json.dump({"fps": 30, "start": 0, "end": 300, "cuts": [], "words": [w for c in caps for w in c["words"]]}, open(os.path.join(cd, "words.json"), "w"))
out = []
E.emit = lambda kind, **kw: out.append(dict(kw, type=kind))
E.cmd_sync_check({"key": key, "timeline": ""})
ok(out and out[-1]["type"] == "sync_checked", "emits sync_checked: %s" % out)
ok([x["id"] for x in out[-1]["late"]] == [1] and out[-1]["captions"], "command reports the late caption with fixed captions")
ok(json.load(open(os.path.join(cd, "plan.json")))["captions"][1]["start"] == 116, "check alone never changes the saved plan")
print("ok  sync_check_test")
