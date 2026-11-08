# eCRF Builder

BU Spark! Fall 2026 · DS519 · Client: Phoenix Clinical Research

A clinical trial protocol PDF goes in. Draft electronic case report forms
come out, one per study visit, with every field carrying the verbatim
sentence from the protocol that requires it. Code (not a model) then
searches the protocol for that sentence and deletes any field whose quote
cannot be found. A reviewer approves and the form is locked. Sites enter
synthetic data through it, edit checks raise queries, and values move through
review, approval and investigator sign-off to a study lock. A dashboard reports
statistics that a separate script has independently recomputed.

![pipeline](docs/pipeline.png)

Only stage two uses a language model. Reading the PDF, checking the quotes,
attaching standard codes and computing the statistics are ordinary code,
which is what makes the result auditable.

## Run it

Requires Python 3.11+ and Node 18+.

```bash
cd ecrf-prototype
cp .env.example .env     # defaults to the offline mock backend, no key needed
./run.sh                 # backend on :8000, frontend on :5173
```

Open <http://localhost:5173>, sign in as `builder@phoenix.demo` with password
`demo1234`, click **Load sample**, then **Extract**. `instructions.md` walks through
every role and page.

```bash
./run.sh test            # backend tests, against a temporary database
./run.sh backend         # backend only
```

## Using a real model

Without a key the app uses `mock`, which replays a recorded extraction of
the bundled sample protocol and works offline. It returns nothing for any
other document, so a real model is needed for real protocols. Add the
OpenAI key to `.env` and the app switches to it automatically
(default model `gpt-6-luna`):

```bash
LLM_API_KEY=sk-...
```

Any provider speaking the OpenAI chat format works. `.env.example` has
blocks for Groq, Gemini and a self-hosted vLLM server. **`.env` is
gitignored. Never commit a key.**

Two practical notes from testing. Some providers count reserved output
tokens against a per-minute limit, so a request can be rejected as too
large even when the prompt is well inside the window. And free tiers around
8,000 tokens per minute cannot process a protocol much over 12 pages,
because the first call sends the whole document to ask what the visits are.

## What is in here

```
ecrf-prototype/
  backend/
    ecrf/            the pipeline and the API
      ingest.py      PDF to text, tables and numbered sections
      extract/       the model adapter; mock and OpenAI-compatible
      verify.py      the grounding check that deletes ungrounded fields
      cdash.py       attaches standard codes from the CDASH library
      checks/        edit check engine and the built-in checks
      auth/          roles, permissions and row scope
      stats/         the fixed registry of approved calculations
      pdf.py         the blank eCRF and the subject casebook
      notify.py      in-app notifications
      api/           FastAPI routes
    verification/    independent statistics. Imports nothing from ecrf/
    data/            CDASH library, sample protocol, recorded fixture
    tests/
  frontend/
    src/api/         types.ts mirrors the backend schema
    src/pages/       one file per page
test_protocols/      two real protocols from ClinicalTrials.gov
docs/                roles, edit checks, analysis plan, database schema, sprint report
BUILD.md             the full original specification
```

## Deployment

The hosted version runs on Railway as three services from this folder:
the web frontend, the API, and a worker that runs extractions in the
background, all sharing one Postgres database. Locally nothing changes:
SQLite and in-process extraction are still the defaults.

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how it fits together and why
- [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md): setting up the services
## More documents

- [instructions.md](instructions.md): running it and a walk through every role
- [docs/roles-and-permissions.md](docs/roles-and-permissions.md): who can do what, and the approval chain
- [docs/edit-checks.md](docs/edit-checks.md): the checks and how to add one
- [docs/sap-mapping.md](docs/sap-mapping.md): the analysis plan page and exactly which statistics exist
- [docs/ecrf-completion-guidelines.md](docs/ecrf-completion-guidelines.md): a draft guide for site staff
- [docs/db-schema.md](docs/db-schema.md): every table and column
- [docs/sprint3-report.md](docs/sprint3-report.md): what Sprint 3 built, and what is not verified

## Continuous integration

`.github/workflows/ecrf-ci.yml` runs on every push and pull request to
`spark-test` or `main`, and can also be started by hand from the Actions
tab.

[CI_README.md](CI_README.md) covers the pipeline on its own: the tool, the
jobs, how to trigger a run and the problems hit setting it up.

```
lint ─┐
      ├─► build
test ─┘
```

| Stage | What it does | Fails when |
| --- | --- | --- |
| Lint | `ruff` over the backend, `eslint` over the frontend | any lint error |
| Test | `pytest` against the offline mock backend | any test fails |
| Build | `tsc` type-check then `vite` bundle | type or bundle error |

Linting and testing run in parallel; the build declares `needs: [lint, test]`
so a bundle is only ever produced from code that passed both. The test job
publishes a pass/fail table to the run summary and uploads its JUnit XML;
the build job uploads the bundle.

Run the same checks locally:

```bash
cd ecrf-prototype/backend  && ruff check . && pytest -v
cd ecrf-prototype/frontend && npm run lint && npm run build
```

## Finding protocols to test with

Completed trials on ClinicalTrials.gov publish their protocol documents.

```bash
cd ecrf-prototype/backend
python scripts/fetch_ctgov_protocol.py --rank 20 --phase PHASE3 --industry
python scripts/fetch_ctgov_protocol.py NCT03541174
```

File size is a poor guide. The largest document found during testing was
31 MB and turned out to be a scan with no text layer, which the pipeline
refuses; a 3.5 MB file held 159 clean pages. The download step reports page
count, whether a text layer exists and a token estimate, which are the
three things that decide whether a protocol can be processed.

`test_protocols/` holds two that are known to work.

## Rules that are not negotiable

- No real patient data. Synthetic or approved de-identified only.
- No client material to unapproved services.
- No generated form used without qualified approval.
- No unsupported analysis attempted. Refuse instead.
- `verification/` imports nothing from `ecrf/`.

## Known limits

- The quote match threshold of 90 is a placeholder. It needs tuning against
  a real approved form.
- A quote is checked for existence, not for relevance. A general sentence
  can be cited by many fields, so grounding catches invented citations but
  not a real citation attached to a field it does not support.
- Section detection treats table-of-contents lines as sections, so the
  section cross-check is unreliable on long protocols and is not displayed.
- Models did not reliably flag a contradiction planted in the sample
  protocol. Treat "refuses to invent fields" as demonstrated and "catches
  contradictions" as not yet demonstrated.
- Scanned PDFs are refused rather than read.
- It runs locally on SQLite. Hosting and Postgres are deferred, and the independent
  statistics read SQLite only.
- Statistics are pooled. There are no treatment arms or analysis populations.
- Investigator sign-off is a recorded action. Nothing here claims compliance with any
  regulation on electronic records or signatures.
