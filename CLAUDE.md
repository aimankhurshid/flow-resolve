# CLAUDE.md — FLOW

Start every session by reading, in order: `docs/HANDOFF.md` (current state, scope, what's live-tested, the Resolve freeze),
`AGENTS.md` (hard rules), `docs/STATUS.md` (change log), `docs/FIND_CLIPS.md`, `docs/ARCHITECTURE.md`.

You run on Aiman's Mac, in his repo, so you CAN run things against Resolve (it must be open with the project loaded).
After every change: `bash scripts/check.sh` → `bash scripts/install.sh` → commit (casual, no AI attribution) → `git push`.
Short answers, tables / numbered steps. Test before claiming anything works in Resolve.

## Usage rules (keep plan usage low)
Aiman runs out of usage fast. Follow these and **say it out loud when a threshold is hit**:
- **Task done** → update `docs/HANDOFF.md`, commit, then say: "Done. Start a new chat for the next task (say: read HANDOFF, do X)."
- **Long session** (context compacted once, or ~40+ tool calls, or 2 hours) → stop at the next safe point, update HANDOFF, commit, and suggest a new chat.
- **Stuck** (same test failing 3 times) → stop, say what you tried, suggest high effort or a new chat. Don't keep looping.
- **Live tests** → never drive the mouse or take screenshots yourself. Give Aiman 3-5 clicks at once; he sends ONE screenshot.
- **Big files** (`plugin/index.html`, `engine/flow_engine.py`) → grep and read line ranges, never the whole file.
- **Effort** → medium by default; high only when stuck. Don't start side work he didn't ask for.
