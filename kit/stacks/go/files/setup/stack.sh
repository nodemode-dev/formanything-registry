#!/usr/bin/env bash
APP_ENGINE_NEEDS="Go 1.26 or newer"
app_engine_program() { printf '%s\n' "$FORMSTARTER_ROOT/engine/bin/formstarter-engine$(app_exe)"; }
app_go_ok() {
  local found
  command -v go >/dev/null 2>&1 || return 1
  found="$(cd "$FORMSTARTER_ROOT/engine" && go env GOVERSION 2>/dev/null)" || return 1
  case "$found" in
    go1.2[6-9]*|go1.[3-9][0-9]*|go[2-9]*) return 0 ;;
    *) return 1 ;;
  esac
}
app_engine_compile() {
  ( cd "$FORMSTARTER_ROOT/engine" && CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o "$1" . ) >&2
}
app_engine_installed() { [ -x "$(app_engine_program)" ]; }
app_engine_fresh() {
  [ -x "$1" ] && [ -z "$(find "$FORMSTARTER_ROOT/engine" -type f \( -name '*.go' -o -name 'go.*' -o -name NOTICES.txt \) -newer "$1" 2>/dev/null | head -1)" ]
}
app_engine_ready() {
  local program
  program="$(app_engine_program)"
  if app_engine_fresh "$program"; then return 0; fi
  if app_go_ok; then
    app_engine_compile "$(app_native_path "$program")" || app_die "the engine did not compile"
  elif [ ! -x "$program" ]; then
    app_die "the engine is not installed: install $APP_ENGINE_NEEDS from https://go.dev/dl, then run ./formstarter install"
  fi
}
app_engine_run() {
  app_engine_ready
  exec "$(app_engine_program)" "$@"
}
app_engine_serve() {
  if [ "${FORMSTARTER_RELOAD:-}" = 1 ] || [ "${1:-}" = --reload ]; then app_say "the engine is a compiled program and does not reload: after a change, stop it and start it again"; fi
  app_engine_run --port "$FORMSTARTER_PORT"
}
app_tools_python() { app_engine_ready; app_python || app_die "Python 3.12 or newer is required for the agents kit"; }
app_rust_host() { rustc -vV 2>/dev/null | sed -n 's/^host: //p'; }
app_engine_target() { printf '%s\n' "${FORMSTARTER_ENGINE_TARGET:-$(app_rust_host)}"; }
app_engine_packed() {
  local ext=""
  case "$1" in *windows*) ext=".exe" ;; esac
  printf '%s\n' "$FORMSTARTER_ROOT/src-tauri/binaries/formstarter-engine-$1$ext"
}
app_engine_built() {
  local target
  target="$(app_engine_target)"
  [ -n "$target" ] && [ -x "$(app_engine_packed "$target")" ]
}
app_engine_tools() { app_go_ok || app_die "$APP_ENGINE_NEEDS is required: https://go.dev/dl"; }
app_engine_doctor() {
  if app_go_ok; then ok "go $(cd "$FORMSTARTER_ROOT/engine" && go env GOVERSION | sed 's/^go//')"; else bad "go" "$APP_ENGINE_NEEDS is required: https://go.dev/dl"; fi
  if app_engine_installed; then ok "engine program"; else warn "engine program" "run ./formstarter install"; fi
  if app_python >/dev/null; then ok "python for the agents kit"; else warn "python" "./formstarter agents, claude, codex, cursor, antigravity and grok need Python 3.12 or newer"; fi
}
app_engine_clean() {
  local p
  for p in src-tauri/binaries engine/bundle/window engine/bundle/skills; do rm -rf "${FORMSTARTER_ROOT:?}/$p"; done
  if [ "${1:-}" = "--all" ]; then rm -rf "$FORMSTARTER_ROOT/engine/bin"; fi
}
