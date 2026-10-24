"""Runtime configuration, read from the environment.

The extraction backend is a config value on purpose. Which LLM service is
approved is still an open question with the client, so nothing outside
ecrf/extract/ names a vendor.

Every provider we might use speaks the OpenAI chat-completions format
(OpenAI, vLLM, Groq, OpenRouter, Gemini's compat endpoint), so one backend
covers all of them and the difference is three env vars.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")


@dataclass(frozen=True)
class Config:
    # "mock" replays a recorded fixture and needs no key. "openai_compat"
    # talks to whatever LLM_BASE_URL points at.
    backend: str

    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_temperature: float

    # "full" sends the whole protocol, "sections" sends only relevant
    # sections, "auto" picks by size.
    context_mode: str
    context_token_limit: int

    # Fuzzy match threshold for quote grounding. PLACEHOLDER until tuned
    # against the answer key. Single most consequential number here.
    quote_match_threshold: int

    # "inline" runs extraction inside the web request (simple, used locally
    # and in tests). "queue" stores a job and returns at once; a separate
    # worker process (python -m ecrf.worker) does the work. Use "queue" in
    # production: a 76 page protocol takes about ten minutes.
    extract_mode: str
    worker_poll_seconds: float
    job_stale_minutes: int
    job_max_attempts: int

    database_url: str
    db_pool_size: int
    db_max_overflow: int
    data_dir: Path


def normalise_database_url(url: str) -> str:
    """Railway and Heroku hand out postgres:// or postgresql:// URLs.
    SQLAlchemy needs the driver named, and this project uses psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def load() -> Config:
    return Config(
        backend=os.getenv("ECRF_BACKEND", "mock"),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0")),
        context_mode=os.getenv("ECRF_CONTEXT", "auto"),
        context_token_limit=int(os.getenv("ECRF_CONTEXT_TOKEN_LIMIT", "60000")),
        quote_match_threshold=int(os.getenv("QUOTE_MATCH_THRESHOLD", "90")),
        extract_mode=os.getenv("EXTRACT_MODE", "inline"),
        worker_poll_seconds=float(os.getenv("WORKER_POLL_SECONDS", "3")),
        job_stale_minutes=int(os.getenv("JOB_STALE_MINUTES", "30")),
        job_max_attempts=int(os.getenv("JOB_MAX_ATTEMPTS", "3")),
        database_url=normalise_database_url(
            os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'ecrf.db'}")),
        db_pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        db_max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "5")),
        data_dir=Path(os.getenv("ECRF_DATA_DIR", ROOT / "data")),
    )


config = load()
