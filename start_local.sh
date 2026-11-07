#!/usr/bin/env bash
# One-command local preview with SQLite (Mac/Linux); Ctrl+C stops both services.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
command -v python3 >/dev/null || { echo 'Please install Python 3.10+'; exit 1; }
command -v npm >/dev/null || { echo 'Please install Node.js 20+ and npm'; exit 1; }
if [ ! -x backend/.venv/bin/python ]; then python3 -m venv backend/.venv; fi
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt
if [ ! -d frontend/node_modules ]; then (cd frontend && npm install); fi
(
  cd backend
  env -u DATABASE_URL .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) &
API_PID=$!
(
  cd frontend
  npm run dev
) &
WEB_PID=$!
cleanup() { kill "$API_PID" "$WEB_PID" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM
echo 'Frontend: http://localhost:3000  API: http://localhost:8000/docs'
echo 'Demo login: admin / admin123 (localhost only)'
# Compatible with macOS's built-in Bash 3.2 (no `wait -n` command).
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 2
done
