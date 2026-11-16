"""Build/source links survive arbitrary renames, duplicate names and later builds; no Resolve needed."""
import json
import os
import sys
import tempfile

os.environ['FLOW_TOOLS'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
import flow_engine as E


class TL:
    def __init__(self, uid, name):
        self.uid, self.name = uid, name
    def GetUniqueId(self): return self.uid
    def GetName(self): return self.name


class Project:
    def __init__(self, timelines): self.timelines = timelines
    def GetTimelineCount(self): return len(self.timelines)
    def GetTimelineByIndex(self, index): return self.timelines[index - 1]


source = TL('source-id', 'George')
build = TL('build-id', 'George FLOW v1')
wrong = TL('wrong-id', 'George')
p = Project([wrong, source, build])
os.makedirs(os.path.join(E.CACHE, 'source-key'), exist_ok=True)
os.makedirs(os.path.join(E.CACHE, 'build-key'), exist_ok=True)
# Saved build record as written at build completion.
plan = {'key': 'source-key', 'built': build.name, 'source_id': source.uid, 'built_id': build.uid}
E.save_plan(plan)
source.name = 'GW renamed source'
build.name = 'Current edit - 0m22 Mike Majlak meets George FLOW v1'
assert E.flow_base(p, build) is source, 'renamed build must find renamed source by id'
build.name = 'Any hand-chosen name'
assert E.flow_base(p, build) is source, 'link must not depend on the FLOW suffix'
assert E.flow_base(p, source) is None, 'source must not link to itself'
p.timelines.remove(source)
assert E.flow_base(p, build) is None, 'missing source must not resolve to a different timeline with the old name'
p.timelines.append(source)
# Build persistence helper must save IDs on both source and build cache entries.
E.remember_build_source(plan, source, build, 'build-key')
for key in ['source-key', 'build-key']:
    saved = json.load(open(os.path.join(E.CACHE, key, 'plan.json')))
    assert saved['source_id'] == source.uid and saved['built_id'] == build.uid
# A subsequent build replaces the source plan; the earlier build retains its own link.
E.save_plan(dict(plan, built_id='later-build', built='Later FLOW v2'))
assert E.flow_base(p, build) is source
# Legacy name-only builds continue to work with older Resolve mocks/API versions.
legacy = TL('legacy', 'Legacy FLOW v1')
clean = TL('clean', 'Legacy')
p.timelines += [legacy, clean]
assert E.flow_base(p, legacy) is clean
assert E.flow_base(p, None) is None
print('build source id ok')
