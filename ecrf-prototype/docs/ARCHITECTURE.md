# Deployment architecture

How the eCRF Builder runs on Railway, and why it is shaped this way.
Setup steps are in [DEPLOY_RAILWAY.md](DEPLOY_RAILWAY.md).

## The four pieces

```
                    browser
                       │
                       ▼
   ┌──────────────────────────────────┐
   │ ecrf-web     (frontend/)         │  static React build served by nginx
   └──────────────────────────────────┘
                       │  HTTPS, VITE_API_BASE_URL
                       ▼
   ┌──────────────────────────────────┐
   │ ecrf-api     (backend/, ROLE=api)│  FastAPI. Uploads, review, data
   │                                  │  entry, dashboard. Puts extraction
   │                                  │  jobs in the queue and returns.
   └──────────────────────────────────┘
                       │  private network
                       ▼
   ┌──────────────────────────────────┐
   │ Postgres                         │  protocols, eCRF versions (audit
   │                                  │  trail), observations, job queue,
   │                                  │  extraction cache
   └──────────────────────────────────┘
                       ▲
                       │  private network
   ┌──────────────────────────────────┐
   │ ecrf-worker  (backend/,          │  takes queued jobs, calls the
   │              ROLE=worker)        │  language model, saves the version
   └──────────────────────────────────┘
                       │
                       ▼
               language model API
```

`ecrf-api` and `ecrf-worker` are the same Docker image. `ROLE` picks what
it runs (`backend/start.sh`).

## Why each decision

**Extraction runs in a worker, not in the web request.** A real 76 page
protocol takes around ten minutes to extract. Inside a request that holds
a web worker for the whole time and runs into proxy timeouts. With
`EXTRACT_MODE=queue` the API stores a job row and answers `202` at once.
The frontend polls `GET /api/jobs/{id}` and shows Queued, then
Extracting. The user can close the page; the run carries on.

**The queue is a Postgres table, not Redis.** Postgres is already there.
`SELECT ... FOR UPDATE SKIP LOCKED` hands each job to exactly one worker
even with several running, with no extra service to run or pay for. At
this project's volume (a few protocols a day) that is ample. If it ever
is not, `ecrf/jobs.py` is the only file that would change.

**Jobs survive crashes and redeploys.** A worker stops cleanly on
`SIGTERM`, finishing the job it holds. While a job runs, its worker sends
a heartbeat every `JOB_HEARTBEAT_SECONDS`. If the heartbeats stop for
`JOB_STALE_MINUTES` (the worker died), the job is put back in the queue and
retried, up to `JOB_MAX_ATTEMPTS`, then marked failed with the reason. A
long extraction on a live worker is never taken over, and an attempt that
lost its job saves nothing. Two Extract clicks at the same moment lock the
protocol row in turn, so they create one job, not two.

**Repeat runs are free.** Each result is saved under a key made from the
protocol text hash, backend, model, prompt version, CDASH library and the
settings that affect output. The same protocol extracted again reuses it
for $0 and still writes a new version, so the audit trail is complete.
`?refresh=true` forces a new run. Every summary records model calls,
tokens and an estimated cost (`LLM_PRICE_*`).

**Schema changes are migrations.** Alembic, in `backend/migrations/`. The
API applies them on start (`alembic upgrade head`), under a Postgres
advisory lock so several replicas starting together take turns. Tests on
Postgres run the migrations rather than `create_all`, so a model change
without a migration fails CI.

**The API holds no state of its own.** Uploaded PDFs are read into the
database and the temporary file is deleted. Nothing is written to the
container disk, so replicas can be added and containers replaced freely.

**The frontend is a separate static service.** It is built once and
served by nginx, so it costs almost nothing and scales separately. The API
address is baked in at build time with `VITE_API_BASE_URL`; the API only
accepts browser calls from the origins in `ALLOWED_ORIGINS`.

## Scaling

| Pressure                         | What to change                                   |
|----------------------------------|--------------------------------------------------|
| Many extractions waiting         | Raise `ecrf-worker` replicas. No code change.    |
| Slow pages under many users      | Raise `ecrf-api` replicas or `WEB_CONCURRENCY`.  |
| "too many connections" from DB   | Lower `DB_POOL_SIZE` / `DB_MAX_OVERFLOW`, or add a pooler. Each process opens up to pool + overflow connections. |
| Provider rate limits             | Fewer worker replicas; extraction calls are the only model traffic. |
| Model cost                       | Cache is on by default; check `estimated_cost_usd` in each summary. |

## What is unchanged from the prototype

The invariants in `CLAUDE.md` all still hold. `verification/` imports
nothing from `ecrf/` (it uses SQLAlchemy only as a driver, with raw SQL).
The grounding check is still code. Versions are still append only;
a cache hit appends a version like any other run. Locally, SQLite and
inline extraction remain the default, so `./run.sh` works as before
with no Postgres and no worker.
