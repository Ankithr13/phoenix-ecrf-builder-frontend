#!/bin/sh
# Railway's start command (railpack.json): one service runs the whole app.
#   1. Bring the database schema up to date.
#   2. Start the extraction worker in the background, and start it again if
#      it stops. ECRF_WORKER=off leaves extraction to a separate worker
#      service instead (the three-service layout in docs/DEPLOY_RAILWAY.md).
#   3. Serve the API and the built frontend from one process, on one domain.
set -eu
cd "$(dirname "$0")"
export ECRF_FRONTEND_DIST="$(pwd)/frontend/dist"
cd backend
python -m alembic upgrade head
# Queue extractions by default in both layouts, so a request returns at once
# instead of holding open for minutes: the worker below picks the job up, or,
# with ECRF_WORKER=off, the separate worker service does. An EXTRACT_MODE set
# on the service still wins.
export EXTRACT_MODE="${EXTRACT_MODE:-queue}"
if [ "${ECRF_WORKER:-on}" != "off" ]; then
  (
    while true; do
      python -m ecrf.worker || true
      echo "extraction worker stopped; starting it again in 5 seconds" >&2
      sleep 5
    done
  ) &
fi
exec python -m uvicorn ecrf.api.app:app --host 0.0.0.0 --port "${PORT:-8000}" \
  --proxy-headers --forwarded-allow-ips '*'
