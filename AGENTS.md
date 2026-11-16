# AGENTS.md — FLOW

Read `docs/HANDOFF.md` first (current goal, plan, what is and isn't tested), then `README.md`, `docs/ARCHITECTURE.md`, `docs/STATUS.md`. Owner: Aiman. Style: short answers, tables/numbered steps, no extra explanation.

## Hard rules
1. In a cloud sandbox Resolve isn't available: run offline checks (`bash scripts/check.sh`) and say what you couldn't run. On Aiman's Mac (Claude Code in the repo) you can run engine commands against Resolve; see docs/HANDOFF.md 'Running things on the Mac'. Never claim a Resolve feature works without a live test.
2. Do not change the engine's JSON event protocol (one JSON object per stdout line, `type` field) without updating `plugin/index.html` and `plugin/main.js` in the same change.
3. The engine must never leave the user's original timeline modified: build/reorder/tighten always create a NEW timeline (`DuplicateTimeline`), names `"<base> <LABEL> v<n>"`.
4. Never commit footage, renders, caches, transcripts, models, or tokens.
5. Resolve scripting quirks: `SetCurrentRenderFormatAndCodec("mp4","H264")` (codec id, not "H.264"); first render of a fresh timeline can return audio-only (engine retries via `has_video`); keep long jobs under the `running` guard in `main.js`.
6. Keep one change per commit with a message saying what was verified (offline / live).

## Design rules (learned the hard way, 2026-11-16 — every new feature must follow them)
1. **Engine decides, panel shows.** Anything about the timeline (which captions a hook covers, how long a hook lasts,
   what Apply can do in place) is computed once in `engine/flow_engine.py`. The panel uses the engine's answer
   (`hook_suggest.range`, `hook_applied.removed_at/texts/hooks`, `applied.rebuild`) and never re-derives it.
   Two copies of one rule drifted apart three times (hook length, lead-in frames, captions to drop).
2. **Tidy timeline: edit in place, keep a record.** (Aiman 2026-11-17, replaces "never delete, switch off".) Resolve's
   Cmd+Z does not undo script edits, so FLOW keeps what it needs to undo in plan.json: captions under a hook are DELETED
   and their dicts kept in the hook record (`caps`); `hook_remove` takes the hook off and the captions stay gone (Aiman:
   "if I removed it, I removed it"), no Rebuild. Hooks share fixed tracks above the captions (`hook_tracks_for`), no new layers per placement; empty
   tracks drop only at the top. Rebuild takes the old build's name and deletes the old build after the new one reads back
   OK (`replace_old_builds`). Stray hook copies on new builds are deleted. Never touch the user's clean timeline.
3. **Disk is the truth.** The panel's memory dies on every reload (installs reload it). Plan, edits, hooks and built
   timeline live in `cache/<key>/plan.json`; the panel re-reads them (`plan` with `only_saved`). Keys include the timeline
   name: a build finds its plan through `built` (`adopt_built_plan`).
4. **Read back what you wrote.** Resolve setters return None even when they work: verify by reading the value.
5. **Touch as little as possible in Resolve.** Every Fusion edit can trip Resolve's render threads (segfault seen):
   skip unchanged items, `comp.Lock()/Unlock()`, park on the Media page while editing. No rebuild/import unless asked.
6. **Every bug gets a regression test** in `tests/` that fails without the fix, then check.sh.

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

## Switching between Claude Code and Codex
- “Continue FLOW” means resume the first unfinished action in the **Resume here** section of `docs/HANDOFF.md`. Before editing, reconcile it with the latest available project conversation, current branch, recent commits, staged and unstaged changes, and untracked work.
- Before a multi-step change, install, or live Resolve job, record the intended action and how to tell if it finished in **Resume here**. Update it after each verified milestone or user decision. If interrupted, inspect the actual files, job, and timeline before retrying. Preserve partial work.
- For a switch on the same task, use the same local checkout with one active writer. For two independent tasks running at once, use a separate Git worktree and branch per task. Record each task and worktree in the handoff before splitting. Coordinate one owner for the shared plugin install and live Resolve session.
- If the previous agent is still working or scheduled to auto-continue, confirm it has yielded before taking over its files or its live Resolve job.

### Handoff contents
When asked to hand off, update the existing **Resume here** checkpoint with:
- Current goal, latest user decisions, and any unresolved question.
- Changed files and functions, why they changed, relevant commit IDs, and the exact diff to inspect.
- Techniques and implementation decisions that matter for continuation, why they were chosen, alternatives already tried and their results, and invariants or edge cases the next agent must preserve. Link the owning code or evidence.
- Tests actually run and their outcomes. State live verification separately from offline checks, including any failed or incomplete attempt.
- Current branch/worktree, staged/unstaged/untracked work relevant to the task, and whether commits were pushed.
- Installed version and whether the open panel has loaded it. Distinguish installed files from the running process.
- Last observed Resolve project/timeline, test copies and edits already made, and any job that may still be running. Give an observation time when known; recheck on takeover.
- The next concrete action, expected result, known blocker, and recovery or rollback details for the current change.

Keep the checkpoint concise and link existing details instead of copying the entire history. Record unknowns explicitly. On takeover, verify the relevant actual state before retrying a mutation. A handoff is a saved checkpoint; unrecorded conversation details require reading the source chat.

## First tasks
Resume from the checkpoint first. For the backlog see `docs/HANDOFF.md` 'Next tasks' (updated 2026-11-15).

## Commits
Casual, human, college-student voice. No AI/Codex/Claude attribution or co-author lines. Push after every change.

## Usage rules (keep plan usage low)
Aiman runs out of usage fast. Follow these and **say it out loud when a threshold is hit**:
- **Task done** → update `docs/HANDOFF.md`, commit, then say: "Done. Start a new chat for the next task (say: read HANDOFF, do X)."
- **Long session** (context compacted once, or ~40+ tool calls, or 2 hours) → stop at the next safe point, update HANDOFF, commit, and suggest a new chat.
- **Stuck** (same test failing 3 times) → stop, say what you tried, suggest high effort or a new chat. Don't keep looping.
- **Live tests** → never drive the mouse or take screenshots yourself. Give Aiman 3-5 clicks at once; he sends ONE screenshot.
- **Big files** (`plugin/index.html`, `engine/flow_engine.py`) → grep and read line ranges, never the whole file.
- **Effort** → medium by default; high only when stuck. Don't start side work he didn't ask for.
