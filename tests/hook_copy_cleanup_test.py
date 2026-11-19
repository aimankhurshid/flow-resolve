"""E2E run 2026-11-19: Remove hook left its copy timeline ('E2E hook 15') in the pool, and every Rebuild left the old
build's copies behind (39 orphan 'GW hook N #k' timelines found). FLOW now deletes a hook copy once Resolve's Usage
for it is 0, after taking a hook off and after deleting an old build. Templates (FLOW hook #N) are never deleted."""
import os, sys, tempfile, warnings

os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
import flow_engine as E


def ok(c, m):
    if not c:
        print("FAIL: " + m)
        sys.exit(1)


class MPI:
    def __init__(self, name, usage):
        self.name, self.usage = name, usage

    def GetName(self):
        return self.name

    def GetClipProperty(self, k):
        return str(self.usage) if k == "Usage" else ""


class Item:
    def __init__(self, mpi, start=10, track=3):
        self.mpi, self.start, self.on = mpi, start, True

    def GetMediaPoolItem(self):
        return self.mpi

    def GetName(self):
        return self.mpi.name

    def GetStart(self):
        return self.start

    def GetClipEnabled(self):
        return self.on


class TL:
    def __init__(self, name, usage=0, tracks=None):
        self.name, self.mpi, self.tracks = name, MPI(name, usage), tracks or {}

    def GetName(self):
        return self.name

    def GetMediaPoolItem(self):
        return self.mpi

    def GetTrackCount(self, kind):
        return max(self.tracks or {0: 0}) if kind == "video" else 0

    def GetItemListInTrack(self, kind, n):
        return list(self.tracks.get(n, []))

    def DeleteClips(self, items):
        for n in self.tracks:
            self.tracks[n] = [i for i in self.tracks[n] if i not in items]
        for i in items:           # Resolve's Usage drops when the placed clip goes
            i.mpi.usage -= 1
        return True

    def DeleteTrack(self, kind, n):
        self.tracks.pop(n, None)
        return True


class Pool:
    def __init__(self, p):
        self.p = p

    def DeleteTimelines(self, ts):
        self.p.tls = [t for t in self.p.tls if t not in ts]
        return True


class Proj:
    def __init__(self, tls):
        self.tls = tls

    def GetTimelineCount(self):
        return len(self.tls)

    def GetTimelineByIndex(self, k):
        return self.tls[k - 1]

    def GetMediaPool(self):
        return Pool(self)


def names(p):
    return sorted(t.name for t in p.tls)


E.timeline_by_name = lambda p, n: next((t for t in p.tls if t.name == n), None)

# 1. only unused copies go; a used copy, a template and a non-hook timeline stay
used, orphan, tmpl = TL("GW hook 15 #4", 2), TL("GW hook 15 #5", 0), TL("FLOW hook #15", 0)
p = Proj([used, orphan, tmpl, TL("GW-01 Spoken 26s", 0)])
gone = E.drop_unused_hook_copies(p, ["GW hook 15 #4", "GW hook 15 #5", "FLOW hook #15", "GW-01 Spoken 26s"])
ok(gone == ["GW hook 15 #5"], "only the unused copy is deleted: %r" % gone)
ok(names(p) == ["FLOW hook #15", "GW hook 15 #4", "GW-01 Spoken 26s"], "left: %r" % names(p))

# 2. Remove hook: take_off_hook deletes the hook's clips, then its copy (Usage now 0)
copy = TL("E2E hook 15", 0)
l1, l2 = Item(copy.mpi, 100), Item(copy.mpi, 115)
copy.mpi.usage = 2
build = TL("E2E-01 Spoken 26s v1", 0, {1: [], 2: [], 3: [l1], 4: [l2]})
p = Proj([build, copy, TL("FLOW hook #15", 0)])
rec = {"id": "E2E hook 15", "lines": [{"track": 3, "start": 100}, {"track": 4, "start": 115}], "off": [], "texts": []}
E.take_off_hook(p, build, rec)
ok("E2E hook 15" not in names(p), "the removed hook's copy is deleted: %r" % names(p))
ok("FLOW hook #15" in names(p), "the template stays")

# 3. Rebuild: the old build's copies go when the old build is deleted; the new build's copy stays
old_copy, new_copy = TL("GW hook 2 #7", 1), TL("GW hook 2 #8", 1)
old_b = TL("GW-02 Spoken 56s v1", 0, {3: [Item(old_copy.mpi)]})
new_b = TL("GW-02 Spoken 56s v2", 0, {3: [Item(new_copy.mpi)]})


class Pool2(Pool):
    def DeleteTimelines(self, ts):
        for t in ts:              # deleting a build frees what was placed on it
            for its in t.tracks.values():
                for i in its:
                    i.mpi.usage -= 1
        return Pool.DeleteTimelines(self, ts)


p = Proj([old_b, new_b, old_copy, new_copy])
p.GetMediaPool = lambda: Pool2(p)
E.same_timeline = lambda a, b: a is b
new_b.SetName = lambda n: setattr(new_b, "name", n)
name, gone = E.replace_old_builds(p, new_b, "GW-02 Spoken 56s v2")
ok(gone == ["GW-02 Spoken 56s v1"], "old build deleted: %r" % gone)
ok("GW hook 2 #7" not in names(p) and "GW hook 2 #8" in names(p), "old copy gone, new copy kept: %r" % names(p))

# 3b. Delete a hooked build (review list / Find clips Delete): its copy goes too, a copy another build uses stays
EV = []
E.emit = lambda typ, **k: EV.append((typ, k))
E.save = lambda: None
dc, shared = TL("SL hook 15 #2", 1), TL("SL hook 9", 2)
ob = TL("SL-01 ORDX v1 v1", 0, {3: [Item(dc.mpi)], 4: [Item(shared.mpi)]})
keep_b = TL("SL-01 Spoken v1", 0, {3: [Item(shared.mpi)]})
p = Proj([ob, keep_b, dc, shared])
p.GetMediaPool = lambda: Pool2(p)
p.GetCurrentTimeline = lambda: keep_b
E.project = lambda: p
E.cmd_clip_delete({"items": ["SL-01 ORDX v1 v1"]})
ok(EV[-1][0] == "clip_deleted" and EV[-1][1]["deleted"] == ["SL-01 ORDX v1 v1"], "deleted: %r" % (EV[-1],))
ok("SL hook 15 #2" not in names(p) and "SL hook 9" in names(p), "orphan copy gone, shared copy kept: %r" % names(p))

# 4. no DeprecationWarning from clone (re.sub count passed by keyword)
with warnings.catch_warnings():
    warnings.simplefilter("error")
    out = E.clone("<Start>5</Start><Duration>9</Duration><Duration>9</Duration>", 5, 7, 3)
ok(out == "<Start>7</Start><Duration>3</Duration><Duration>9</Duration>", "clone: %r" % out)
print("hook_copy_cleanup_test OK")
