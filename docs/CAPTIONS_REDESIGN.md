# Captions panel redesign — spec (2026-11-16, agreed with Aiman)

Read docs/HANDOFF.md first. Captions are FLOW's second job (finding clips is first), but this panel is what he uses on every clip.
Build in small steps, test each live in Resolve with him, commit + push after each step.

## Problems he reported (all confirmed)
| # | Problem | Cause / evidence |
|---|---|---|
| 1 | His edits get reset | The main "Build captioned timeline" button runs `plan` then `build` every time → a fresh plan overwrites his edits |
| 2 | If an edit changes timing, only timing should change, style must stay | Same cause: re-plan restyles everything |
| 3 | Resolve crashes on Build | Known Resolve Fusion deadlock during the full rebuild/import, ~1 in 4 (see HANDOFF "The Build freeze") |
| 4 | Word strip is hard to use | One long run of words; no line grouping, no clear selection vs playing state, no per-word menu |
| 5 | No order / unclear buttons | Build, Rebuild, Make clip, Tighten, Story, Analyze story all at one level, no steps |
| 6 | Hooks not live/previewable | Picker shows text chips only; real animation only visible in Resolve after placing |
| 7 | Hook didn't remove captions under it (George test, 0 removed) | Fixed: `61ecdf8` + key fallback + SetInput read-back, **Live OK from a script** 2026-11-16 |
| 8 | Glow too strong | Panel preview glow (CSS) too heavy vs Resolve. He wants the **NeoEditFX glow as the default look** |

## Rules
1. **Plan once per clip.** After that, edits are kept. Re-plan only on an explicit **Start over** (confirm first).
2. **Apply changes in place** on the existing built timeline: text, colour, size, glow, hide → write onto the existing Fusion
   title items (find them by the `flow:caption` marker / saved plan layout; `text_tool(item).SetInput(...)`, `DeleteClips` for hide).
   No rebuild, no import → no freeze. Button reads **Apply N changes**.
3. **Timing change** of one line: adjust only that line (and never silently move neighbours; block overlaps instead).
   The API has no SetStart/SetEnd for timeline items; options to evaluate (test first, report before building):
   a) place captions like hooks: per-style library timeline + `AppendToTimeline(trackIndex, recordFrame, startFrame, endFrame)`
      nested clips (proven for hooks, import-free per change); b) full rebuild only for timing changes (freeze risk, watchdog).
4. Styles stay exactly as he set them through any rebuild.
5. Never touch the clean timeline; builds go to "X FLOW vN" as today.

## Layout (top to bottom, numbered, one highlighted next action)
```
① CLIP     <timeline> · transcript ready ✓            [Analyze] only if not analysed
② LOOK     [NeoEditFX Glow (default)][Yellow][Red][Clean][My styles ▾]   Size S M L   Glow Soft/Med/Strong
           hover a look = live preview in the panel; click = apply to all non-edited lines
③ EDIT     big 9:16 preview  ◄►  caption CARDS (one card per caption line, scroll with playback)
           playing card = outline, selected card = filled (keep these two states separate)
           click a word → small menu: ● colour  ⬆ bigger  ✦ glow  ↵ new line (split)  ⊘ hide  ✎ retype  ↑ Hook  ⧉ Split styles
           between cards: ✂ split here · ⤒ merge into previous (directional labels, one undo step each)
           line timing: start [−][+] end [−][+] (0.1 s), numeric
           keys: ←/→ word, S split, M merge, ⌘Z undo
④ TIMELINE [Build] (first time) → [Apply N changes] → · Start over
More ▾     old Tighten / Story / Advanced tools
```

## Hooks (NeoEditFX Stylized Hooks, 21 presets) — smooth, live, previewable
1. Select 2–10 words → Hook ↑ → picker of fitting styles (existing `hook_suggest`), each with a **small looping preview**
   (render each library timeline `FLOW hook #<id>` once to a tiny mp4, cache it; or use previews if the bundle has them).
2. Click a style → `hook_apply` in place (already built, import-free) → **jump Resolve's playhead to it and play**.
3. Click another style → **swap in place** (remove the last placed hook's items + its `used` copy, place the new one), play again.
   Arrow keys = next/previous style. Keep = stop swapping. Undo = remove.
4. Per-line ± nudge (frames) for hook lines.
   Rule (his feedback 2026-11-16): nothing may show on top of a hook. A caption half under it is removed; its outside words
   join the touching caption.
5. Verify live first: Codex's caption-removal fix (`61ecdf8`) on a test duplicate (HANDOFF "Resume here").

## Per-word styles inside one caption ("Split styles") — he said "yes maybe", confirm with a mock first
Example caption "HOW MANY": HOW = NeoEditFX Slide Up (left), MANY = Slide Down (right), shown together as one caption,
each word animating its own way — like hook layers. Select words in a card → Split styles → each word gets a style dropdown →
FLOW places them as separate layers side by side (or stacked), timed to each word, positions set via the Text+ Center input.

## NeoEditFX material on his Mac (installed in Resolve)
`/Users/ayeman/Downloads/NeoEditFX - The Full Stack Bundle/01 Latest (installed in Resolve)/`
- Caption Creator Pack 1.0 (`Caption Creator Pack.drfx` + `Stylized Hooks.drp`): caption title presets (Glow Pop Up,
  Slide Down, Glow Scale Up… = his "My pack") → **default look = NeoEditFX Glow Pop Up**; add all its caption presets to Look.
- Animated Text Pack 2.0 (`.drfx` + 138 `.setting` files in "Setting Files for Fusion Page"): per-word/per-letter animations
  (Slide Up/Down/Left/Right ±Fade/Bounce/Blur/Flicker, Word Slide…, Letter Scale In…, Scale In Bounce…), all "(30)" = 30 fps.
  Candidate source for Split styles and extra looks.
- Effects Core Pack 3.0, Motion Essentials V1.01, Highlighter Pro V1.1 also installed.
- Missing: Animated Text Pack with Neo TextMotion, Transitions Pack.

## Glow
Glow Soft / Medium / Strong switch, default Soft, used both in the panel preview CSS and the Resolve titles. Calibrate the panel
preview against one real Resolve render so they look the same.

## References used
Captions.ai editing + word effects (phrase/word inspector, word-only changes), Submagic highlight colours, ChatCut caption cards +
hover-to-preview + saved styles, OpusClip retype/select-many, subtitle-timing UX guide (split/merge labels, playing vs selected,
numeric timing, no silent neighbour shifts), Descript Word Bar.

## Suggested build order
1. ~~Live-verify `61ecdf8` hook caption removal~~ done 2026-11-16 (2 live bugs fixed, see HANDOFF Resume here).
2. Plan-once + edits stick + Start over (fixes #1, #2). Built 2026-11-16, mock-tested; live panel test pending.
3. Apply changes in place (fixes #3 for non-timing edits). Built + live from a script 2026-11-16; panel test pending.
4. New numbered layout + caption cards + word menu (#4, #5).
5. Hook previews + try/swap live (#6).
6. NeoEditFX default look + glow switch (#8).
7. Split styles (mock first, ask him).
8. Timing-change path (test options a/b, report, then build).
