# Status (2026-11-09, engine r15, UI r15)

## Verified live on the real panel
Startup auto-load of the saved transcript; Analyze story without extra steps; hook line fill + H1 recompute; keyword cleanup; auto "Adapt to speech" when hook text overflows;
window fits screen; Make caption plan -> Build timeline (52/52 captions verified, 2 hook layers) with working toast; Hook-only preview renders with picture + poster and Resolve returns to its prior page;
Story campaign dropdown lists unadded templates ("＋ Add Expedia x IShowSpeed").

## Not confirmed
- Panel auto-refocus + macOS notification after a >8 s job (panel was in front after the preview, but my own click may have caused it).

## Fixed this round (r12 -> r15)
Reorder command + "Build this order as a new timeline"; transcript carry-over to built timelines; startup auto-load; template dropdown; hook-fit auto Adapt; sentence-initial junk keywords;
serial job queue; black-preview detection + page restore; render retry when Resolve returns audio-only.

## Open gaps
1. ~~Hard-coded paths~~ done: `FLOW_TOOLS`, `FLOW_ENV`, `FLOW_PY`, `FLOW_FFMPEG`, `FLOW_WHISPER` env vars override the defaults (engine + main.js). Defaults unchanged, so nothing to set on the current Mac.
2. ~~Timeline naming~~ fixed in r16 (`versioned()` strips a same-label suffix: `... FLOW v1` -> `... FLOW v2`). Verified live 2026-11-09: building from `ORDD v1 FLOW v1` made `ORDD v1 FLOW v2`.
3. Audio click at hard cuts where the hook fragment is copied (add 2-3 frame audio crossfade).
4. Speaker labels (check H5 is manual).
5. ~~Scratch timelines pile up~~ added "Tidy scratch timelines" button (r17): moves `<name> FLOW|TIGHT|ORDER|ORDD vN` timelines into a "FLOW scratch" bin, never deletes, never touches the open timeline. Fake-Resolve + UI mock tests pass (tests/scratch_engine_test.py, tests/tidy_test.js); the real `MoveClips` on timelines is not tested live yet.
6. Watermark + pre-flight not part of the same Build pass (user adds watermark in CapCut for now). Export + pre-flight deferred by the user.
7. "Make clip" button (header, r16): analyze -> story, stop to pick hook + order, plan, stop to check captions, build + hook preview, then a final checklist. UI-only, all old controls stay. Mock-tested (tests/make_clip_test.js), Step 1 (analyze + story + first stop) verified live 2026-11-09; the plan, build and preview stages are mock-tested only. Posting is never automated.
8. Zach (host) presence in the 9:16 crop is a manual pre-flight tick for Double Coverage.
9. Note: Blackmagic Camera on the S25U does record open gate + 10-bit (HEVC Main 10, BT.2020) with the Samsung Log HDR colour space, checked with ffprobe 2026-11-12. Samsung S25U PowerGrade ("Odyssey — Samsung Log S25U", Resolve) still has to be applied to a real clip; confirm Input Gamma Linear / Gamut Mapping None.

## 2026-11-12 update (see docs/HANDOFF.md for the full picture)
10. Find moments step 1 `mtranscribe` (whole long video -> transcript, cached): run live on a 27 min video (~5 min). Parser test: tests/mtranscribe_test.py.
11. Find moments step 2 `moments` (rule-based ranker, engine/flow_moments.py): run live on the same video, top 15 listed. Offline test: tests/moments_test.py. Ranking not reviewed by Aiman; known weak spots listed in HANDOFF.md.
12. Find moments step 3 (UI card + send a moment to a new timeline): not started.
13. Reference data added under data/reference (analytics with retention, 6 viral Shorts breakdown, SFX shortlist, fonts).

20. Viral caption look: FLOW Viral/Hook/Pill titles in `titles/` (installed by `scripts/install.sh` into Resolve's Fusion Titles/FLOW). Positions are set at build via `FLOW_Y`; keep in sync with `scripts/make_titles.py`.
21. One-button "Build captioned timeline" (plan then build). Looks picker: viral / viral_red / glow / clean / pack (`LOOKS` in the engine). Words 1/2/3 is strict.
22. Live preview is the main card: `pvsource` renders a cached 360x640 clean video; the panel draws the captions on top (instant edits, no Resolve render). Tap a line's colour dot to cycle white/yellow/red; edited lines get an orange bar; Rebuild applies them. Advanced toggle shows per-line style dropdowns and pacing/roles/punch/hook presets. The Export card is hidden (kept in the DOM because Make clip's final checklist uses it).
23. Framing: `engine/flow_textscan.py` + `textscan` command find text already burned into the footage (edge-density bands that persist across frames; heuristic, best effort) and suggest a clear caption height. Plan/build take `y` (0 bottom..1 top, None = each style's default) and `scale` (0.5-1.6). `place_y` keeps the hook on the other half when captions go up. `width_units` weights letters (W wide, I narrow) for auto-fit. The preview draws text with the same numbers (CAP_FLOW 3.3, 0.23 width per size unit per char measured on a render), but still needs one real calibration against a Resolve render. Panel: drag on the preview (snaps to centre), Upper/Middle/Lower/Auto, size slider, safe-zone overlay, red boxes for detected text. Auto runs once before the first build of a clip; placement is remembered per clip in prefs.place.
Next: word-level model (words own their times; lines are derived), per-word colour, combos/free-form styling, picker with live thumbnails, then Find moments card. Proxy: Resolve scripting can't generate proxy media; user makes them by hand (right-click > Proxy Media); FLOW should just warn when a source has none.
24. Find clips pane (first tab). Engine: `episode`, `episode_load`, `episode_info`, `clip_preview`, `clips_make`, `clip_review`, `clip_open`, `proxy_check`; modules `flow_signals.py`, `flow_episode.py`. See docs/FIND_CLIPS.md. Tests: signals_test, episode_test, clips_engine_test (fake Resolve), find_clips_ui_test. NOT verified on real Resolve/ffmpeg/whisper yet.
25. Find clips handles a folder of videos (2026-11-13). Pick several files, Analyze runs one `episode` pass per file (top 6 each), clips merge with `F01-`/`F02-` ids, `clips_make` runs per video key, review items carry the key, proxy banner shows "N of M". Test: tests/find_clips_multi_test.js. Not verified on real footage yet. Next for Aiman: make project MajlakRebel_Campaign, import the 15 Clips, generate proxies by hand, Analyze in FLOW, then Claude does the smart pass (reads episodes/<key>/episode.txt + sheets, writes smart.json). Full plan in docs/CAMPAIGN_WORKFLOW.md.
26. Shape + Fill/Fit options when making timelines, and breathing room at clip heads/tails/cuts (head 0.30 s, tail 0.45 s, cut only dead air >= 0.6 s, 0.22 s kept each side). See docs/FIND_CLIPS.md. Not verified on real Resolve.
27. Fixed word times drifting early (whisper --vad clock mismatch), clips snap to whole sentences and trimming only cuts between sentences. Run scripts/fix_cached_times.py once for already-cached transcripts. Not verified on real Resolve.
28. Readable timeline names (video, start, title, version) and a Delete button (two presses) on each review row.
29. Changing Shape/Picture re-shapes all timelines in the review list in place (clips_shape).
30. Pace (Relaxed/Normal/Fast), audio fade at cuts, punch-in on alternate pieces in Make timelines. Offline only.
31. smart.json 'cuts' (boring parts removed inside a clip) + 'What Aiman wants' section in every pack from review reasons. Offline only; existing smart picks have no cuts yet.
32. Campaign rules read from <campaign>/rules.md (nothing campaign-specific in code); cuts added to 14 Mike picks.
33. FLOW learns cuts (flow_learn.py): video type + per-sentence boring score, retrained from smart cuts, Keeps and Skip/Fix reasons. Leave-one-out: precision 0.81 / recall 0.24 at thr 0.6. Offline + eval on real transcripts; timelines not checked live.
34. Safe defaults: boring parts = red Cut?/Filler markers (cut only if chosen), fades/punch-in off; protected beats (laughs, 0.7 s beat, closing breath); sentence ends for unpunctuated transcripts; cut threshold from out-of-fold scores; rules.md keys + Post text + check (flow_rules.py). Offline tests only. whisper.cpp 1.9.5 still drifts with --vad. Not done: no-speech skip, reframing.

## 2026-11-14 update
- Keep / Skip / Fix: pressing the selected one again un-selects it (back to To review); repeat clicks are no longer logged twice. Offline-tested; user to confirm in the panel.
- Captions tab: word-select editor under the preview (drag or shift-click words; colour, glow, size, hook, own caption, hide, undo). Offline-tested only; not yet tried live.
- Hook with no typed lines now adapts to the clip's own words (never the preset's sample text). Verified live: "If you were / going to start a / podcast, right,".
- Captions tab always works from the clean timeline: opening "X FLOW vN" analyses/builds from "X". Verified live (FLOW v5 has one caption track, one hook set).
- Rebuild replaces: older "X FLOW vN" go to FLOW clips / Old (delete me) (moved, never deleted). Verified live (v1-v4).
- Find clips "Make timelines" does the same for re-made clips ("X", "X 2" ...). Offline-tested; live test pending.
- Export stays out of FLOW (owner exports by hand); the hidden Export card stays hidden. Find clips re-make replacement verified live.
- Word editor, Hook ↑: now suggests the animated hook library styles (the 21 Neo-style presets) for the selected words (new engine command `hook_suggest`: needs >= as many words as the style has lines, scores how well each layer's text length fits, penalises styles that run on past the words and would cover later captions, leaves out Comment/$$$ styles). Picking one sets the plan's single hook (adapt + speech timing) on those words and removes the captions under it. "Plain big text" keeps the old non-animated hook. Offline-tested; live test pending.
- Hook ↑ pick now shows the hook's words in the live preview (plain stand-in, appears as they are spoken); before, the words just vanished from the preview until Build. Offline-tested.
- Build freeze (tested live 2026-11-15): Resolve's own ImportTimelineFromFile deadlocks about 1 build in 4, from the panel AND from scripts, with 70 captions or 3 (series A 3/3 ok, B 1/2, C 1/2, D 0/1, 3-caption F 3/4). Thread samples: Fusion title doc load vs MediaPropCache, main thread waits on the lock. Not the hook preset, not the panel launch, not duplicate IDs (checked the built .drt: every title has fresh ids). The API can't place titles by track/length, so there's no import-free path. Watchdog added: a separate watcher process (a thread cannot: the stuck call holds the Python lock, seen live); after 60 s (FLOW_IMPORT_TIMEOUT) the engine stops with 'Resolve froze … force-quit, reopen, press Build again'. Offline-tested (tests/import_watchdog_test.py). Next: bug report to Blackmagic with the samples.
- Hook ↑ in place (2026-11-15): after a Build, picking a hook style puts it straight onto the built timeline, no rebuild (new engine command `hook_apply`). Each hook style is stored once as a small timeline in the 'FLOW hooks' bin (each layer alone in its own slot); a per-use copy (FLOW hooks/used) gets the words, and each layer is dropped as a nested clip at the moment its words are said, on its own new top track. Captions under the hook (FLOW* titles) are deleted. Undo = Cmd+Z in Resolve. Verified live from a script (#13 on George FLOW v5: 3 lines at spoken times, 2 captions removed, 2 s). Panel wiring mock-tested only. Known: hooks are drawn for 9:16, so on a 16:9 timeline they look small; older build-made hook layers aren't removed by it.
- Live preview video now always comes from the clean timeline (it was rendered from a captioned FLOW build: burned-in captions + the live overlay, and the text scan flagged them as footage text). Old preview caches are re-made once. Offline-checked.
- Hooks are only the animated NeoEdit styles now: no automatic hook in plans (Advanced 'Neo hook' row hidden), no automatic big-text 'Hook' first caption, no 'Plain big text' option in Hook ↑. A hook comes only from picking words + a style with Hook ↑. Offline-tested.
- Hook ↑ works on any open timeline (no Build needed): the FLOW build if the panel made one, else whatever is open in Resolve (e.g. self-captioned). Refuses a timeline that isn't the analysed clip. Only FLOW* captions under it are removed. Offline-tested.
- One-click Smart pass (2026-11-15): button after Analyze runs engine 'smart_pass': sends episode.txt to Claude Code on the Mac (claude -p, Aiman's own login), parses the JSON reply, cleans it (times inside the video, 5-180 s, bad setup/order/cuts dropped), writes smart.json (old one kept as .bak), then loads the picks. Copy pack path / Load smart picks stay for the manual way.
