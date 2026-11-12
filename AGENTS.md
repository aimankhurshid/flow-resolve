# AGENTS.md — FLOW

Read `docs/HANDOFF.md` first (current goal, plan, what is and isn't tested), then `README.md`, `docs/ARCHITECTURE.md`, `docs/STATUS.md`. Owner: Aiman. Style: short answers, tables/numbered steps, no extra explanation.

## Hard rules
1. Resolve and the Mac are not available in a cloud sandbox. You can edit and run offline checks (`bash scripts/check.sh`); anything touching Resolve (`engine` commands that use `resolve`/`project`) cannot be run by you. Say what you could not run. Never claim a Resolve feature works without a live test.
2. Do not change the engine's JSON event protocol (one JSON object per stdout line, `type` field) without updating `plugin/index.html` and `plugin/main.js` in the same change.
3. The engine must never leave the user's original timeline modified. Use `temp_copy()` / `drop_temp()` for working copies (Resolve returns None when a name is taken, and then the user's timeline is still current): build/reorder/tighten always create a NEW timeline (`DuplicateTimeline`), names `"<base> <LABEL> v<n>"`.
4. Never commit footage, renders, caches, transcripts, models, or tokens.
5. Resolve scripting quirks: `SetCurrentRenderFormatAndCodec("mp4","H264")` (codec id, not "H.264"); set `ExportVideo`/`ExportAudio` in their own `SetRenderSettings` call BEFORE the rest, or Resolve 21.1 renders audio-only after an Analyze (the engine does this; `has_video` retry stays as a backstop); keep long jobs under the `running` guard in `main.js`.
6. Keep one change per commit with a message saying what was verified (offline / live).

## Commands
- Offline: `bash scripts/check.sh` (py_compile, node --check, UI mock test if Playwright is installed)
- Deploy (Mac only): `bash scripts/install.sh`

## Model and effort (for Codex)
| Task | Model | Effort |
|---|---|---|
| Features, bug fixes across engine + UI | newest Codex flagship in the picker (as of Oct 2026 release notes: GPT-6.1 Sol is the default; before that gpt-5.5) | high |
| Hard bugs in Resolve scripting / story scoring / reorder logic | same model | xhigh (extra high) |
| Copy changes, renames, small UI tweaks | same model | low or medium |
Check the model picker; names change. `codex` config: `model_reasoning_effort = "high"`.

## First tasks
See `docs/HANDOFF.md`. In order: (1) ~~fix the Find moments scorer weak spots~~ done 2026-11-12, (2) build Find moments step 3 (UI card + `moment_send`), (3) deploy r17 + new engine files and live-test with Aiman, (4) `docs/STATUS.md` open gaps.

## Commits
Casual, human, college-student voice. No AI/Codex/Claude attribution or co-author lines. Push after every change.
