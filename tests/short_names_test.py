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
print('short names ok')
