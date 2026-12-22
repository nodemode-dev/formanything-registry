#!/usr/bin/env bash
APP_ENGINE_NEEDS="Rust 1.88 or newer"
app_engine_program() { printf '%s\n' "$FORMSTARTER_ROOT/engine/target/release/formstarter-engine$(app_exe)"; }
app_cargo_ok() {
  local found major minor
  app_rust_env
  command -v cargo >/dev/null 2>&1 || return 1
  found="$(rustc --version 2>/dev/null | awk '{print $2}')"
  IFS=. read -r major minor _ <<< "$found"
  [ "${major:-0}" -gt 1 ] || { [ "${major:-0}" -eq 1 ] && [ "${minor:-0}" -ge 88 ]; }
}
app_engine_compile() { ( cd "$FORMSTARTER_ROOT/engine" && env -u CARGO_TARGET_DIR cargo build --release --locked --quiet "$@" ) >&2; }
app_engine_installed() { [ -x "$(app_engine_program)" ]; }
app_engine_fresh() {
  local e="$FORMSTARTER_ROOT/engine"
  app_engine_installed && [ -f "$e/target/.built" ] && [ -z "$(find "$e/src" "$e/Cargo.toml" "$e/Cargo.lock" -newer "$e/target/.built" 2>/dev/null | head -1)" ]
}
app_engine_ready() {
  local built="$FORMSTARTER_ROOT/engine/target/.built"
  if app_engine_fresh; then return 0; fi
  if app_cargo_ok; then
    mkdir -p "${built%/*}" && : > "$built.new"
    app_engine_compile || app_die "the engine did not compile"
    mv -f "$built.new" "$built"
  elif ! app_engine_installed; then
    app_die "the engine is not installed: install $APP_ENGINE_NEEDS from https://rustup.rs, then run ./formstarter install"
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
app_engine_built() { [ -x "$FORMSTARTER_ROOT/src-tauri/engine/formstarter-engine$(app_exe)" ]; }
app_engine_tools() { app_cargo_ok || app_die "$APP_ENGINE_NEEDS is required: https://rustup.rs"; }
app_engine_doctor() {
  if app_cargo_ok; then ok "rust $(rustc --version | awk '{print $2}') for the engine"; else bad "rust" "$APP_ENGINE_NEEDS is required: https://rustup.rs"; fi
  if [ "$(app_os)" = linux ] && ! pkg-config --exists dbus-1 2>/dev/null; then bad "dbus-1" "the engine reaches the system's keyring through it: sudo apt install pkg-config libdbus-1-dev"; fi
  if app_engine_installed; then ok "engine program"; else warn "engine program" "run ./formstarter install"; fi
  if app_python >/dev/null; then ok "python for the agents kit"; else warn "python" "./formstarter agents, claude, codex, cursor, antigravity and grok need Python 3.12 or newer"; fi
}
app_engine_clean() {
  rm -rf "${FORMSTARTER_ROOT:?}/src-tauri/engine"
  if [ "${1:-}" = "--all" ]; then rm -rf "$FORMSTARTER_ROOT/engine/target"; fi
}
