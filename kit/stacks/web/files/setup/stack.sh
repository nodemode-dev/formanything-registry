#!/usr/bin/env bash
APP_AGENT_NEEDS="Rust 1.82 or newer"
app_engine_program() { printf '%s\n' "$FORMSTARTER_ROOT/src-tauri/agent/target/release/formstarter-agent$(app_exe)"; }
app_cargo_ok() { app_rust_env; command -v cargo >/dev/null 2>&1; }
app_engine_compile() { ( cd "$FORMSTARTER_ROOT/src-tauri/agent" && env -u CARGO_TARGET_DIR cargo build --release --locked --quiet ) >&2; }
app_engine_installed() { [ -x "$(app_engine_program)" ]; }
app_engine_fresh() {
  local a="$FORMSTARTER_ROOT/src-tauri/agent" listed="$FORMSTARTER_ROOT/frontend/src/engine/catalogue.json"
  app_engine_installed && [ -f "$a/target/.built" ] && [ -z "$(find "$a/src" "$a/Cargo.toml" "$a/Cargo.lock" "$listed" -newer "$a/target/.built" 2>/dev/null | head -1)" ]
}
app_engine_ready() {
  local built="$FORMSTARTER_ROOT/src-tauri/agent/target/.built"
  if app_engine_fresh; then return 0; fi
  if app_cargo_ok; then
    mkdir -p "${built%/*}" && : > "$built.new"
    app_engine_compile || app_die "the agent program did not compile"
    mv -f "$built.new" "$built"
  elif ! app_engine_installed; then
    app_die "the MCP server and the command line need $APP_AGENT_NEEDS when they run from source: https://rustup.rs. The window needs none"
  fi
}
app_engine_run() {
  app_engine_ready
  exec "$(app_engine_program)" "$@"
}
app_engine_serve() { app_die "this app has no engine process: the engine is in the window (frontend/src/engine). Run ./formstarter frontend"; }
app_tools_python() { app_python || app_die "Python 3.12 or newer is required for the agents kit"; }
app_engine_built() { return 0; }
app_engine_tools() { return 0; }
app_engine_doctor() {
  if app_engine_installed; then ok "agent program (MCP and the command line)"; elif app_cargo_ok; then warn "agent program" "run ./formstarter install"; else warn "agent program" "the MCP server from source needs $APP_AGENT_NEEDS: https://rustup.rs"; fi
  if app_python >/dev/null; then ok "python for the agents kit"; else warn "python" "./formstarter agents, claude, codex, cursor, antigravity and grok need Python 3.12 or newer"; fi
}
app_engine_clean() {
  if [ "${1:-}" = "--all" ]; then rm -rf "${FORMSTARTER_ROOT:?}/src-tauri/agent/target"; fi
}
