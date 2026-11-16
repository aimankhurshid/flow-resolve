# flow_step: the guided Find clips step comes from disk state (engine decides, panel shows)
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_engine as E
assert E.flow_step(False, False, []) == "video"
assert E.flow_step(True, False, []) == "video"
assert E.flow_step(True, True, []) == "make"
assert E.flow_step(True, True, [{"status": "review"}]) == "review"
assert E.flow_step(True, True, [{}]) == "review"
assert E.flow_step(True, True, [{"status": "keep"}, {"status": "fix"}]) == "review"
assert E.flow_step(True, True, [{"status": "keep"}, {"status": "skip"}]) == "captions"
print("flow_step ok")
