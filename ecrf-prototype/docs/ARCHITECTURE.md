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
   │                                               │  restarted if it
   │                                               │  crashes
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
  an API route). When Railway stops a deploy it sends `SIGTERM` to the
  script, which passes it on to the worker and uvicorn and waits for both.
  The worker is restarted only after a crash, never after a clean stop.
- Because the pages and the API share a domain, the session cookie works with
  no cross-site settings and no `ALLOWED_ORIGINS` or `VITE_API_BASE_URL` is
  needed.

A request's path: the browser loads the React app, then calls `/api/...`
with its session cookie. FastAPI checks the permission, reads or writes
Postgres through SQLAlchemy and answers. The per-visit field extraction is
the one slow step, so it goes through the job queue described below. The
one other model call, finding the visits, is made by the API inside the
request.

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
   │                                  │  entry, dashboard. Makes the Find
   │                                  │  visits call; puts field extraction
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

**Field extraction runs in a worker, not in the web request.** Extraction
has two model steps with a person between them. **Find visits**
(`POST /api/protocols/{id}/extract/visits`) is one call, and the API makes
it inside the request. After a person confirms the visit list, **Confirm
and extract fields** (`.../extract/fields`) makes one call per visit,
which takes minutes on a real protocol (up to about ten for a 76 page
one). Inside a request that would hold a web worker the whole time and run
into proxy timeouts. With `EXTRACT_MODE=queue` the API stores a job row of kind
`fields` and answers `202` at once. The Visits page polls
`GET /api/jobs/{id}` and the button reads "Queued, waiting for the worker…",
then "Extracting fields, N calls…". The user can close the page; the run
carries on, and the Protocols list shows its status. The whole-run route,
`.../extract` (both passes with no person between, used by tests and
scripts), queues a job of kind `full` the same way. With the default
`EXTRACT_MODE=inline`, as in local development, both run inside the
request.

**The worker holds no transaction while the model runs.** For each job it
reads what the run needs in one short session, makes the model calls with
no session open, then saves the new version in one short transaction that
first checks the job is still its own. Postgres may drop an idle
transaction or its connection during a minutes-long run, after the calls
have been paid for; this way there is none to drop.

**The queue is a Postgres table, not Redis.** Postgres is already there.
`SELECT ... FOR UPDATE SKIP LOCKED` hands each job to exactly one worker
even with several running, with no extra service to run or pay for. At
this project's volume (a few protocols a day) that is ample. If it ever
is not, `ecrf/jobs.py` is the only file that would change.

**Jobs survive crashes and redeploys.** A worker stops cleanly on
`SIGTERM`, finishing the job it holds; `railway-start.sh` forwards the
signal to it on a redeploy. While a job runs, its worker sends
a heartbeat every `JOB_HEARTBEAT_SECONDS`. If the heartbeats stop for
`JOB_STALE_MINUTES` (the worker died), the job is put back in the queue and
retried, up to `JOB_MAX_ATTEMPTS`, then marked failed with the reason. A
long extraction on a live worker is never taken over, and an attempt that
lost its job saves nothing. Two Extract clicks at the same moment lock the
protocol row in turn, so they create one job, not two.

**Repeat runs are free.** There are two caches. Every model call is saved
under the hash of its exact request (`llm_call`), so any call made before,
whether Find visits or one visit's fields, is answered from the database
for $0. That is what makes a repeated **Confirm and extract fields** free:
the visit list was edited by hand, so there is no whole-run result to
reuse, but each call still hits. Whole runs through `.../extract` are also
saved as one result (`extraction_cache`), keyed by the protocol text hash,
backend, model, prompt version, CDASH library and the settings that affect
output (`EXTRACTION_CACHE=off` turns this one off). A reused result still
writes a new version, so the audit trail is complete. `?refresh=true` on a
whole run, or `?force=true` on any extraction route, skips the caches and
pays for a new run. Every summary records model calls, calls served from
the cache, tokens and an estimated cost (`LLM_PRICE_*`).

**Schema changes are migrations.** Alembic, in `backend/migrations/`. The
API applies them on start (`alembic upgrade head`), under a Postgres
advisory lock so several replicas starting together take turns. Tests on
Postgres run the migrations rather than `create_all`, so a model change
without a migration fails CI.

**The API holds no state of its own.** Uploaded PDFs are not kept. Each is
copied to a temporary folder, read, and the folder is deleted whether the
read worked or not; only the extracted text goes into the database. A file
over `MAX_UPLOAD_MB` (50 by default) is refused with `413` before it is
parsed, and parsing runs in a worker thread so it does not hold up other
requests. Nothing stays on the container disk, so replicas can be added and
containers replaced freely.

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
| "too many connections" from DB   | Lower `DB_POOL_SIZE` / `DB_MAX_OVERFLOW`, or add a pooler. A worker opens up to pool + overflow connections. A web process opens up to twice that, because the independent statistics check keeps its own pool of the same size (see below). |
| Provider rate limits             | Fewer worker replicas. The per-visit calls come from the workers; the API makes only the Find visits calls, one per click. |
| Model cost                       | Cache is on by default; check `estimated_cost_usd` in each summary. |

## What is unchanged from the prototype

The invariants in `CLAUDE.md` all still hold. `verification/` imports
nothing from `ecrf/` (it uses SQLAlchemy only as a driver, with raw SQL).
Because it shares nothing, it also opens its own engine and connection
pool, sized from the same `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` settings, so
each web process may hold up to twice pool + overflow connections. With the
defaults (5 + 5) the one-service layout can open about 30: 20 for uvicorn
and 10 for the worker.
The grounding check is still code. Versions are still append only;
a cache hit appends a version like any other run. Locally, SQLite and
inline extraction remain the default, so `./run.sh` works as before
with no Postgres and no worker.
