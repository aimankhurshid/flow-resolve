"""E2E 2026-11-19: story_apply put the markers on the open clean clip only; the captioned build (where the clip is
worked on) had none. Now the build of a clean clip gets them too, and a re-run replaces them on both."""
import os, sys, tempfile

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


class TL:
    def __init__(self, name, start=108000):
        self.name, self.start, self.mk = name, start, {}

    def GetName(self):
        return self.name

    def GetStartFrame(self):
        return self.start

    def DeleteMarkerByCustomData(self, tag):
        k = next((f for f, m in self.mk.items() if m[-1] == tag), None)
        if k is None:
            return False
        del self.mk[k]
        return True

    def AddMarker(self, fr, color, name, note, dur, tag):
        if fr in self.mk:
            return False
        self.mk[fr] = (color, name, tag)
        return True


clean, build, other = TL("E2E-01 Spoken 26s"), TL("E2E-01 Spoken 26s v1"), TL("Unrelated v1")
tls = {t.name: t for t in (clean, build, other)}
P = type("P", (), {"GetCurrentTimeline": lambda s: clean})()
E.project = lambda: P
E.timeline_by_name = lambda p, n: tls.get(n)
E.clip_builds = lambda p, t: ["E2E-01 Spoken 26s v1", "Unrelated v1"] if t is clean else []
E.same_timeline = lambda a, b: a is b
E.save = lambda: None
other.start = 5        # a build with another start frame is left alone
seen = []
E.emit = lambda kind, **kw: seen.append((kind, kw))
mk = [{"frame": 108004, "color": "Blue", "name": "Build", "dur": 1}, {"frame": 108004, "color": "Red", "name": "Hook", "dur": 1}]
E.cmd_story_apply({"markers": mk})
ok(len(clean.mk) == 2 and len(build.mk) == 2, "both get the markers (a clash is nudged a frame): %r %r" % (clean.mk, build.mk))
ok(not other.mk, "a timeline with another start frame is skipped")
ok(seen[-1][1]["also"] == ["E2E-01 Spoken 26s v1"] and seen[-1][1]["added"] == 2, "event names the build: %r" % (seen[-1],))
E.cmd_story_apply({"markers": mk[:1]})
ok(len(clean.mk) == 1 and len(build.mk) == 1, "a re-run replaces them on both")
print("story_markers_build_test OK")
