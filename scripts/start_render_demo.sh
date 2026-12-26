#!/usr/bin/env bash
set -euo pipefail

celery -A backend.app.celery_app.celery_app worker --loglevel=info --pool=solo --concurrency=1 &
worker_pid=$!

cleanup() {
  kill "$worker_pid" 2>/dev/null || true
  wait "$worker_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" &
api_pid=$!

set +e
wait -n "$worker_pid" "$api_pid"
result=$?
set -e
exit "$result"
