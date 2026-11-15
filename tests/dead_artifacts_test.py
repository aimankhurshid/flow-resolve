"""Dead artifacts are archived after a grace period and live or recent files stay in place."""
import errno
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
import flow_engine as E

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    names = ['beat_111', 'fault_111.log', 'beat_222', 'fault_333.log', 'fault_444.log', 'notes']
    for name in names:
        (root / name).write_text(name)
        os.utime(root / name, (100, 100))
    os.utime(root / 'fault_333.log', (980, 980))
    def alive(pid, signal):
        if pid == 111:
            raise ProcessLookupError(errno.ESRCH, 'dead')
        if pid == 444:
            raise PermissionError(errno.EPERM, 'unknown')
    with patch.object(E, 'FREEZES', str(root)), patch.object(E.os, 'kill', side_effect=alive):
        E.archive_dead_artifacts(now=1000)
        E.archive_dead_artifacts(now=1000)
    archived = list((root / 'dead_processes').iterdir())
    assert len(archived) == 2
    assert {f.read_text() for f in archived} == {'beat_111', 'fault_111.log'}
    assert all((root / name).exists() for name in names[2:])
print('dead artifacts archived safely')
