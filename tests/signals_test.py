import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_signals as S
fails = []
def t(n, c):
    if not c: fails.append(n)
# laughs: loud, no words
words = [["hello", 0.0, 0.4], ["there", 0.5, 0.9], ["friend", 5.0, 5.4]]
loud = [[i * 0.5, -30 if i < 8 else -20 if 8 <= i <= 11 else -45] for i in range(20)]   # loud 4.0-6.0 s
sp = S.laughs(loud, words)
t("loud stretch with no words is a laugh", len(sp) == 1 and sp[0]["start"] < 4.6)
t("speech is not a laugh", all(not (l["start"] <= 0.2 < l["end"]) for l in sp))
t("no words, no laughs", S.laughs(loud, []) == [])
# pauses
t("pause found", S.pauses([["a", 0, 1], ["b", 2.5, 3]]) == [{"at": 1.0, "len": 1.5}])
t("short gap ignored", S.pauses([["a", 0, 1], ["b", 1.2, 3]]) == [])
# word confidence
js = {"transcription": [{"tokens": [
    {"text": " Warren", "offsets": {"from": 0, "to": 400}, "p": 0.31},
    {"text": " Zeiders", "offsets": {"from": 400, "to": 900}, "p": 0.2},
    {"text": " is", "offsets": {"from": 900, "to": 1000}, "p": 0.99},
    {"text": " good", "offsets": {"from": 1000, "to": 1400}, "p": 0.95},
    {"text": ".", "offsets": {"from": 1400, "to": 1500}, "p": 0.1}]}]}
wc = S.words_conf(js)
t("low-confidence word flagged", len(wc) == 2 and wc[0][0] == "Warren")
t("punctuation not flagged", all(w[0] != "." for w in wc))
t("scene cuts parsed", S.scene_cuts("x pts_time:1.5 y\n pts_time:7.25 pts_time:1.5") == [1.5, 7.25])
t("speaker turns", S.speaker_turns({"transcription": [{"tokens": [{"text": "[SPEAKER_TURN]", "offsets": {"from": 2000, "to": 2000}}]}]}) == [2.0])
# tags
segs = [["What do you think about crypto?", 10, 13], ["Honestly I think it is a scam, 100 grand gone.", 13, 18], ["Wow.", 18, 19]]
clip = dict(start=10, end=19, text=" ".join(s[0] for s in segs), why=["hot take"], parts={})
tg = S.tags(clip, segs)
t("tags Q&A, hot take, number", {"Q&A", "hot take", "number"} <= set(tg))
t("plain clip gets a fallback tag", S.tags(dict(start=0, end=5, text="we went to the store", why=[], parts={}), [["we went to the store", 0, 5]]) == ["moment"])
# context
ep = [["So tell me about the Lamborghini you bought in Dubai?", 100, 105], ["Yeah it was a rental honestly.", 106, 109],
      ["The Lamborghini cost forty thousand dirhams a week.", 300, 304], ["That is why Dubai is insane.", 304, 307]]
c = S.context_flag(ep, 106, 109)
t("answer with question before is high confidence", c and c["conf"] == "high" and c["setup"]["start"] == 100)
c = S.context_flag(ep + [["It was crazy, that thing with the Lamborghini.", 500, 504]], 500, 504)
t("back-reference finds the Lamborghini lines", c and c["setup"] and c["setup"]["start"] in (100, 300))
t("self-contained clip has no flag", S.context_flag([["I bought a house in Texas last year.", 50, 54]], 50, 54) is None)
c = S.context_flag([["Something else.", 10, 12], ["That is insane to me.", 400, 403]], 400, 403)
t("reference with no setup is unclear, not guessed", c and c["conf"] == "unclear" and c["setup"] is None)
print("signals ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
