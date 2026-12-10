# CI pipeline

How the eCRF Builder is checked on every change. For setup and running the
app, see the [README](../README.md).

## The tool

**GitHub Actions.** The code is already hosted on GitHub, so there is no
runner to host and no webhook to wire up, and results show on every commit
and pull request. The whole pipeline is one file,
[.github/workflows/ecrf-ci.yml](../../.github/workflows/ecrf-ci.yml) at the
repository root (GitHub reads workflows from nowhere else), registered as
the workflow **eCRF CI**.

## The jobs

Linting and testing do not depend on each other, so they run at the same
time. The build waits for both.

```
lint ─┐
      ├─► build
test ─┘
```

| Job | What it runs | Fails when |
| --- | --- | --- |
| Lint (ruff + eslint) | `ruff check .` over `backend/`, `npm run lint` over `frontend/` | any lint error |
| Unit tests (pytest) | `pytest` over `backend/`, with `ECRF_BACKEND=mock`: the recorded extraction of the bundled sample, so no API key and no network | any test fails |
| Build frontend | `npm test`, then `npm run build` (a `tsc` type check and a `vite` bundle) | a failing test, a type error or a bundle error |

The test job writes a pass and fail table into the run summary and uploads
its JUnit XML as `pytest-results`. The build job uploads the bundle as
`frontend-dist`. The build declares `needs: [lint, test]`, so a bundle only
ever comes from code that passed both; a lint failure skips the build even
when the tests pass.

The extended suites (`backend/tests/s01_…` to `s15_…`) run inside the test
job, so a full run takes a few minutes. Tests run on SQLite, against a
temporary database.

## Triggers

- A push to, or a pull request into, `main`, `dev` or `staging` that changes
  anything under `ecrf-prototype/` or the workflow file itself. The rest of
  the repository belongs to another project and does not start a run.
- By hand: Actions tab, **eCRF CI**, **Run workflow**. Or by API:
  ```bash
  gh api -X POST \
    repos/BU-Spark/se-phoenix-clinical/actions/workflows/ecrf-ci.yml/dispatches \
    -f ref=dev
  ```
- **Re-run all jobs** on an existing run.

## Running the same checks locally

```bash
cd ecrf-prototype/backend  && ruff check . && pytest -q
cd ecrf-prototype/frontend && npm run lint && npm test && npm run build
```

`./run.sh test` runs the backend tests the same way.

## Problems hit, and how they were fixed

**The workflow stopped running without anyone noticing.** When the project
moved into `ecrf-prototype/`, the workflow moved with it, to
`ecrf-prototype/.github/workflows/`. GitHub only reads the repository root's
`.github/`, so for weeks no backend test ran on `dev` and snapshot tests went
stale. The file now lives at the root again, named `ecrf-ci.yml` because the
repository already has a `ci.yml`, with a paths filter so it only runs for
eCRF changes.

**Running the tests wiped the working database.** An early test script
deleted the development database, and a running server kept a handle on the
deleted file, so every later write failed with "attempt to write a readonly
database". `tests/conftest.py` now points the tests at a temporary database
before anything from `ecrf` is imported. CI was never affected, because each
run starts from a fresh checkout.

**No API key for the first weeks.** The tests were built against a recorded
extraction that replays offline (the `mock` backend). They still are, so CI
needs no key and makes no paid calls.

**Snapshot tables drift.** Suites 06, 07, 09, 12 and 15 compare against
stored output. After an intended change to routes, response shapes, the
schema or what a user sees, rebuild the table with that suite's
`make_cases.py` and commit the difference; see
[backend/tests/README.md](../backend/tests/README.md).
