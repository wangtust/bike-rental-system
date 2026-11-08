#!/usr/bin/env bash
# Start the app against an existing local OceanBase Database instance.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
if [ ! -f .env ]; then
  echo 'Missing .env: configure DATABASE_URL for your existing database.'
  exit 1
fi
set -a
source .env
set +a
: "${DATABASE_URL:?Configure DATABASE_URL in .env}"
if [ ! -x backend/.venv/bin/python ]; then
  echo 'Create backend/.venv with Python 3.10+ and install backend/requirements.txt first.'
  exit 1
fi
API_PID=''
WEB_PID=''
cleanup() {
  [ -z "$API_PID" ] || kill "$API_PID" 2>/dev/null || true
  [ -z "$WEB_PID" ] || kill "$WEB_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM
(
  cd backend
  exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) &
API_PID=$!
(
  cd frontend
  exec npm run dev -- --port 3001
) &
WEB_PID=$!
echo 'Frontend: http://localhost:3001  API: http://localhost:8000/docs'
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 2
done
