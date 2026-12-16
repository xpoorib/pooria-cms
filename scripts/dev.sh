#!/usr/bin/env bash
# Development server launcher for POORIA CMS.
# Usage: scripts/dev.sh   (binds to 0.0.0.0:8000)
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment…"
  python3 -m venv .venv
fi

.venv/bin/pip install -q -e ".[dev]" 2>/dev/null || true

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  echo "No .env found — copy .env.example to .env for custom settings."
fi

exec .venv/bin/uvicorn app.main:create_app --factory --reload \
  --app-dir backend --host 0.0.0.0 --port 8000
