# Claude Code continuity for FLOW

## How can the two agents start with the same instructions?

### Takeaway

FLOW already has both entry files pointing at a single handoff. The missing discipline is writing current work into it during the task.

### Cited Findings

- FLOW's existing [CLAUDE.md](../../CLAUDE.md) tells Claude in prose to open [the handoff](../../docs/HANDOFF.md) and [AGENTS.md](../../AGENTS.md). The locally installed CLI reports 2.1.325.
- When both root files exist, Claude’s default reads CLAUDE.md. Anthropic documents placing a literal `@AGENTS.md` in CLAUDE.md to load shared instructions directly and retaining Claude-specific text below it. [Anthropic project instructions](https://code.claude.com/docs/en/memory#share-one-file-with-other-coding-tools)

### Inferences

- Keep one shared handoff, with a short current block near its top. Write the goal, latest decision, last completed action and evidence, open changes, and exact next action at the beginning and after meaningful milestones. A switcher can say “Continue FLOW from the handoff and inspect the working tree first.”

### Gaps

- Existing instructions do not prove the handoff captures every decision. Provider configuration and running desktops may differ from the locally tested CLI.

## What survives a quota interruption?

### Takeaway

On the same Mac and checkout, saved project files and Git state are available to the other agent. Intent and off-repo Resolve state need a written record or fresh inspection.

### Cited Findings

- `claude --resume` in the same directory lets a user pick a Claude session after a restart. Claude's `/export [filename]` exports conversation text. Claude's `/import codex` imports configuration, with instructions, skills and servers in scope. [Anthropic troubleshooting](https://code.claude.com/docs/en/troubleshooting#command-hangs-or-freezes) · [Command reference](https://code.claude.com/docs/en/commands)
- Claude's rewind can restore edits tracked in the Claude session, with limits for shell-only file changes. [Checkpointing](https://code.claude.com/docs/en/checkpointing#bash-command-changes-not-tracked)
- FLOW records a previous live test's target timeline, which words remained to select, and verification by surface. [Project handoff](../../docs/HANDOFF.md)

### Inferences

- After a hard stop read the handoff, inspect git status (including untracked files), staged and unstaged diffs and recent commits. Check any in-progress install, render or live timeline before repeating it. Handle a chat-only decision with a targeted local export if the Claude interface supports the command. Keep exports outside Git.
- Sharing a checkout enables immediate sequential takeover. Pause or end an auto-resuming Claude turn before giving Codex ownership of the same files. With parallel worktrees, transfer commits or deliberately transfer outstanding changes.

### Gaps

- The cited Anthropic tools provide no evidence of automatic bidirectional transfer of a live chat, pending permissions or running commands. No quota interruption or live transfer was staged here.

## Can a hook rescue work at the last moment?

### Takeaway

A local command hook can record an interruption, but the dependable content is the human-readable state written before it.

### Cited Findings

- For an API error, Claude Code runs StopFailure in place of Stop, accepts a rate_limit matcher and includes the rendered API error in last_assistant_message. Hook payload transcript paths may lag the current turn. Some quota events also support automatic resumption. [Hooks reference](https://code.claude.com/docs/en/hooks#stopfailure) · [Notification hooks](https://code.claude.com/docs/en/hooks#notification)

### Inferences

- Optional later improvement: use a deterministic local command to capture the time, branch, HEAD and list of dirty paths on a matching failure. It cannot infer an unwritten design decision. Ordinary Stop-only hooks miss the documented API-error path. FLOW's headless smart-pass subprocess is a separate scope from interactive development.

### Gaps

- No evidence establishes the exact event delivered for every plan cap across all Claude surfaces or for a machine crash. No hook tested in FLOW.
