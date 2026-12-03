"""FastAPI application. Run with:  uvicorn ecrf.api.app:app --reload"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ecrf import __version__
from ecrf.api import (
    admin,
    auth,
    chain,
    checks,
    dashboard,
    data,
    frontend,
    jobs,
    protocols,
    queries,
    reports,
    sap,
    sites,
    studies,
)
from ecrf.config import check_production, config, docs_settings
from ecrf.storage import db, migrate

log = logging.getLogger("ecrf")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # The schema is owned by Alembic now. Starting on a database that is
    # behind would surface as bare 500s on the first query, so refuse here
    # with the command that fixes it.
    check_production(config)
    migrate.assert_up_to_date(db._engine)
    log.info("ecrf %s backend=%s model=%s db=%s", __version__, config.backend,
             config.llm_model if config.backend != "mock" else "recorded",
             config.database_url.split("://", 1)[0])
    yield


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


app = FastAPI(title="eCRF Pipeline", version=__version__, lifespan=lifespan, **docs_settings(config))


@app.exception_handler(db.FormLocked)
def _form_locked(_request, _exc):
    return JSONResponse(status_code=409, content={"detail": protocols.LOCKED})

# Comma separated list, e.g. "https://ecrf-web.up.railway.app". Local dev
# origins are always allowed so nothing changes on a laptop.
_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
_origins += [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]

# Credentials are allowed because the session is a cookie. Only the origins
# listed above may send it; a wildcard origin is never used.
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# Named once here so the route walk in the permission tests sees all of them.
ROUTERS = (auth.router, admin.router, protocols.router, checks.router, studies.router,
           sites.router, data.review_router, queries.router, data.router, chain.router,
           dashboard.router, sap.router, reports.router, jobs.router)
for router in ROUTERS:
    app.include_router(router)


@app.get("/api/health")
def health():
    """Used by Railway's health check. Returns 503 if the database is
    unreachable, so a broken deploy is never put into service."""
    db_ok = db.ping()
    body = {"ok": db_ok, "version": __version__, "backend": config.backend,
            "model": config.llm_model if config.backend != "mock" else "recorded",
            "context_mode": config.context_mode,
            "quote_match_threshold": config.quote_match_threshold,
            "extract_mode": config.extract_mode,
            "database": "postgres" if not db.IS_SQLITE else "sqlite",
            "database_ok": db_ok}
    return JSONResponse(body, status_code=200 if db_ok else 503)


# Last, so the page catch-all never shadows an API route. Set on Railway's one
# service (railway-start.sh); locally Vite serves the pages.
if config.frontend_dist:
    frontend.mount(app, config.frontend_dist)
