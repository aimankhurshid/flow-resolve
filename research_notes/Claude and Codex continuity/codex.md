# Codex desktop continuity

## Can Codex continue Claude Code chats?

### Takeaway
Yes. OpenAI ships a selective import for recent Claude Code conversations and project folders. Open the resulting chat to continue. Desktop automatic updates can keep imported work current. [Import guide](https://learn.chatgpt.com/docs/import)

### Cited Findings
- Desktop path is Settings → Import. On builds with the older layout, use Settings → General → Import other agent setup. Select Import → Claude Code → Continue → choose FLOW's project and chats → Continue. Open the imported chat. Enable automatic updates in Settings → Import for repeated use. [Import guide](https://learn.chatgpt.com/docs/import)
- The desktop import supports recent chats from the past 30 days and uses the existing project folders. An idle Codex CLI has an alternative slash command, `/import`, with up to 50 chats from the past 30 days. The native `/resume` picker reopens previously saved Codex sessions. [Import guide](https://learn.chatgpt.com/docs/import) [Developer commands](https://learn.chatgpt.com/docs/developer-commands)
- OpenAI documented the import and sync feature in the August 11, 2026 release. [Release notes](https://learn.chatgpt.com/docs/changelog#codex-2026-08-11-app)

### Inferences
- Start with FLOW project/chats. Leave global settings and plugins unchecked if only conversation continuity is wanted. Open the imported chat separately from any pre-existing Codex thread. Do not treat imported progress prose as proof of an action completing.

### Gaps
- Documentation describes source-to-desktop updates. No evidence here of Codex turns writing back to Claude, automatic transfer when a quota trips, sync latency, mid-tool execution migration, private reasoning/cache transfer or conflict-resolution behavior if both agents continue the same imported conversation. The user's device has not undergone an end-to-end import test.

## How should FLOW share the current workspace?

### Takeaway
Keep the sequential handoff on the same local checkout. Give independent, genuinely concurrent work separate worktrees. [Worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)

### Cited Findings
- Imported projects use the same folders. Codex Local refers to the existing checkout. Each additional Git worktree has its own checkout. The app's Handoff action moves a Codex chat between Local and Worktree. [Import guide](https://learn.chatgpt.com/docs/import) [Worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)
- Codex discovers repository instructions at startup, including root AGENTS.md. [AGENTS.md guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

### Inferences
- One writer per task. On takeover, inspect actual branch, status, diff, last commit and handoff. Recheck interrupted commands, dirty or untracked files and live Resolve state before re-running an operation. Worktrees do not isolate an open Resolve project or shared plugin installation.

### Gaps
- The import guide gives no guarantee it adopts external unsaved UI state.

## Which account supplies usage?

### Takeaway
The Codex continuation uses the user's ChatGPT sign-in and its plan limits. [OpenAI Help](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

### Cited Findings
- OpenAI includes Codex in ChatGPT plans and describes access through ChatGPT sign-in, with limits varying by plan. [OpenAI Help](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

### Inferences
- The built-in import plus shared checkout requires no separate API integration. Developer handoff alone does not change which model a running FLOW feature invokes.

### Gaps
- No account-specific balance was checked.
