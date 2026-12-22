#!/usr/bin/env bash
APP_ENGINE_BUILDS="backend/build backend/dist-engine src-tauri/engine"
APP_ENGINE_NEEDS="Python 3.12 or newer"
app_engine_installed() { [ -f "$FORMSTARTER_ROOT/backend/venv/bin/activate" ] || [ -f "$FORMSTARTER_ROOT/backend/venv/Scripts/activate" ]; }
app_engine_ready() {
  local act="$FORMSTARTER_ROOT/backend/venv/bin/activate"
  [ -f "$act" ] || act="$FORMSTARTER_ROOT/backend/venv/Scripts/activate"
  [ -f "$act" ] || app_die "the engine is not installed, run ./formstarter install"
  source "$act"
}
app_engine_run() {
  app_engine_ready
  cd "$FORMSTARTER_ROOT/backend"
  exec python formstarter_engine.py "$@"
}
app_engine_serve() {
  local watch=()
  app_engine_ready
  cd "$FORMSTARTER_ROOT/backend"
  if [ "${FORMSTARTER_RELOAD:-}" = 1 ] || [ "${1:-}" = --reload ]; then watch=(--reload --reload-dir app); fi
  exec python -m uvicorn app.main:app ${watch[@]+"${watch[@]}"} --host 127.0.0.1 --port "$FORMSTARTER_PORT"
}
app_tools_python() {
  app_engine_ready
  command -v python
}
app_engine_built() { [ -x "$FORMSTARTER_ROOT/src-tauri/engine/formstarter-engine$(app_exe)" ]; }
app_engine_tools() { app_python >/dev/null || app_die "$APP_ENGINE_NEEDS is required"; }
app_engine_doctor() {
  local venv_py="$FORMSTARTER_ROOT/backend/venv/bin/python" py
  [ -x "$venv_py" ] || venv_py="$FORMSTARTER_ROOT/backend/venv/Scripts/python.exe"
  if py="$(app_python)"; then ok "python $("$py" -V 2>&1 | awk '{print $2}')"; else bad "python" "$APP_ENGINE_NEEDS is required"; fi
  if app_engine_installed; then ok "engine venv"; else warn "engine venv" "run ./formstarter install"; fi
  if [ -x "$venv_py" ] && "$venv_py" -c "import PyInstaller" 2>/dev/null; then ok "pyinstaller in the engine venv"; else warn "pyinstaller" "freezing the engine for a desktop build needs ./formstarter install-desktop"; fi
}
app_engine_clean() {
  local p
  for p in $APP_ENGINE_BUILDS; do rm -rf "${FORMSTARTER_ROOT:?}/$p"; done
  find "$FORMSTARTER_ROOT/backend" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
  if [ "${1:-}" = "--all" ]; then rm -rf "$FORMSTARTER_ROOT/backend/venv"; fi
}
