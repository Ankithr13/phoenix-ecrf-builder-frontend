# Deploying to Railway

## One service (how the project is hosted)

Live at <https://phoenix-ecrf.up.railway.app>, in BU Spark's Railway
workspace, with a Railway Postgres database in the same project.

One Railway service runs everything: the API, the built frontend and the
extraction worker. Pages and `/api` share one domain, so the session cookie
needs no cross-site settings.

| Setting        | Value                  |
|----------------|------------------------|
| Source branch  | `dev` (a merge into it redeploys) |
| Root Directory | `/ecrf-prototype`      |
| Builder        | Railpack (`railpack.json`; no config file path needed) |
| Health check   | `/api/health`          |

Until 10 December 2026 the service deployed from `staging`. That branch
numbered its migrations differently (its 0020 is dev's 0025), so before the
switch a one-off SQL script brought the live database onto dev's migration
chain: it renamed two unique constraints, added the job, cache and query
answer tables dev's earlier migrations create, copied the existing query
answers across, and set the revision to 0025. `staging` is no longer
deployed; do not point the service back at it without restoring a backup
taken before that date.

`railpack.json` installs Python 3.12, Node 22 and `poppler-utils`, and builds
the frontend. `poppler-utils` provides `pdffonts`, which the upload check uses
to look for text on every page; without it the check reads only the first
three pages and turns away a protocol whose text starts later. The Dockerfile
installs it too.

`railway-start.sh` then applies the migrations, sets `EXTRACT_MODE=queue`
unless the service sets it, starts the extraction worker in the background
(restarted if it crashes), and serves the API and the pages with uvicorn.
On a redeploy it passes Railway's `SIGTERM` on to both, so the worker
finishes the job in hand. Set `ECRF_WORKER=off` to leave extraction to a
separate worker service instead; extractions are still queued, for that
worker to pick up. Queue mode covers the per-visit field calls; the one
Find visits call always runs in the API.

Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, a private `SECRET_KEY`
and `DEMO_PASSWORD`, `ECRF_ENV=prod`, and the model settings from
`.env.example`. To load the demo study into the database, run
`python scripts/load_postgres.py` from `backend/` with `DATABASE_URL` set to
the database's public URL. On an empty database with no demo study,
`SEED_DEMO=1 python scripts/seed_demo.py --missing` creates just the accounts
(with `ECRF_ENV=prod` it also needs `DEMO_PASSWORD` set to something other
than the development default).

To check a deploy, open `/api/health`: it should show `"database":"postgres"`
and `"database_ok":true`.

## Three services (the alternative)

Project: **Phoenix Clinical - ECRF tool**. It already has a Postgres
service. These steps add three services that deploy from the `dev`
branch. Why it is laid out this way: [ARCHITECTURE.md](ARCHITECTURE.md).

| Service       | Root Directory              | Config file path                                  |
|---------------|-----------------------------|---------------------------------------------------|
| `ecrf-api`    | `/ecrf-prototype/backend`   | `/ecrf-prototype/backend/railway.json`            |
| `ecrf-worker` | `/ecrf-prototype/backend`   | `/ecrf-prototype/backend/railway.worker.json`     |
| `ecrf-web`    | `/ecrf-prototype/frontend`  | `/ecrf-prototype/frontend/railway.json`           |

Railway does not look for the config file inside the Root Directory, so
the config file path must be set on every service, written in full from
the repository root as above.

## 1. API service

The existing service `se-phoenix-clinical` fails because it builds the
repository root, which is a different project. Reuse it as the API.

1. Open the service, **Settings**, rename it to `ecrf-api`.
2. **Source**: branch `dev`, Root Directory `/ecrf-prototype/backend`.
3. **Config-as-code**: Railway config file
   `/ecrf-prototype/backend/railway.json`.
4. **Variables** (Raw Editor):

   ```
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   EXTRACT_MODE=queue
   ALLOWED_ORIGINS=https://${{ecrf-web.RAILWAY_PUBLIC_DOMAIN}}
   LLM_API_KEY=${{shared.LLM_API_KEY}}
   ```

   Put the OpenAI key once in the project's **Shared Variables** as
   `LLM_API_KEY`. With a key the app uses OpenAI (`gpt-6-luna` unless
   `LLM_MODEL` is set); without one it uses the offline mock, which only
   extracts the bundled sample protocol. For another model or provider,
   also set `LLM_MODEL`, `LLM_BASE_URL` and the `LLM_PRICE_*` values.
5. **Networking**: Generate Domain.
6. Deploy. The log should show `Running upgrade -> 0001`, `0002`, `0003`
   on the first start, then uvicorn. Check
   `https://<api domain>/api/health` shows `"database":"postgres"` and
   `"database_ok":true`.

## 2. Worker service

1. In the project: **New**, **GitHub Repo**, the same repository.
2. Rename it to `ecrf-worker`.
3. **Source**: branch `dev`, Root Directory `/ecrf-prototype/backend`.
4. **Config-as-code**: `/ecrf-prototype/backend/railway.worker.json`.
5. **Variables**: the same as the API, plus

   ```
   ROLE=worker
   ```

   `ALLOWED_ORIGINS` is not needed. Do not generate a domain; the worker
   takes no web traffic.
6. Deploy. The log should show `worker ... started`.

The worker makes the per-visit model calls, so it must have
`LLM_API_KEY=${{shared.LLM_API_KEY}}` too. The API needs it as well, for
the Find visits call.

## 3. Web service

1. **New**, **GitHub Repo**, the same repository. Rename it `ecrf-web`.
2. **Source**: branch `dev`, Root Directory `/ecrf-prototype/frontend`.
3. **Config-as-code**: `/ecrf-prototype/frontend/railway.json`.
4. **Variables**:

   ```
   VITE_API_BASE_URL=https://${{ecrf-api.RAILWAY_PUBLIC_DOMAIN}}
   ```

   This is read at build time. After changing it, redeploy `ecrf-web`.
5. **Networking**: Generate Domain. Then redeploy `ecrf-api` once, so its
   `ALLOWED_ORIGINS` picks up the new web domain.

## 4. Check it

Open the web domain. **Load sample protocol**, then **Extract**. The
button shows Queued, then Extracting, and the row then shows the field
counts and the estimated cost. Extract the same protocol again from a new
upload: it says "reused earlier result" and costs $0.

If the page shows a network error: the browser console usually says CORS.
`ALLOWED_ORIGINS` on the API must be exactly the web address, with
`https://` and no trailing slash.

If Extract stays on Queued: the worker is not running, or has a different
`DATABASE_URL` from the API.

If Extract fails with 401: the key is wrong or was revoked. Update
`LLM_API_KEY` in Shared Variables and redeploy `ecrf-worker`.

## Signing in

The app now has accounts, and the session is a cookie. Two things are not
set up for Railway yet:

- **No accounts exist on a new database.** Locally `run.sh` creates the
  demo accounts. On Railway, run `SEED_DEMO=1 python scripts/seed_demo.py --missing`
  once from the `ecrf-api` service shell.
- **The cookie may not reach the API.** The web and API services have
  separate domains, which browsers can treat as different sites, and the
  cookie is `SameSite=Lax`. If sign-in does not stick, serve the API from
  the web service's own domain (an `/api` proxy in
  `frontend/deploy/nginx.conf.template`) rather than loosening the cookie.

## Day to day

- Merging into `dev` redeploys only the services whose folder changed
  (watch paths in each `railway.json`).
- New tables or columns: add a migration in `backend/migrations/versions/`
  (`alembic revision --autogenerate -m "..."` against a Postgres
  database). The API applies it on its next start.
- More extraction capacity: `ecrf-worker`, **Settings**, **Replicas**.
- Never paste keys into code or commits. They live in Railway variables
  and in your local `.env`, which git ignores.

## How to use load_postgres.py

`backend/scripts/load_postgres.py` prepares a Postgres database for a
hosted deployment. Run it from your own computer, in `backend/`, with the
virtual environment active. It needs the database's **public** URL:
Railway, Postgres service, **Variables**, `DATABASE_PUBLIC_URL`
(`DATABASE_URL` there works only inside Railway).

Put the settings for each database in its own file, for example
`staging.env`, and pass it with `--env-file`. A database URL in that file
always wins over one left in your shell, so a file for staging can never
reach production. Every run first prints the host and where the URL came
from; stop it (Ctrl+C) if that is not the database you meant.

| Mode | What it does | Deletes anything? |
|------|--------------|-------------------|
| `--migrate-only` | Applies the migrations | Never |
| `--admin EMAIL` | Migrations, then the first administrator | Never; refuses if any account exists |
| `--accounts-only` | Migrations, then the ten demo accounts | Only with `--replace` |
| *(no mode)* | Migrations, then the demo study: ten accounts, 16 synthetic patients | Only with `--replace` |

### Example 1: a real deployment

Real patients' data will be entered through the app, so nothing synthetic is
loaded. `prod.env` holds the database URL and the first administrator's
starting password, which must be private (at least 8 characters, not
`demo1234`):

```
DATABASE_PUBLIC_URL=postgresql://postgres:...@...proxy.rlwy.net:12345/railway
ADMIN_PASSWORD=a-long-private-starting-password
```

1. Create the tables:

   ```bash
   python scripts/load_postgres.py --env-file prod.env --migrate-only
   ```

2. Create the first administrator:

   ```bash
   python scripts/load_postgres.py --env-file prod.env --admin owner@yourorg.com --admin-name "Study Owner"
   ```

   They sign in with `ADMIN_PASSWORD` and must choose their own password
   straight away. Every other account is then added in the app under
   **Admin**, **Users**. Delete `ADMIN_PASSWORD` from `prod.env` afterwards.

3. Check that the running app reads and writes Postgres directly:

   - `https://<your-domain>/api/health` shows `"database": "postgres"` and
     `"database_ok": true`. `sqlite` here means the service's
     `DATABASE_URL` variable is not set to `${{Postgres.DATABASE_URL}}`.
   - Once a study is locked and a site assigned, register a patient in the
     site portal, then look for them in the database (Railway, Postgres,
     **Data**, or `psql "$DATABASE_PUBLIC_URL"`):

     ```sql
     SELECT code, created_at FROM subject ORDER BY id DESC LIMIT 5;
     ```

     The new patient code (for example `BGH-001`) is there. Entering a value
     for them adds a row you can see with
     `SELECT subject_id, visit, field_name, value_text, value_num FROM observation ORDER BY id DESC LIMIT 5;`.

### Example 2: a disposable demo

`demo.env` holds the demo database's URL and a private password for all ten
demo accounts. The default `demo1234` is refused, because it is written in
this repository and the deployment is open to anyone with the link:

```
DATABASE_PUBLIC_URL=postgresql://postgres:...@...proxy.rlwy.net:23456/railway
DEMO_PASSWORD=a-private-demo-password
```

```bash
python scripts/load_postgres.py --env-file demo.env
```

The demo study is built first on a temporary SQLite file on your computer,
through the real API, exactly as `run.sh` builds it locally. Building it
directly over the network would take thousands of round trips to the hosted
database; on SQLite it takes about a minute, and the finished rows are then
copied across in a few batches. The copy is checked by running the
independent statistics on both databases and comparing them.

The script refuses a database that already holds records: patients,
protocols, accounts, anything beyond what the migrations create. To swap
them for the demo, add `--replace`:

```bash
python scripts/load_postgres.py --env-file demo.env --replace
```

**`--replace` deletes every record in that database**, including accounts
and any real data. Never use it on a database that matters. It is all or
nothing: the demo is copied into a scratch schema (`ecrf_load`) beside the
live tables and checked there, and only then swapped in, in one transaction.
If the build, the copy or a check fails, the database keeps exactly what it
had.
