# HANDOFF (2026-11-15) — read this first, then AGENTS.md, docs/STATUS.md, docs/FIND_CLIPS.md, docs/ARCHITECTURE.md

## Resume here — 2026-11-15

- **Goal:** finish live verification of hook caption replacement and hook-word marking from `61ecdf8`.
- **Resume blocker:** at the latest check the Mac was locked, Resolve's main process was absent, and its UI was inaccessible. A status engine had been stuck for over 22 minutes alongside stale `fuscript -s`; sent TERM to those two processes. Unlock the Mac, open Resolve and load MajlakRebel_Campaign before attempting live checks.
- **Installed state:** SHA-256 comparisons confirmed installed `flow_engine.py` and `index.html` match the repo. The panel loading this version remains unverified.
- **Repository:** main, all intended changes pushed through `86f6def` before this checkpoint update. Only `.codex-attachments/` was untracked; user screenshots remain uncommitted.
- **Next action:** inspect the current timeline and existing hooks before changing anything. Use a test duplicate, prepare a fresh caption plan, then apply one hook. Confirm the word strip retains words in order with gold ↑ markers, selected normal caption words disappear underneath the hook, and outside words survive. Inspect the existing George Spoken FLOW v2 test copy before creating another.
- **Handoff verification:** a fresh read of this file and Git recovered the implementation commit, pending test, test-copy warning and offline/live distinction. Installed files matched. Actual cross-app takeover and sudden quota cutoff have not been tested end to end.
- **User workflow:** keep one active FLOW chat per app. “Hand off to Claude/Codex” saves a checkpoint; “Continue FLOW” resumes from it. Archiving is optional. Chat messages require an explicit source-chat read when their details are absent here.

## Previous session evidence

- **Live reload-message check passed on the reopened panel.** It initially showed “Transcript ready.” Verified the installed main.js and index.html matched the repo, touched the installed index.html to trigger the watcher, and read “FLOW updated: the panel reloaded the new version.” in the live panel after seven seconds. Aiman previously confirmed the first three manual checks.
- **George Hook ↑ panel test: placement passed live, caption replacement failed.** On George Spoken FLOW v1, selected “thank you for being the first president,” and applied the first suggestion (#6 Shine). Read back three hook clips on V3–V5 starting at relative frames 276, 294 and 308 (30 fps); all end at 333. The panel reported 0 captions removed. V2 still contains three overlapping “Glow Pop Up” captions (273–291, 291–310, 310–333). No render/playback assessment yet.
- **Hook fixes implemented, offline verification only so far.** Pack caption cleanup now matches the saved plan's caption track by its full clip layout, and preserves outside words on partial captions. New builds mark owned titles with flow:caption. The word strip keeps hook-covered words in speech order with gold colour and ↑. Existing hook words in an already-open panel need a fresh plan to restore the old removed strip entries.
- **Next live check:** reload the panel after install, prepare a fresh plan and apply one hook on a test duplicate. Verify strip words remain marked and normal caption words are replaced correctly. A test duplicate **George … Spoken FLOW v2** was created from v1; its first cleanup attempt stopped at an assertion before edits. Subsequent read-only Resolve calls were slow/unresponsive while Aiman was testing additional hooks on the clean Spoken timeline. Reconcile the actual open timeline/job first.
- **Code to inspect:** `61ecdf8` changes `engine/flow_engine.py` (`hook_captions`, caption ownership markers in `_build`, and cleanup in `cmd_hook_apply`), `plugin/index.html` (`wsBuild`, `wsApplyHook`, selection guards), and regression checks in `tests/hook_captions_test.py` and `tests/word_edit_test.js`. Use `git show 61ecdf8` for the full diff.
- **Techniques behind the hook fix:** name matching missed custom pack styles. New builds add `flow:caption` clip markers. Older builds use the saved plan's complete clip layout to locate the caption track, then compare timing, style and text before changing a caption. The clean timeline's current track count proved unreliable because extra tracks had been added. Partial-caption cleanup keeps words outside the hook range. The strip merges hook-covered word records with caption tokens by speech time, preserving visibility while keeping those words out of normal caption output. Regression tests cover ownership, edited text, partial words, strip order and hook marking. These are implementation decisions with offline proof; live replacement remains pending.
- **Verification/deploy checkpoint:** `bash scripts/check.sh` passed including the updated word-editor mock and caption ownership regression. `scripts/install.sh` completed; backup `~/Downloads/flow_build/backup_20261115_042802`. The running panel loading this version and the final replacement result have not been verified live. For rollback, inspect that backup and the commit diff before restoring.
- **Repository checkpoint:** the code fix was pushed on main. At this handoff-rule update, only `.codex-attachments/` was untracked before documentation edits; those user screenshots are outside the code deliverable and were left uncommitted. Recheck current Git state and any Resolve job at takeover.
- **User preference:** keep both subscriptions usable through the same repo. “Hand off to Claude” saves this checkpoint; “Continue FLOW” resumes from it. Archiving a chat is optional sidebar organization. Conversation messages do not automatically merge between the two chats.
- At future switches, update this section at each completed milestone with the last user decision, what was verified, and the next action. On takeover, compare the latest conversation turn with this checkpoint, then inspect Git and any ongoing Resolve job before retrying.

Owner: **Aiman** (Culture Clipped, YouTube Shorts + paid clipping campaigns). 8 GB M2 MacBook Air, DaVinci Resolve Studio 21.1,
external SSD `/Volumes/AimanTB`. Current campaign: **Mike Majlak x Rebel Audio** (Resolve project `MajlakRebel_Campaign`).
He may sell FLOW later: everything must run inside the plugin, with free tools, on any video.

## How to work with him (important)
- Very short answers. Tables and numbered steps. One step at a time. No long explanations. Get to a recommendation fast.
- He gets frustrated by long silent work and token burn. Say in one line what you're doing; test before building when unsure;
  never loop on guesses. If something will take long, say how long first.
- Commit + push after every change. Commit messages: casual, human, college-student voice. **No AI/Claude/Codex attribution
  or co-author lines.**
- Show shell commands in a visible Terminal window when running things on his Mac for him to watch.
- Move to Bin, never hard-delete his files. Never delete Codex chats/history.
- Never claim a Resolve feature works without a live test. Say "mock-tested only" when that's the truth.
- Ask before changing a clip's grade. No Helvetica in captions.

## What FLOW is (scope he set on 2026-11-15)
- **One video, one timeline.** He puts ONE video on a timeline; FLOW finds the best clip moments in it and builds the clip.
  Not a mass/batch tool (the several-videos mode still exists but is hidden under "More options").
- **Main job = finding the best parts + cutting them for retention.** Captions are second.
- **Hooks = the animated NeoEdit hook presets only** (21 styles in the hook library). No plain big-text hooks, no automatic hooks.
  The point of the hook tool: NeoEdit hooks have fixed timing; his words have different lengths in every video, and he used to
  re-time them by hand in Resolve. FLOW must time each hook line to when the words are spoken.

## How the panel works now (Find clips tab, first tab)
1. **This video** card: reads the open timeline's V1 video (engine `tl_video`, cheap). **Live**: re-checks every 5 s while the tab
   shows (and on panel focus), never while a job runs. Shows only that video's clips; switching timelines clears/loads.
2. **Find best clips** = `episode` (transcribe with whisper.cpp + rank + signals, cached) then `smart_pass`.
3. **Smart pass** = engine runs **Claude Code on the Mac** (`~/.local/bin/claude -p`, his own login, no API key) on the pack
   `FlowTools/episodes/<key>/episode.txt`; reply JSON is cleaned (`clean_smart`) into `smart.json` (old kept as `.bak`).
   Claude's picks are `S01..` ("smart pick"); FLOW's rule-based picks `C01..` are hidden when smart picks exist (toggle to show).
4. **3 · Make timelines** (`clips_make`): one timeline per variant (As spoken / With context / Reordered) in media pool bin
   `FLOW clips / To review`. Shape (9:16 default) + Picture (Fill default). Re-made clips archive older copies to
   `FLOW clips / Old (delete me)` (moved, never deleted). Keep / Skip / Fix review rows; reasons are the learning signal.
5. "More options" (folded): proxies check, YouTube info, title/guests, campaign keywords, several videos, manual smart pass.

Captions tab: Analyze → Build captioned timeline (plan + build), live preview, word editor (colour, glow, size, own, hide, undo),
and **Hook ↑**: select words → `hook_suggest` ranks the NeoEdit styles that fit (layers vs words, text length, run-on) →
pick one → `hook_apply` puts it **straight onto the open/built timeline, no rebuild**:
- each style is stored once as a small library timeline `FLOW hook #<id>` in bin `FLOW hooks` (each layer alone in a 900-frame
  slot on V1, +450 frames hold), made by importing a tiny .drt built from `TOOLS/stylized_hooks.drt`;
- per use: `DuplicateTimeline` → copy in `FLOW hooks / used` (holds the text, don't delete), words written per layer,
  each layer appended as a nested clip at the frame its words are spoken (`AppendToTimeline` with trackIndex/recordFrame/
  startFrame/endFrame), on new top tracks; FLOW* caption titles under it are deleted. Undo = Cmd+Z in Resolve.
- hook library runs at 30 fps; clips may be 23.976 → lengths are converted by fps ratio.
- refuses if the open timeline isn't the analysed clip (key check).

## Verified live vs not
| Thing | State |
|---|---|
| Find clips analyse + smart pass via Claude Code (Radio heart, Bonnie blue) | **Live OK** (engine run + panel screenshot) |
| `tl_video` on real Resolve | **Live OK** |
| Re-make archives old copies; rebuild archives old FLOW builds | **Live OK** |
| Shape 9:16 setting (SetSetting width/height) | **Live OK** directly; his last Make had Shape set to 16:9 by mistake |
| Make timelines from the panel at 9:16 + Fill (George S01: Spoken 55.8 s / With context 62 s, both 1080x1920 custom, Scaling=Fill, 3 red Cut? markers, 2 review rows, ~12 s) | **Live OK** 2026-11-15. Reordered skipped (no `order` in that pick) |
| `hook_apply` (#13 on George FLOW v5, 3 lines at spoken times, 2 captions removed, 2 s) | **Live OK from a script**; panel wiring mock-tested |
| Live-follow panel (George -> Bonnie blue switch, list followed in ~5 s; header now refreshes too) | **Live OK** 2026-11-15 (needs Cmd+R after install) |
| One-button Find best clips, hide C picks, HOOK label in preview | mock-tested only |
| Word editor / Keep un-select | mock-tested only |
| Build freeze watchdog (process watcher, fires after 120 s / `FLOW_BUILD_TIMEOUT`) | **Live OK** (fired at 45 s in a test) |

## The Build freeze (Resolve bug) — know this
- About **1 build in 4**, Resolve deadlocks during the caption build (70 captions or 3, panel or script, hook or not).
  Thread samples: main thread waits on a mutex in Fusion (`SyncProjectSettings` / `FuAction::Trigger`), another thread is in
  `FusionDocManager::LoadDocScriptVal`, `MediaPropCache::QueryProps` queries the same doc. Engine-side, the hang shows right
  after "Collecting N caption styles…" (scratch timeline + `InsertFusionTitleIntoTimeline`) at the next API call.
- Ruled out: hook preset #11, panel launch, duplicate DRT ids (every title has fresh UUIDs), number of titles.
- Not ruled out: the scratch-title insert step. A test switch exists: env `FLOW_REUSE_STYLES=1` reuses `cache/<key>/styles.drt`
  instead of inserting titles — **its one live test was invalid** (didn't kick in). Worth a proper 10-build test.
- Mitigation shipped: `freeze_guard` watcher process → error "Resolve stopped responding… force-quit, reopen, Build again".
  A thread can't do it (the stuck call holds the GIL).
- Recovery: `pkill -f flow_engine; pkill fuscript; pkill -x Resolve; sleep 3; pkill -9 -x Resolve; pkill -9 fuscript;
  open -a "DaVinci Resolve"`, then open the project. A stale `fuscript -s` blocks scripting until killed.
- Hook ↑ in place does no import/rebuild → avoids this path.

## Other known issues
- Hooks are drawn for 9:16; on 16:9 timelines they look small. Captions wrap on 16:9 ("IHEARTRADI / O").
- `textscan` (text-in-footage detector) false-positives on busy street lights → moves captions; Middle/Reset fixes it.
- Find again re-asks Claude → picks can change between runs.
- If a FLOW build's clean timeline was deleted, preview/analyse refuse with a clear message (open a clean copy).

## Running things on the Mac (Claude Code)
- Repo: `~/Documents/GitHub/flow-resolve` (github aimankhurshid/flow-resolve, branch main).
- Installed copies: engine → `/Volumes/AimanTB/Resolve_Work/FlowTools/app/`; plugin → `/Library/Application Support/
  Blackmagic Design/DaVinci Resolve/Workflow Integration Plugins/FLOW/`. **After editing: `bash scripts/check.sh` then
  `bash scripts/install.sh`**, then reopen the panel (Workspace > Workflow Integrations > FLOW) or Cmd+R in it.
- Engine CLI: `/Volumes/FlowEnv/venv/bin/python /Volumes/AimanTB/Resolve_Work/FlowTools/app/flow_engine.py <cmd> <args.json>`
  (args = path to a JSON file). One JSON event per stdout line. Resolve must be open with the project loaded.
- Data: `FlowTools/cache/<key>/` (transcripts, plans, previews), `FlowTools/episodes/<key>/` (episode.txt pack, smart.json,
  made.json), hook library `FlowTools/hooks_catalog.json` + `stylized_hooks.drt`, campaign rules
  `Resolve_Work/Campaigns/<Name>/rules.md`, review log `FlowTools/data/reference/notes/clip_reviews.jsonl`.
- Test helpers (not in repo) in `~/Downloads/flow_build/`: `live_nohook.py` (analyze→plan→build), `live_few.py` (3 captions),
  `live_hookp.py <preset>`, `stress2.py / stress3.py <tag> <runs> [script]` (repeated builds with 100 s watchdog, logs in /tmp).
- Resolve process name is `Resolve`. `check.sh` now fails when a UI mock test fails.

## Session 2026-11-15 night (Claude Code) — where it stopped
- Done live: live-follow (needs Cmd+R in the panel after every install — the stale panel looked like a bug), header refresh
  fix, Make timelines 9:16 + Fill (George S01), Build captioned timeline on `George … Spoken` → `Spoken FLOW v1` in ~14 s, no freeze.
- Stopped mid Hook ↑ test: words "thank … president," not yet picked. Background clicks can't drag-select in the word strip;
  Aiman does that step by hand. Resume: open FLOW panel → Captions → Analyze (saved) → drag words → Hook ↑ → top style → verify.
- Resolve quit by itself ~4 min after that Build while idle (no FLOW job running, no macOS crash report). Left a stale
  `fuscript -s`; killed it, reopened, project fine. Cause unknown — watch if it repeats.
- Fixed: "Load preview" before a Build now says so on screen + toast (offline-tested). Playwright installed (npm, not saved
  in repo): check.sh runs all 9 UI mock tests again, all pass; make_clip_test prints a harmless ERR_FILE_NOT_FOUND (mock video).
- Fixed (offline + UI mock tests, not seen live yet): bottom status bar shows the latest log line on every tab (the Log card
  is only on Captions, so Find clips hints were invisible); "Find again" asks first (two presses, 4 s); main.js reloads the
  panel by itself when install.sh copies new panel files (waits for a running job; a main.js change asks for a reopen).
  The panel open before this install runs the OLD main.js: reopen it once, after that installs reload it automatically.
- Found, not fixed: (b) timeline "Radio heart show 0m24 … Spoken FLOW v1" holds Bonnie blue.mp4 (wrong name from an earlier make/build).

## Next tasks (in order)
1. Finish the Hook ↑ live test on `George … Spoken FLOW v1` (see above). Find best clips button still not live-tested.
2. Clip quality (the main job): get his notes on a few made clips; feed them into rules.md / review reasons / the smart prompt.
3. Proper `FLOW_REUSE_STYLES=1` freeze test (10 builds); if clean, make it the default. Bug report to Blackmagic with samples.
4. Open offers he hasn't answered: one-click "Add captions" on Keep timelines; folding the old Tighten/Story tools.
