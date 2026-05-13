#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="$ROOT_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "[error] Virtual env not found at .venv. Create it first: python3 -m venv .venv"
  exit 1
fi

# Ensure latest editable install is registered (fast no-op if already up to date).
"$PYTHON_BIN" -m pip install -e "$ROOT_DIR" -q --no-cache-dir

# Auto-fit terminal window in character cells.
# Works in macOS Terminal/iTerm that support xterm window ops.
# Disable with: NETTOP_DASH_AUTOFIT=0 ./scripts/run.sh
if [[ "${NETTOP_DASH_AUTOFIT:-1}" == "1" ]] && [[ -t 1 ]]; then
  # Default geometry based on actual table width (+ small side margin).
  AUTOFIT_ROWS="${NETTOP_DASH_ROWS:-45}"
  AUTOFIT_COLS="$("$PYTHON_BIN" - <<'PY'
from nettop_dashboard.tui import table_total_width
print(table_total_width() + 6)
PY
)"
  printf '\033[8;%s;%st' "$AUTOFIT_ROWS" "$AUTOFIT_COLS"
  sleep 0.15  # give terminal time to physically resize before curses reads PTY size
fi

if [[ "${1:-}" == "--help" ]]; then
  "$PYTHON_BIN" -m nettop_dashboard.main --help
  exit 0
fi

sudo --preserve-env=LANG,LC_ALL,LC_CTYPE,TERM "$PYTHON_BIN" -m nettop_dashboard.main "$@"
