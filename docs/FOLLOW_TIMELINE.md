# Follow the open timeline (design + code map, 2026-11-16)

Goal: the Captions panel works on the timeline open in Resolve, without ever losing unapplied edits.

## Rules
- Never lose edits: pending edits are saved per clip (draft on disk) before any switch.
- Engine decides which clip a timeline belongs to (`status.open_key`, `open_kind`); the panel never re-derives it.
- Disk is the truth (drafts survive a panel reload).
- No new polling: decide on status replies that already happen + window focus.
- Nothing heavy on its own: no auto-analyze (transcription) or auto-build; only offers.

## Code map (step 1)
| Where | What it does today | Problem for "follow" |
|---|---|---|
| `status()` index.html ~403 | sets `curTl/curKey/curCached` from engine status | only updates the header; nothing reacts |
| `ensureAnalysis()` ~409 | before a plan: analyzes the open timeline if it isn't the analyzed one | only runs when you press Build |
| `analyze()` ~416 | on a different key **drops the plan** (`plan=null`) | unapplied edits are lost |
| `loadSavedPlan()` ~423 | loads `cache/<key>/plan.json` (only_saved) | fine; reuse it for switching |
| `applyNow()` ~441 / `build()` ~765 | act on `plan` (its key), not on the open timeline | the button never says which clip |
| `fdNow()` ~1111 (Find tab) | `tl_video` poll; calls `status()` when the name changes | keep: the only regular poll |
| poll timer ~1135 | `setInterval(fdTick,10000)` | **bug**: the focus listener got commented out on the same line |
| engine `cmd_status` | key = `tl_key(flow_base(t) or t)` | a FLOW build whose source is gone, and hook-library timelines ("FLOW hook #N"), get keys as if they were clips |
| engine `tl_key` | hash of project, name, start/end, V1 items | a re-cut source = a new key (correct: new transcript) |

## Decision table (`follow(status)`)
| Situation | Action |
|---|---|
| busy / settling / error / a job running | nothing (decide on the next reply) |
| reply older than the newest one seen | ignore |
| no timeline open | keep the clip, say "No timeline open" |
| same clip (incl. its FLOW build) | nothing |
| other clip, no pending edits | save nothing, load its saved plan, or offer Analyze |
| other clip, pending edits | yellow bar: Switch (edits saved as a draft) / Stay |
| back to a clip with a draft | draft edits come back |
| hook-library timeline / orphan FLOW build / project changed | message, no switch / clear and load |

## Order of work
1 map (this) · 2 engine status kinds · 3 drafts · 4 follow() + log · 5 bar + Build label · 6 focus fix · 7 false-case tests (each fails without its guard) · 8 check + live · 9 commit + handoff
