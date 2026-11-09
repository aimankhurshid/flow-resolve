# Architecture

```
Resolve (Workflow Integrations > FLOW)
  plugin/index.html  --window.flow.run(cmd,args)-->  preload.js  --IPC flow:run-->  main.js
  main.js: writes args to a temp json, spawns  python engine/flow_engine.py <cmd> <argfile>, refuses a 2nd job while one runs,
           streams stdout JSON lines to the panel; after jobs >8 s: win.show/moveTop/app.focus + macOS Notification
  flow_engine.py: talks to Resolve via DaVinciResolveScript (resolve, project, timeline), ffmpeg, whisper-cli
```
- UI side serialises calls with `runJob` (promise chain) so `main.js`'s `running` guard never rejects a legitimate call.
- Engine events: `log`, `progress`, plus a result event per command (`status, analyzed, plan, built, preview, story, reordered, exported, ...`). Errors: `{"type":"error","msg":...}`.

## Engine commands (`COMMANDS` in flow_engine.py)
status, analyze (transcribe+align, cached), plan (captions/roles/hook plan), build (new timeline with title clips), preview (low-res render + poster + black check),
story (type/hook/order analysis), story_apply, export_info, tighten (silence/dead-air cuts, new timeline), reorder (new timeline from absolute-frame segments),
watermark, preflight, selftest, camp_import, export.

## Key concepts
- `tl_key` = sha1(project, timeline name, start/end frames, V1 items). Transcript cache: `cache/<key>/words.json`; `build` and `reorder` copy words to the new timeline's key (word remap in `flow_tighten.remap_words_multi`).
- Story modes A cold-line, B teaser, C question-first, D tension-open, E chronological. `segments` = `[role,a,b,dup,text]` in absolute frames. Story analysis never cuts; `reorder` does.
- Hook preset catalog: `data/hooks_catalog.json`, `data/stylized_hooks.drt` (Fusion titles), `data/style_catalog.json`, `data/style_order.json`.
- Campaigns: `data/campaigns/campaigns.json` (templates: Double Coverage Weekly, Personal, Expedia x IShowSpeed). Pre-flight (`flow_preflight.py`) checks required words/hashtags/blocked words/watermark.
- Render helper: `render_range` -> `_render_once` + `has_video` retry (see AGENTS rule 5).
