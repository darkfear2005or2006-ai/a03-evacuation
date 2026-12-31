#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/streamlit" ]; then
    ./setup.sh
fi
exec .venv/bin/streamlit run streamlit_app.py
