---
name: add-router
description: Adds an engine route to FormStarter where the architecture allows it, behind the window key. Use when the window or an outside tool needs a new /api route, and to decide whether it should be a command instead.
---

# Add a router

Load `sub-skills/laws-and-logs/SUB-SKILL.md` first.

## A command or a route?

Anything that changes the document is a command (`sub-skills/add-command/SUB-SKILL.md`), never a route of its own: a command reaches the window, the command line and MCP at once, and gets undo for free. A route is for what is not a command: health, capabilities, the live channel, reading engine state the window shows, serving a file. When in doubt, write a command.

## Steps

1. Write `engine/internal/server/<name>.go` with one method, `func (e *Engine) <name>(mux *http.ServeMux)`, that registers its routes with their method (`mux.HandleFunc("GET /api/<path>", ...)`). Keep the work in a package of its own under `engine/internal/` or in the document, not in the handler: the handler reads the request with `take`, calls one function and answers with `reply`, or `fail` with a plain sentence.
2. Mount it with one word in the list `routes()` returns in `engine/internal/server/server.go`. Two routes that clash stop the engine as it starts, so boot it once right after.
3. Leave the guard alone. `engine/internal/guard/guard.go` refuses a request from another computer or a foreign origin, and asks every `/api` and `/mcp` path for the window key in the `x-formstarter-token` header, except the short open list (`/api/health` and the window's one-time claim `POST /api/window/key`). The outside agents' key in `agent.token` is good only for `/mcp`, so a new `/api` route answers the window alone. A new route is guarded the moment it is mounted. Adding a path to the open list is a security decision: log the reason in `engine/HASHOUT_LOG.md` and say so in your report.
4. Outside agents never call `/api` routes; they come in through MCP. If an agent needs what the route gives, expose it as a read-only command or an MCP tool instead of opening the route.
5. If the window calls the route, call it through the engine client in `frontend/src/io/api.ts`, which sends the key; never with a bare `fetch`.
6. Verify: compile, selfcheck, boot, then `curl -s 127.0.0.1:8280/api/<path>` answers 401 or 403 without the key (the guard working) and the window gets its answer with it. Log the route in `engine/HASHOUT_LOG.md` in the same commit.

## What a route never does

- Bind or call anything but 127.0.0.1.
- Write a file outside the engine's data folder, or a folder the person chose.
- Keep state of its own that the document or a service does not own: `cli` and `mcp` must see what the window sees.
