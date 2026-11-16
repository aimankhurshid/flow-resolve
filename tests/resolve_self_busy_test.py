"""Polls don't connect while Resolve is busy on its own: right after it saves/backs up/scans templates (its log), or just
after it started. A hung poll is a 'busy' event, not a force-quit error (2026-11-17 crashes). No Resolve needed."""
import os, sys, tempfile, time, json
os.environ['FLOW_TOOLS'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
import flow_engine as E

log = os.path.join(E.TOOLS, 'ResolveDebug.txt')
now = time.time()
def ts(t): return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t)) + ',317'
def write(lines):
    with open(log, 'w') as f:
        f.write('\n'.join(lines) + '\n')

write(["0x1 | SyManager | INFO  | %s | 'GW-01 Spoken' timeline backup is created in 50 ms." % ts(now - 5)])
left = E.resolve_self_busy(log, now=now, window=20)
assert 13 <= left <= 16, left
write(["0x1 | UI | WARN  | %s | Inspector - Active tab is not part of visible tabs" % ts(now - 2)])
assert E.resolve_self_busy(log, now=now, window=20) == 0, 'other lines are not busy'
write(["0x1 | SyManager.ProjectManager | INFO  | %s | Start saving project X" % ts(now - 30)])
assert E.resolve_self_busy(log, now=now, window=20) == 0, 'old save: done'
write(["0x1 | Fusion | INFO  | %s | Template changes detected; 800 templates scanned" % ts(now - 1)])
assert E.resolve_self_busy(log, now=now, window=20) > 15, 'template scan counts'
assert E.resolve_self_busy(os.path.join(E.TOOLS, 'missing.txt'), now=now) == 0, 'no log: go ahead'

# poll reasons
E.resolve_age = lambda: 30
assert 'started 30 s ago' in E.poll_quiet_reason()
E.resolve_age = lambda: 5000
E.RESOLVE_LOG = log
orig = E.resolve_self_busy
E.resolve_self_busy = lambda *a, **k: 12.0
assert 'saving or backing up' in E.poll_quiet_reason()
E.resolve_self_busy = lambda *a, **k: 0.0
assert E.poll_quiet_reason() == ''
E.resolve_age = lambda: None
assert E.poll_quiet_reason() == '', 'ps failing never blocks'
print('ok  resolve_self_busy_test')
