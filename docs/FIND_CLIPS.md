# Find clips (first pane of the panel)

Goal (Aiman, 2026-11-13): the main job is finding the interesting moments in a long video and making the cuts or
rearrangements. Captions come second. The panel opens on **Find clips**.

## Flow
1. **Analyze episode** (`episode` command): whisper.cpp transcript (saved), loudness, rule-based shortlist (`flow_moments`),
   then `flow_signals`: laughs/applause (loud with no words), pauses, low-confidence words, scene cuts, speaker turns
   (only if whisper ran tinydiarize), tags per clip (hot take, Q&A, story, funny, number, debate, reaction), and
   context flags (clip leans on something said earlier -> likely setup, with high/medium/unclear confidence).
   Contact sheets (5 frames per clip) go to `FlowTools/episodes/<key>/sheets/`. Optional: YouTube link via yt-dlp
   (title, chapters, Most Replayed) and a hand-typed title/keywords.
2. **Smart pass (Claude, in chat):** Aiman says "smart pass". Claude reads `FlowTools/episodes/<key>/episode.txt`
   (whole transcript with markers + shortlist) and the contact sheets, then writes `episodes/<key>/smart.json`.
   Aiman presses "Load smart picks". Not for sale as-is: later an optional API-key version could do the same.
3. **Make timelines** (`clips_make`): one timeline per clip and variant, in the media pool bin `FLOW clips / To review`.
   Variants: A as spoken (dead air cut with `flow_tighten`), B with context (setup first), C reordered (needs `order`
   from the smart pass). They reference the media pool clip, so they use its proxies; nothing is rendered.
4. **Review** (`clip_review`): Keep / Skip / Fix moves the timeline to its bin (nothing deleted) and logs to
   `FlowTools/data/reference/notes/clip_reviews.jsonl`. `flow_episode.review_bias` turns the log into a small score
   adjustment per tag/why-chip (needs 3+ reviews of a chip).
5. **Proxy check** (`proxy_check`): reports whether the source has proxy media. Resolve scripting cannot generate
   proxies (only `LinkProxyMedia`), so Aiman right-clicks > Proxy Media > Generate by hand.

## smart.json (written by Claude)
```json
{"clips": [{
  "id": "S01", "start": 394.0, "end": 418.5, "title": "short hook line", "why": "setup -> twist -> payoff",
  "tags": ["story","number"], "score": 9,
  "setup": {"start": 120.0, "end": 127.5},
  "order": [[410.0, 418.5], [394.0, 409.0]],
  "note": "optional note shown under the row"}]}
```
- Times are seconds in the source video. `setup` and `order` are optional. `order` = play order of pieces (variant C).
- Smart picks are listed first, marked "smart pick".

## Not verified live yet
`clips_make`, `clip_review`, `proxy_check` (which clip-property key holds the proxy path), `clip_open` are tested only
against a fake Resolve (`tests/clips_engine_test.py`). Check on the real Resolve: the timeline frame rate vs source,
bins created, `GetClipProperty()` keys containing "proxy", scene-cut run time on a 4K HEVC file.

## Several videos (folder of short clips)
Pick more than one file and press Analyze. FLOW runs one `episode` pass per file (top 6 clips each), then merges them into one list. Clip ids get a file prefix (`F01-C01`, `F02-C01`, ...) and each row shows its file name. Make timelines calls `clips_make` once per video, and review items carry the video key. The proxy banner reads "N of M have proxies". Test: `tests/find_clips_multi_test.js`. Not yet run on real footage.

## Shape, Fill/Fit and cut room (2026-11-14)
Make timelines card has **Shape** (project default, 9:16, 4:5, 1:1, 16:9) and **Picture** (project default, Fill = crop, Fit = bars). Shape sets the new timeline's own size (`useCustomSettings` + width/height); Fill/Fit sets each clip's `Scaling` (SCALE_FILL / SCALE_FIT). If Resolve refuses, the timeline is still made and the panel shows a note. Not verified on real Resolve.
Cuts: head 0.30 s, tail 0.45 s of room, never more than half the gap to the neighbouring word (no previous/next sentence leaking in). Only dead air of 0.6 s or more is removed and each side of a cut keeps 0.22 s. Reordered and setup pieces get the same room, and pieces that run on from each other are joined so audio never repeats.

## Cuts land on sentences (2026-11-14)
- Bug fixed: whisper.cpp with `--vad` gives segment times on the real clock but word (token) times on the silence-removed clock, so words drifted earlier through the video (1-5 s in the 70 s clips). Every word-based cut was misplaced. `flow_signals.unshift_vad` puts tokens back using their segment's times; used by `wcpp_words` and the signals step. Already-cached transcripts are repaired with `scripts/fix_cached_times.py` (no re-transcribing).
- Clip edges snap to whole sentences (`flow_episode.snap`, reach 4 s) and dead-air trimming only cuts where a sentence ends (`flow_tighten.plan(at=...)`); a pause in the middle of a sentence is kept. No punctuation in a transcript: falls back to cutting any dead air.

## Names and Delete (2026-11-14)
Timelines are named `<video> <start> - <short title> - Spoken | With context | Reordered`, e.g. `Radio heart show 0m24 - What if I told you you could fire - Spoken`. Each review row has a **Delete** button (press twice: Delete, then Sure?) that runs `clip_delete`: deletes the timeline from Resolve (no undo), opens another timeline first if it was the open one (makes an empty `<project> Main` if nothing is left), and drops it from made.json. Not verified on real Resolve.

## Shape/Picture re-shape the review list (2026-11-14)
Changing **Shape** or **Picture** now re-shapes every timeline in the review list in place (`clips_shape`): same timelines, new size / Fill or Fit. "Project default" puts a timeline back on the project setting. Make timelines (new clips only) uses the same two boxes. Not verified on real Resolve.

## Pace, fades, punch-in (2026-11-14)
Make timelines card: **Pace** Relaxed / Normal / Fast (shortest silence that gets cut: 1.0 / 0.6 / 0.4 s, speech kept each side 0.30 / 0.22 / 0.12 s; still only at sentence ends). **Audio fade at cuts**: 3-frame fade in/out on each piece's audio (first fades out only, last fades in only). **Punch-in**: every 2nd, 4th... piece gets 110% zoom (zoom only, no grade). Offline tests only, not seen on real Resolve yet.

## Cutting boring parts + learning from reviews (2026-11-14)
- smart.json clips may carry `"cuts": [[a,b], ...]` (source seconds, sentence-aligned): stretches inside the clip that get taken out. Spoken and With context honour it; pieces under 1 s are dropped. Cuts are picked in the smart pass, not by a rule.
- Every episode pack now starts with **WHAT AIMAN WANTS**: standing rules (no mid-sentence cuts, only interesting parts, Mike + Rebel Audio, standalone clips), per-tag keep/skip bias, and the latest reasons typed on Skip / Fix. The smart pass reads it first, so typing a reason on every Skip / Fix is the training signal. This is a feedback loop, not model training.

## Rules per campaign (2026-11-14)
The general rules (sentence cuts, only interesting parts, standalone clips) are the same everywhere. Anything campaign-specific goes in `<Campaigns>/<Name>/rules.md` (one rule per line); the pack picks it up from the video's folder, so a new campaign needs only its own rules.md. Reviews are logged with the campaign name. The Mike Majlak x Rebel Audio rules.md is in its folder. smart.json `cuts` were added to the 14 Mike videos' picks (backups: smart.json.bak).

## FLOW learns the cuts (2026-11-14)
`engine/flow_learn.py` (stdlib only). Make timelines now: (1) detects the video type (street / conversation / monologue) from speaker turns, question share, sentence length; (2) uses cuts chosen by hand in smart.json if there are any, otherwise (3) asks the learned model for cuts: each sentence is scored "boring?" from length, fillers, ack words ("yeah", "okay"), closers ("thank you", "good meeting you"), repeats of the previous sentence, questions, pauses, position, plus the video type. The hook (first sentence) and any sentence containing a capitalised name from the campaign's rules.md are never cut; at most 45% of a clip is cut.
Training data, retrained on every Make: all smart.json cuts (clips with none count as "nothing boring"), cuts on clips marked Keep (auto-cut ones), and the Skip/Fix reasons ("boring, drags" lowers the threshold, "cut off, choppy" raises it; 0.40-0.85, start 0.60). Model saved in FlowTools/data/model/cut_model.json. Checkbox "Cut boring parts (FLOW learns this)" on the Make card.
`scripts/learn_eval.py`: leave-one-video-out check on the 13 videos with transcripts. Threshold 0.60: precision 0.81, recall 0.24 (careful, misses most). 0.50: precision 0.53, recall 0.45. Default stays 0.60 so it rarely cuts something good. It will improve as Keep / Skip / Fix reasons come in; more campaigns = more data.

## Safer defaults, protected beats, rules and post text (2026-11-14)
- **Boring parts** dropdown on the Make card: **Suggest (red markers)** is the default. The cut is not applied; FLOW adds red `Cut?` markers (and yellow `Filler` markers on um/uh) on the timeline so you can look and delete what you agree with. **Cut them** applies the cuts (and only those clips count as "cuts accepted" when you mark Keep). **Leave alone** does nothing. Markers carry `customData` `flow:cut` / `flow:filler`. Marker position is frames from the timeline start; if Resolve refuses, it retries from the timeline start frame. Not seen on real Resolve yet.
- **Audio fade** and **Punch-in** are off by default. Fades are 1 frame (Resolve only does whole frames, about 35 ms). Punch-in alternates 110% on real jump cuts only; a scene change in the removed stretch resets it.
- **Protected beats** (always on): laughs are never cut and a laugh right after a line stays in; a pause of 2 s or more is shortened to a 0.7 s beat, never removed; the last piece gets a 0.8 s closing breath. Reorder now uses the same cuts as the other versions.
- **No punctuation:** when a transcript has none, sentence ends are placed after pauses of 0.5 s or more (`ensure_punct`), so cuts and the cut model work on those videos too.
- **Cut threshold** is now picked from out-of-fold scores (each video scored by a model that never saw it): the lowest threshold whose precision is at least 0.75 with at least 8 predicted cuts, else 0.60. Re-done only when the training data changes. Your Skip/Fix reasons still nudge it.
- **rules.md** now has checkable keys (see `engine/flow_rules.py`): `hashtags:`, `mentions:`, `description:`, `disclosure:`, `duration: 15-60`, `logo: yes`. Any other line is a note for the smart pass. **Post text + check** on the Make card writes `<campaign>/Posts/<timeline>.txt` and lists what the brief would reject (blocking: missing tag / mention / description, disclosure not near the top, duration outside the window; heads-up: more than 5 hashtags, logo reminder). Nothing campaign-specific is in the code.
- **whisper.cpp**: 1.9.5 is installed and the VAD token drift still happened on it, so `unshift_vad` stays as a real fix, not a fallback (the research note said upstream fixed it in 1.9.2; it did not on this machine).
- Not done on purpose: skipping no-speech videos, face-aware reframing.
