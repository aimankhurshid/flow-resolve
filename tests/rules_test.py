import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import flow_rules as R

fails = []
def t(n, c):
    if not c: fails.append(n)

txt = """hashtags: #BrandX #Promo
mentions: @brandx
description: Brand X edits your whole podcast in one click.
disclosure: #ad
duration: 15-60
logo: yes
- Host should be prominent
Keep it fun
"""
r = R.parse(txt)
t("keys are read", r["hashtags"] == ["#BrandX", "#Promo"] and r["mentions"] == ["@brandx"] and r["min_s"] == 15 and r["max_s"] == 60 and r["logo"])
t("other lines are notes for the smart pass", r["notes"] == ["Host should be prominent", "Keep it fun"] and r["structured"])
t("plain prose rules are not structured", not R.parse("- Mike featured\n- be fun")["structured"])
text = R.post_text(r)
t("disclosure comes first, tags last", text.splitlines()[0] == "#ad" and text.splitlines()[-1] == "#BrandX #Promo @brandx")
t("the generated text passes its own pre-flight", [i for i in R.preflight(r, text, 30) if i["tier"] == "block"] == [])
bad = R.preflight(r, "no tags here", 70)
msgs = " | ".join(i["msg"] for i in bad if i["tier"] == "block")
t("missing tags, description, disclosure and a long clip are blocking", "#BrandX" in msgs and "@brandx" in msgs and "Description" in msgs and "Disclosure" in msgs and "Too long" in msgs)
t("too short is blocking", any("Too short" in i["msg"] for i in R.preflight(r, text, 5)))
t("logo is a warning, not a block", any(i["tier"] == "warn" and "logo" in i["msg"] for i in R.preflight(r, text, 30)))
# E2E P2-7: clips_post warned "FLOW can't check the picture" with the watermark on V5. It reads the timeline now
t("watermark on the timeline: no logo warning", not any("logo" in i["msg"] for i in R.preflight(r, text, 30, True)))
t("no watermark on the timeline: says so", any("no watermark" in i["msg"] for i in R.preflight(r, text, 30, False)))
t("more than 5 hashtags warns", any(i["tier"] == "warn" and "hashtags" in i["msg"] for i in R.preflight({}, "#a #b #c #d #e #f")))
t("disclosure far down the text blocks", any("Disclosure" in i["msg"] for i in R.preflight(r, ("x " * 100) + " #ad " + text, 30)))
t("open duration windows", R.parse("duration: 15-")["min_s"] == 15 and R.parse("duration: 15-")["max_s"] is None and R.parse("duration: -60")["max_s"] == 60)
if fails:
    print("FAIL", fails); sys.exit(1)
print("rules ok")
