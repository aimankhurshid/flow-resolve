# HANDOFF (2026-11-15) — read this first, then AGENTS.md, docs/STATUS.md, docs/FIND_CLIPS.md, docs/ARCHITECTURE.md

## Resume here — 2026-11-16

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
- **Next:** live-test steps 2+3 in the panel (Build once → edit → Apply), then "Hey," own space (move leftover caption clear of
  the hook instead of joining it, his choice), then step 4.
