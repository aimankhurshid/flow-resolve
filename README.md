# FLOW

DaVinci Resolve Studio 21 panel (Workflow Integration plugin, Electron) that runs a short-form clipping workflow on any timeline:
transcribe, tighten, story/hook choice, reorder, captions + hook titles, preview, pre-flight, export.
Built for the Culture Clipped page; meant to be sold later. Private repo, all rights reserved.

## Layout
| Path | What |
|---|---|
| `plugin/` | Panel UI (`index.html`), Electron main (`main.js`, spawns the engine), `preload.js`, `manifest.xml` |
| `engine/` | Python engine run by `main.js`: `flow_engine.py` (commands), `flow_story.py` (hook/story analysis), `flow_tighten.py` (silence cuts, word remap), `flow_preflight.py` (campaign rules checks) |
| `data/` | Seed data: hook catalog, style catalog/order, `.drt` hook libraries, campaign templates |
| `tests/` | Offline UI mock test (Playwright) + fixtures |
| `scripts/install.sh` | Deploy to the Mac (backs up old files first). `scripts/check.sh` runs offline checks |
| `docs/` | `ARCHITECTURE.md`, `STATUS.md` (what is verified, bugs, roadmap) |

## Machine it runs on
M2 MacBook Air 8 GB, DaVinci Resolve Studio 21.1, SSD `AimanTB`. Paths are hard-coded (see AGENTS.md "Known issues"):
engine `/Volumes/AimanTB/Resolve_Work/FlowTools/app/`, plugin `/Library/Application Support/Blackmagic Design/DaVinci Resolve/Workflow Integration Plugins/FLOW/`,
Python `/Volumes/FlowEnv/venv/bin/python` (3.11, stdlib only), `ffmpeg`/`whisper-cli` from Homebrew (`/opt/homebrew/bin`), whisper model `ggml-large-v3-turbo-q5_0.bin`.

## Run
1. `bash scripts/check.sh` (offline).
2. `bash scripts/install.sh` on the Mac, then in Resolve: Workspace > Workflow Integrations > FLOW, Cmd+R in the panel.
3. Engine by hand: `/Volumes/FlowEnv/venv/bin/python engine/flow_engine.py status` (needs Resolve open, scripting enabled).

Start with `AGENTS.md` if you are an AI agent.
