#!/usr/bin/env bash
FORMSTARTER_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FORMSTARTER_WINDOW_PORT=6280
FORMSTARTER_PREVIEW_PORT=6281
FORMSTARTER_PORT="${FORMSTARTER_PORT:-8280}"
export FORMSTARTER_ROOT FORMSTARTER_PORT
app_say() { printf '[formstarter] %s\n' "$*"; }
app_die() { printf '[formstarter] error: %s\n' "$*" >&2; exit 1; }
app_os() {
  case "$(uname -s 2>/dev/null)" in
    Darwin) echo macos ;;
    Linux) echo linux ;;
    MINGW*|MSYS*|CYGWIN*|*_NT-*) echo windows ;;
    *) echo unknown ;;
  esac
}
app_python() {
  local c
  for c in python3.14 python3.13 python3.12 python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
      echo "$c"
      return 0
    fi
  done
  return 1
}
app_venv() {
  local act="$FORMSTARTER_ROOT/backend/venv/bin/activate"
  [ -f "$act" ] || act="$FORMSTARTER_ROOT/backend/venv/Scripts/activate"
  [ -f "$act" ] || app_die "backend venv missing, run ./formstarter install"
  source "$act"
}
app_node_ok() {
  command -v node >/dev/null 2>&1 && node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 12) ? 0 : 1)'
}
app_native_path() {
  if [ "$(app_os)" = windows ] && command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s\n' "$1"; fi
}
app_exe() { [ "$(app_os)" = windows ] && echo ".exe" || echo ""; }
app_version() {
  sed -n "s/^export const VERSION = '\(.*\)';$/\1/p" "$FORMSTARTER_ROOT/frontend/src/version.ts" 2>/dev/null
}
app_rust_env() {
  [ -d "$HOME/.cargo/bin" ] && PATH="$HOME/.cargo/bin:$PATH"
  export PATH
  unset RUSTC RUSTC_WORKSPACE_WRAPPER RUSTFLAGS CARGO_ENCODED_RUSTFLAGS CARGO_BUILD_RUSTFLAGS CARGO_BUILD_TARGET CARGO_TARGET_DIR CARGO_BUILD_TARGET_DIR CARGO_BUILD_RUSTC
  export RUSTC_WRAPPER="" CARGO_BUILD_RUSTC_WRAPPER=""
  if [ -n "${FORMSTARTER_RUST_TOOLCHAIN:-}" ]; then export RUSTUP_TOOLCHAIN="$FORMSTARTER_RUST_TOOLCHAIN"; fi
  if [ -n "${FORMSTARTER_CARGO_TARGET_DIR:-}" ]; then export CARGO_TARGET_DIR="$FORMSTARTER_CARGO_TARGET_DIR"; fi
}
app_port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
app_engine_port_clash() {
  case "$FORMSTARTER_PORT" in
    ''|0*|*[!0-9]*) echo "FORMSTARTER_PORT is \"$FORMSTARTER_PORT\", which is not a port number. Unset FORMSTARTER_PORT to use 8280, or set it to a free port from 1024 to 65535." ;;
    *)
      if [ "$FORMSTARTER_PORT" -lt 1024 ] || [ "$FORMSTARTER_PORT" -gt 65535 ]; then
        echo "FORMSTARTER_PORT is $FORMSTARTER_PORT, outside 1024 to 65535. Unset FORMSTARTER_PORT to use 8280, or set it to a free port in that range."
      elif [ "$FORMSTARTER_PORT" = "$FORMSTARTER_WINDOW_PORT" ] || [ "$FORMSTARTER_PORT" = "$FORMSTARTER_PREVIEW_PORT" ]; then
        echo "FORMSTARTER_PORT is $FORMSTARTER_PORT, a port the window takes ($FORMSTARTER_WINDOW_PORT for the window, $FORMSTARTER_PREVIEW_PORT for its preview), so the window would send its engine requests to itself. Unset FORMSTARTER_PORT to use 8280, or set it to another free port."
      fi ;;
  esac
}
app_engine_port_ok() {
  local clash
  clash="$(app_engine_port_clash)"
  [ -z "$clash" ] || app_die "$clash"
}
app_port_free() {
  app_port_busy "$1" || return 0
  case "$1" in
    "$FORMSTARTER_PORT") app_die "port $1, the engine's, is taken by another program, perhaps FormStarter started earlier. Stop that program, or set FORMSTARTER_PORT to a free port." ;;
    *) app_die "port $1, the window's, is taken by another program, perhaps FormStarter started earlier. Stop that program, then start again; ./formstarter doctor lists the three ports." ;;
  esac
}
