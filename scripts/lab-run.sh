#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../backend"

# Prefer 3.12 (the lab image), but fall back to any modern python3 so the
# demo also boots on a contributor laptop that doesn't carry the lab toolchain.
pick_python() {
  for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

if ! PYTHON_BIN=$(pick_python); then
  echo "error: no python3 interpreter found on PATH" >&2
  exit 1
fi

# Default venv is backend/.venv. Lancaster VDI home-drives (H-drive) are
# mounted noexec, which stops the venv's own python/pip from running — so
# detect that and fall back to /tmp, which is always local and executable.
PRIMARY_VENV="$(pwd)/.venv"
FALLBACK_VENV="/tmp/scc200-8-2-venv-${USER:-default}"

venv_is_usable() {
  [ -x "$1/bin/python" ] && "$1/bin/python" -c 'import sys' >/dev/null 2>&1
}

ensure_venv() {
  local dir="$1"
  if venv_is_usable "$dir"; then
    return 0
  fi
  rm -rf "$dir"
  "$PYTHON_BIN" -m venv "$dir" || return 1
  venv_is_usable "$dir"
}

if ensure_venv "$PRIMARY_VENV"; then
  VENV_DIR="$PRIMARY_VENV"
else
  echo "note: $PRIMARY_VENV not usable (likely a noexec-mounted home drive); using $FALLBACK_VENV" >&2
  rm -rf "$PRIMARY_VENV"
  if ensure_venv "$FALLBACK_VENV"; then
    VENV_DIR="$FALLBACK_VENV"
  else
    echo "error: neither $PRIMARY_VENV nor $FALLBACK_VENV is usable" >&2
    exit 1
  fi
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

# 'python -m pip' rather than the pip shebang script — the shebang is the
# other thing that breaks on a noexec filesystem.
python -m pip install -q --disable-pip-version-check -r requirements.txt

if [ ! -f .env ]; then
  secret=$(python -c 'import secrets; print(secrets.token_hex(32))')
  {
    echo "SECRET_KEY=$secret"
    grep -v '^SECRET_KEY=' .env.example
  } > .env
fi

exec python app.py
