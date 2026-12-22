---
name: add-router
description: Adds an engine route to FormStarter where the architecture allows it, behind the window key. Use when the window or an outside tool needs a new /api route, and to decide whether it should be a command instead.
---

# Add a router

Load `sub-skills/laws-and-logs/SUB-SKILL.md` first.

## A command or a route?

Anything that changes the document is a command (`sub-skills/add-command/SUB-SKILL.md`), never a route of its own: a command reaches the window, the command line and MCP at once, and gets undo for free. A route is for what is not a command: health, capabilities, the live channel, reading engine state the window shows, serving a file. When in doubt, write a command.

## Steps

1. Write the work in a module of its own under `frontend/src/engine/`, or in the document.
2. Mount it with one entry in `ROUTES` of `frontend/src/engine/index.ts`: `'GET /api/<path>': () => ...`. A key that ends in `/` takes the last part of the path as its second argument. Throw `Refusal(status, 'A plain sentence.')` to refuse.
3. There is no guard, because nothing outside the window can call a route: they are function calls in the page. What an outside agent may do goes through `frontend/src/engine/outside.ts`, which asks the person.
4. If an agent needs what the route gives, make it a read-only command, and answer it in `src-tauri/agent/src/mcp.rs` from the files when it should work with the app closed.
5. If the window calls the route, call it through the engine client in `frontend/src/io/api.ts`, which goes through `transport.ts`; never with a bare `fetch`.
6. Verify: type check, build, and use it in the window and on the built page. Log the route in `frontend/HASHOUT_LOG.md` in the same commit.

## What a route never does

- Call an address on the network that the person did not choose.
- Write a file outside the engine's data folder, or a folder the person chose.
- Keep state of its own that the document or a service does not own: what the MCP server reads from the files must be what the window shows.
