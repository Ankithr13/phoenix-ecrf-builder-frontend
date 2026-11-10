"""Background worker: runs queued extraction jobs.

    python -m ecrf.worker

Run as many copies as you like (Railway: raise the worker service's
replica count). Each job is handed to exactly one worker. Stops cleanly on
SIGTERM, finishing the job in hand first, which is what Railway sends on a
redeploy.
"""

import logging
import os
import signal
import socket
import time

from ecrf import jobs
from ecrf.config import config

log = logging.getLogger("ecrf.worker")
_stop = False


def _request_stop(signum, _frame):
    global _stop
    _stop = True
    log.info("signal %s received; stopping after the current job", signum)


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    # The schema is owned by Alembic: start.sh (API service) and run.sh apply
    # migrations. Until they have, the loop below logs the error and retries.
    log.info("worker %s started (backend=%s, poll every %ss)",
             worker_id, config.backend, config.worker_poll_seconds)
    while not _stop:
        try:
            job_id = jobs.run_once(worker_id)
        except Exception:
            log.exception("worker loop error; retrying shortly")
            job_id = None
        if job_id is None:
            time.sleep(config.worker_poll_seconds)
    log.info("worker %s stopped", worker_id)


if __name__ == "__main__":
    main()
