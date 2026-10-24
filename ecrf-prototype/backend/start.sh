#!/bin/sh
# Container entry point.
#   ROLE=api     (default) apply migrations, then serve the API
#   ROLE=worker  run queued extraction jobs (python -m ecrf.worker)
set -e

ROLE="${ROLE:-api}"

if [ "$ROLE" = "api" ]; then
  # Safe to run on every deploy: it only applies migrations not yet applied.
  alembic upgrade head
  exec uvicorn ecrf.api.app:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --proxy-headers \
    --forwarded-allow-ips "*"
fi

if [ "$ROLE" = "worker" ]; then
  # Wait for migrations: the API service applies them on deploy.
  exec python -m ecrf.worker
fi

echo "Unknown ROLE: $ROLE" >&2
exit 1
