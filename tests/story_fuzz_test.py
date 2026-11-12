"""Story analysis must never crash, whatever is typed in the campaign boxes or however odd the transcript is."""
import sys, os, json, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_story as S

random.seed(5)
VOC = "I think you know the money was like never what why crazy bro he said million 100k no way wait really".split()


def words(n, fps):
    out, t = [], 108000
    for _ in range(n):
        a = t + random.choice([0, 0, 1, 2, 5, 20, 60]); b = a + random.randint(1, 14)
        out.append([random.choice(VOC) + (random.choice(".?!,") if random.random() < .18 else ""), a, b]); t = b
    return out


for trial in range(150):
    fps = random.choice([24, 25, 30, 60])
    W = words(random.choice([0, 1, 3, 8, 30, 120, 400]), fps)
    end = (W[-1][2] if W else 108000) + 5
    p = {"key": "x", "type": random.choice(["auto", "hot_take", "story", "comedy", "interview"]),
         "mode": random.choice([None, "A", "B", "C", "D", "E"]), "profile": random.choice(["balanced", "safe", "bold"]),
         "scope": random.choice(["auto", "whole"]), "weights": {},
         "campaign": random.choice([{}, {"min": "20", "max": "60", "hashtags": "#x"}, {"min": "abc"}, {"max": "30s"}, {"min": " ", "max": "-5"}]),
         "custom_hook": random.choice(["", "this is wild", "x" * 200]), "window": random.choice([0, 0, 1, 5])}
    if W and random.random() < .3:
        a, b = sorted([random.randint(108000, end), random.randint(108000, end)]); p["range"] = [a, b]
    out = S.run({"fps": fps, "start": 108000, "end": end, "cuts": [], "words": W}, p)     # must not raise
    if out.get("error"):
        continue
    json.dumps(out)
    assert out["mode"] in out["modes"]
    for m in out["modes"].values():
        for s in m["segments"]:
            assert s["b"] - s["a"] >= 2, ("empty piece in order " + m["id"], s)
print("story fuzz ok")
