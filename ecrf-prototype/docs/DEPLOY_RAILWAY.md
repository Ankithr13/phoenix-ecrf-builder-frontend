# Deploying to Railway

## One service (how the project is hosted)

One Railway service runs everything: the API, the built frontend and the
extraction worker. Pages and `/api` share one domain, so the session cookie
needs no cross-site settings.

| Setting        | Value                  |
|----------------|------------------------|
| Root Directory | `/ecrf-prototype`      |
| Builder        | Railpack (`railpack.json`; no config file path needed) |
| Health check   | `/api/health`          |

`railpack.json` installs Python 3.12, Node 22 and `poppler-utils`, and builds
the frontend. `poppler-utils` provides `pdffonts`, which the upload check uses
to look for text on every page; without it the check reads only the first
three pages and turns away a protocol whose text starts later. The Dockerfile
installs it too.

`railway-start.sh` then applies the migrations, sets `EXTRACT_MODE=queue`
unless the service sets it, starts the extraction worker in the background
(restarted if it stops), and serves the API and the pages with uvicorn. Set
`ECRF_WORKER=off` to leave extraction to a separate worker service instead;
extractions are still queued, for that worker to pick up.

Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, a private `SECRET_KEY`
and `DEMO_PASSWORD`, `ECRF_ENV=prod`, and the model settings from
`.env.example`. To load the demo study into the database, run
`python scripts/load_postgres.py` from `backend/` with `DATABASE_URL` set to
the database's public URL.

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

The worker is the service that calls the model, so it must have
`LLM_API_KEY=${{shared.LLM_API_KEY}}` too.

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
  demo accounts. On Railway, run `python scripts/seed_demo.py --if-empty`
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
