"""Short names step 1: tag store + name helpers. No Resolve needed."""
import os
import sys
import tempfile

os.environ['FLOW_TOOLS'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
import flow_engine as E

# tag cleaning: 2-4 letters/digits, upper-case, junk dropped
assert E.clean_tag(' gw ') == 'GW'
assert E.clean_tag('g-w!') == 'GW'
assert E.clean_tag('g') is None and E.clean_tag('abcde') is None and E.clean_tag('') is None and E.clean_tag(None) is None

# persistence across reads; invalid tag saves nothing
assert E.get_tag('George washington.mp4') is None
assert E.set_tag('George washington.mp4', 'gw') == 'GW'
assert E.set_tag('Other.mp4', 'x') is None and E.get_tag('Other.mp4') is None
assert E.get_tag('George washington.mp4') == 'GW'

# numbering counts up per tag and never repeats; tags are independent
assert [E.next_clip_number('GW') for _ in range(3)] == [1, 2, 3]
assert E.next_clip_number('MM') == 1
assert E.next_clip_number('GW') == 4

# names
assert E.clip_short_name('GW', 1, 'Reordered') == 'GW-01 Reordered'
assert E.clip_short_name('GW', 12, 'Spoken') == 'GW-12 Spoken'
assert E.short_hook_name('GW', 6) == 'GW hook 6'
assert E.short_build_name([], 'GW-01 Reordered') == 'GW-01 Reordered v1'
assert E.short_build_name(['GW-01 Reordered v1', 'GW-01 Reordered v2'], 'GW-01 Reordered') == 'GW-01 Reordered v3'
assert E.short_build_name(['GW-01 Reordered v1'], 'GW-01 Reordered v1') == 'GW-01 Reordered v2'   # build from a build
assert E.short_build_name(['GW-02 Reordered v1'], 'GW-01 Reordered') == 'GW-01 Reordered v1'    # other clip's builds ignored

# ---- step 2: short names are recognised as builds / hooks, plain names are not
assert E.FLOW_SUFFIX.search('GW-01 Reordered v2') and E.FLOW_SUFFIX.search('George FLOW v1')
assert not E.FLOW_SUFFIX.search('Edit v2') and not E.FLOW_SUFFIX.search('GW-01 Reordered')   # clean clip / user timeline
assert E.FLOW_SUFFIX.sub('', 'GW-01 Reordered v2') == 'GW-01 Reordered'
assert E.FLOW_SUFFIX.sub('', 'George FLOW v1') == 'George'
assert E.FLOW_SUFFIX.sub('', 'Edit v2') == 'Edit v2'
assert E.HOOK_LIB.search('GW hook 6') and E.HOOK_LIB.search('FLOW hook #13') and E.HOOK_LIB.search('FLOW hook 6 - pays')
assert not E.HOOK_LIB.search('GW-01 Reordered v2') and not E.HOOK_LIB.search('Hook of the day')


class TL:
    def __init__(self, name, item=None): self.name, self.item = name, item
    def GetName(self): return self.name
    def GetMediaPoolItem(self): return self.item


class Item:
    def __init__(self): self.props = {}
    def SetClipProperty(self, k, v): self.props[k] = v
    def GetClipProperty(self, k): return self.props.get(k)


class Proj:
    def __init__(self, names): self.t = [TL(n) for n in names]
    def GetTimelineCount(self): return len(self.t)
    def GetTimelineByIndex(self, i): return self.t[i - 1]


assert E.next_name(Proj(['GW-01 Reordered', 'GW-01 Reordered v1']), 'GW-01 Reordered') == 'GW-01 Reordered v2'
assert E.next_name(Proj(['GW-01 Reordered', 'GW-01 Reordered v1']), 'GW-01 Reordered v1') == 'GW-01 Reordered v2'
assert E.next_name(Proj(['George', 'George FLOW v1']), 'George') == 'George FLOW v2'    # old style unchanged

# stable clip numbers per (source, clip id)
a = E.clip_number('vid.mp4', 'ZZ', 'c1')
b = E.clip_number('vid.mp4', 'ZZ', 'c2')
assert (a, b) == (1, 2) and E.clip_number('vid.mp4', 'ZZ', 'c1') == 1 and E.clip_number('vid.mp4', 'ZZ', 'c3') == 3

# long name kept in Notes (Comments) and read back
it = Item()
assert E.set_long_name(TL('GW-01 Reordered', it), 'George washington 0m49 - Reordered') is True
assert it.props['Comments'] == 'George washington 0m49 - Reordered'
assert E.set_long_name(TL('x', None), 'n') is False
print('short names ok')
