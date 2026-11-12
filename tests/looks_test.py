"""Looks and strict word count."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E
fails = []
def t(n, c):
    if not c: fails.append(n)
for k in ("viral", "viral_red", "glow", "clean"):
    t("look " + k, set(E.LOOKS[k]) >= {"Normal", "Punch", "Number", "Question", "Hook"})
W = [[w, 100 + i * 8, 106 + i * 8] for i, w in enumerate("this is a very long sentence that keeps going on".split())]
caps = E.group_words(W, [], fps=25.0, strict=True, MAXW=2, MAXC=18)
t("strict 2 words never exceeds 2", all(len(c["text"].split()) <= 2 for c in caps) and len(caps) > 0)
print("looks ok" if not fails else "FAIL " + ", ".join(fails)); sys.exit(1 if fails else 0)
