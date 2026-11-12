"""Find moments scorer: a clear hook+payoff window must beat filler, and picks must not overlap."""
import os, sys, tempfile
os.environ.setdefault("FLOW_TOOLS", tempfile.mkdtemp())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_moments as m

segs, t = [], 0.0
def add(txt, d):
    global t
    segs.append([txt, t, t + d]); t += d + 0.2
for _ in range(12):
    add("So yeah, we were just kind of hanging out and", 3.0)
    add("you know, talking about stuff like that.", 3.0)
good_start = t
add("How much money did you lose in one day?", 2.5)
add("I lost $400k in a single trade.", 2.5)
add("No way, that's insane.", 1.5)
add("I think nobody believes me, honestly.", 2.5)
add("Bro, what?", 1.0)
add("It was the worst day of my life.", 2.5)
add("That's crazy!", 1.2)
good_end = t
for _ in range(12):
    add("And then, um, we went back to the", 3.0)
    add("place where we started the whole thing.", 3.0)

R = m.find_moments(segs, min_len=12, max_len=60, top=5)
assert R, "no moments"
top = R[0]
assert top["start"] <= good_start + 0.01 + 6 and top["end"] >= good_end - 6, (top["start"], top["end"], good_start, good_end)
assert good_start - 0.01 <= top["start"] , "best pick should start on the hook, got %s" % top["start"]
for a in R:
    assert 12 <= a["dur"] <= 60
    for b in R:
        if a is not b:
            ov = min(a["end"], b["end"]) - max(a["start"], b["start"])
            assert ov <= 0.3 * min(a["dur"], b["dur"]) + 0.01, "overlap"
# loudness spike should raise the score
loud = [[x * 0.5, -25.0] for x in range(int(t * 2))]
s0 = m.find_moments(segs, loud=loud, top=1)[0]["score"]
for x in loud:
    if good_start <= x[0] <= good_end and int(x[0]) % 5 == 0:
        x[1] = -12.0
s1 = m.find_moments(segs, loud=loud, top=1)[0]["score"]
assert s1 > s0, (s0, s1)
print("moments scorer ok")
