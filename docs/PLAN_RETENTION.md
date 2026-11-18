# Plan: score the whole clip for retention (2026-11-18)

Trigger: GW-02 Short ("People Being Mad At You PAYS") got 800 views in its first 3 h, the best of the recent Shorts.
But only 40.7% stayed to watch (normal is 45–48%) and average view was 32.3% (normal is 41–44%), about 11 s of 35 s.
So FLOW found a topic that gets pushed, but it can't see that the first second loses people or that the middle sags.
Aiman: "update the flow engine and bars and caption suggestions, based on the whole of things not some parts".

## What FLOW does now (research)
| Part | File | How it scores | Gap |
|---|---|---|---|
| Story bars (Hook, Arc, Payoff, Emotion, Specifics, Length) | `engine/flow_story.py` `score_window` (~325), panel `sBars` (index.html ~1085) | `hook` = best of the first 2 lines; `pay` = best of the last 2; `emo` = top 3 lines; `arc` = the peaks | Uses `max()` over a few lines, so one good line hides a dull rest. Nothing for second 0–1, nothing for a sag in the middle. |
| Find clips score | `engine/flow_moments.py` `score_window` (~89) | Hook = text in the first 4 s, plus body density, ending, loudness, length | Hook window is 4 s, but viewers decide in about 1 s. Body is an average, so a dead 8 s stretch doesn't count. |
| Caption style suggestions | `engine/flow_engine.py` `rank_caption_styles` (~5092) | Animate time + read time against spoken time, line length | Doesn't know where in the clip the caption sits (frame 1, a weak spot, the punchline). |
| Hook suggestions | `suggest_hooks` (~5003) | Split quality only | Doesn't check that the hook covers second 0. |
| Learning | `flow_episode.review_bias`, `flow_learn` | Your Keep/Skip/Fix only | Never sees the real YouTube numbers. |

## What the outside research says (secondary sources, no official YouTube doc)
- Stayed to watch = share who didn't swipe in the first seconds. It is the hook test.
- Avg % viewed / the curve = pacing. A steep early cliff means the start doesn't match the promise. A slow slide means pacing.
- Burned-in captions that change 2–3 times in the first 3 s are claimed to help, but that's unverified.
- No published model predicts retention for podcast clips, so FLOW's model has to be our own and learn from your results.

## Plan (each step is its own commit + tests, mock first)
1. **Whole-clip hold curve** (new `engine/flow_hold.py`, pure Python).
   - For every second of the clip, give an interest value from signals FLOW already has: new info/specifics, emotion, words per second against the video's normal pace, dead air, fillers, "he/that" with no context, laugh/loud spikes.
   - Turn it into a predicted curve, viewers left at each second (survival = product of 1 − drop).
   - Outputs: **predicted stayed %** (after 1 s), **predicted avg % viewed**, and a list of **weak spots** (from–to s, why).
   - Clip score = area under the curve, not peaks.
2. **First-second check.**
   - First word starts after 0.3 s? Starts on filler, breath, greeting, or "so/and"? No strong word or number in second 0–1? Each lowers predicted stayed %.
   - Suggests "start at X s" (the strongest line, even mid-sentence) as a cut.
3. **New bars.** Top row: **First second · Holds middle · Ending · Predicted watch %**. The old 6 bars stay as "details".
   - A small curve strip under the bars, weak spots in red, click to jump. The same score shows on Find clips rows.
4. **Middle-sag fixes.** Each weak spot offers one of three fixes, and the engine picks the best:
   - Cut it (goes to the cut suggestions / `flow_tighten`)
   - Emphasis caption: glow/size on the strongest word there
   - Zoom marker
5. **Caption + hook suggestions use the curve.**
   - Hook text must cover frame 1.
   - Faster (word-by-word) styles rank up where pace is low. Punch styles go on the punchline and on weak spots.
   - `suggest_hooks` ranks by fit + predicted stayed gain.
6. **Learn from real results.**
   - New "Results" box: paste the YouTube Studio numbers (views, stayed %, avg % viewed, avg duration) for a posted clip.
   - They're saved to `clip_results.jsonl` with that clip's curve and features.
   - From 5+ results, refit the curve weights (same out-of-fold method as `flow_learn`). The panel shows "predicted 41% / real 40.7%".
   - GW-02 is the first data point.
7. **Docs + live test.**
   - Update HANDOFF/STATUS.
   - Aiman runs the story card on GW-02 and checks that the predicted numbers and weak spots look right (3–5 clicks, one screenshot).

## Clip finding + cutting upgrades (from the GW-02 teardown, 2026-11-18)
Teardown: the driver line "People being mad at you pays" sits at about 49–52 s of the 58 s source, and the title promises it.
Average view was 11 s, so most viewers never heard it. The Spoken variant was posted. The Reordered variant (C) would have
opened on it, but C only exists when a smart pass in chat writes `order` (`flow_episode.plan_segments` ~227).

| # | Upgrade | Where | Done when |
|---|---|---|---|
| 8 | **Driver line**: find the one most quotable line in each clip (take, number, edgy, short) and score how late it comes | `flow_story` feats + new `driver_line()` | GW-02 source → driver = "people being mad at you pays", flagged "comes at 85%" |
| 9 | **Auto Reordered**: build variant C with no smart pass. Open on the driver line (teaser), then setup, then build, then a loop ending | `flow_episode.plan_segments`, reuse `flow_story` teaser/modes | C made for every clip. GW-02 C starts on the driver line, about 25 s long |
| 10 | **Cut tangents**: hold-curve weak spots + tangent phrases ("I think I made that up", "you know what I'm saying") become cut suggestions | `flow_learn.suggest_cuts` gets a hold-curve feature | GW-02 middle cuts suggested, at most 45% cut kept |
| 11 | **Loop ending**: prefer an end line that ties back to the opening line. Drop outros ("that's right, that's what he said") | `flow_story` ending + `flow_moments` ending | GW-02 ends on "publicity is good, folks" |
| 12 | **Pick the variant to post**: Make timelines shows predicted watch % for A/B/C and marks the best | `clips_make` result + Find clips rows | Panel shows "post C: 52% vs A: 33%" (made-up numbers for the test) |
| 13 | **Shorter bands**: hot take 30–60 → 20–35 s, advice 25–45 → 20–35 s | `flow_story.TYPES` | Test updated |
| 14 | **Results tied to the variant**: the step 6 Results box saves which variant was posted, so FLOW learns Spoken vs Reordered | `clip_results.jsonl` | Fit uses the variant as a feature |

Order: 1 → 2 → 8 → 9 → 3 → 10 → 11 → 12 → 4 → 5 → 13 → 6/14 → 7. One step per chat.

## Real data (14 Shorts, pulled 2026-11-18, CSV in `FlowTools/data/reference/shorts/shorts_analytics_2026-11-18.csv`)
- Warren Zeiders clips (5): flat or >100% (rewatches) for 0–3 s, then a **cliff at 4–10 s** (falls to 35–56% by 10 s), ending at 11–16%.
  So the first frame works and the line *after* the hook loses people. Step 2 must check seconds 3–10, not only second 0–1.
- Jingle Jared "meeting jelly roll" (0:41): drops to about 80% by 10 s, then **flat at about 60% to the end**. Best shape on the channel. Use it as the reference.
- Masvidal (0:33): steady slow drop, 40% at the end. Avg 73% viewed.
- "Broadway podcast" (0:44): cliff at 4–10 s down to 32%, ends at 4%. Worst shape.
- GW-02: not enough data yet (stayed 44.9% at about 1.1K views). Re-pull in 48 h.
- Fit target for `flow_hold`: these 10 curves (0/3/10/end %). Strong 3→10 s drop = the post-hook line is weak or it's setup.

## Rules kept
Engine decides, panel shows. No new dependencies. Nothing written to Resolve in steps 1–3 and 6 (read-only scoring).
Every step gets a regression test, including a GW-02 fixture: its transcript should predict a weak first second and a middle sag.

## Open questions for Aiman
- "Bars" = the Story card bars (Hook/Arc/Payoff…)? Or also the Find clips score?
- GW-02 posted length is 35 s (from YouTube), the timeline says 56 s. Which cut was posted?
