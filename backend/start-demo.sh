#!/usr/bin/env bash
# One small container running migrations, the worker and the API (for a free-tier demo).
set -euo pipefail
alembic upgrade head
celery -A app.worker.celery_app:celery worker --beat --schedule=/tmp/celerybeat --concurrency=1 \
  --without-gossip --without-mingle --without-heartbeat --loglevel=warning &
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers --no-access-log &
# If either process dies, stop the container so the host restarts it.
wait -n
exit 1
