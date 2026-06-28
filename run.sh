#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo ""
echo "Bewa running -> http://127.0.0.1:8000  (Ctrl+C to stop)"
echo ""
uvicorn backend.main:app --host 127.0.0.1 --port 8000
