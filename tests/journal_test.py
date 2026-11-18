"""Clip journal (Aiman 2026-11-18): every changing command is logged per clip, caption edits as before -> after,
read-only commands are not, exports are remembered, and a posted Short is matched to its clip by what is said
(CapCut changes the name and length, so file names can't be trusted)."""
import os, sys, json, tempfile, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import flow_journal as J

fails = []


def t(name, ok, info=""):
    if not ok:
        fails.append("%s %s" % (name, info))


T = tempfile.mkdtemp()
D = J.jdir(T)
plan = lambda caps: {"key": "k1", "captions": [{"text": c} for c in caps]}

# 1. logging + caption diffs
J.record(T, "analyze", {"force": False}, [{"type": "analyzed", "key": "k1", "timeline": "GW-02 Spoken"}], 3.2)
J.record(T, "apply", {"timeline": "GW-02 Spoken", "plan": plan(["hello there", "big money"])}, [{"type": "applied"}], 1)
J.record(T, "apply", {"timeline": "GW-02 Spoken", "plan": plan(["hello there", "BIG money", "new one"])}, [], 1)
J.record(T, "status", {}, [{"type": "status"}], .1)                       # read-only: not logged
J.record(T, "export", {"timeline": "GW-02 Spoken"}, [{"type": "exported", "path": "/x/GW-02.mp4", "size": [1080, 1920]}], 9)
L = [json.loads(x) for x in open(os.path.join(D, "k1.jsonl"))]
t("4 lines, status skipped", [x["cmd"] for x in L] == ["analyze", "apply", "apply", "export"], [x["cmd"] for x in L])
t("timeline name -> key", L[1]["cmd"] == "apply" and os.path.exists(os.path.join(D, "k1.jsonl")))
d = L[2].get("captions") or {}
t("caption diff before->after", d.get("n_changed") == 1 and d["changed"][0] == {"i": 1, "was": "big money", "now": "BIG money"}
  and d.get("added") == 1, d)
idx = json.load(open(os.path.join(D, "index.json")))
t("export remembered", idx["clips"]["k1"]["exports"][0]["path"] == "/x/GW-02.mp4", idx["clips"]["k1"])
t("plan not dumped whole", "plan" not in L[1]["args"], L[1]["args"])
t("big args shrunk", J.small(list(range(500))) == {"n": 500} and len(J.small("x" * 999)) < 210)
t("never raises", J.record("/nonexistent/\0bad", "apply", {"key": "z"}, [], 1) is None)

# 2. matching by what is said
src = "if you were going to start a podcast what would it be on who are you dressed as this is george washington " \
      "people being mad at you pays makes a lot of views bro haters are going to hate"
W = [[w, i * .4, i * .4 + .3] for i, w in enumerate(src.split())]
other = [[w, i * .4, i * .4 + .3] for i, w in enumerate("she got a brand new car from warren and cried a lot today".split())]
posted = "Who are you dressed as? This is George Washington. People being mad at you pays, makes a lot of views, bro."
r = J.match_words(posted, [("clip:gw", W), ("clip:car", other)])
t("posted Short matched", r and r[0]["id"] == "clip:gw" and r[0]["score"] > .8, r)
t("posted span = source seconds", r and 4 <= r[0]["a"] <= 6 and 12 <= r[0]["b"] <= 14, r and (r[0]["a"], r[0]["b"]))
t("sure", J.verdict(r) == "sure", r)
r2 = J.match_words(posted, [("clip:gw", W), ("clip:gw_v2", W), ("clip:car", other)])
t("copies are one family", r2[0].get("copies") == ["clip:gw_v2"] and J.verdict(r2) == "sure", r2)
cut2 = [x for x in W if x[1] > 5.5]                                        # another cut of the same moment, starts later
r3 = J.match_words(posted, [("clip:gw", W), ("clip:ctx", cut2)])
t("two cuts close -> unsure", J.verdict(list(r3)) == "unsure", r3)
t("the exported one wins", J.verdict(r3, {"clips": {"ctx": {"exports": [1]}}}) == "sure" and r3[0]["id"] == "clip:ctx", r3)
t("unrelated -> none", J.verdict(J.match_words("totally different words about cooking pasta tonight", [("clip:gw", W)])) == "none")

# 3. posted + results land in the clip's journal
rec = J.save_posted(T, "YT1", J.match_words(posted, [("clip:k1", W)]), "sure")
J.save_results(T, "YT1", {"views": 800, "stayed": 40.7})
L = [json.loads(x) for x in open(os.path.join(D, "k1.jsonl"))]
t("posted line", L[-2]["cmd"] == "posted" and L[-2]["yt"] == "YT1", L[-2])
t("results line", L[-1]["cmd"] == "results" and L[-1]["stats"]["views"] == 800, L[-1])

# 4. the engine writes the journal for a real command run (offline story)
env = dict(os.environ, FLOW_TOOLS=T)
os.makedirs(os.path.join(T, "cache"), exist_ok=True)
fx = json.load(open(os.path.join(ROOT, "tests", "fixtures", "gw02_words.json")))
a = os.path.join(T, "a.json")
json.dump({"key": "gwfx", "words_data": fx}, open(a, "w"))
subprocess.run([sys.executable, os.path.join(ROOT, "engine", "flow_engine.py"), "journal_results",
                json.dumps({"results": {"YT1": {"views": 1100}}})], env=env, capture_output=True, timeout=60)
L = [json.loads(x) for x in open(os.path.join(D, "k1.jsonl"))]
t("engine run writes results", L[-1]["cmd"] == "results" and L[-1]["stats"]["views"] == 1100, L[-1])

print("journal ok" if not fails else "FAIL\n" + "\n".join(fails)); sys.exit(1 if fails else 0)
