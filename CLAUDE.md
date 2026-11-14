# CLAUDE.md — FLOW

Start every session by reading, in order: `docs/HANDOFF.md` (current state, scope, what's live-tested, the Resolve freeze),
`AGENTS.md` (hard rules), `docs/STATUS.md` (change log), `docs/FIND_CLIPS.md`, `docs/ARCHITECTURE.md`.

You run on Aiman's Mac, in his repo, so you CAN run things against Resolve (it must be open with the project loaded).
After every change: `bash scripts/check.sh` → `bash scripts/install.sh` → commit (casual, no AI attribution) → `git push`.
Short answers, tables / numbered steps. Test before claiming anything works in Resolve.
