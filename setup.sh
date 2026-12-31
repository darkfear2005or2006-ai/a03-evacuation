#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=== A03 Campus Emergency Routing Simulator — Setup ==="
if command -v uv >/dev/null 2>&1; then
    uv venv .venv
    uv pip install --python .venv/bin/python -r requirements.txt
    uv pip install --python .venv/bin/python -e . --no-deps
else
    python3 -m venv .venv
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python -m pip install -e . --no-deps
fi
echo "Setup complete! Launch UI with ./run_app.sh or run tests with .venv/bin/pytest -v"
