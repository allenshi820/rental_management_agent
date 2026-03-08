#!/usr/bin/env bash
set -euo pipefail

if [ -n "${CONDA_PREFIX:-}" ] && [ -x "${CONDA_PREFIX}/bin/python3" ]; then
  PYTHON_BIN="${CONDA_PREFIX}/bin/python3"
elif command -v python3.12 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3.12)"
else
  PYTHON_BIN="$(command -v python3)"
fi

"${PYTHON_BIN}" -m venv --clear .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .[dev]

cp -n .env.example .env || true
mkdir -p data

echo "Local bootstrap complete."
echo "Run API: source .venv/bin/activate && uvicorn app.main:app --reload"
echo "Run tests: source .venv/bin/activate && pytest"
