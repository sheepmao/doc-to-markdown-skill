#!/usr/bin/env bash
set -euo pipefail

pick_python() {
  local candidate
  for candidate in python3.11 python3.12 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      "$candidate" - <<'PY' && echo "$candidate" && return 0
import sys
major, minor = sys.version_info[:2]
raise SystemExit(0 if (major, minor) >= (3, 10) else 1)
PY
    fi
  done
  return 1
}

PYTHON_BIN="$(pick_python || true)"
if [[ -z "${PYTHON_BIN}" ]]; then
  echo "ERROR: Need Python >= 3.10 (tried: python3.11/python3.12/python3.10/python3)" >&2
  exit 1
fi

echo "Using: ${PYTHON_BIN}"

if [[ ! -d ".venv" ]]; then
  "${PYTHON_BIN}" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install 'markitdown[all]'

echo "OK: .venv ready"
