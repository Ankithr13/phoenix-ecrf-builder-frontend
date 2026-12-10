#!/bin/sh
# Railway's start command (railpack.json): one service runs the whole app.
#   1. Bring the database schema up to date.
#   2. Start the extraction worker in the background, and start it again if
#      it crashes. ECRF_WORKER=off leaves extraction to a separate worker
#      service instead (the three-service layout in docs/DEPLOY_RAILWAY.md).
#   3. Serve the API and the built frontend from one process, on one domain.
set -u
cd "$(dirname "$0")"
export ECRF_FRONTEND_DIST="$(pwd)/frontend/dist"
cd backend
python -m alembic upgrade head || exit 1
# Queue extractions by default in both layouts, so a request returns at once
# instead of holding open for minutes: the worker below picks the job up, or,
# with ECRF_WORKER=off, the separate worker service does. An EXTRACT_MODE set
# on the service still wins.
export EXTRACT_MODE="${EXTRACT_MODE:-queue}"
# Railway stops a deploy with SIGTERM to this script. Pass it on to the
# worker and the web server, so the worker finishes the job in hand (a job a
# killed worker leaves behind is retried, but that repeats paid calls).
WORKER_PID=""
WEB_PID=""
stop() {
  [ -n "$WORKER_PID" ] && kill -TERM "$WORKER_PID" 2>/dev/null
  [ -n "$WEB_PID" ] && kill -TERM "$WEB_PID" 2>/dev/null
  return 0
}
trap stop TERM INT

if [ "${ECRF_WORKER:-on}" != "off" ]; then
  (
    child=""
    trap '[ -n "$child" ] && kill -TERM "$child" 2>/dev/null; [ -n "$child" ] && wait "$child"; exit 0' TERM INT
    while true; do
      python -m ecrf.worker &
      child=$!
      # A clean exit means the worker was asked to stop: do not restart it.
      if wait "$child"; then exit 0; fi
      echo "extraction worker stopped unexpectedly; starting it again in 5 seconds" >&2
      sleep 5
    done
  ) &
  WORKER_PID=$!
fi

python -m uvicorn ecrf.api.app:app --host 0.0.0.0 --port "${PORT:-8000}" \
  --proxy-headers --forwarded-allow-ips '*' &
WEB_PID=$!
# Returns when the web server exits or a signal arrives. Either way, stop
# both and wait for them, then exit with the web server's status.
status=0
wait "$WEB_PID" || status=$?
if [ "$status" -gt 128 ]; then
  # wait was cut short by the signal; collect the web server's own status.
  stop
  status=0
  wait "$WEB_PID" || status=$?
fi
stop
wait
exit "$status"
