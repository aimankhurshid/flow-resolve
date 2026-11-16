"""After a build, nothing waits for a rebuild: saved plan has no `edited` flags and the panel's draft.json is gone
(bug 2026-11-17: Rebuild 2 changes -> built -> still said Rebuild 2 changes). No Resolve needed."""
import json
import os
import sys
import tempfile

os.environ['FLOW_TOOLS'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
import flow_engine as E

for k in ('clean', 'built'):
    os.makedirs(os.path.join(E.CACHE, k), exist_ok=True)
    with open(os.path.join(E.CACHE, k, 'draft.json'), 'w') as f:
        json.dump({'key': k, 'n': 2, 'built': 'GW-01 Spoken v4', 'captions': []}, f)

plan = {'key': 'clean', 'captions': [{'start': 1, 'text': 'a', 'edited': True}, {'start': 2, 'text': 'b'},
                                     {'start': 3, 'text': 'c', 'edited': True}]}
E.built_done(plan, 'built')
assert not any('edited' in c for c in plan['captions']), plan
assert [c['text'] for c in plan['captions']] == ['a', 'b', 'c']
for k in ('clean', 'built'):
    assert not os.path.exists(os.path.join(E.CACHE, k, 'draft.json')), k
E.built_done({'key': 'missing', 'captions': []}, None)   # no folder, no draft: no error
print('ok  build_done_test')
