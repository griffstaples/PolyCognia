#!/usr/bin/env bash
# Start Polycognia for local development: backend on :8000, frontend on :5173.
# Installs dependencies the first time. Ctrl+C stops both.
set -e
cd "$(dirname "$0")"

# Backend
[ -d backend/venv ] || python3 -m venv backend/venv
backend/venv/bin/pip install -q -r backend/requirements.txt  # quick when nothing changed
if [ ! -f backend/.env ]; then
  cp backend/env.example backend/.env
  echo "Created backend/.env. Add your OpenAI API key to it, then run ./dev.sh again."
  exit 1
fi

# Frontend
[ -d frontend/node_modules ] || (cd frontend && npm install)

trap 'kill 0' EXIT  # stop both servers when this script exits
(cd backend && venv/bin/uvicorn app.main:app --reload --port 8000) &
(cd frontend && npm run dev) &
wait
