"""A build right after a preview render waits for Resolve to settle (two freezes on 2026-11-16 started seconds after a
render); with no recent render it doesn't wait at all."""
import os, sys, tempfile, time
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
os.environ["FLOW_SETTLE_S"] = "0.6"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import io, contextlib
import flow_engine as E
assert E.settle_after_render() == 0.0, "no render yet: no wait"
E.mark_render()
t0 = time.time()
with contextlib.redirect_stdout(io.StringIO()) as out:
    w = E.settle_after_render()
assert w > 0.3 and time.time() - t0 >= 0.3 and "settle" in out.getvalue(), (w, out.getvalue())
assert E.settle_after_render() == 0.0, "already settled"
print("settle after render ok")
