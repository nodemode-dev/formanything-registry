---
name: agent-dock
description: Says that this app has no agent dock and what to use instead. Use when someone asks for a terminal or an agent tab inside the FormStarter window.
---

# No agent dock

FormStarter's engine is a part of its window, and no process of its own could run a terminal or an agent program, so the window has no agent dock. Start the agent program in a terminal of its own: `./formstarter claude`, `codex`, `cursor`, `antigravity` or `grok` starts one with the MCP server attached, and `./formstarter agents install` registers the server for all of them. Then follow `sub-skills/connect-and-status/SUB-SKILL.md`.
