#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export PYTHONPATH="$ROOT_DIR/src"

if [[ "${1:-}" == "--help" ]]; then
  python -m nettop_dashboard.main --help
  exit 0
fi

sudo -E python -m nettop_dashboard.main "$@"
