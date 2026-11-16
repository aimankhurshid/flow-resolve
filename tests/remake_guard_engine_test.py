"""Engine helpers for the Make timelines fail-safe: same cuts + settings = same sig; only a still-existing timeline
counts as already made. No Resolve needed."""
import os, sys, tempfile
os.environ['FLOW_TOOLS'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
import flow_engine as E

a = E.make_sig([(10, 20), (30, 40)], '9:16', 'fit', {'punch': False, 'fade': True}, 'suggest')
assert a == E.make_sig([(10, 20), (30, 40)], '9:16', 'fit', {'punch': False, 'fade': True}, 'suggest')
assert a != E.make_sig([(10, 20), (30, 41)], '9:16', 'fit', {'punch': False, 'fade': True}, 'suggest'), 'cuts count'
assert a != E.make_sig([(10, 20), (30, 40)], '16:9', 'fit', {'punch': False, 'fade': True}, 'suggest'), 'shape counts'
assert a != E.make_sig([(10, 20), (30, 40)], '9:16', 'fit', {'punch': True, 'fade': True}, 'suggest'), 'punch counts'
made = [{'id': 'C01', 'variant': 'spoken', 'timeline': 'GW-01 Spoken', 'sig': 'x'},
        {'id': 'C01', 'variant': 'spoken', 'timeline': 'GW-01 Spoken 2', 'sig': 'y'},
        {'id': 'C01', 'variant': 'context', 'timeline': 'GW-01 With context'}]
assert E.existing_make(made, {'GW-01 Spoken', 'GW-01 Spoken 2'}, 'C01', 'spoken')['timeline'] == 'GW-01 Spoken 2', 'newest'
assert E.existing_make(made, {'GW-01 Spoken'}, 'C01', 'spoken')['timeline'] == 'GW-01 Spoken', 'deleted one skipped'
assert E.existing_make(made, set(), 'C01', 'spoken') is None, 'all deleted: make it'
assert E.existing_make(made, {'GW-01 Spoken'}, 'C02', 'spoken') is None
assert E.existing_make(made, {'GW-01 With context'}, 'C01', 'context')['timeline'] == 'GW-01 With context'
print('ok  remake_guard_engine_test')
