# HANDOFF (2026-11-12) — read this first, then AGENTS.md, STATUS.md, ARCHITECTURE.md

Owner: Aiman (Culture Clipped, YouTube Shorts clipper). 8 GB M2 MacBook Air, Resolve Studio 21, external SSD `/Volumes/AimanTB`.
He plans to sell FLOW. Everything must run inside the plugin, with free tools, on any video.

## How to work with him
- Short answers. Tables and numbered steps. One step at a time. No long explanations.
- Commit + push every change. Commit messages: casual, human, college-student voice. **No AI/Codex/Claude attribution lines.**
- Show shell commands in a visible Terminal window. Move to Bin, never hard-delete. Never delete Codex chats/history.
- Before changing any clip's grade: say so and wait for a yes.
- Never claim a Resolve feature works without a live test. Say "mock-tested only" when that's the truth.
- Caption fonts: no Helvetica.

## The main goal right now: "Find moments"
He said this is THE feature: give FLOW a long video, get the best clip moments, send one to a timeline, then run Make clip.

| Step | What | State |
|---|---|---|
| 1 | `mtranscribe`: transcribe a whole long video file (whisper.cpp + Silero VAD), cached in `FlowTools/cache/m_<key>/transcript.json` | **Done, run live.** 27 min video -> ~5 min, 6,647 words. Timings spot-checked against a second pass (within ~1 s). |
| 2 | `moments`: rule-based ranker (`engine/flow_moments.py`) -> top 15 windows with start/end/score/why/hook | **Done, run live on the FOMO video. Not validated by Aiman yet.** Offline test: `tests/moments_test.py`. |
| 3 | UI card "Find moments" + `moment_send` (make a new 9:16 timeline from the picked range, then Make clip) | **Not started.** |

### Engine usage (no Resolve needed for 1 and 2)
```
python3 engine/flow_engine.py mtranscribe '{"file": "/path/video.mp4"}'
python3 engine/flow_engine.py moments '{"file": "/path/video.mp4", "keywords": ["fake","larp"], "min_len": 12, "max_len": 60, "top": 15}'
```
Without `file`, both use the source file of the first V1 clip on the open Resolve timeline.
Events: `transcribed {key, duration, words, segments}`, `moments {key, count, moments:[{start,end,dur,score,hook,last,why,text}]}` (seconds, source time).

### Scorer weak spots: fixed 2026-11-12 (evening), offline-tested + rerun on the FOMO video
1. Loudness now compares each window with the video's own p90/p99 level and needs real dynamic range (flat audio scores 0).
2. "Fast back-and-forth" only counts when a window is 1.3x faster than the video's normal pace.
3. Cold-open trailer is detected (3+ lines of 5+ words from the first 2 min said again later) and skipped. FOMO video: trailer ends at 22.6 s.
4. Endings on a new, unanswered question are penalised.
5. Campaign keywords: auto-extracting them from a pasted brief gave junk ("focus", "footage", "seconds"), so that was dropped. Keywords stay a hand-typed list (`keywords` arg; the UI should offer a small text field).

### Still weak (not fixed)
- No speaker info, no visual signal, no LLM re-rank (research says re-rank helps most; 8 GB limits local models).
- Weights are hand-set from 14 of his Shorts + 6 viral refs. Small sample. Aiman has not reviewed the picks yet.
- Window ends can still land one line early/late; step 3 should let him nudge start/end before sending.

### Step 3 plan
1. `plugin/index.html`: new card "Find moments": [Use open timeline's video | Pick file] -> run `mtranscribe` (progress events `stage: transcribe`) -> `moments` -> list rows: time, length, hook line, why chips, Preview, **Send to timeline**.
2. Engine `moment_send {key, start, end, pad}`: import the file if needed, `CreateTimelineFromClips`/`AppendToTimeline` with `startFrame/endFrame` (source fps!), project is 1080x1920. New timeline name `"<video> M<n> v<k>"` via `versioned()`. Never touch existing timelines.
3. Then the existing Make clip flow (analyze -> story -> plan -> build) runs on that new timeline.
4. Mock test like `tests/tidy_test.js`, then live test with Aiman watching.
5. Log which moments he picks / skips to `data/reference/notes/` so weights can be tuned (the "recall" he asked for).

## What the reference data says (data/reference/)
- `analytics/`: his 14 Shorts with retention. Named people win. Stayed-to-watch >= 36% on every Short over 1,190 views. Warren clips drop off a cliff at 3-4 s -> payoff must land in the first ~4 s. Long + slow loses.
- `viral_examples/`: 6 viral Shorts broken down (fonts, layout, captions, music, SFX timing). Hook text on frame 1; 1-3 word caps captions with one coloured word, placed 50-73% down; the 3 biggest are 3:4 not 9:16.
- `sfx/`: meme SFX shortlist (don't bundle in a sold product, rights unclear).
- `fonts/`: Montserrat Black/ExtraBold, Anton, Poppins, Bebas Neue etc. (Google Fonts; check licences before bundling).
- `docs/research/viral_moment_detection_research.md`: papers/tools survey. Key point: every vendor "virality score" is unvalidated; best academic precision ~27%. So FLOW ranks a shortlist, the human picks.

## Current campaign (test material)
- FOMO x ClipFarm (Content Rewards): $2/1k views, $4 min payout (= 2,000 views), needs 40%+ Tier 1 audience (not checked yet), every caption must mention @fomo, each clip needs >= 8 continuous seconds from the focus video, no misleading hooks.
- Focus video: `/Volumes/AimanTB/Resolve_Work/Footage/FOMO/Guess The Fake Millionaire (ft. Brez).mp4` (26:58, 1920x1080, **25 fps**).
- Resolve project `MAIN_CAMPAIGN` (copy of `CLIPPING_TEMPLATE`, working folders on the SSD): 25 fps, 1080x1920, timeline "FOMO source" holds the full video.
- Top picks from the first `moments` run (source time): 6:34 (23.8 s, "100X… I think he's a LARP"), 21:43 (15.3 s), 25:07 (16.2 s, the reveal), 8:43 (34.3 s, biggest loss/win numbers), 11:29 (23.3 s). Aiman has not reviewed them.

## Audit 2026-11-12
Read `docs/AUDIT_2026-11-12.md`: 16 bugs fixed, what was verified live, what is still open.

## Not tested live yet (be honest about these)
- Tidy scratch timelines button (`MoveClips` on timelines).
- Make clip: plan, build, preview stages (step 1 was verified live).
- The plugin folder in Resolve is still r16-ish: **r17 UI + the new engine files are NOT deployed**. Check `scripts/install.sh` copies `engine/flow_moments.py` too, then run it (it backs up first).
- `/Volumes/FlowEnv` (venv disk image) was not mounted on 2026-11-12; `mtranscribe`/`moments` only need stdlib so they ran with system `python3`. The plugin spawns the venv python, and `ensure_env()` mounts the image.

## Resolve scripting quirks learned
- A timeline's frame rate is locked once it has clips. Set project `timelineFrameRate` while the project has no timelines.
- `timelinePlaybackFrameRate` can't be set from a script (do it in Project Settings by hand).
- `MediaPoolItem.ReplaceClip(path)` relinks a moved file.
- Resolve can crash on 8 GB during long script jobs; keep scripts short, close other apps.

## Backlog after Find moments
Audio crossfade at hard cuts (2-3 frames); speaker labels; caption style presets from the viral refs (3:4 frame option, title pill, coloured keyword); optional SFX/music slots (user supplies files); Samsung Log PowerGrade step.
