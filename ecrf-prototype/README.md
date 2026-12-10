# Phoenix eCRF Builder

BU Spark! Fall 2026 · DS519 · Client: Phoenix Clinical Research

**Live:** <https://phoenix-ecrf.up.railway.app> (hosted on BU Spark's Railway,
deployed from the `dev` branch)

## Overview

A clinical trial protocol PDF goes in. Draft electronic case report forms
(eCRFs) come out, one per study visit, and every field carries the verbatim
sentence from the protocol that requires it.

**The problem.** Building eCRFs by hand from a protocol takes a data manager
days per study, and it is easy to miss or invent a field. A language model
can draft the forms in minutes, but it will sometimes invent a field that
sounds right. In clinical data that is not acceptable.

**The approach.** The model is never trusted on its word. It must quote the
protocol for every field it proposes, and ordinary code then searches the
protocol for that quote and deletes any field whose quote is not there. A
named person reviews every field before a form is locked.

**Target users.** Sponsor staff at Phoenix Clinical (database builders, data
managers, monitors, auditors) and site staff at hospitals running the study
(investigators, coordinators, data entry).

**Objectives.**

- Cut the time from protocol to a reviewable draft eCRF from days to minutes.
- Make every field traceable to the protocol sentence that requires it.
- Carry the forms through to synthetic data entry, cleaning, sign-off and
  statistics, so the whole study flow can be demonstrated end to end.

### Core features

| Area | What it does |
| --- | --- |
| Extraction | Upload a protocol (or load the bundled sample). The model proposes the visit list, you confirm it, then it drafts fields visit by visit. Scanned PDFs are refused. |
| Grounding check | Code deletes any field whose quote is not in the protocol. Fields with no stated unit or range are flagged, with suggestions from the protocol text, the CDASH library or a plausibility guess, each labelled. |
| Review | Approve, edit or reject each field. A reason is kept with each decision and is required to reject or restore. One named approver per form. Rejected fields can be restored. Fields and visits can be added by hand and are marked as manual. "Show only when" makes a field conditional on an answer at the same or another visit. Fields can be marked for source data verification (SDV). |
| Standards | CDASH and SDTM codes are attached from Phoenix's own library. A standards check compares each form against Phoenix's guidelines. |
| Forms out | Blank eCRF as a paper-style PDF, an annotated eCRF labelling each field with its CDASH code, domain, unit, range and codelist, and a draft preview of both before locking. Every approval is a new row, so the version history is the audit trail. |
| Sites and patients | Sponsors assign locked forms to sites. Sites register synthetic patients and enter visit data. Skipped visits are recorded and shown on Page status. |
| Data cleaning | Built-in edit checks (range, required, format, cross-form such as a lab date before consent or an adverse event before treatment) raise queries automatically. Sponsor and site can raise and answer queries. |
| Sign-off | Values move through monitor review, data manager approval and investigator sign-off to a study lock. The approval chain is configurable in Admin. Investigators can delegate data entry. |
| Statistics | A dashboard built from a fixed registry of approved calculations, each recomputed by a separate script and shown side by side, with an eCRF-to-SAP traceability matrix linking each result to its form fields. There is no free-text query path. |
| Reports | Subject casebook PDF, data listings with CSV export, notifications, and a glossary of terms. ODM-XML and SDTM-style exports from the command line. |

```mermaid
flowchart TD
    A["Read the PDF<br/>text, tables, sections (code)"] --> B["Find visits<br/>one model call"]
    B --> C["A person confirms the visit list"]
    C --> D["Extract fields, one call per visit<br/>model, on the worker in production"]
    D --> E["Verify quotes (code)<br/>deletes any field whose quote is not in the protocol"]
    E --> F["Standard codes and gap-filling (code)<br/>CDASH library, stated units, plausible ranges"]
    F --> G["Review and lock (person)<br/>every save is a new version"]
    G --> H["Data entry, edit checks,<br/>queries, sign-off"]
    H --> I["Dashboard<br/>every statistic computed twice:<br/>by the app and independently"]
```

Only finding the visits and extracting the fields use a language model.
Reading the PDF, checking the quotes, attaching standard codes and computing
the statistics are ordinary code, and a person confirms the visits and
decides every field, which is what makes the result auditable.

## Technical architecture

The hosted app is **one Railway service** plus a **Railway Postgres**
database. The same FastAPI process serves the API under `/api` and the built
React pages from `frontend/dist`, so pages and API share one domain and the
session cookie needs no cross-site settings. An extraction worker runs in the
same container and makes the slow, per-visit model calls.

```mermaid
flowchart LR
    B[Browser<br/>React app] -- "HTTPS: pages and /api" --> A
    subgraph R[Railway service]
        A[FastAPI + uvicorn<br/>API and frontend/dist]
        W[Extraction worker<br/>ecrf.worker]
    end
    A -- "SQL" --> P[(Railway Postgres)]
    W -- "takes queued jobs,<br/>saves versions" --> P
    A -- "Find visits:<br/>one call" --> O[OpenAI API<br/>gpt-6-luna]
    W -- "fields, one call per visit<br/>(OpenAI chat format)" --> O
```

How the parts talk:

1. The browser loads the React app from the FastAPI service and calls
   `/api/...` on the same domain. Login sets an httpOnly session cookie.
2. FastAPI handles uploads, review, data entry and the dashboard. It reads and
   writes Postgres through SQLAlchemy. Uploaded PDFs are not kept: each is
   read from a temporary copy that is always deleted, and only its text goes
   into the database, so the container keeps no state. Uploads over
   `MAX_UPLOAD_MB` (50 by default) are refused.
3. Extraction has two model steps with a person between them. **Find
   visits** is one call and runs inside the request. **Confirm and extract
   fields** makes one call per visit, which takes minutes, so it stores a job
   row and returns at once (`EXTRACT_MODE=queue`). The worker picks the job
   up from the Postgres job table, calls the model, runs the grounding check
   and saves a new eCRF version; the Visits page polls the job until it
   finishes. The worker holds no database transaction while the model runs.
4. Every model call is cached by its exact request, so re-running the same
   protocol costs nothing.

Locally the same code runs on SQLite with both extraction steps inside the
request and the Vite dev server for the pages; nothing else changes. A
three-service layout (separate web, API and worker services) is also
supported. Details and the reasons for each decision are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Directory structure

```
ecrf-prototype/
  run.sh               one command: set up, migrate, seed, run, test
  railpack.json        Railway build (Python 3.12, Node 22, poppler)
  railway-start.sh     Railway start: migrate, worker, uvicorn
  .env.example         every setting, with comments
  backend/
    ecrf/              the application
      ingest.py        stage 1: PDF to text, tables and numbered sections
      extract/         stage 2: the model adapter (mock and OpenAI-compatible)
      verify.py        stage 3: the grounding check
      pipeline.py      runs stages 1 to 3
      hints.py, cdash.py, guess.py   fill missing units and ranges, in that order
      standards.py     standards check against Phoenix's guidelines
      checks/          edit check engine and the built-in checks
      auth/            accounts, sessions, roles, permissions, row scope
      stats/           the fixed registry of approved calculations
      pdf.py           blank and annotated eCRF, casebook, traceability
      export.py        ODM-XML and SDTM-style exports (command line)
      jobs.py, worker.py   the Postgres job queue and the worker
      api/             FastAPI routes, one file per area
    verification/      independent statistics; imports nothing from ecrf/
    migrations/        Alembic schema migrations
    scripts/           demo seeding, Postgres loader, ClinicalTrials.gov fetcher
    data/              CDASH library, sample protocol, recorded fixture
    tests/             pytest: unit, API and extended suites (s01 to s15)
  frontend/
    src/api/           types.ts mirrors the backend schema; client.ts holds every URL
    src/pages/         one file per page
    src/components/    shared components; charts are hand-rolled SVG
    src/styles/        tokens.css holds every colour, size and font
  docs/                architecture, deployment, CI, roles, edit checks, schema,
                       the role-by-role walkthrough and the demo data
  midterm-assets/demo/ demo.sh: the app on a ready-made demo database
  test_protocols/      real public protocols from ClinicalTrials.gov
  CLAUDE.md            invariants and pitfalls, for anyone changing the code
```

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, TypeScript 5, Vite 5, React Router 6, plain CSS (no UI framework, no chart library) |
| Backend | Python 3.11+ (3.12 in production), FastAPI, uvicorn, Pydantic 2 |
| Database | PostgreSQL in production (Railway), SQLite locally; SQLAlchemy 2 and Alembic migrations |
| PDF | pdfplumber to read protocols, ReportLab to write forms, poppler `pdffonts` (optional) to detect scans |
| Matching and statistics | rapidfuzz for the quote search; pandas and SciPy for statistics |
| Language model | OpenAI `gpt-6-luna` through the OpenAI Python SDK; any OpenAI-compatible provider works; an offline mock replays a recorded run |
| Hosting | Railway (one service, Railpack build) and Railway Postgres |
| CI | GitHub Actions: ruff, eslint, pytest, frontend tests, type-check and build |

## API

The API is FastAPI. With the backend running locally, the interactive
documentation is at <http://localhost:8000/docs> and the OpenAPI schema at
`/openapi.json`. Both are switched off in production (`ECRF_ENV=prod`).

- Routes live in `backend/ecrf/api/`, one file per area (protocols, data,
  queries, sites, dashboard, reports, admin and so on).
- Every route checks a permission; who can call what is in
  [docs/roles-and-permissions.md](docs/roles-and-permissions.md).
- Every table and column is in [docs/db-schema.md](docs/db-schema.md).
- The request and response shapes are Pydantic models; the frontend copy is
  `frontend/src/api/types.ts`.

## Installation and running locally

### Prerequisites

- Python 3.11 or newer
- Node 22.6 or newer (the frontend tests use Node's built-in TypeScript support)
- Optional: poppler (`brew install poppler` or `apt install poppler-utils`),
  used to detect scanned PDFs quickly. Without it a slower check is used.

### Steps

```bash
git clone https://github.com/BU-Spark/se-phoenix-clinical.git
cd se-phoenix-clinical/ecrf-prototype
cp .env.example .env     # works as copied: offline mock backend, no key needed
./run.sh                 # backend on :8000, frontend on :5173
```

`./run.sh` creates the Python virtual environment, installs dependencies,
applies the database migrations (`alembic upgrade head`), adds the demo
accounts, then starts both servers. The first run takes a few minutes.

Open <http://localhost:5173> and sign in as `builder@phoenix.demo` with
password `demo1234`. Click **Load sample protocol**, then **Extract**, **Find
visits** and **Confirm and extract fields**. The login page lists every demo
account in development. [docs/walkthrough.md](docs/walkthrough.md) walks
through every role and page.

### Using a real model

Without a key the app uses `mock`, which replays a recorded extraction of the
bundled sample protocol. It returns nothing for any other document. To use a
real protocol, create an API key at <https://platform.openai.com/api-keys> and
add it to `.env`; the app switches to it automatically (default model
`gpt-6-luna`):

```bash
LLM_API_KEY=sk-...
```

Any provider speaking the OpenAI chat format works; `.env.example` has blocks
for Groq, Gemini and a self-hosted vLLM server. **`.env` is gitignored. Never
commit a key.**

Free tiers around 8,000 tokens per minute cannot process a protocol much over
12 pages, because the first call sends the whole document to ask what the
visits are. Some providers also count reserved output tokens against the
per-minute limit.

### Database

SQLite is the local default (`backend/ecrf.db`, created on first run). To use
Postgres, set `DATABASE_URL=postgresql+psycopg://...` in `.env`; the same
migrations apply. `backend/scripts/load_postgres.py` copies the demo study into
a Postgres database (see [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md)).

Each web process opens up to `DB_POOL_SIZE` + `DB_MAX_OVERFLOW` connections
(5 + 5 by default). The independent statistics check in `backend/verification`
keeps its own pool of the same size, because by design it shares nothing with
the app, so allow twice that per web process, plus one pool per worker,
against the database's connection limit.

### Tests

```bash
./run.sh test                          # backend, against a temporary database
cd frontend && npm test                # frontend unit tests
cd frontend && npm run lint && npm run build
cd backend && ruff check .
```

The backend tests never touch `backend/ecrf.db`. To run them against
Postgres instead, start pytest with `DATABASE_URL=postgresql://...` pointing
at a database you can write to. CI runs all of the above on every push
and pull request to `main`, `dev` and `staging`; see [docs/ci.md](docs/ci.md).

## Deployment

The live app runs on **Railway** in BU Spark's workspace, as one service
deployed from the **`dev`** branch, with a Railway Postgres database.

| Setting | Value |
| --- | --- |
| Root directory | `/ecrf-prototype` |
| Builder | Railpack (`railpack.json`) |
| Start command | `sh railway-start.sh` |
| Health check | `/api/health` |

- **Build:** Railpack installs Python 3.12, Node 22 and `poppler-utils`, then
  builds the frontend (`npm ci && npm run build`).
- **Start:** `railway-start.sh` applies the migrations, starts the extraction
  worker in the background (restarted if it crashes) and serves the API and
  the pages with uvicorn. When Railway stops a deploy, the script passes
  `SIGTERM` on to both, so the worker finishes the job in hand before it
  exits.
- **Variables:** `DATABASE_URL=${{Postgres.DATABASE_URL}}`, a private
  `SECRET_KEY` and `DEMO_PASSWORD`, `ECRF_ENV=prod`, and `LLM_API_KEY` with the
  model settings from `.env.example`. Set them in Railway, never in the
  repository.
- **Releasing:** merge into `dev` and Railway redeploys.

Step-by-step setup, the three-service alternative and loading demo data are
in [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md).

## More documents

- [docs/walkthrough.md](docs/walkthrough.md): using the app, role by role
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the hosted app fits together and why
- [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md): setting up Railway
- [docs/roles-and-permissions.md](docs/roles-and-permissions.md): who can do what, and the approval chain
- [docs/edit-checks.md](docs/edit-checks.md): the built-in edit checks and when they run
- [docs/standards-check.md](docs/standards-check.md): the check against Phoenix's guidelines
- [docs/sap-mapping.md](docs/sap-mapping.md): results on the Dashboard, the traceability matrix and exactly which statistics exist
- [docs/ecrf-completion-guidelines.md](docs/ecrf-completion-guidelines.md): a draft guide for site staff
- [docs/db-schema.md](docs/db-schema.md): every table and column
- [docs/demo-data.md](docs/demo-data.md): the ready-made demo database and the live walkthrough
- [docs/ci.md](docs/ci.md): the CI pipeline
- [CLAUDE.md](CLAUDE.md): invariants and known pitfalls for anyone changing the code

## Finding protocols to test with

Completed trials on ClinicalTrials.gov publish their protocol documents.

```bash
cd ecrf-prototype/backend
python scripts/fetch_ctgov_protocol.py --rank 20 --phase PHASE3 --industry
python scripts/fetch_ctgov_protocol.py NCT03541174
```

The download step reports page count, whether a text layer exists and a token
estimate, which decide whether a protocol can be processed. File size is a
poor guide: a 31 MB file turned out to be a scan with no text, while a 3.5 MB
file held 159 clean pages. `test_protocols/` holds four that are known to work.

## Rules that are not negotiable

- No real patient data. Synthetic or approved de-identified only.
- No client material to unapproved services.
- No generated form used without qualified approval.
- No unsupported analysis attempted. Refuse instead.
- `verification/` imports nothing from `ecrf/`.

## Known issues

- The quote match threshold of 90 is a placeholder. It has not been tuned
  against a real approved form.
- A quote is checked for existence, not relevance. A general sentence can be
  cited by many fields, so grounding catches invented citations but not a real
  citation attached to a field it does not support.
- Roughly half the fields on a real protocol come back flagged, almost always
  because the protocol states no unit or range. That is intended; a person
  decides.
- Section detection treats table-of-contents lines as sections, so there is no
  section cross-check.
- Models did not reliably flag a contradiction planted in the sample protocol.
  "Refuses to invent fields" is demonstrated; "catches contradictions" is not.
- The first extraction call sends the whole protocol, so providers with a small
  per-request limit fail on long protocols.
- Scanned PDFs are refused rather than read.
- The wrong-password limit (`LOGIN_MAX_FAILURES`) is counted in memory by each
  server process. With several uvicorn workers or replicas an attacker gets
  that many more guesses, and a restart resets the count. Railway's one
  service runs one process; moving the count into the database would fix it.
- No Content-Security-Policy header is sent yet. The other standard security
  headers are; a policy needs testing in a browser before it is turned on.
- Statistics are pooled. There are no treatment arms or analysis populations.
- Investigator sign-off is a recorded action. Nothing here claims compliance
  with any regulation on electronic records or signatures.
- `npm audit` reports advisories in React Router 6 and in Vite 5's esbuild
  (development server only). Fixing them needs major upgrades (React Router 7,
  Vite 6 or later), which were left for a later change.

## Not built

Asked about or expected in a production eCRF system, but out of scope for
this prototype:

- Protocol amendments: a locked form cannot be revised into a new version
  for an amended protocol; a new protocol upload starts over.
- Separate development, test (UAT) and production environments for a study.
- Randomisation and treatment arms.
- Visit windows with overdue-by-date tracking; Page status shows progress,
  not lateness.
- Wiring the ODM-XML and SDTM exports into the app; they run from the command
  line only.

## Future work

- Trim the first extraction call to the schedule of activities and the section
  headings, so long protocols fit on providers with small limits.
- Tune the quote match threshold against forms Phoenix has approved.
- Check that a cited quote actually supports its field, not only that it exists.
- Read scanned PDFs with OCR.
- Keep the wrong-password count in the database, so it holds across workers.
- Add a Content-Security-Policy, tested against every page.
- Treatment arms and analysis populations in the statistics.
- Upgrade React Router and Vite to clear the remaining advisories.
- Electronic signatures and audit controls to the standard a regulated study
  needs, if the tool moves beyond demonstration.
