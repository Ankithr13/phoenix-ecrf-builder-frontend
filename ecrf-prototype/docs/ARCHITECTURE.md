# Deployment architecture

How the eCRF Builder runs on Railway, and why it is shaped this way.
Setup steps are in [DEPLOY_RAILWAY.md](DEPLOY_RAILWAY.md).

## How it is hosted: one service

The live app (<https://phoenix-ecrf.up.railway.app>) is one Railway service,
deployed from the `staging` branch, plus a Railway Postgres database.

```
                    browser
                       │  HTTPS, one domain: pages and /api
                       ▼
   ┌───────────────────────────────────────────────┐
   │ Railway service   (root /ecrf-prototype)      │
   │                                               │
   │   uvicorn + FastAPI (ecrf.api.app)            │  API under /api, and the
   │                                               │  built React app from
   │                                               │  frontend/dist for every
   │                                               │  other path
   │                                               │
   │   extraction worker (python -m ecrf.worker)   │  background process,
   │                                               │  restarted if it stops
   └───────────────────────────────────────────────┘
          │  SQL                      │  SQL            │ HTTPS
          ▼                           ▼                 ▼
   ┌──────────────────────────────────────┐     language model API
   │ Railway Postgres                     │     (OpenAI, gpt-6-luna)
   │ protocols, eCRF versions (audit      │
   │ trail), observations, queries, job   │
   │ queue, extraction cache, sessions    │
   └──────────────────────────────────────┘
```

- **Build** (`railpack.json`): Python 3.12, Node 22 and `poppler-utils`; the
  frontend is built with `npm ci && npm run build`.
- **Start** (`railway-start.sh`): `alembic upgrade head`, then the worker in
  the background, then uvicorn serving the API and `frontend/dist`
  (`ECRF_FRONTEND_DIST`, mounted last in `ecrf/api/app.py` so it never shadows
  an API route).
- Because the pages and the API share a domain, the session cookie works with
  no cross-site settings and no `ALLOWED_ORIGINS` or `VITE_API_BASE_URL` is
  needed.

A request's path: the browser loads the React app, then calls `/api/...`
with its session cookie. FastAPI checks the permission, reads or writes
Postgres through SQLAlchemy and answers. Extraction is the one slow step, so
it goes through the job queue described below; the worker is the only part
that calls the model.

## The alternative: three services

The code also supports splitting the same pieces into three Railway
services, which scale separately. Setup is in
[DEPLOY_RAILWAY.md](DEPLOY_RAILWAY.md#three-services-the-alternative).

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
   │ Postgres                         │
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
it runs (`backend/start.sh`). The one-service layout was chosen for the live
app because it is cheaper, has one domain (so sign-in needs no cross-site
cookie work) and is ample at this project's volume. Setting
`ECRF_WORKER=off` on the one service leaves extraction to a separate worker
service, which is the first step towards the split.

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

**The frontend is served by the API in the one-service layout.** It is
built once at deploy time and FastAPI serves the files, so there is one
domain and nothing extra to run. In the three-service layout it is a
separate static service served by nginx instead; the API address is then
baked in at build time with `VITE_API_BASE_URL`, and the API only accepts
browser calls from the origins in `ALLOWED_ORIGINS`.

## Scaling

| Pressure                         | What to change                                   |
|----------------------------------|--------------------------------------------------|
| Many extractions waiting         | Move to three services and raise `ecrf-worker` replicas. No code change. |
| Slow pages under many users      | Raise replicas, or `WEB_CONCURRENCY` in the three-service layout. |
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
