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

## 2026-11-12 night: full bug audit (see docs/AUDIT_2026-11-12.md)
14. Audit fixed 16 bugs. Engine verified LIVE on MAIN_CAMPAIGN with a 24 s FOMO clip: analyze, plan (33 captions), build (33/33 verified),
    preview (picture OK, luma 127), tighten (3 cuts), tidy listing, then all test timelines removed. Panel UI changes are mock-tested only.
15. Big one found live: every preview/export after an Analyze rendered audio-only (Resolve ignores ExportVideo inside a big settings dict
    right after an audio-only render). Fixed by setting ExportVideo/ExportAudio on their own first. This was the real cause of the old
    "first render comes out audio-only" quirk.
16. Still not deployed to the Resolve plugin folder. Run `bash scripts/install.sh` (backs up first), then Cmd+R in the panel.

## 2026-11-13: deployed + live click-through in the real panel
17. install.sh run (backup in ~/Downloads/flow_build/backup_*). Panel opened fresh, Make clip run end to end on "FOMO M1 6m34" (24 s, 25 fps):
    analyze -> story -> Continue -> plan (32 captions, hook #10) -> Build + preview. Result "FOMO M1 6m34 FLOW v1": 32 captions + 1 hook layer,
    preview has a picture, Resolve back on the Edit page, source timelines untouched, no temp timelines left.
18. Open: the very first render of a session (Analyze from the panel) once sat on "Ready" and never started, even with the start re-sent 3 times.
    The panel now shows a clear error instead of hanging; running Analyze again worked. Cause unknown. Watch for it.
19. The render-flag fix (ExportVideo/ExportAudio set on their own first) was missing from the previous commit; added now.
