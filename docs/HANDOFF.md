# HANDOFF (2026-11-15) — read this first, then AGENTS.md, docs/STATUS.md, docs/FIND_CLIPS.md, docs/ARCHITECTURE.md


## Resume here — Antigravity on Aiman's Mac

- Aiman chose Antigravity only for all new FLOW work. Use this checkout on main. Claude and Codex chats are historical references. Keep one writer and one owner of the install and Resolve session. Read AGENTS.md, CLAUDE.md, README.md, docs/STATUS.md, docs/FIND_CLIPS.md and docs/ARCHITECTURE.md. Use medium effort, focused line ranges and the usage limits in AGENTS.md. Save a checkpoint before changes and after each milestone. Use the engine's lock and hard_exit for Resolve scripts. For live UI checks give Aiman 3–5 clicks and review one screenshot.
- Claude's **HANDOFF and FLOW Hooks review** (session f2bdf81c-7716-48e0-b769-0fbcbed069d7) merged both branches. Verified GitHub and local main at 0ce201b, installed 18 engine and 5 plugin files byte for byte. Open panel version unknown. See `git diff 9197f23 0ce201b` for the merged work. Claude reported 119 checks passed. The scratch rebuild verified reveal timing, not the real clip.
- Codex **Review flow-resolve handoff** (01a1dc2a-a067-7961-8e7c-25bb5f611508): Aiman chose the shortest S02 Spoken version and approved playback. Keep its hooks and original source safe. Select exact words → Suggest (H) for caption styles and hooks. + One caption (M) groups words, with restore and pending feedback. Fit is estimated. See plugin/index.html (wsOp, wsUnGroup), engine/flow_engine.py (cmd_effect_suggest), tests/word_edit_test.js and tests/captions_test.py. The initial grouping tests were offline. For the later E2E work see Codex chat 01a1f222-0f31-7a01-ae4d-ffdc7df326b2 and docs/E2E_RUN_2026-11-19.md.
- Antigravity CLI in this folder automatically loaded AGENTS.md. DaVinciResolve MCP get_resolve_status returned running, Studio 21.1, with a session-only permission for that query. Installed engine status read Untitled Project, no timeline. Open MajlakRebel_Campaign and verify the actual timeline before testing. No timeline edits during setup. The system Python 3.15 check timed out in resolve_lock_test.py. Full checks passed with the FLOW venv including Playwright. Resume Antigravity conversation 2de403c9-9144-495d-bd8f-b288e784a8c0, which read both rules files and this checkpoint. User attachments are untracked and excluded.
- **Next: fix the timing of `SLP-03 Spoken 125s v1` (checked 2026-12-28, NOT fixed yet).** The reveal feature is fine, the clip's saved
  timing is bad: 24 of 178 captions last under 3 frames, 5 end before they start, 39 words share a start frame with the word before.
  words.json (whisper.cpp fallback, before 5917d96) and plan.json are both off. How plan.json got that way is not proven. "podcasts and" itself is
  timed right in the plan (108999-109030, "and" from frame 26), so checking only that spot misses this.
  Proof: WhisperX on the clip's own audio.wav (scratch copy) = same 319 words, none sharing a start; group_words on it = 173 captions,
  0 short, 146/146 multi-word ones reveal, first word 0-2 frames after its caption.
  Fix, only when Aiman says Resolve can be open: project MajlakRebel_Campaign, open `SLP-03 Spoken 125s` (clean), Analyze card
  **Redo**, then Captions **Start over** (style was Inverted Pop Slide, small, y 0.32; no edited captions or hooks in the plan), then the
  blue button. After: words.json must say timing "whisperx" and no caption may be under 3 frames.
- Other plans: no short captions in the last 30. SLP-01 (12) and SLP-04 (6-7) also have words sharing a start frame, so their reveal
  can be a bit off there; same fix if Aiman sees it. Then do the Area 6 panel walk below.
- Resolve got a SIGTERM at 20:08 and 20:22 on 2026-12-28 (saved first, no crash; sender unknown). Aiman said not now to reopening it: ask first.

## main has everything again (2026-12-28), mock-tested, installed
- Merged to main: word-by-word captions (claude/busy-napier-acf60e) and the style + hook picker fallback
  (claude/nifty-brahmagupta-3412b2). Start from main; Use Antigravity for new work as noted above.
- Tests: all 119 files in check.sh pass (run in parallel, not through check.sh itself). Playwright was gone from the Mac:
  `npm i --no-save --no-package-lock playwright && ./node_modules/.bin/playwright install chromium` brings it back.
- **Next:** see Resume here above (SLP-03 timing fix, then the area 6 panel walk).

## Word-by-word caption reveal DONE (2026-11-21, merged to main 2026-12-28)
- How: every style's Text+ "Template" has Write On (End = fraction of characters). Build/Apply/hook write a step
  expression on End (`iif(time < 8, 0.6111, 1)`), so word k shows from its own frame; first word from caption start.
  One title per caption stays (hooks, Apply, Rebuild, sync_check unchanged). Engine: `reveal_steps`, `reveal_expr`,
  `caption_reveal`, `set_reveal` (next to `cap_text_size`). Off = expression `1` (clearing an expression leaves End 0 =
  no text, seen live). plan.json `reveal: "word"|"all"` (default word), `reveal_built` = what the timeline has; Apply
  rewrites only End when they differ (old builds upgrade on Apply). Panel: checkbox "Show each word when it's said"
  (under Size), saved as default for new clips (prefs.reveal, autocap too); live preview hides later words the same way.
- Tests: tests/word_reveal_test.py, tests/word_reveal_panel_test.js, hook_captions_test updated. check.sh ok, installed.
- Live: probe + full Rebuild of scratch `SLP-05 Spoken 23s v1` (38/38, reveal_bad none): still 108026 "have",
  108032 "have listened" (listened said at 108031). Not live: Apply toggle, hook merge path, multi-line caption, panel.
- Scratch `SLP-05 Spoken 23s` + `v1` deleted (clip_delete). **TODO next chat:** Aiman checks a real clip (Rebuild, or Apply after toggling the checkbox).

## Captions "early" (Aiman 2026-11-20): investigated, one fix, word-by-word reveal NOT done
- Aiman: in Resolve playback captions sometimes come 0.5-2 s early, and the 2nd/3rd word shows before it's said.
- Measured: SLP-03 Spoken 125s v1 plan captions == WhisperX word times (median 0.002 s, none early >= 0.2 s); export check
  on SLP-01 v1: caption on screen 0-1 frame before the voice. So each caption's FIRST word is on time.
- Real causes: (1) a 2-3 word caption shows all its words at its first word: later words up to 0.8 s early (SLP-03 worst
  "podcasts and"). **Aiman chose (2026-11-21): word-by-word reveal, "dynamic mostly"**: keep 2-3 word captions,
  each word appears when it is said. Aiman: "base should be word by word" = the DEFAULT for every style and every
  video (all-at-once only as an opt-out). NEXT TASK: build it (engine decides the per-word
  times from plan `words`; build writes them into the Fusion title or as cumulative items; live-check in Resolve playback). (2) Bug fixed: clip
  Analyze's WhisperX failed on every recent clip (cause not kept; aligner runs fine now) and the fallback read whisper.cpp
  word times raw; with --vad they're on a clock with silences cut, so words.json drifted up to 36 s early on SLP-03
  (story / hook features read words.json). Now `fallback_words` (unshift_vad), 1 retry, error in `align_err.txt`,
  words.json `timing`. Test `tests/align_fallback_test.py`. A `retime` repair was tried and dropped: plans already use
  aligned times, mapping by raw frame moved captions the wrong way.
- Not checked: Resolve viewer playback lag (heavy timeline can play video ahead of audio). Ask Aiman to compare one spot
  in an export vs playback.

## E2E Part 2 open bugs FIXED (2026-11-19, branch claude/nostalgic-tereshkova-e9d763, commit 2ef8ae0), area 6 still NOT done
- P2-4: hook can't keep "be?" (caption can't be shortened, next caption 1.4 s away) -> now reported: log + panel toast
  "Hook hides "be?" too", `hook_applied.words_lost`. P2-5: watermark saves its args in a `flow:watermark` item marker;
  Rebuild re-places it (`carry_watermark`, `built.watermark`). P2-6: `hook_tracks_for` skips watermark tracks.
  P2-7: clips_post reads the timeline (`timeline_has_logo`). P2-8: `follow_tag_files` (source label + Posts txt).
  P2-9/10 not done (reasons in the E2E table). All live-checked on `SLP-01 Dream guest v1` except the Posts rename (mock).
- Scratch now: `SLP-01 Dream guest`, `SLP-01 Dream guest v1` (hook 15 on V3/V4 + watermark V5), `SLP hook 15`.
- **Next:** area 6 panel walk (Word editor, Story card, hook preview -> check the "Hook hides" toast, Find clips list incl.
  **Mark as cut up** + "used" chip) on those 3 timelines, write an "Area 6" section in docs/E2E_RUN_2026-11-19.md,
  then delete the 3 scratch timelines.

## E2E Part 2 on Podcast about sleeping.mp4 (2026-11-19), areas 1-5 DONE, area 6 (panel walk) NOT done
- CLI run of Rebuild/apply/hook_edit, smart_pass, reorder + hooks carried, clips_shape/shape_now, review Skip/Fix,
  rename_family, rename_tag, clip_delete, export/watermark/preflight/clips_post. Table: docs/E2E_RUN_2026-11-19.md "Part 2".
- Fixed + tests (live): rename_tag now renames hook ids in plan.json (`swap_hook_ids`); clip_delete deletes the deleted
  builds' unused hook copies; clips_make refuses unknown version names.
- Open: P2-4 hook drops a caption word with no touching neighbour ("be?"), P2-5 Rebuild loses the watermark, P2-6 hook after
  watermark goes above it, P2-7..10 low.
- **Next:** area 6 panel walk (Word editor, Story card, hook preview, Find clips list incl. **Mark as cut up** + "used" chip)
  on kept scratch `SLP-01 Dream guest` / `SLP-01 Dream guest v1` / `SLP hook 15` (tag now SLP), then delete them.

## E2E run on George washington.mp4 DONE (2026-11-19), engine CLI against Resolve, full list in docs/E2E_RUN_2026-11-19.md
- Steps 1-6 all ran (episode, clips_make, keep, analyze, autocap plan+build 60/60, story + markers, effect_suggest, hook_apply/remove, clip_open). Scratch `E2E-*` timelines deleted (82 timelines again).
- Fixed + tests: hook copy timelines were never deleted (Remove hook, every Rebuild: 39 orphans `GW hook N #k` in the project, Usage 0; NOT deleted, ask Aiman) -> `drop_unused_hook_copies` (`tests/hook_copy_cleanup_test.py`, live OK); clips_make skipped versions are now reported ("Not made: C01 With context (no setup line before it)") and accepts plain clip ids (`tests/clips_make_ids_test.py`); `re.sub` DeprecationWarning in `clone`.
- Also fixed (live-checked): (5) clip Analyze lost the first sentence (VAD thr .3 + mc 64, `whisper_clip_cmd`); (6) filler cut capped at 25% of the clip; (7) story markers also go on the captioned build. 38 old orphan hook copies deleted.
- Still open (low): 8 two "best line" names, 9 review_bias uses long `why` text as chips, 10 speaker_turns 0 vs audio_sig turns, 11 2-word split across clauses, 12 clips_make speed, 13 hook at frame 1.
- Yellow "Captions are on" bar SEEN LIVE (Claude drove the panel with Aiman's OK, Electron window on the LG screen): shows on clean `GW-01 With context 31s`, **Open captioned timeline** opens the build. Found: the bar stayed ~15 s after the click (status 'busy: Resolve settling'); now hidden at once (`tests/cap_on_banner_test.js`).

## "Captions are on X" banner DONE (2026-11-19), mock-tested, needs a live look
- Aiman: on the clean clip the panel draws captions live but Resolve shows none; he had to hunt for the build in the pool.
- `open_timeline` (status) now adds `open_build` = the clip's captioned build (plan.json `built`, else the newest).
  Panel: yellow bar at the top "This is the clean clip (no captions). Captions + hooks are on <name>." +
  **Open captioned timeline** (runs `clip_open`). Gone once the build is open. Test: `tests/cap_on_banner_test.js`.
- Buttons land on the build too: `clip_open` on a clean clip with a build opens the build (`clean:true` = the clean
  one); review-row **Open** and Find clips **Open Captions** use it. Test: `tests/clip_open_build_test.py`.

## Signals B4: text meaning DONE (2026-11-19), tested + real run on GW-02, seen live in the panel 2026-11-20
- New `engine/flow_text.py`. Extract (FlowEnv venv): `venv/bin/python engine/flow_text.py <cache_dir>` -> `text_sig.json`:
  one unit per sentence (same split as `flow_story.segment`, seconds from source start) with `pay` (best cosine to an
  earlier line 6-180 s back, `src` = which), `setup` (best cosine to a later one), `coh` (cosine to the 3 lines before).
  Lines under 4 words get no links / no topic score ("Yes, sir" <-> "No, sir" matched on surface words). Reads
  words.json (timeline) or transcript.json (episode). GW-02: 31 lines, ~8 s (model load), 26 s first time.
- Model: sentence-transformers/all-MiniLM-L6-v2 in `FlowTools/models/hf` (~90 MB). Venv: + sentence-transformers
  5.1.2 (pinned < 5.2; the latest pulled transformers 5.x, pinned back to 4.57.6 so whisperx / funasr still import).
- `flow_engine.text_sig(d, start=True)` launches it detached at the same spots as audio_sig (Analyze, mtranscribe,
  Story run, clips_make). A json older than words.json / transcript.json counts as stale and is redone.
- Hold curve: `s["txt"] = flow_text.line_bonus(...)` (-1..1: payoff up to +.25, setup up to +.15, full at cosine .7,
  nothing under .4; topic-coherence z < -1.3 = jump, -.4). `line_value` adds `TXT_W (.1) * txt`;
  `hold_for_segments(..., tsig=)` maps made cuts. No json = no change.
- GW-02 (story window, kept3 / kept10 / avg): none 53.5 / 28.2 / 19.8 -> text 53.9 / 28.4 / 20.0; aud+vis
  52.4 / 27.7 / 19.6 -> all three 52.7 / 27.9 / 19.8, same weak spots. Biggest: "Would you ever consider starting a
  podcast…" +.17 (calls back the opening question, which gets +.10), "We might get canceled…" and "Like, there's a lot
  of people on the other side of the fence" -.40 (topic jumps).
- Test: `tests/text_sig_test.py` (pure parts + real extract on the GW-02 fixture when FlowEnv + model are there).
- Part 1 check (same day): offline `story` on GW-02 with audio + vision = 52.4 / 27.7 / 19.6, aud/vis on all 31 lines;
  `audio_sig(d, start=True)` on a temp copy wrote audio_sig.json + .log. Live: Aiman ran Story on SLP-01 Dream guest v1
  (cache 58318e98c8db, not GW-02): card OK, 36 / 19 / 23 = first run, no signals yet; text + audio jobs then finished
  in the background (text 28 s, audio ~100 s). Offline with them: 37.0 / 19.4 / 23.6 (text adds ~0: 9 lines, no link
  >= .4). No vision there (no pv_src.mp4 yet).
  SEEN LIVE 2026-11-20 on SLP-04 Spoken 16s v1 (cache c672380474f6, audio + vision + text all there): panel Story card
  58 / 30 / Ending 40 / 42 = offline 58.0 / 29.5 / 41.5 (words only 58.4 / 30.1 / 42.0). B2-B4 signals live-checked.

## Signals B3: vision signals DONE (2026-11-19), tested + real run on GW-02, not seen in the panel yet
- New `engine/flow_vision.py`. Extract (FlowEnv venv): `venv/bin/python engine/flow_vision.py <video> <out.json>` ->
  `vision_sig.json`, per second: `motion` (frame change, 0..1), `cut` (new shot), `face` / `faces` / `fsize` (OpenCV
  YuNet, biggest face share of the picture), `text` (on-screen characters, Apple Vision `flow_ocr`, 30 frames per call).
  2 frames/s, black letterbox bars cropped first (cropdetect) so small faces in a 9:16 Short of a landscape shot are
  found. GW-02: 7 s total (scan 1.4 s, OCR 5.2 s), faces in 59/59 s, no cuts.
- Model: `FlowTools/models/yunet/face_detection_yunet_2023mar.onnx` (230 KB). Venv: + opencv-python-headless.
  MediaPipe tried and dropped (short-range model missed every small face). No CLIP (ViT-B/32 ~600 MB, not worth it yet).
- Picture: timeline caches use `pv_src.mp4` (live-preview render, same time origin as audio.wav; `proxy.mp4` is audio
  only), episode caches the source file (`flow_engine.vision_src`). `vision_sig(d, start=True)` launches it detached
  after Analyze, mtranscribe, the first Story run, clips_make, and right after pv_src.mp4 is rendered (which also drops
  a stale vision_sig.json). So a timeline gets vision signals once its live preview has been made.
- Hold curve: `s["vis"] = flow_vision.line_bonus(...)` (-1..1: excite z of motion / face size / text change, +.2 new
  shot on or just before the line, -.3 truly still shot: motion < .012, no cut, no close face). `line_value` adds
  `VIS_W (.1) * vis`; `hold_for_segments(..., vsig=)` maps made cuts like audio. No json = no change.
- GW-02 (story window): none 53.5 / 28.2 / 19.8 (kept3 / kept10 / avg) -> audio 53.0 / 27.9 / 19.8 -> vision
  52.9 / 27.9 / 19.6 -> both 52.4 / 27.7 / 19.6, same weak spots. Made cuts (audio -> audio+vision): Spoken 19.6 -> 19.5,
  Reordered 27.6 -> 27.7. Biggest: "It's going to hate, though." +.40, "This is George." -.35.
- Test: `tests/vision_sig_test.py` (pure parts + a synthetic letterboxed mp4 with a still part, a moving box and a cut).

## Signals B2: audio signals DONE (2026-11-19), tested + real run on GW-02, not seen in the panel yet
- New `engine/flow_audio.py`. Extract (FlowEnv venv only): `venv/bin/python engine/flow_audio.py <audio.wav>` ->
  `audio_sig.json` next to it, per second: `db` (energy), `voiced`, `f0` + `pr` (median pitch / p90-p10 range,
  semitones, parselmouth), `rate` (syllables/s, intensity peaks), `laugh` / `clap` / `shout` (PANNs
  Cnn14_DecisionLevelMax, framewise), `arousal` (emotion2vec_plus_base, 3 s windows every 2 s; 4 s/4 s over 10 min).
  Every model is optional (a failure just leaves its keys out). GW-02 (59 s): ~35 s total on MPS, 1.3 GB RAM.
- Models: `FlowTools/models/panns/` (313 MB), `FlowTools/models/hf/` (emotion2vec, ~1.1 GB incl. a stale partial
  blob). New venv packages: praat-parselmouth, panns_inference, librosa, soundfile, funasr (omegaconf went 2.4 -> 2.3.1;
  whisperx still imports).
- When it runs: `flow_engine.audio_sig(d, start=True)` launches it detached (no wait, offline) after Analyze, after
  episode transcribe (`mtranscribe`) and on the first Story run of an older source. `audio_sig.log` in the cache dir;
  one run per 30 min max.
- Hold curve: `flow_story.run` sets `s["aud"] = flow_audio.line_bonus(...)` (-1..1: excite z-score of energy / pitch
  range / arousal / rate vs this source's own speech, +.25 pitch spike, +.5 laugh/applause on the line or 1.5 s after,
  -.4 monotone low energy). `flow_hold.line_value` adds `AUD_W (.15) * aud`. No audio_sig.json = no change.
  Made cuts too: `hold_for_segments(..., sig=)` maps each line's play time back to its source seconds (weighted per
  piece); `clips_make` passes the episode's audio_sig, so "watch ~N%" uses it. GW-02 check: Spoken 19.6 -> 19.6,
  Reordered 27.2 -> 27.6.
- GW-02 result: tiny change, as meant (kept3 53.5 -> 53.0, kept10 28.2 -> 27.9, avg 19.8 -> 19.8, same weak spots and
  driver). Top audio lines: "Thank you, sir." +.42, "George Washington." +.30; "That's right, that's what he said." -.25.
  No laughter / applause in GW-02 (max .007). Weight gets refit in B5 / retention step 6.
- Speakers: `spk` per second + `turns` (pyannote wespeaker-voxceleb-resnet34-LM embeddings, open, no HF token; 1.5 s
  windows, average-linkage cosine 0.85, small clusters folded in, smoothed). A line starting on a new voice gets
  +.15 in `aud`. GW-02: 4 turns, second voice at 33-40 s ("Talking about, like, Trump…") and 52-54 s ("Haters…").
- Test: `tests/audio_sig_test.py` (pure parts + a synthetic wav through parselmouth when FlowEnv is mounted).

## Most Replayed peaks -> clips DONE (2026-11-19), offline-tested, not run on a real episode with a graph yet
- `flow_episode.replay_peaks`: heatmap bars >= 0.55 merged into peaks, widened 8 s before (setup) / 6 s after,
  snapped to whole sentences, 15-45 s, best first. `cmd_episode`: a peak a found clip already covers tags that clip
  ("most replayed (N%)", tag `replayed`) and moves it to the top; otherwise it's added as a new clip at the top.
- Needs: the Find clips "YouTube link" box filled with THE SAME video as the local file (same timing). YouTube
  only shows Most Replayed on videos with enough views (a recent Impaulsive episode had none; popular videos have 100 bars).
- Test: `tests/replay_peaks_test.py`.

## Signals B1: reference library + sound finder BUILT (2026-11-18), offline-tested, first real pull running
- Plan: `docs/PLAN_SIGNALS.md`. Commands: `refs_pull`, `refs_report`, `sounds_find` (all offline, no Resolve).
- Real test: 4 of Aiman's own Shorts pulled OK (GW-02 hook text read off the screen: "people being mad at you pays").
- First pull: 6 channels × 25, log in `FlowTools/data/refs/pull.log`. When it's done: run `refs_report` then `sounds_find`.
- Test: `tests/refs_sounds_test.py`.
- WARNING: `scripts/check.sh` unmounts FlowEnv (scratch test): never run it while a refs pull / sounds_find is running.

## Clip journal DONE (2026-11-18), offline-tested + match run on real Shorts, no panel UI yet
- Why: FLOW must know which posted Short came from which clip and what Aiman edited, so results can train it.
  Aiman finishes most clips in CapCut, so matching uses what is SAID, not file names or length.
- `engine/flow_journal.py`. `emit()` keeps this run's events. `main` registers an atexit hook that writes one line per
  changing command to `FlowTools/data/journal/<key>.jsonl` (args shrunk, last 6 results, caption before -> after).
  Read-only commands are skipped. `index.json` keeps timeline name -> key, exports, posted ids.
- `journal_match {ids}` (offline): yt-dlp downloads the Short's audio, whisper.cpp transcribes it, then its word
  triples are looked up in every `cache/*/words.json` + `cache/m_*/transcript.json`. Returns sure / unsure / none plus
  the source seconds that were posted. Copies with the same transcript = one family. When two close cuts compete,
  the one FLOW exported wins. `journal_match {id, confirm:"clip:<key>"}` = Aiman picked.
- `journal_results {results:{yt_id: stats}}`: Claude pulls Studio numbers through Chrome, they get added to that clip's journal.
- Real run: GW-02 (FRjRzU0J9Jg) → clip 3d64305977d2 (+2 copies), 83% of the words, "unsure" against aa2510ef6c88
  (another cut, 78%). Jingle Jared Short → none (FLOW never analyzed that source). Old clips have no exports logged,
  so they come out unsure; new ones won't.
- Not done: panel "Is this GW-02? Yes/No" card (for now Claude asks in chat). Test: `tests/journal_test.py`.

## Retention plan steps 1-3, 8-12: hold curve, opening check, panel bars, driver line, auto Reordered, tangent cuts, loop end, post pick DONE (2026-11-18), offline-tested, engine only (no panel yet)
- Plan: `docs/PLAN_RETENTION.md` (14 steps, set order). Real data: 14 Shorts pulled from YouTube Studio, CSV in `FlowTools/data/reference/shorts/`.
- New `engine/flow_hold.py`: per-second interest from the story line signals, then a predicted curve with 3 zones
  (swipe 0-3 s, post-hook 3-10 s, body). Returns kept3, kept10, end, avg_pct, score, parts (first/middle/body/ending),
  weak spots (from-to s + why: dead air / filler / slow / needs context / no new info) and the biggest 3 s drop.
- `flow_story.run` adds `hold` to every window (`win.hold` too). Nothing shows in the panel yet (that's step 3).
- Test: `tests/hold_curve_test.py` (GW-02 fixture `tests/fixtures/gw02_words.json`: avg 24%, weak 5-10 s + 39-47 s).
- Known gap: "People being mad at you pays" gets only 0.35 line value ("pays" isn't in any word list). Step 8 (driver line) fixes it.
- Step 2 DONE too: `flow_hold.open_check` flags the opening (first word late > 0.3 s, opens on um/so/and/a greeting,
  opens on he/that, no strong word in second 0-1) and "seconds 3-10 drag". Each problem adds swipe in 0-3 s.
  `best_start` tries a stronger later line (real opener: 4+ words, hook >= .3 or value >= .5) and keeps it if it
  holds 5+ more points at 10 s. Story `win.hold.start_at` = {at, text, kept10, gain}. GW-02 → start at 17.3 s
  ("Would you ever consider…"), +18 points at 10 s.
- Step 8 DONE: `flow_hold.quote_value` (short general claim, punchy verb like pays/wins/kills, number/absolute,
  "you"; minus he/that, past-tense story beats, filler; a "…but guess what?" tease hands its value to the next line).
  `driver_line` picks the best line per window → `hold.driver` {text, at, pos, score, late}. Late (> 50%) adds a story
  note: "Best line comes at 86% … Open on it (Reordered)". Quote value also feeds the hold curve (`s["quote"]`).
  GW-02 → "People being mad at you pays…" at 86%. Known: "Haters are going to hate" also scores high (a cliché).
- Step 9 DONE: `flow_episode.auto_order` makes variant C (Reordered) with no smart pass: driver line first, then
  the setup (best_start, moved later until it fits 35 s), then what follows. `no_replay` keeps head/tail room from
  replaying the moved line. A smart-pass `order` still wins. No C when the best line is already in the first 25%.
  GW-02 C = "People being mad at you pays…" → 24.4-50.4 s → 53.4-58.6 s, about 35 s. Panel checkbox now reads
  "Reordered (opens on the best line)". Test: `tests/auto_order_test.py`. Not run on real Resolve yet (clips_make).
- Step 3 DONE (panel, mock-tested): the Story card has 4 hold bars (First 3 s = kept3, Holds 10 s = kept10, Ending,
  Watch % = avg_pct, red when low), the predicted curve with red slow spots (click = jump the preview), "Opening: …"
  chips, "Best line at N%" (late = use Reordered), "Start at X s". The old 6 bars sit under "Details". The summary
  shows "watch ~N%". Test: `tests/hold_panel_test.js` (real engine output for GW-02). Not on Find clips rows yet.
- LIVE CHECK for Aiman: Captions page → card "3 · Story" → Analyze story. Look at the 4 bars + curve, click a red spot.
- Step 10 DONE: `flow_hold.tangent_cuts` (lines in slow spots, tangent/filler phrases, plain acks), merged with the
  learned cuts in `clips_make` (`merge_cuts`, 45% cap). Never cut: the first line, the best line, its setup (up to 3
  lines back that share words with it), questions/names, protected words. GW-02: cuts "I don't know. I think I might
  have made that up." + "No, sir. Talking about, like, Trump… you know what I'm saying?" + short acks.
- Step 11 DONE: `loop_end` / `end_trim`: drop trailing outros/acks, end on the last strong line. Used in `auto_order`
  (tail) and on every made clip's end (only if it stays >= 10 s). GW-02 Reordered ends on "Haters are going to hate".
- Step 12 DONE: `clips_make` adds `watch` (predicted avg %) + `kept10` per made version via `hold_for_segments`.
  `mark_best` sets `best` per clip. The review rows show "watch ~N%" + a "post this" chip. GW-02: Spoken 20% vs
  Reordered 36%. Tests: `tests/tangent_cuts_test.py`, `tests/variant_pick_test.js`.
- LIVE CHECK for Aiman (Find clips): Analyze GW source → tick Spoken + Reordered → Make timelines → the review rows
  show "watch ~N%" and "post this"; open the Reordered one: it should open on the best line and end on the punchline.
- Step 4 DONE (2026-11-19, offline + mock tested; chips + timeline markers seen live on GW-02 Spoken 56s ORDC v3 v1): `flow_hold.slow_fixes` gives every weak spot ONE fix the engine picks:
  cut (filler / dead air / greeting / tangent, never the first or best line), emph (emphasis caption on the strongest
  word there, ALL CAPS) or zoom (punch-in when there's nothing to cut or punch). Plus pattern interrupts (punch in / out)
  wherever nothing changes for > 3.5 s (refs: winners ~3 changes per 10 s, rest 2.2). Story `win.hold.fixes`
  {fixes, interrupts, pace{now, after, target}}. Story card hold section: "Fix slow spots" chips (✂ / ★ / ⤢) and
  "Pattern interrupts" time chips, click = jump. "Add markers to timeline" now writes them (red Cut?, orange Punch: WORD,
  pink Zoom / Interrupt; the old single "Pattern interrupt" marker is replaced). GW-02: zoom at 5.1 s, cut 39.1-47.6 s
  (filler), 15 interrupts, pace 0.3 -> 2.9 per 10 s. Tests: `tests/slow_fixes_test.py`, `tests/hold_panel_test.js`.
- LIVE CHECK (step 4): Captions page -> card "3 · Story" -> Analyze story -> chips under the curve; click one (preview jumps); press
  "Add markers to timeline" -> red/orange/pink markers on the timeline.
- Step 5 DONE (2026-11-19, offline + mock tested): captions + hooks use the curve. `flow_hold.curve_marks` (weak spots,
  best line, punchline, pace, once per clip) + `context_at(words)` = {at0, slow, punch, pace_low, why}.
  `rank_caption_styles(..., ctx)`: word-by-word styles +10 in a slow spot / slow talk, punch styles (pop / scale up /
  glow / shine) +12 on the best line, punchline or a slow spot; the reason says so ("punch style on the best line").
  Glow look (`pick_neo_glow`) uses it per caption. `suggest_hooks(..., ctx)`: score = fit + predicted stayed gain
  (`hook_gain`: extra viewers at 3 s when the text is on screen from 0 s; strong word > weak; slow to read < fast).
  A hook not in the first second gets 0 and the note "not at 0 s (it starts at N s)". Word editor shows
  "Here: first second, best line" + "+N viewers at 3 s" on each hook. Refs baseline `flow_hold.REFS`: 2 words
  (Words = Auto now groups 2, strict; was median 3), ALL CAPS (already), y 0.46 from the bottom = 0.54 from the top
  (default when the clip has no saved height and the look isn't Pack), hook at 0 s.
  Known gap: Hook ↑ still places the hook at its words' time; frame 1 is only enforced by ranking + the note.
  Tests: `tests/curve_captions_test.py`, `tests/word_edit_test.js`.
- Step 5 seen live 2026-11-19 on GW-02 Spoken 56s ORDC v3 v1: "Here: best line", punch styles top (Inverted Pop Slide, Border Scale Up, Glow Slide Down), hooks say "not at 0 s". Caption list was empty before: styles_index.json never existed, now falls back to style_catalog.json.
- 2026-11-20: panel picker had the same gap ("Pick a style (0)", black role tiles on Advanced). `previews/` was never built
  (no generator in git). Panel now falls back to `style_catalog.json` (258 names) + `hooks_catalog.json`, name tiles instead
  of videos, no "Preview failed to load". Test: `tests/style_fallback_test.js`. Real preview clips = separate job if wanted.
- LIVE CHECK (step 5): Captions tab -> Make caption plan (Words = Auto): captions are 2 words, a bit above the
  lower third. Word editor: select the first 3-4 words -> Hook ↑: "+N viewers at 3 s"; select the best line -> caption
  "★ Best fit" says "here: best line" and a pop/glow style is on top.
- Next: prove steps 1-5 on 5-6 posted clips (journal), step 13 (shorter bands), step 6/14 (Results box).

## Panel stuck on "Checking…" after reopen FIXED (2026-11-18 05:17), mock-tested (main_run_test 4c), needs panel reopen
- Cause: a `status` check hung in `scriptapp` (Resolve connect, right after Resolve restarted). flow_freeze reported it
  (bugs.jsonl 23:48:07Z) but the engine never closed, so main.js never answered: panel on "Checking…", analyze refused
  ("Another FLOW job is using Resolve, status pid 78281"). Killed 78281 by hand; a fresh status read the build fine.
- Fix (main.js): after a `froze` event, 5 s grace then SIGKILL + answer; status jobs have a 60 s hard deadline
  (`FLOW_FROZE_GRACE_MS`, `FLOW_STATUS_LIMIT_MS`). main.js changes need the panel closed and reopened.

## Word strip: Out of caption, deselect, fix hook words DONE (2026-11-18), mock-tested, live check by Aiman pending
- Pick words inside a One caption: the M button turns into "− Out of caption" (`wsOp` kind `out`): they become their own
  captions again with their old style (from `groupUndo`), marked `fromGroup` so "Restore original captions" takes them back too.
- Click empty space on the word strip = deselect (Esc still works).
- Double-click a word of a placed hook: engine `hook_edit` {key,id,wi,text} rewrites only the changed line of the hook
  copy (`hook_fix_chunks` keeps each line's word count = its timing; $$$ untouched), reads it back, saves the record,
  emits `hook_edited` {texts, hooks}. NOT live-tested: assumes editing the copy timeline updates the placed clips (same
  assumption as `move_placed_hooks`). Glow words already edited fine in the mock.
- Tests: `tests/word_group_edit_test.js` (in check.sh), `tests/hook_edit_test.py`.

## Smart hook split for 2/3/4-layer hooks DONE (2026-11-18), mock-tested, live check by Aiman pending
- Engine only (`split_hook_words`, `hook_layer_texts`, `write_hook_lines`, `hook_layer_el` in flow_engine.py). Brute force
  over split points; score per line: big layer (size >= 0.3) = one strong word (number / STRONG_WORDS / long word),
  break at punctuation, never end a line on the/a/of/to/your... (-1.0), length close to the sample. `suggest_hooks` fit =
  that score (+0.02 per extra word line), so 3/4-line hooks rank first when the words suit them.
- Decor layers (no letters, `$$$`) take no words and keep their text: presets 7 and 19 are offered now. Apply leaves
  the decor tool untouched (picked by its own text: $$$ and Income start on the same frame); build clones each layer's
  element from its own track (old `el_at` gave both tied layers the $$$ element). CTA presets (9/16/21) still skipped.
- Tests: `tests/hook_split_test.py`, `tests/captions_test.py` updated (#7 offered with "$$$").
- Live check: GW-02 Spoken 56s v1, select words, Suggest (H), read card texts, Apply one (try #7 or a 4-line #3/#12).

## Fix a word on the word strip DONE (2026-11-18), mock-tested, live check by Aiman pending
- Panel only: double-click a word bubble, or right-click > "Edit word", types in the bubble (Enter / click away saves,
  Esc or empty cancels). `wsFixWord` changes caption text + that word, timing kept (two typed words split its time),
  no `edited` flag, so Apply/Live puts it on in place (no Rebuild). Undo works. Hook words: not editable here.
- Test: `tests/word_fix_test.js` (in check.sh).

## Check sync button DONE (2026-11-18, branch claude/friendly-bartik-d91432), mock-tested + read-only engine run on GW-02, panel live check pending
- Engine `cmd_sync_check` / `sync_report` / `speech_onsets` (before `cmd_apply`): caption start (built timeline item via
  `caption_items`, else plan) vs first word heard (words.json time, or speech onset in audio.wav for words after a ≥5-frame pause).
  Late = >2 fr after the word, early = >15 fr before. Global offset when most are late by the same amount. Returns fixed
  captions (start = word − 2 fr, previous caption trimmed); never writes plan or timeline. Engine writes the summary `msg`.
- Panel: Captions card "Check sync" → rows (click = jump preview to the word) + "Fix N": puts the times in the plan as
  edits (`edited`), blue button becomes "Rebuild N changes" (timing can't change in place).
- Real `GW-02 Spoken 56s v1` (read only): 88/88 on time; timeline items == plan; audio onset is 1-2 fr AFTER Whisper's word
  start, so word times aren't late. If captions still look late there, it's the style's pop-in animation (not measured).
- Tests: `tests/sync_check_test.py`, `tests/sync_check_panel_test.js` (in check.sh).

## Bin layout v2 DONE (2026-11-18), mock-tested, live check by Aiman pending
Aiman: Hooks bin full of templates was confusing; wants sources and clips being edited apart. Picked:
`FLOW / 1 Sources` (source videos, moved at Make clips: `move_to_sources`), `2 Review` (new clips), `3 Editing` (Kept + builds),
`Extras / Hooks` (templates + `used`), `Extras / Temp`. `_clips_bin` maps old names (`_BIN_MAP`, `_BIN_PARENT`) and migrates the
old layout once per run (`_migrate_bins`: no folder rename in the API, so clips/sub-bins move and the emptied bin is deleted).
Tests: bin_layout_test.py (migration + sources) + 4 updated. Live: any FLOW bin action migrates (e.g. Tidy scratch timelines).
Source video already in Master moves on the next Make clips only.

## Story order keeps caption edits + hooks DONE (2026-11-18), mock-tested, live check by Aiman pending
- Engine `order_plan` (`engine/flow_engine.py`, before `cmd_reorder`): unhooks the clip's saved plan, maps captions through
  the reorder spans (same rule as `remap_words_multi`: word middle inside a span), keeps style/colour/mul/text fixes; a caption
  split by a cut keeps only its kept words; teaser copies (`dups`) get the style too; ids renumbered. Hooks become unplaced
  records `{preset, words, range}` only at their non-teaser place (cut words → hook dropped). Drops built/built_id/source_id/hook_lines.
- `cmd_reorder` saves it as the ORD key's plan.json; emits `reordered.hooks`. Build (blue button) puts hooks on via the existing
  `replace_hooks` (captions under them hidden as usual).
- Panel: sends `dups`, log says "with your caption edits … Press Build captioned timeline"; unplaced hooks show as
  "Hook #N: … (on Build) ✕ Drop" and their words aren't doubled on the word strip.
- Tests: `tests/order_plan_test.py`, `tests/order_plan_panel_test.js` (in check.sh). Dry run on real GW-02 plan: 101 captions → 102, 6 hooks kept.
- Live run 1 (Aiman, ORDC): plan carried ("3 hooks go back on"), but `GW-02 Spoken 56s ORDC v1` was read as a FLOW build
  (short-name rule: ends in ` v1`) → "clean timeline is gone" + live preview refused. Fixed: `SCRATCH_COPY` (ORD?/ORDER/TIGHT vN)
  is never a build. ✕ Drop on an unplaced hook now saves via `hook_remove {key, words}` (plan only, no Resolve), survives reload.
- Live run 2: Build of ORDC v1 worked (3 hooks placed, plans saved) but was named `ORDC v2` (short names strip ` v1`) →
  looked like an order copy → Apply placement "Open the captioned timeline". Fixed: builds of an order keep its name
  (`X ORDC v1 v1`), and an order-looking name that a saved plan `built` is a build (`_built_names`, 2 s cache).
- Live check (Aiman): Story card on `GW-02 Spoken 56s` → pick an order → Build this order as a new timeline → Build captioned timeline
  → screenshot of the ORD v1 timeline + panel. Expect his styles/glow + 6 hooks (fewer if cut) at new times.

## Build order failed on a built clip FIXED (2026-11-18), mock-tested, live check by Aiman
Aiman (screenshot): Make clip > Continue with order C on `GW-02 Spoken 56s v1` open -> "Build order failed." bugs.jsonl: reorder fail "The open timeline isn't the one that was analyzed". **Cause:** the panel follows the clean clip (`GW-02 Spoken 56s`, analysis.key/timeline) while Resolve had the build open; `reorder` (and `tighten`, same code) got no `timeline`, so the engine used the open one and its tl_key (has the name) didn't match. **Fix:** panel sends `timeline: analysis.timeline` to `reorder` and `tighten` (engine already supports it). Test tests/order_timeline_test.js (failed before, in check.sh). **Live check (Aiman):** keep `GW-02 Spoken 56s v1` open, Story card: order C Question-first, "Build this order as a new timeline": a new `GW-02 Spoken 56s ORDC v1` appears, no "Build order failed".

## "Use as Hook text" FIXED (2026-11-18), mock + LIVE OK (Aiman)
Was dead: it filled the old hidden "Neo hook" prefs (hookOn/hookMode/hookPreset/hookLines) that no build read since hooks moved to the word strip. Now `useHookText` (panel): not built = log "Build first"; finds the hook text's words on the word strip (`hookFind`: word for word, case + punctuation ignored; if the Story option's text matches, the place nearest its `start` wins, so a repeated line picks the right one); not found = log "not found word for word"; found = selects them and opens Hook ↑ (`wsHookOpen` -> effect_suggest), Apply hook = `hook_apply` on the build, same as by hand. Make clip: no longer clicks it before the plan; after the build it calls it (if no hook placed yet) and says "Hook cards are open under the words". Removed the dead hidden prefs path (hookBox UI, hookMeta/renderHook/renderHookLines/fillHookLines/fitHookMode, prefs defaults). Word matching only, the hook's range still comes from the engine. Test tests/use_hook_text_test.js (failed before, in check.sh); ui_mock_test 6a/6b + make_clip_test hook prefs lines dropped. **Live check (Aiman):** open a built clip (e.g. `GW-02 Spoken 56s v1`), Captions tab: Analyze story, click a hook option in the Story card's "Hook text", press "Use as Hook text": the words go blue on the word strip and the hook cards open; pick an "Animated hooks" card, Apply hook: hook lands on the timeline, caption under it hidden.
**LIVE OK (Aiman screenshot, 2026-11-18):** `GW-02 Spoken 56s v1`, Story option "The other 50% are mad at you" > Use as Hook text: log "Hook text picked on the word strip", words picked + cards open, Apply hook -> "Hook #2 is on GW-02 Spoken 56s v1 (3 lines, 4 captions under it hidden)". That build now has 6 hooks (#10, #18, #15, #2, #13, #2), several from earlier tests: ask Aiman which to keep (✕ Remove).

## Refresh button FIXED (2026-11-18), mock-tested, live check by Aiman
Aiman: "does Refresh do anything?". It only ran `status` (+ tl_video on Find): busy Resolve (quiet window/lock) = silently nothing; nothing loaded in Captions = only the header text changed (Analyze needed); no feedback. Now `refreshNow`: logs "Refresh: Resolve has X open, FLOW is on it / loading it / switch or stay", busy = "Resolve is busy… trying again" up to 3 retries 8 s apart, Resolve gone = says so, nothing loaded + open clip = loads it (`followTo`: saved transcript loads, else the Analyze bar). Button shows "Refreshing…" while it runs. Test tests/refresh_btn_test.js (failed before). **Live check (Aiman):** open another clip in Resolve, press Refresh: the bottom line says what it did and the Captions tab shows that clip.

## Hook didn't hide the caption under it FIXED (2026-11-18), mock + LIVE OK
Aiman (screenshot): Hook #10 on "George Washington." on `GW-02 Spoken 56s v1` showed the hook AND the caption "George" under it; word strip had "George George↑ Washington. Washington.↑". Saved hook record `off: []`. **Cause:** `hook_captions.owned()` only owned a caption whose Resolve title name == plan style and text == plan text; he had pressed word-bar Glow on that caption first, so the plan said `Glow Pop Up` (waiting for Rebuild) while Resolve still had `Inverted Pop Slide` -> not owned -> the half-covered caption (starts 2 frames before the hook) was left on. **Fix:** a marked `flow:caption` title is owned by its place (start/end), any pending style/text; unmarked old titles still need exact style + text. Test in tests/hook_captions_test.py (failed before). Installed. **LIVE OK (Aiman, 2026-11-18):** Remove hook, Rebuild, hook #10 again on "George Washington." -> only the hook shows, no caption under it.

## Word-bar Glow = NeoEditFX DONE (2026-11-18, 27e865e), mock + PANEL LIVE OK
Aiman: wants NeoEditFX glow on picked words (word strip, like picking a hook) via the word bar's Glow button; he also liked the Look -> Glow NeoEditFX set in Resolve playback, so that stays. Panel `wsOp` kind glow: picked words become their own piece in `Glow Pop Up` (`NEO_WORD_GLOW`) with `color` white/red from their colour; Glow again = off (FLOW Viral colour); recolour white/red keeps the preset (Live in place), yellow/green = no glow; word chips show the glow colour. Needs Rebuild (new piece = new timing). Tests tests/word_glow_neo_test.js (failed before), word_edit_test.js updated. **Live (Claude drove the panel, ~02:00):** `GW-02 Spoken 56s` Captions, clicked "Who" in the word strip, Glow: preview drew "Who" glowing white as its own piece, button "Rebuild 2 changes"; Rebuild -> "Up to date ✓", Resolve read-back: `GW-02 Spoken 56s v1` replaced in place, 102 titles on V2, first = `Glow Pop Up` "Who" (Template, white), rest his pack `Inverted Pop Slide`. No crash. bugs.jsonl 20: the 4 new lines are the status checks killed during the 01:36 Resolve crash (kept, real event). Test copies deleted earlier (GW-99). prefs.look is "glow" now (auto Keep builds use it); My pack = his old default.

## Look -> Glow = NeoEditFX glow set DONE (2026-11-17), mock + engine-live, panel NOT driven live
**Found (drfx + Resolve):** Resolve has `Caption Creator Pack.drfx` in ~/Library/.../Fusion/Templates; its `03 Glow` folder = 22 presets (Full Text: Pop Up, Scale Up, Pop Slide, Fade, Flicker, Tracking, Slide Up/Down/Left/Right, No Animation; Word: Slide Up/Down/Left, Fade, Typewriter; Letter: Slide Up/Down/Left/Right, Fade, Typewriter). Each = Fusion group with Text+ `Template` (StyledText, Size 0.2, Center, Red1/Green1/Blue1 published) + `NeoGlow` group that glows the text image, so the glow takes the text colour.
**In place vs Rebuild:** text, Size slider, caption height, hide, and colour (white/red per caption, `c.color`, Red1/Green1/Blue1 on Template) = Live in place. Another glow preset (other animation) = another title = Rebuild. Word-bar Glow untouched (still FLOW Viral Glow; a word-bar recolour on a NeoEditFX caption = style switch = Rebuild).
**Built:** engine `NEO_GLOW`, `neo_glow_installed()` (reads the drfx), `pick_neo_glow` (per caption best timing/length fit via new `rank_caption_styles`, used presets lose 6 pts each, never same twice in a row; No Animation never auto-picked), plan look glow -> NeoEditFX + colour red for Punch/Number; build writes colour only for red (`set_neo_color`, rule 5); apply writes a colour change and counts `color` as a change. Fallback to FLOW Viral Glow (`LOOKS['glow']` kept): pack not installed at plan or build, or a preset Resolve can't insert/read (`NeoMissing` -> `neo_fallback` -> one retry). Panel: preview draws NeoEditFX glow in c.color with glow shadow (was white, no glow), template font after build, Size .2 base before build; colour dot flips white/red keeping the preset (Apply, not Rebuild); Look hint updated.
**Tests:** tests/neo_glow_test.py, tests/neo_glow_panel_test.js (both failed before).
**LIVE (engine script with the lock, ~20:50):** duplicated `GW-01 Spoken 27s` -> `GW-99 Glowtest 27s`, plan look glow: 46 captions on 20 different glow presets, build `GW-99 Glowtest 27s v1` 46/46 verified, read back: every caption title = its preset, Text+ is `Template`, Red1/Green1 match c.color (0 mismatches), Size 0.17 (small). Apply recolour of "George Washington." to red: done 1, rebuild 0, read back 1.0/0.18/0.18. bugs.jsonl 16, no freeze. Not seen by eye in the Resolve viewer (no screen access). **Test timelines left (ask Aiman before deleting):** `GW-99 Glowtest 27s`, `GW-99 Glowtest 27s v1`. His `GW-01 Spoken 27s v1` and saved plan untouched.
**Panel run (Claude drove, 2026-11-18 01:34):** GW-99 test timelines deleted (Aiman OK, read back, 13 timelines). Opened `GW-01 With context 31s`, Captions > Look Glow (hint OK), Start over x2, Build captioned timeline: build finished and saved 01:35:23 (`GW-01 With context 31s v1` replaced in place, 54 captions on 21 different glow presets, 0 red: no punch words), preview drew white glowing "Who are". **Then Resolve CRASHED at ~01:36:15**: SIGSEGV in a Fusion render thread (`Fusion::Image::GetBlurSupport` / FuThreadPool), same family as the 11-16 blur crashes; the panel's next status poll got killed (bugs.jsonl 16 -> 18: status freeze + engine_signal). NeoGlow = a blur per title, so 54 glow titles may be heavy for Resolve's render threads (rule 5). One crash, not proven to be caused by the glow set (the 46-title GW-99 build did not crash). prefs.look is now "glow" (auto Keep builds use it). **Next:** Aiman reopens Resolve; check `GW-01 With context 31s v1` exists and plays; if Resolve crashes again on glow builds, consider fewer/heavier-blur presets out of the set or Look glow back to FLOW Viral Glow.
**Live check (Aiman):** open `GW-99 Glowtest 27s v1` (deleted now), play it: glow captions animate differently line by line; one red line "George Washington.". Captions tab: tap a colour dot -> Apply 1 change, Resolve recolours, no Rebuild.

## Auto Captions on Keep DONE (2026-11-17, 0429d06 + follow-up), mock + engine-live, panel NOT driven live
**Design (engine-side queue, why):** Keep (Find tab `clip_review` status keep, Captions tab `keep`) calls `autocap_add`: queues the clean clip in `FlowTools/autocap.json` (disk = truth: the panel reloads on every install and can be closed). Engine `autocap_next` (HEAVY, so quiet window after) builds ONE clip per run under the Resolve lock: waits out the quiet window, transcribes if no words.json (A1 all off = clear fail, no render), `textscan` like the blue button when no saved placement, `plan` with his saved prefs.json defaults (look, words, size, pacing, rulebook, per-clip place; reuse saved plan), `build` (same path: Fairlight page, import bin, repeat fail-safes), puts back the timeline he had open. Inner commands run via `_inner` (their fail() comes back as a result, so a failed clip never stops the next). Never twice: skipped if the clip has a build (`clip_builds` = shape_family + plan.built) or is queued/building, re-checked at run time. Skip/un-Keep before its turn drops it. A 'building' item left by a dead job is retried once, then failed. Keep never fails because of the queue (`autocap_add` catches).
**Panel:** Review card switch "Keep also builds the captioned timeline" (`#acOn`, prefs.autoCap, default on), `#acOut` shows "Building captions 1 of 2: …" (event `autocap_state`), each result + "Auto captions done: 1 built, 1 failed". `acRun` loops `autocap_next` one job at a time (runJob chain), starts 1.5 s after a Keep so quick Keeps join one run; resumes a queue left on disk at panel start; blue button refuses a clip the queue holds; open clip refreshes to "Up to date ✓" when its build lands. Panel closed mid-build: the engine child may die with the pipe; next run retries it (dedupe stops a double build).
**Tests:** tests/autocap_queue_test.py (order, 1 of 2 fails + 2 of 2 builds, prefs used, dedupe x3, drop, stale retry, audio off, open timeline restored), tests/autocap_panel_test.js (2 Keeps → 1 of 2 / 2 of 2, max 1 job, failure reported, built clip skipped, switch, resume, blue button guard, Up to date). Both failed before.
**LIVE (engine from terminal, panel access request timed out, 2026-11-17 ~20:25):** clip_review Keep on 3 clips: `GW-01 Spoken 27s` skipped ("already has a captioned timeline (GW-01 Spoken 27s v1)"), `GW-02 Spoken 56s` + `GW-01 With context 31s` queued in order. autocap_next x3: 1 of 2 FAILED, 2 of 2 FAILED (both "rendered audio is almost silent"), then idle: queue/fail-report/next-runs worked live. **Cause:** audio track A1 is switched OFF on all three clips in Resolve (read back; even GW-01 Spoken 27s, transcribed earlier). FLOW never switches audio off; left as is (ask Aiman). Added the early "A1 is off" message. Cleanup: un-Kept the 2 test clips (back in FLOW / Clips, made.json review), my 4 test lines trimmed from bugs.jsonl (16; backup bugs.jsonl.bak_autocap_live). **PANEL LIVE OK (Claude drove the panel, 2026-11-18):** Claude turned A1 on for the 3 clips (Resolve only takes SetTrackEnable on the OPEN timeline, read back). Renders stayed silent (-91 dB, even GW-01 Spoken 27s, -24 dB the day before) until Aiman opened + played `GW-01 Spoken 27s` in Resolve; after that both video and audio-only renders had sound again (Resolve-side, cause unknown, FLOW code unchanged). Also found live + fixed (91a8f49): the A1 check read a CLOSED timeline, which Resolve always reports off; now checked after opening. Then Find clips > Review: un-Keep + Keep on `GW-02 Spoken 56s` and `GW-01 With context 31s`: panel "Building captions 1 of 2: GW-02 Spoken 56s…", then "Auto captions done: 2 built." Read back: `GW-02 Spoken 56s v1` 101/101, `GW-01 With context 31s v1` 54/54, both in FLOW / Done, clean clips have 0 titles, his open timeline restored, 15 timelines. bugs.jsonl: the silent-audio fail lines trimmed back to 16 (backup bugs.jsonl.bak_autocap_live2). Not live: Size/colour Live on these new builds (normal build path, tested before), panel switch off.

## Open bug hooks: [] FIXED + test leftovers deleted (2026-11-17), mock-tested only
**Cause:** `cmd_build` copied the plan to the BUILD's own cache key (`remember_build_source`) before the hooks went back on; `replace_hooks` records them only in the CLIP's plan. So the build's plan.json had `hooks: []` and the panel opened on the build (key = build's) couldn't find the placed hook, Remove hook did nothing. **Fix:** `mirror_hooks_to_build(key, built_key)` after `replace_hooks` copies hooks + captions into the build's plan. Test tests/build_plan_hooks_test.py (failed before). **LIVE OK (Claude drove the panel, 2026-11-17 ~18:45, "you do it"):** Start over, Build captioned timeline (`GW-01 Spoken 27s v1`, 44/44), picked "Do you know who this is," > Suggest > Hook #18 > hook on V3/V4, styled "Yes," Glow, Rebuild 2 changes (hook re-placed, 43/43, replaced in place), build key plan.json then HAD the hook (before: `[]`), ✕ Remove hook worked (2 captions back on, tracks gone, button Up to date). bugs.jsonl 16. **Found live:** Remove updated only the clip's plan, so the build's twin plan kept a dead hook. Fixed: `sync_twin_plans(sp)` (same `built_id`) after hook place + remove, test in build_plan_hooks_test.py; stale file fixed by hand. Not live: that sync (installed, mock-tested). Resolve now has 11 timelines: the clean clips, 6 `FLOW hook #…` templates and the test build `GW-01 Spoken 27s v1` (the 2 test hook copies were deleted with Aiman's OK). Old saved plans (7421..., fdde...) stay `hooks: []`, rebuild fixes them.
**Cleanup (Aiman said yes, Claude, script, read back):** deleted build `GW-01 Spoken 27s v1` + all 17 `GW hook ...` copies in FLOW / Hooks / used. Resolve now has 10 timelines: George washington, GW-02 Spoken 56s, GW-01 Spoken 27s, GW-01 With context 31s, FLOW hook #15/#6/#18/#10/#1/#20. Clip `GW-01 Spoken 27s` is open. Cache plan.json of the deleted build stays (disk only). Build GW-01 Spoken 27s again from the panel to test the fix.

## Size floor 1% + placed hooks drawn in the preview (2026-11-17), mock-tested only
Aiman: (1) Size slider stopped at 50%: now 1-160% (`#lpSize min=1`, engine `clamp_scale` floor 0.01, per-caption A- / `clamp_mul` floor 0.01; test textscan_test.py). (2) Hook and combined-word hook invisible in the preview: `lpFrame` only drew the pending pick `plan.hook`; once placed it is `plan.hooks` (records with `words`, `range`) and the captions under it are switched off, so the preview was empty during a hook. Now placed hooks are drawn too (words as spoken, yellow label "on the timeline (Resolve animates it)"). Test tests/hook_preview_test.js (failed before, in check.sh). I read "combined word hook" as the hook made of several words (e.g. "George Washington."); a merged "One caption" is a normal caption and was already drawn: tell me if he meant something else. Stand-in is plain text, not the animated template.

**Visual check in Resolve viewer (Claude, same day, engine `clips_shape` on `GW-01 Spoken 27s v1`, read back each time, restored to 9:16 Fit after):** 4:5 = captions and hook #10 "George Washington." sit on the picture at the same height, fit the frame. 16:9 = same Fusion sizes, so text is only ~1/3 of the frame width (Fusion title Size follows frame HEIGHT: 1080 vs 1920). Consequence: the engine is not shape-aware, so a reshape gives exactly what a Rebuild would, and wide -> tall (16:9 -> 9:16) lands on the normal 9:16 look: no overflow (can't overflow by construction; not tested on a build that was made at 16:9). If captions look tiny on 16:9 use the Size slider (now up to 160%, down to 1%). 9:16 -> 4:5 text is 0.7x smaller. Not live-tested: the placed-hook preview (needs Load preview = a Resolve render): Aiman, reload FLOW on `GW-01 Spoken 27s v1`, Load preview, play over the hooks: the white hook words should show.

**LIVE OK (Claude drove the panel, 2026-11-17 ~18:35, installed e44d1de):** found + fixed while doing it: the Load preview BUTTON never rendered (`onclick=lpLoad` passed the click event as `quiet` = cached_only; test hook_preview_test.js, failed before). Then Load preview rendered, seek to 0.9 s: placed hook #10 shows "GEORGE WASHINGTON." with the yellow "HOOK · on the timeline (Resolve animates it)" label (small because Size 50%). Size slider reached 1% (Live applied 95 captions, Resolve alive), then set back to 50%: Resolve read-back Fusion Size 0.085 on 99 caption clips (4 at 0.102 = A+ ones), same as the Inspector showed before; bugs.jsonl 16. Note: Live in Resolve is ON, so any Size drag rewrites all captions in Resolve (rule 5); fine here, 2 rewrites survived. Preview video of the clean clip was re-rendered (pv_src.json is back).

## Shape / Picture after captions DONE (2026-11-17), mock-tested only, live check pending
Aiman: forgot to set Shape / Picture before captions; they must work after. **Two causes:** (1) panel: the dropdowns sat inside `#fdMakeCard`, which `fdStepApply` dims (`fdOff` = opacity .4 + pointer-events none) at every step except Make, so once a clip was kept/captioned they were unclickable (and the Captions tab had none); (2) engine `clips_shape` only touched the timelines named (the clean clips) and wrote `Scaling` to every video item, titles included.
**Fix:** engine `cmd_clips_shape` now brings the whole family along (`shape_family`: clean clip + every `X vN` / `X FLOW vN` build + builds linked by plan.json `built`) and reshapes each in place (`reshape_timeline`): timeline size (`_set_shape`) + `Scaling` on **V1 footage only** (`footage_items`; captions/hooks/watermark tracks never get a Scaling write). Nothing already right is written ("same"), size + Scaling read back, `make_current` + Media page while editing, current timeline/page restored, no new timelines, no Fusion edit (rule 5), plan.json untouched. `shape`/`fit` = `"keep"` leaves that part alone. After a change made.json `sig` of the reshaped clips is cleared (remake guard) and `pv_src.json` removed (preview video redraws on next Load preview). Events: `clips_shaped` now also has `builds`, `same`.
**Geometry check (read from code):** captions/hooks are Fusion titles placed by normalized `Center` (0-1) and `Size` x SIZE_MUL; `_build` never scales anything by timeline size, so a Rebuild at the new shape would give the same Center/Size as the in-place reshape. Hook `y`/`hook_lines`/records in plan.json stay valid (not rewritten). Visual effect: text height is a fraction of frame height, so going to a NARROWER frame (16:9 -> 9:16) makes the same text wider relative to the frame (check long captions); wider/shorter frames are fine.
**Panel:** new always-active card "Shape and picture" in Find clips (same ids `fdShape`/`fdFit`, outside the dimmed Make card); Captions tab "4 · Captions" has `capShape` / `capFit` (default "Keep as is") for the open clip + its build; confirm first (cancel puts it back), result in `capShapeOut`; Find dropdowns mirror the new value. `reshapeRun` is the shared panel call.
**Tests (fail before, pass after):** tests/reshape_build_test.py (family reshaped, no title/hook Scaling write, plan.json byte-identical, same = no write, keep, refused size, made sig + preview stale), tests/reshape_after_captions_test.js (controls not dimmed at Review/Captions step, Captions tab reshapes open clip, no build/apply run); clips_engine_test.py mock now stores settings. Both in check.sh.
**Live bug found by Aiman's screenshot + my own live run (same day), fixed:** "2 failed… Resolve wouldn't set Fill/Fit" although the write WORKED (Resolve read Scaling 3 after). Cause: Resolve's `SCALE_FIT/FILL` constants are FLOATS (2.0 / 3.0, read live via run_script) but `GetProperty("Scaling")` reads back an INT, and my read-back compared the text '3' with '3.0'. Now `same_scaling` compares numbers. (First guess, "no SCALE_* attributes", was WRONG; `scale_const` keeps a 0/2/3 fallback, harmless.) Test reshape_build_test.py uses float constants like Resolve (failed before). Lesson: mocks must return the same types as Resolve.
**"Now:" label (Aiman asked):** Captions tab shows `Now: 9:16 · Fit (bars)` above the dropdowns. Engine `shape_now` (read only, in POLLS, not QUIET_AFTER) reads size + V1 Scaling of the open clip's timeline; panel `capShapeNow` runs when the Captions tab opens and after a reshape (not polled). Tests in reshape_build_test.py + reshape_after_captions_test.js. Picture reads: Fit = 2, Fill = 3, 0 = project default.
**Live run by Claude (Aiman said "you do it", 2026-11-17 ~17:40, drove the panel):** label read `Now: 9:16 · Fit (bars)`; Picture → Fill (crop) and → Fit (bars) both confirmed in the panel; Resolve read-back after: both timelines Scaling 2, 1080x1920, `v1` still 5 video tracks / 103 caption clips on V2, no new timelines, bugs.jsonl 16. Found + fixed: label stayed stale right after a change (Resolve quiet window answered busy): `capShapeNow` retries every 8 s up to 3x; result text now says "incl. 1 captioned build" also when the build itself was asked for. **Shape live OK too (same run, installed ef858cc):** 9:16 -> 4:5 on `GW-01 Spoken 27s v1`: "Changed 2 timelines incl. 1 captioned build to 4:5 feed" (took ~20 s), Resolve read-back both 1080x1350, Scaling 2, `v1` 5 tracks, 103 captions on V2, hooks on V3/V4 (3 clips each), 28 timelines before and after, button stayed Up to date, no freeze, bugs.jsonl 16. Then back to 9:16: both 1080x1920 Fit, label `Now: 9:16 · Fit (bars)`. Resolve left exactly as found (9:16 Fit). Not checked by eye: what the captions look like at 4:5 in the viewer (read-back only).
**Live check (Aiman):** build `GW-01 Spoken 27s v1` in FLOW / Done with hooks #10, #18. (1) Captions tab, clip open: Shape dropdown = 16:9 (or 4:5), OK the confirm. Expect "Changed 2 timelines incl. 1 captioned build…", button stays "Up to date ✓", no new timeline in Resolve, captions + hooks on V2-V4 look the same in Resolve (just a different frame). (2) Picture = Fit (bars): V1 picture shows bars. (3) Set back to 9:16 + Fill. Watch: no freeze, bugs.jsonl stays 16 lines.

## LIVE CHECK 1 FIXED (2026-11-17), live OK
Bug: after a panel reload + Analyze, the blue button stayed "Build captioned timeline" on a built clip (GW-01 Spoken v4). Cause: `loadSavedPlan` never refreshed the button (no `chgCount()`), and its baseline `origCaps` was taken before caption ids were set (all captions counted as changed). Fix in plugin/index.html `loadSavedPlan`: ids first, then `chgCount()`. Test tests/reload_uptodate_test.js (in check.sh; failed before). **Live (Claude drove the screen):** GW-01 Spoken v4 → Captions → Refresh → Analyze: button greyed "Up to date ✓", pressing it does nothing, bugs.jsonl unchanged (16 lines).
**Check 2 PASS (2026-11-17 05:49-05:59, Claude):** Find clips tab, 5 min with Resolve in front, then 5 min with the FLOW window in front (design: polls only while FLOW focused). bugs.jsonl stayed 16 lines (9 kind=freeze), no new freezes/ folder, same Resolve pid 47785, no red boxes.
**Make clips on an empty timeline FIXED (2026-11-17), mock + live:** `fdNow` with no video on V1 now calls `fdStepApply('video')`, so the step strip resets and the Make clips button shows (it stayed hidden behind the previous clip's "Open Captions"). Test tests/empty_timeline_step_test.js (failed before). Live: `FLOW fresh empty` open → Make clips showed.
**Check 3 live run (Claude pressed Make clips once, nothing Kept/Skipped):** Step 1 (select video → timeline): reopened the existing timeline `George washington` (same file already has one, no duplicate), V1 has George washington.mp4. Then the chain STOPPED with "Could not read the new timeline. Press Refresh." (`fdNow(true)` right after `tl_from_source` failed, probably Resolve's quiet window after the heavy job; panel body stayed stale on `"FLOW fresh empty" has no video on V1` until a second Refresh). Steps 2 (analyse + smart pass) and 3 (make timelines) never ran. After Refresh the panel is on `George washington`, step 4 (source already analysed, GW-01 Spoken Keep + GW-01 With context Skip exist) so Make clips is hidden again. **FIXED after (mock only, NOT live):** `fdNowWait` retries the read up to 10 x 3 s when busy, used after tl_from_source and after the analyse step; test one_button_test.js (busy x2). **Open:** a truly fresh source (no made clips) is still needed to see steps 2+3 live. bugs.jsonl unchanged (16).
Setup left in Resolve (ask before deleting): bin `FLOW fresh test` (George washington.mp4 + empty timeline `FLOW fresh empty`); Master no longer holds the video; open timeline is `George washington`.

## Check 3 LIVE OK (2026-11-17 ~15:55, Claude drove the panel)
Aiman OK'd cleanup: deleted all old GW-01 timelines (Spoken, v4, With context), `George washington`, `FLOW fresh empty`, 13 `GW hook` copies, bin `FLOW fresh test`; moved the video back to Master. made.json of George washington cleared (backup `episodes/m_691d8acd68c0/made.json.bak_before_livetest`). Then selected the video, pressed Make clips once: step 1 made timeline `George washington` from the selected video (hook-template timeline was open), step 2 skipped (already analysed), step 3 ticked S01+S02, tag GW, made 3 timelines in `FLOW clips / To review`: GW-02 Spoken, GW-01 Spoken, GW-01 With context. ~1 min, no freeze, bugs.jsonl still 16. Nothing Kept/Skipped. Note: S01 got GW-02 (tags.json counts kept GW-01 for S02).
**Bin layout + names DONE (2026-11-17), mock + live:** one top bin `FLOW` with `Clips` (new/review/skip/fix; status lives in made.json), `Done` (Keep), `Hooks` (templates + used copies), `Temp` (old builds, scratch, import landing). Engine constants `CLIPS_BIN="FLOW"`, `_BIN_MAP`, `OLD_BIN/IMPORT_BIN/SCRATCH_BIN="Temp"`, `HOOK_BIN="Hooks"`; panel texts updated. Clip names now `GW-01 Spoken 55s` (tag, number, kind, length); remaking archives older same-clip timelines (any length) to Temp. Source media-pool label renamed `GW source` (`rename_source_clip`, label only, FLOW finds it by file path). Tests: tests/bin_layout_test.py (new) + 8 updated. Live: migrated Resolve bins by script (old FLOW clips/hooks/scratch/import deleted when empty), Make clips made `GW-02 Spoken 56s`, `GW-01 Spoken 27s`, `GW-01 With context 31s` in FLOW/Clips, old ones in Temp, bugs.jsonl 16. **Live OK:** Keep on `GW-01 Spoken 27s` moved it to `FLOW / Done`. New clips are numbered in pick order (S01 first; mock test). Hook copies go to `FLOW / Hooks / used` (mock test only, not placed live). Cleared: 3 old timelines in Temp, made.json backups. Existing numbering left as is (GW-02 Spoken 56s = S01). Numbering quirk: S01 is GW-02 because tags.json counts kept GW-01 for S02.

## Rebuild left the button on "Rebuild 2 changes" FIXED (2026-11-17), mock + installed, live recheck pending
Live (Aiman, GW-01 Spoken 27s v1, 4 hooks): Rebuild worked (replaced in place, 4 hooks put back, 102/102, bugs.jsonl unchanged) but the blue button stayed "Rebuild 2 changes". Disk plan + Resolve were fine (read back: 0 rebuilds needed, 87 captions). Cause: the `built` handler swapped `plan.captions` for the engine's list (87, fewer than the 89 table rows, the 2 changes were baked in) without redrawing `#tbl`; `chgCount` walks the table rows, hit a missing caption, threw, so `chg` stayed {2,2}. Fix: `renderPlan(true)` when `r.plan_captions` arrives. Test tests/rebuild_fewer_caps_test.js (failed before, in check.sh). **Live check (Aiman):** reload is automatic; on GW-01 Spoken 27s v1 press ✕ Remove on a hook, then Rebuild: button must end "Up to date ✓", table count matches.

## Hook copies into FLOW / Hooks / used: LIVE OK (2026-11-17, Aiman clicked, Claude read back)
Built `GW-01 Spoken 27s v1` (landed in FLOW / Done), placed hooks #10, #1, #18, #6 from the panel. Resolve read-back: `FLOW / Hooks / used` holds `GW hook 10`, `GW hook 1`, `GW hook 18`, `GW hook 6`; library timelines (`FLOW hook #15/#6/#18/#10`, new `#1`) stay in `FLOW / Hooks`. No freeze, bugs.jsonl still 16. Test copies left in Resolve (ask before deleting): build `GW-01 Spoken 27s v1` + 4 used copies.

## Resolve crash 05:17:03 (2026-11-17), MITIGATED (mock-tested, NOT live)
Same Resolve bug as 07:31 on 11-16: SIGSEGV in fusionscript `RemoteApp::Connect` (DoStartScripting thread) while a FLOW poll connected (`tl_video`, Find tab poll `fdTick` every 10 s; freeze folder freezes/20261117_051723, stuck_call scriptapp). 12 s earlier Resolve made a timeline backup ('GW-01 Spoken' backup 05:16:51). Resolve log: logs/LogArchive/ResolveDebug_C1.txt. Aiman reopened Resolve. Second one 05:20:13: a poll hung 20 s while the reopened Resolve was still starting (template scan); Resolve itself was fine (raw connect 0.0 s after), but FLOW said "force-quit". **Built:** (1) panel `fdTick` only while the FLOW window has focus, backoff `FD_GAPS` 10/30/60 s (same result or busy = slower, change = 10 s), focus checks at once (max every 5 s); (2) engine `poll_quiet_reason`: polls answer busy within 90 s of Resolve starting (`resolve_age`, FLOW_START_QUIET_S) and 20 s after Resolve's own backup/save/template scan/sleep lines in ResolveDebug.txt (`resolve_self_busy`, FLOW_SELF_QUIET_S); (3) a hung poll emits `busy` ("Resolve settling…", no thread sample) instead of the force-quit error. Tests resolve_self_busy_test.py, find_best_test.js (backoff). Live check: leave the Find clips tab open ~5 min with Resolve in front; no freeze toasts, bugs.jsonl gets no new freeze lines. Was the idea: `fdTick` only when the FLOW window has focus (`document.hasFocus()`), back off 10→30→60 s when nothing changes, and treat Resolve's own backup/save lines in ResolveDebug.txt (last ~20 s) as a quiet window.

## Repeat-build fail-safes DONE (2026-11-17), mock-tested only, NOT live
Nothing changed = nothing runs. Panel `upToDate()` = built + no caption edits + `liveSigNow()===liveSig` (placement/size count). Blue button: "Up to date ✓" is disabled and `planAndBuild` returns early (also guards double presses, `planBusy`); a drag with Live off reads "Apply placement". Apply on a deleted build (`apply_missing`) now asks before a full build. Make clip guide "Build + preview" skips the build when already built and unchanged. Saved-plan load sets `liveSig` (reload no longer re-applies every caption). Make timelines on the same picks: engine `clips_make` skips a clip+version whose timeline still exists (any bin) with the same `sig` (`make_sig` = cuts + shape + fit + punch + fade + cut mode; older records with no sig count as same), returns `same`; panel asks "Make again anyway?" and reruns with `remake:true, only:[[id,variant]]` (old copy moves to Old as before). Tests remake_guard_test.js, remake_guard_engine_test.py, clips_engine_test.py updated. **Live OK (Claude drove the panel, 2026-11-17):** S02 ticked, Make timelines -> dialog "Already made, same settings: GW-01 Spoken, GW-01 With context" -> Cancel -> "Made 0 timelines", Resolve timelines unchanged, bugs.jsonl unchanged. Test tests/repeat_build_test.js. **Live check (Aiman):** after a build the blue button is greyed "Up to date ✓"; pressing it does nothing.

## Live in Resolve LIVE OK (2026-11-17)
Aiman live-checked on GW-01 Spoken v4: dragged caption low → "Live: Applied 96 captions on GW-01 Spoken v4. No rebuild."; Resolve viewer matched the preview ("bro?" under the video), no freeze, bugs.jsonl unchanged (9 lines), hooks kept (V5+V6, 7 captions off). Watch: a height drag rewrites all 96 captions (rule 5 crash risk), survived once.
Bug found + fixed same check (65f5717, mock + live): after "Rebuild 2 changes" the button still said "Rebuild 2 changes" (saved plan kept `edited`, panel draft.json kept "2 unapplied edits"). `built_done` clears both; panel saves the cleared draft at once. Live: button now "Up to date ✓". Old draft kept as cache/3ece916a80a3/draft.json.stale, plan backups plan.json.bak_edited (3ece…, 72af…), delete later. Note: build log "0 hook layers" counts only plan.hook template layers, not hooks put back (log "Put 2 hook(s) back").

## (was) Live in Resolve, mock notes
Panel: "Live in Resolve" switch (default on, prefs.live) above Build/Apply. After a build, any preview edit (drag height, size, colour, text, hide) is applied to the built timeline by itself through the same `apply` path: debounced 1.5 s (2.5 s for height/size, which rewrite every caption = crash risk, rule 5), one apply in flight, waits while a job runs or a word-strip drag is active, signature check (`liveSigNow`) prevents loops, no build if the timeline is gone (`apply_missing` only logs), timing / style-kind changes still need Rebuild. Before the first build nothing is applied. Also fixed (98a9cba): pack captions ignored the dragged height. Tests: tests/live_apply_test.js, pack_height_test.py. **Live check (Aiman):** build on GW-01 Spoken, drag the caption low in the preview, wait ~3 s, Resolve should follow; watch for Resolve freezes/crashes (FlowTools/bugs.jsonl). If Resolve is unstable, switch off Live and tell me.

## ONE button "Make clips" DONE (2026-11-17), mock-tested only, NOT live
Panel `#fdAuto` (top of "This video", shown at steps video/make): no video on timeline -> `tl_from_source`; not analysed/no picks -> analyse + smart pass (`fdFindRun`, extracted from the Find button); empty tag -> initials of the file name (George washington -> GW); ticks Claude's picks (else top 3); runs `fdMake`; refreshes the step to Review. A failed step stops the chain with the engine's message. Step-by-step buttons (Use selected video, Find best clips) moved into Advanced. Keep/Skip stays manual. Test tests/one_button_test.js. Not done: auto Captions Build on Keep; live test (Aiman: select the video, press Make clips on a fresh bin).

## Use selected video DONE (2026-11-16), mock-tested only, NOT live
Engine `tl_from_source` (QUIET_AFTER): makes a timeline from the media pool clip (`GetSelectedClips`; none selected -> the only video in the open bin). Edge cases handled + tested (tests/tl_from_source_test.py): 2+ selected, not a video (audio/timeline/still/offline), none/many in bin, name taken (numbered), same file already has a timeline (reopens it, no duplicate), Resolve refuses, selection API missing, fps mismatch note, V1 read back. Panel: "Use selected video" button in "This video" when the open timeline has no video (tests/source_btn_test.js). Not handled: several videos at once (use Advanced > Pick video(s)). Live test: Aiman selects George washington.mp4 in the Media Pool, presses the button.

## Guided Find clips DONE (2026-11-16), mock-tested only, NOT live
Engine `flow_step(analysed, smart, made)` (video -> make -> review -> captions) rides on `tl_video` as `flow_step`, from disk (smart.json, alive made.json statuses). Panel: step strip + hint in "This video" card, only the current step's card active (others dimmed `.fdOff`), step 4 shows "Open Captions" (switches to Captions tab). Analyze/Smart pass/Load picks/Copy path/proxies/YouTube already folded in one "Advanced" fold; "Find again" renamed "Redo analysis". Tests: tests/flow_step_test.py, find_best_test.js (step strip). Engine commands unchanged. **Next:** Aiman live-checks the Find tab (step strip follows Make / Keep clicks within ~10 s poll); short names step 5 live test still open.

## Resume here — 2026-11-16 (late, Claude Code → Codex)

**Short names: tag rename + hook names DONE (2026-11-16), mock-tested only, NOT live.** Engine `rename_tag` (args old, new; renames all `GW-NN ...` clips + builds + `GW hook N` copies, moves tags.json tags/counts, refuses clashes/used tags); panel "Change tag" button per source (confirm first). Hook copies that collide are now `GW hook 6 #2` (was `GW hook 6 2`, read like hook 62). Tests tests/rename_tag_test.py, short_names_ui_test.js. **Disk (measured, nothing deleted):** FlowTools 4.3 GB = FlowEnv.sparseimage 2.3 GB, cache 772 MB (104 folders; biggest a79b6701ef41 197 MB, m_e7cd68920047 54 MB, m_8407d7ae4c2d 53 MB), py 614 MB, models 549 MB, episodes 103 MB, freezes 7.5 MB; ~/Downloads/flow_build 19 MB (install backups). Ask Aiman before deleting any. **Still open:** step 5 live test (Aiman clicks), backlog ("Hey" own space, captions redesign step 4/bug #6, bug #9) not started.

**Short names part 2, step 4 of 5 DONE (2026-11-16), mock-tested only, NOT live.** Panel (Find clips > Make timelines): one "Short tag" box per source (prefilled from engine `episode.tag` = saved tag), sent as `tag` to `clips_make`; Review card has one rename box + Rename button (selected clip, calls `rename_family`, list names update from `renamed` map). Test tests/short_names_ui_test.js (in check.sh). Not done: step 5 = install + live test (make with tag GW, rename family, Keep, hook, v2 build). Tag rename for all clips not built.

**Short names part 2, step 3 of 5 DONE (2026-11-16), mock-tested only, NOT live.** New engine command `rename_family` (args `timeline` = clip or any build, `name` = new clip name; emits `renamed` {renamed, old_key, new_key, family}). Renames the clean clip + all its `vN` / `FLOW vN` builds (not the Old bin ones' other families), moves cache folder + plan/draft/made.json via new `rename_group` (split out of `rename_kept`). Refuses empty names, names ending `vN`, hook-like names, and names another family uses. `rename_kept` (Keep) now leaves short names alone (no `Current edit - …`). Test tests/rename_family_test.py; check.sh passed. Not done: tag rename (GW→XY for all clips + hooks), panel UI (step 4: ask tag per source, send `tag` to clips_make, one rename box calling `rename_family`), live test (step 5).

**Short names part 2, step 2 of 5 DONE (2026-11-16), mock-tested only, NOT live.** `cmd_make` (args.tag, else saved tag) names clips `GW-01 Reordered` (stable number per source+clip via tags.json `clips`), long name stored in clip Comments (read back) and made.json `long`; no tag = old long names. `next_name` gives `GW-01 Reordered v2` for short sources; `FLOW_SUFFIX` is now `_BuildSuffix` (matches old `X FLOW v2` and short `GW-01 .. v2`, never plain `Edit v2`); `HOOK_LIB` matches `GW hook 6`; hook copies named `GW hook 6` when the timeline is short-named. `archive_old_builds` handles both styles. Test: tests/short_names_test.py (extended); check.sh passed. Not done: panel does not send `tag` yet (step 4); family rename (step 3, also lines ~3340-3420 rename code still assumes old names); `_hook_apply` name collisions use free_name (`GW hook 6 2`).

**Short names part 2, step 1 of 5 DONE (2026-11-16), offline only.** Engine helpers in `engine/flow_engine.py` (before `_campaign_dir`): `clean_tag`, `set_tag/get_tag` (FlowTools/tags.json), `next_clip_number`, `clip_short_name` (GW-01 Reordered), `short_build_name` (… v2), `short_hook_name` (GW hook 6). Not wired into make/build/hooks yet. Test `tests/short_names_test.py`; full check.sh passed. Next: step 2 = engine uses the names + long name in Notes/plan.json; step 3 family rename event; step 4 panel UI (ask tag per source at FLOW start); step 5 install + live test.

**Short names part 1 DONE (27fe067, 2026-11-16), mock-tested only.** `flow_base` resolves saved `built_id` → `source_id` before legacy name lookup. `_build` saves both IDs in source and per-build plan.json, preserving older build links when later builds replace the source plan. Regression `tests/build_source_id_test.py` failed before the fix and passes after (renames with/without FLOW suffix, duplicate names, missing source, persistence, later builds, legacy fallback). Full `bash scripts/check.sh` passed; `bash scripts/install.sh` passed (backup `~/Downloads/flow_build/backup_20261116_093841`), installed engine matches checkout. No live Resolve calls or timeline edits/deletes; event protocol and panel files unchanged. Existing renamed builds without IDs are NOT repaired automatically. Main checkout; implementation pushed; this checkpoint committed/pushed separately. Untracked `.codex-attachments/` preserved. Running project/timeline/panel state unknown. Next: short names part 2 only on request; stop here.


**Resolve crash 07:31:02 (mitigated, quiet window):** SIGSEGV in Resolve's own fusionscript `RemoteApp::Connect` (script connect) while Resolve ran an AVF hardware encode right after a build (S02 Spoken FLOW v2 had finished + saved at 07:30:59; v1 archived to Old). Trigger = a panel poll (`tl_video`) connecting during Resolve's background encode. Mitigation shipped: heavy jobs (QUIET_AFTER) write FlowTools/quiet_until = now+15 s; polls (status, tl_video) answer busy without connecting until then; panel retries status after; Find tab polls every 10 s. Test tests/quiet_window_test.py. Resolve bug itself can't be fixed by FLOW. Also: the poll that was connecting at the crash hung forever inside `scriptapp` (unwatched), holding the lock + panel queue; killed by hand, and the connect is now watched (CONNECT_LIMIT 20 s, tests/connect_watch_test.py). Evidence: logs/LogArchive/ResolveDebug_C1.txt crash dump. Aiman will finish S02 Spoken v2 checks himself.

**Shape + font (f5892ba, live ~07:30):** Aiman wants 9:16 **Fit (black bars)** like a Reel. Find-clips timelines restored to 9:16 Fit; S02 Reordered rebuilt as **FLOW v9** (1080x1920, Scaling 2=Fit, 45/45, Hook #6). Shape/Picture dropdowns now confirm before reshaping all made timelines (Aiman had picked 16:9 → that's why builds went wide). Preview now uses the template's real font/size (`plan.fonts` read at build: Minimal Word Slide Up = Inter SemiBold). Accepted S02 Spoken FLOW v1 is 9:16 but **Fill (Scaling 3)** — rebuild only if Aiman asks. Panel dropdown still shows Fill: Aiman should pick Fit.

**Word-strip styling DONE (57aa6f5, Claude Code ~06:30):** Codex's Suggest (caption styles + hooks for the exact picked words, preview card) and **+ One caption** (Pending/Applied line + ✕ Restore) verified in the live panel on the disposable S02 Reordered FLOW v2. Live bugs fixed with tests: (1) `apply` edited a timeline that wasn't current → Resolve silently ignores `SetClipEnabled` (proved live) → `make_current()`; (2) split pieces kept the parent's `w0`; (3) Apply hid the old captions before the merged one was rebuilt (words vanished) → old captions stay on until Rebuild; (4) the group/Restore line moved above the strip (the floating bar covered it). Rebuild (engine) made **Reordered FLOW v3** (in Skip, next to its source) with "makes a lot of views every" as one caption, 42/42.
- **Rebuild keeps hooks — FIXED (live):** `cmd_build` takes `plan.hooks` off (unhook_captions), builds, `replace_hooks` puts each back via `_hook_apply` (a failing hook is logged, never fails the build), then reopens the build. Live: Rebuild → Reordered FLOW v4/v5 with Hook #6 on V3–V5, its 2 captions OFF, merge kept. Test tests/rebuild_hooks_test.py.
- **Style fit calculated (live):** `suggest_caption_styles` = timing (animate-in by type + chars/30 cps vs said time + 0.25 s hold) × screen length (32 chars) × word-count suit; reason names the shortfall. Live "As the president?": 100/87/87/82. **Best pick (live):** top caption + top hook get ★ Best fit + `why_best`; best caption preselected (1/Apply uses it); score adds +8 for no Rebuild, +4 same family.
- **Caption table folded (live):** behind "List view ▸" (prefs.listView), word strip is the main editor. Keys done (live): H Suggest, M + One caption, 1–4 use that card (number badges), ignored while typing; Undo resets the hint. Note: "Pending Apply" shows on Reordered FLOW v3 only because that build was run from the engine with edited flags in the plan.

**Current checkpoint (Codex, 2026-11-16):** Aiman chose one shortest version. Review panel marked S02 Spoken 30 s Keep and S01 Spoken 56 s, S02 With context 37 s and S02 Reordered 31 s Skip (“Keeping the shortest version”); live UI showed 1 Keep / 3 Skip. On the kept S02 Spoken, panel Analyze → My pack, 1 word → Build made **George washington 0m49 - George Washington people being - Spoken FLOW v1** with 119/119 captions. Panel Hook ↑ #6 Shine on “People being mad at you pays,” yielded 3 lines and 6 switched-off captions. Locked Resolve readback confirmed the built timeline is in **Keep**, V2 has 119 clips with 6 disabled, V3–V5 each have one hook layer at frames 608, 624 and 630 relative to timeline start (30 fps), all ending at 655. The hook is ~20 s into this as-spoken version; the skipped Reordered FLOW v2 places it at the start. **Aiman played the kept output in Resolve and reported it flawless and working perfectly.** Original S02 Spoken also remains in Keep; no timeline was deleted.
- **Other work:** panel hook on S02 Reordered FLOW v2 passed live before the shorter version was chosen (3 layers, 2 captions disabled; “Pace,” corrected to “pays,”). It remains a separate built timeline; its parent review item was marked Skip. Maintenance commits `ee26070` and `ef7afa5` archive dead-PID artifacts and unify new bug timestamps to UTC ISO milliseconds. Both passed regression and full checks, installed and pushed. Existing bug entries unchanged.
- **Next:** The chosen S02 Spoken FLOW v1 is accepted after Aiman's playback review. Wait for his next FLOW task; do not rebuild or switch versions without a new request.


**Goal now:** fresh end-to-end run on ONE video (George washington.mp4): find clips → make timelines → captions → hooks.
Aiman cleaned the project: everything else moved to `FLOW clips/Old (delete me)` (he deleted some himself).

**Done this session (all pushed to main, installed):**
| Commit | What | Tested |
|---|---|---|
| d2b7347 | every Resolve call watched (`Watched` proxy + heartbeat `freezes/beat_<pid>`, `flow_freeze.py --calls`), per-call limits `SLOW_CALLS`, default 90 s | **live**: caught `SetCurrentFolder` stuck 90.1 s during a build import, sampled, logged, killed engine |
| 3c54927 | `FlowTools/bugs.jsonl` bug log (fail/crash/freeze/resolve_gone/engine_signal), crash dumps `freezes/crash_<ts>/`, Resolve-died check, disk check (`FLOW_MIN_FREE_GB`), panel reports engine signal exits | signal message live (SIGTERM); rest mock |
| dd7d0c1 | **cross-process Resolve lock** `flock FlowTools/resolve.lock` (`resolve_lock`): polls (`status`,`tl_video`) emit `{"type":"busy"}` and exit 0, jobs wait `FLOW_LOCK_WAIT` (20 s) then fail naming holder. Cause: panel `tl_video` poll (GetClipProperty→MediaPropCache) ran during a terminal build import → Resolve deadlock | mock + live runs since: no freezes |
| 4846f81 | Review list drops timelines deleted in Resolve (`_alive_made`, made.json NOT rewritten); Refresh/Find tab re-read; freeze tests set `FLOW_FREEZE_SAMPLE=0` (were sampling live Resolve → flaky) | **live**: list shows exactly 4 |
| 06fa98a | engine leaves via `hard_exit()` (flush, atexit, `os._exit`): fusionscript thread segfaulted in `RemoteApp::FindLocalObject` during Python teardown = the "Python quit unexpectedly" popups | live: 5 status runs, 0 crash reports |

**Live pipeline state (Resolve 21.1, project MajlakRebel_Campaign, ~04:58):**
1. Step 1 done: Find again → Claude 2 picks (S01 0:22–1:18 56 s, S02 0:49–1:18 29 s). Old picks in smart.json.bak.
2. Step 2 done: Make timelines → 4 in `FLOW clips/To review` (S01 Spoken; S02 Spoken / With context / Reordered), 1080x1920.
3. Step 3 done: S01 → "George washington 0m22 - Mike Majlak meets George - Spoken FLOW v1", 228/228 captions (look "My pack",
   1 word each), key 94f4d2622427, original untouched.
4. **Step 4 done (live, ~05:05, via engine hook_suggest/hook_apply with the lock, not the panel UI):** words "who are you guys
   dressed as?" (frames 108032–108074), preset 15 (top score 0.83). Read back: V3 108030–108074 "who are you guys", V4
   108044–108074 "dressed as?", 6 captions under it disabled (222/228 enabled). Copy "FLOW hook 15 - who are you guys dressed
   as" in `FLOW hooks`. No freeze, bugs.jsonl unchanged. Undo = hook_remove.
5. **S02 Reordered captioned (live, engine run with lock, ~05:10):** "George washington 0m49 - George Washington people
   being - Reordered FLOW v1", key 8abd25a5e62e, 45/45 verified (plan args look "pack", words 1, size small; 45 caps for 31 s:
   check words-per-caption matches the panel's "My pack" prefs). No hook yet.
6. **Bin bug FIXED (live):** `place_next_to` puts build/tighten/reorder output in the source's bin (Old bin source → To review), read back. Live: S02 rebuilt as Reordered FLOW v2 with FLOW hooks current → landed in To review; v1 archived to Old. Test tests/build_bin_test.py.
7. **Aiman checked by eye (05:20): captions + hook on the open FLOW v1 timeline look correct before and after the hook.**
8. **NEXT:** Aiman watches S01 FLOW v1 (hook) + S02 Reordered FLOW v1; hook for S02 on "People being mad at you pays"; then
   Review (Keep/Skip/Fix). Hook via the panel UI (word strip → Hook ↑) is still untested live this run.

**Notes for next agent:**
- Drive the panel (Electron window, bundle com.github.Electron), not terminal engine runs, for live tests; if you run the engine
  from a terminal the lock now protects Resolve, but ad-hoc scripts must call `E.resolve_lock("tidy")` and exit with `os._exit`.
- Dead-PID beat/fault files are archived on startup since ee26070 (see current checkpoint).
- bugs.jsonl lines 1 (04:21 fake freeze from an old test) can be ignored; Aiman may move freezes 040551–042101 to Bin.
- New bugs.jsonl timestamps use UTC ISO milliseconds since ef7afa5; older entries retain their original format.
- Backlog after hooks: Apply rewrites every caption. (Captions redesign step 4 / bugs #6, #9: done, see bug log.) ("Hey" own space: done, Aiman checked.)

## Older notes — 2026-11-16

- **Captions redesign step 1 done, Live OK from a script** (hook removes the captions under it). Bugs fixed live: clean timeline
  gone → no plan found (now falls back to the clip key); `SetInput` returns None even when it works (now reads text back).
- **His feedback on HOOKTEST, now a rule:** "Hey," (half-covered caption) overlapped the hook. Resolve can't shorten a title and
  Fusion `Blend` can't be keyframed from a script (tried live: ConnectInput False). So a caption that runs into the hook is
  removed and its outside words move onto the touching caption before/after (else dropped). Live on `HOOKTEST2 George Spoken v1
  copy`: removed 3, "to meet you." → "to meet you. Hey,", hook alone from 276, "by the way." kept. Long joined text may need a
  size check (title size isn't recomputed).
- **Step 2 built (mock-tested only):** plan once per clip. `build` saves the plan it gets to `cache/<key>/plan.json` (atomic);
  `plan` with `reuse:true` returns that saved plan (`saved:true`). Main button: reuses the in-memory plan, else the saved one.
  **Start over** (press twice in 4 s) = fresh plan, shown in the preview, no auto build. Tests: `plan_once_test.js`,
  `plan_once_engine_test.py`. Not live yet: Build from the panel on a clip with a saved plan.
- Test copies to delete later (Bin, by him): `HOOKTEST …`, `HOOKTEST2 …`, orphan `FLOW hook 6 … president 2` in FLOW hooks/used.
- **Step 3 built: Apply in place (engine `apply`, panel main button becomes "Apply N changes" after a build).** Writes only
  changed captions onto the built timeline's own titles: text, size (base sizes saved in plan.json after a build; worked back
  out for older builds), colour within FLOW Viral flat/glow families (Red1/Green1/Blue1), height, hide (DeleteClips). Timing
  changes and other-kind style switches come back as `rebuild` (panel keeps them marked → Rebuild with my edits). Missing build
  → `apply_missing` → panel builds. Hook ↑ now returns `removed_at`/`texts` and updates the saved plan, so Apply matches.
- **Live (script) 2026-11-16 on `APPLYTEST2 George FLOW v1`:** done 2, hidden 1, style switch reported, 4 s, Resolve alive after.
  First try (`APPLYTEST …`, rewrote all 76 captions) → **Resolve segfault in Fusion blur render thread** 6 s later. Same crash at
  01:56 right after a hook test (logs: `logs/LogArchive/ResolveDebug_C2.txt`). Hardening: touch only changed captions,
  `comp.Lock()/Unlock()` per edit, park Resolve on the Media page during edits. One clean run so far: watch it.
- Tonight's Resolve problems in its log: mutex hangs (00:52, 01:04, 01:07, 02:21 force-quit) and blur crashes (01:56, 02:22).
- **Panel Apply: Live OK** (he applied edits, no freeze). His bug: Hook ↑ #4 on "Thank you, sir." removed 10 captions and
  marked "would you ever consider starting a podcast" yellow: the hook ran for the preset's own length (~4 s). Fixed: `hook_end`
  = last word end + 0.6 s (min last word start + 1 s), same in panel, build and suggest. Mock/offline only.
- **Panel reload lost his view** (install → auto-reload wipes panel memory + its Undo). Plan was safe on disk. Fix: on Analyze
  (also at startup) the panel asks `plan` with `only_saved` → shows the clip's saved captions; engine answers `no_plan` if none.
- Seen on `APPLYTEST2 George FLOW v2`: a Build from a FLOW build whose clean timeline is gone stacks new captions (V6) over the
  old ones (V2, switched off). Works, but messy: build from a clean copy.
- **Reopen on the build itself:** `tl_key` includes the timeline name, so `X FLOW v2` has another key than the clip it was
  built from, where the plan lives. `adopt_built_plan`: no plan for this key → copy the plan whose `built` == this timeline name.
  Live-checked on his cache (ad747c… adopted 209 captions from f67b20…). **Panel Live OK** 2026-11-16 (captions show after
  reload; auto preview no longer fires on reload).
- **Hook length (his bug x2):** hook ends at last word + 0.6 s (min +1 s after its start) but **never past the next spoken
  word's start** (`hook_end(words, fps, next_start)`, panel same math). Before, "who this is," swallowed "bro? God bless.".
- **Auto word (his idea):** Hook ↑ adds the next word if it finishes the sentence (or a neighbour when only 1 word is picked,
  <0.5 s gap), coloured teal with "+", toast + "added by FLOW" in the picker, "Don't add" button. Mock-tested only.
- **FLOW's own hook undo (his bug: Cmd+Z did nothing, hook words invisible after reload).** Resolve's Cmd+Z doesn't undo
  script edits. `hook_apply` now **switches off** (SetClipEnabled False) the captions under a hook instead of deleting them and
  saves a record in plan.json `hooks` (clips, switched-off starts, moved-word texts, removed caption dicts). `hook_remove`
  deletes the hook clips + its empty tracks, switches captions back on, restores texts + plan. Panel: yellow hook words and a
  "Hook #N: words ✕ Remove" tag come from plan.hooks (survive reloads). Apply/hook_captions skip switched-off clips.
  Captions touching the hook only by lead-in frames are left alone. **Live (script) OK** on APPLYTEST2 v2: place #10 on
  "who this is?" → 3 off, ends at "This"; remove → 2 clips gone, 4 back on (before lead-in fix), tracks cleaned.
  Old hooks (deleted captions, no record) are only removable as clips; their captions are gone.
- **Robustness pass (his ask: "learn from the errors").** 6 design rules now in AGENTS.md (engine decides/panel shows, never
  delete/switch off, disk is the truth, read back, touch little, regression test per bug). Applied: `hook_suggest` returns the
  engine's `range` (panel uses it); `hook_applied.range` overrides the panel's; Apply hides by switching off and un-hide
  switches back on (never the captions a hook switched off). Live (script): suggest range ends at "This" (108115); hide
  "George." → off, un-hide → on, no rebuild; hook #10 untouched.
- **Full panel run 2026-11-16 03:28–03:45 (Claude drove the panel), all 4 steps passed live:** Make timelines (George 0m22
  S01, 1 clean timeline) → Build captioned timeline (215/215, ~5 s, styles reused, no title insert) → edit + Apply 1 change
  (Resolve viewer shows THAT'S, no rebuild) → Hook ↑ #1 on "who are you" (3 off, "guys" kept) → ✕ Remove (3 back on, tracks
  deleted) → Hook ↑ #4 (ends at frame 43 = "guys" start). Resolve stayed up after the style-cache fix.
  Bug log from that run:
  | # | Bug | State |
  |---|---|---|
  | 1 | Old timeline's word strip + hook tag stayed after switching clips | Fixed (61cc75d) |
  | 2 | This clip's transcript has no capitals/punctuation ("who this is george george") | Fixed: whisper itself wrote it that way (it copies the style it starts in). Every whisper run now gets `--prompt` (WHISPER_PROMPTS[0], no question marks: a question prompt made it write "- " dialogue dashes), retries once with prompt 2 if `punctuated()` says no, and `clean_word` strips dashes. Live: George 0m22 re-analyzed in 27 s, 223 words in sentences. Saved plan of that clip is still lowercase: Start over to re-plan |
  | 3 | "Build failed." without the reason | Fixed: shows the engine's message |
  | 4 | Build froze Resolve again at "Collecting 1 caption styles" (same deadlock signature, sample saved) | Mitigated: `cached_styles` finds saved styles from ANY clip by the name in FieldsBlob (`style_blob_tag`, exact); was never matching before (titles are all "Fusion Title" in a .drt). Default on. 1 clean build so far |
  | 5 | Live preview empty after a build when captions came from the saved plan | Fixed: preview loads after build |
  | 6 | "Rebuild with my edits" big blue next to Apply: easy to hit, freeze-prone | Fixed: Rebuild is a plain button now (Apply is the only blue one), tooltip explains the risk. Mock-tested only |
  | 7 | Placement hint said "Press Rebuild" though Apply does it | Fixed |
  | 8 | Hook picker said "covers 0.8 s of the next captions" (stale since hook_end) | Fixed |
  | 9 | While a hook is being placed the counter briefly says "3 lines changed, press Apply" | Fixed: `hookPlacing` flag, counter says "Putting the hook on the timeline…" and Live waits; counter also says "Updating Resolve by itself…" when Live is on. Test in word_edit_test.js. Mock-tested only |
  | 10 | Build froze again at 03:55 (after Start over). Freezes at 03:32 and 03:55 both started seconds after a preview render (pvsource); the 03:39 build with no render before it went through. Sample: main thread in libFusionPage on a mutex | Hypothesis fix: `settle_after_render` (build waits until the last render is FLOW_SETTLE_S=8 s old) + build parks Resolve on the Media page. Untested live |
  | 11 | Froze again 04:03 at "Importing the new timeline…" (styles reused, no inserts, settled, Media page). So the trigger is `ImportTimelineFromFile` of built.drt (223 Fusion titles), not the style insert | Freeze catcher added: `engine/flow_freeze.py` (watchdog samples Resolve BEFORE stopping, saves steps + context + summary to `FlowTools/freezes/<time>/`, error names the folder). Next freeze = exact data |
  | 12 | Theory from the samples: the deadlock always includes `MediaPropCache::QueryProps` (media pool props/thumbnail) racing the import's Fusion title loads; at 04:03 the Media page showed the bin the new timeline lands in | Build now parks on the Fairlight page (`FLOW_BUILD_PAGE`) and imports into an empty `FLOW import` bin, then moves the timeline back. **Live-tested 2026-11-16: George 0m22 built 223/223 verified, no freeze** |
  Note: a placement/size change makes Apply rewrite every caption (many Fusion edits = crash risk, rule 5). Watch it.
- **Next:** live-test steps 2+3 in the panel (Build once → edit → Apply), then "Hey," own space (move leftover caption clear of
  the hook instead of joining it, his choice), then step 4.

## Follow timeline (2026-11-16, steps 1-6 done, live test half done)
- Live test found 2 bugs, fixed + tests: Build label plain until first edit; "follow: waiting: a job is running" never re-checked (now re-checks when the job queue empties).
- Next: redo live test (open 0m49 Reordered in FLOW clips > Skip, edit a caption, open 0m22 Spoken in Keep, click FLOW -> Switch/Stay bar, Switch, go back -> edit back). Then step 9 docs.

## Next: short names (user asked 2026-11-16, style chosen: "GW-01 Reordered")
- At FLOW start: ask a short tag per source video (e.g. GW). Clips: `GW-01 Reordered`, builds `GW-01 Reordered v2`, hooks `GW hook 6`. Long original name kept in clip Notes/metadata. One rename place in the panel renames the whole family.
- WATCH: user hand-renamed a build to "Current edit - 0m22 Mike Majlak meets George FLOW v1": flow_base finds sources by NAME, so renames break the link. Link by stored id/metadata (plan.json / clip property), not name, before adding renames.
- Clutter done 2026-11-16: Reordered FLOW v1-v8 + 9 unused hook copies moved to Old (delete me). Kept: Reordered v9, Spoken v2, 0m22 build, hook copies in use (15 "50 The 2", 15 "who are you", 6 "pays 8", "pays 9").
- Disk clutter (caches/renders) not measured yet: measure, show list + sizes, ask before deleting files.


## Reopen keeps the preview (latest)
Panel reopen: `loadSavedPlan` calls `lpLoad(true)` -> `pvsource {cached_only:true}`; engine returns the cached `pv_src.mp4` or `none:true` (never renders). Red boxes now say "text in the footage" and only draw over a loaded video; cleared on plan switch. Test: `tests/reopen_preview_test.js`. Live-tested by Aiman (Resolve): reopen brings the preview back, works good.


## Live in Resolve: verified live
Aiman tested Live in Resolve (drag caption in preview -> Resolve follows by itself): works. Aiman also live-checked: pack caption height via Apply, Make clips on fresh bin, Rename / Change tag, short names step 5 (Build, hook, v2). All work. No open live tests.


## Hook goes on the BUILD after a panel reload (latest)
Found from Aiman's log: after a reload the panel's `built` is empty, so `wsApplyHook` sent no timeline and the hook landed on the open CLEAN clip (GW-01 Spoken, "0 captions switched off") while v2 kept its captions. Now `tgt` falls back to `plan.built` (saved plan's build name). Test: tests/word_edit_test.js (built=null + plan.built). Mock-tested only; Aiman's Rebuild afterwards (v3) put the hook back fine. Live check: reload FLOW on a built clip, place a hook, hint should say it is on the `vN` build and N captions switched off.


## Hook + captions share one height DONE (2026-11-17), mock-tested only, NOT live
Aiman: dragging in the preview swapped hook and captions. Fixed: `place_y` / panel `placeY` no longer flip the hook to the other half at y .55; hook sits at the caption y. Engine `move_hook_tools(tools, y)` shifts every hook line's `Center` by one delta so the block of lines is centred at y (spacing kept, skip if already there, comp Lock/Unlock, read back; y None = template's own place). Used in: build (`hook_items`, lines saved as `plan.hook_lines`), `_hook_apply` (moves the library COPY's lines before placing; y from args, else saved plan; panel now sends `y`), Apply/Live (`move_placed_hooks` when y changed: `hook_lines` direct clips + each hook record's copy timeline; emits `hooks_moved`). Test tests/hook_height_test.py, textscan_test.py updated.
**Risk:** hook templates that animate position through other tools (Path1Displacement on Inverted Pop Slide) may not follow. **Live check (Aiman):** on a built clip with a hook, drag the caption low in the preview, wait ~3 s: hook and captions should both go low in Resolve. Try 2 presets (e.g. #15 and #6). Watch for freezes.


## Hook drawn 2-3x FIXED (83144a0, 2026-11-17), mock-tested only + live cleanup
Cause: (1) a stray `GW hook 15` sat on clean GW-01 Spoken V2/V3 (old reload bug), every build copied it; (2) old-style `plan.hook` (preset 15) was built in next to the placed record, which Rebuild re-places. Fix: `switch_off_stray_hooks` on new builds, `built_in_hook` skips plan.hook when a placed hook overlaps. Test tests/hook_double_test.py.
**Live cleanup (Aiman said yes, script with lock, read back):** deleted `GW hook 15` from GW-01 Spoken V2/V3, and from v3 + v4 V2/V3 plus the built-in hook (V5/V6). Left: v3 `GW hook 15 #2` V7/V8, v4 `GW hook 15 #3` V7/V8, captions V4 (103, 3 off under hook). Empty tracks V2/V3/V5/V6 left (deleting tracks shifts indexes the hook records use).
(Open bug `hooks: []` after a build: FIXED 2026-11-17, see top.)

## Tidy timeline: steps 1, 2, 3, 5, 6 DONE (2026-11-17), mock-tested only, NOT live
**His words:** one place for the hook, base captions stay, every change edits that specific thing in place: no new layers, no switched-off clips.
- **Hook on fixed tracks:** `_hook_apply` uses `hook_tracks_for(t, n, a, b)` = first n tracks in a row above the highest non-hook track that are free over the hook's time; tracks are only added past the top. A new hook overlapping an older one on the same timeline takes the old one off first (`take_off_hook`), carrying its deleted captions into the new record.
- **Captions under a hook are HIDDEN (switched off), not deleted** — Aiman chose this 2026-11-17 after the Rebuild explanation: Remove hook is instant, no Rebuild. `take_off_hook` deletes the hook clips, switches the hidden captions back on, puts moved words back, drops empty tracks only at the top. Records from the short "delete" period still work (their captions come back in the plan, `rebuild` list → blue button says Rebuild).
- **New builds delete stray hook copies** (`delete_stray_hooks`, was switch off).
- **Rebuild replaces in place:** `replace_old_builds(p, nt, name, plan.built)` after the build reads back OK: deletes all older `<clip> vN` / `FLOW vN` builds of the clip (DeleteTimelines, NOT the Old bin any more) and renames the new one to the last build's name (`plan.built`, else highest vN). Runs before words.json copy / plan save / replace_hooks, so the key and hook records use the final name. `archive_old_builds` is no longer called (kept for its test).
- **AGENTS.md design rule 2** rewritten ("Tidy timeline").
- Tests: `tests/tidy_timeline_test.py` (new), `hook_double_test.py` updated.
- **Step 4 DONE (mock-tested):** blue button = Build captioned timeline → Apply N changes → Up to date ✓; turns into "Rebuild N changes" (calls `build()`) when only rebuild-needed (`c.edited`) changes are left (`chg` in `chgCount`, `planAndBuild`). `#build` is hidden; shows only when there are both Apply and Rebuild changes ("Then rebuild N changes Live can't do"). Clip name moved to its title. Tests updated (plan_once, follow, one_click_build, word_edit).
- Naming not changed: first build still `GW-01 Spoken v1`; the handoff idea `GW-01 Spoken captioned` would touch `_BuildSuffix`/rename_family, so skipped.
- **Live check (Aiman):** on GW-01 Spoken v4 (has `GW hook 15 #3` V7/V8): (1) press Rebuild → should come back as `GW-01 Spoken v4` (or the name in plan.built), v3/v4 gone, no v5, hook on the first tracks above captions, no switched-off clips. (2) place a hook on other words → same tracks reused if free. (3) ✕ Remove hook → hook gone, captions orange, Rebuild brings them back.
- Open bug still open: `hooks: []` in saved plan after 03:07 build (see above).

## NEXT TASK: live check above (Rebuild in place, shared hook tracks, Remove hook → blue button says Rebuild)
