# Claude and Codex continuity

**When Claude Code hits its limit, open its imported FLOW chat in Codex and continue in the same local project folder.** Codex can import recent Claude conversations and receives its own allowance through your ChatGPT sign-in. For the return trip, FLOW already has a shared handoff that both tools read. Keep that handoff current while you work so even a sudden cutoff leaves the next agent a specific action. ([OpenAI import guide](https://learn.chatgpt.com/docs/import) · [Codex plan access](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) · [FLOW handoff](../docs/HANDOFF.md))

## Set up Claude → Codex once

In Codex desktop, open **Settings → Import**. If your version has the older layout, use **Settings → General → Import other agent setup**. Choose **Claude Code**, select the **flow-resolve** project and its development chat, then finish the import. You can leave unrelated settings and plugins unchecked. Turn on **automatic updates** under Import for future Claude activity. At the switch, open the imported chat in the existing **Local** project folder. The guide covers chats from the past 30 days. The import and its update timing have yet to be tested on your Mac. ([OpenAI import guide](https://learn.chatgpt.com/docs/import))

## Make the return trip take one sentence

[CLAUDE.md](../CLAUDE.md) and [AGENTS.md](../AGENTS.md) already direct both agents to [docs/HANDOFF.md](../docs/HANDOFF.md). At the top of that file, have the active agent record the current goal, last decision, last verified result, unfinished work, and exact next action after each meaningful milestone. OpenAI documents updates **from Claude into Codex**. Anthropic’s native Codex import covers configuration. For **Codex → Claude**, the shared handoff carries the task back. ([OpenAI import guide](https://learn.chatgpt.com/docs/import) · [Anthropic command reference](https://code.claude.com/docs/en/commands))

Use the same restart prompt in either app:

> Continue FLOW from docs/HANDOFF.md. Check the current branch, recent commit and all local changes. Verify any interrupted Resolve job before taking the next unfinished step.

## Recover an abrupt stop and avoid duplicate work

If a limit hits mid-edit, leave the files in place. Pause the outgoing agent if it has queued an automatic retry. The incoming agent can inspect `git status --short --branch`, `git diff`, `git diff --cached` and the latest commit, including any untracked files listed by status. In Resolve, check the current project, timeline and job before repeating a build. A pending tool call has no documented cross-app resume guarantee. For genuinely simultaneous coding, give each agent a separate Git worktree and task. Keep one agent at a time in charge of the shared plugin install and live Resolve session. ([Claude hook reference](https://code.claude.com/docs/en/hooks#notification) · [Git worktrees](https://git-scm.com/docs/git-worktree) · [FLOW handoff](../docs/HANDOFF.md))

## When the full reverse conversation matters

**Hopsesh** is an optional third-party route for moving a saved Codex conversation into Claude. Its maintainer documents a read-only transfer preview and a separate command that writes to the destination history. Older turns can be shortened. The project is alpha and was neither installed nor tested here. For FLOW’s current task, the handoff already identifies the pending check precisely enough to resume without a converter. ([Hopsesh repository](https://github.com/roeehrl/hopsesh) · [Maintainer’s transfer guide](https://codonic.dev/guides/continue-codex-session-in-claude-code))

The first practical check is whether the receiving agent can identify **the George clip, the pending “thank … president” word selection, and the difference between the successful script test and the pending panel test**. Switching development agents also leaves FLOW’s built-in smart pass on its configured Claude Code login. ([FLOW handoff](../docs/HANDOFF.md))
