#!/bin/sh
# Container entry point.
#   ROLE=api     (default) apply migrations, then serve the API
#   ROLE=worker  run background extraction jobs (added in a later PR)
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

echo "Unknown ROLE: $ROLE" >&2
exit 1
