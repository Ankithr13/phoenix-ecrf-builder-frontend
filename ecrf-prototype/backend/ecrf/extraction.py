"""Run the extraction pipeline for a stored protocol and save the result.

Shared by the web API (inline mode) and the background worker (queue
mode), so both paths produce exactly the same version row.
"""

import hashlib
import json
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ecrf import ingest, pipeline
from ecrf.config import config
from ecrf.extract import get_extractor
from ecrf.extract.base import Usage
from ecrf.extract.prompts import PROMPT_VERSION
from ecrf.schema import DraftECRF, ExtractionPlan
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, ExtractionCache, Protocol


def document_from_protocol(p: Protocol) -> ingest.Document:
    """Rebuild a Document from stored text + sections, no re-parse.

    Each section's body is sliced back out of the stored normalised text
    using the offsets recorded at upload. Leaving it empty (as an earlier
    version did) silently breaks ECRF_CONTEXT=sections: section selection
    scores sections by their body, so with empty bodies it either picks a
    section on its title alone and sends the model a heading with no
    content, or finds nothing and falls back to the whole document. Both
    look like success from outside.
    """
    doc = ingest.Document(text=p.normalised, pages=p.pages, hash=p.text_hash,
                          tokens_estimate=p.tokens_estimate)
    doc.sections = [ingest.Section(s["number"], s["title"], s["page"],
                                   p.normalised[s["start"]:s["end"]],
                                   s["start"], s["end"]) for s in p.sections]
    return doc


@lru_cache(maxsize=1)
def _library_hash() -> str:
    return hashlib.sha256((config.data_dir / "cdash_library.yaml").read_bytes()).hexdigest()[:12]


def backend_and_model(backend: str | None) -> tuple[str, str]:
    b = backend or config.backend
    return b, ("recorded/PHX-401-201" if b == "mock" else config.llm_model)


def cache_key(protocol_hash: str, backend: str | None) -> str:
    """Everything that can change the extracted forms is part of the key, so
    a cached result is only reused when a fresh run would give the same."""
    b, m = backend_and_model(backend)
    parts = [protocol_hash, b, m, PROMPT_VERSION, _library_hash(),
             config.quote_match_threshold, config.context_mode,
             config.context_token_limit, config.llm_temperature,
             config.extract_strategy, config.reasoning_effort, config.max_output_tokens]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def cached_result(s: Session, protocol_hash: str, backend: str | None,
                  refresh: bool) -> dict | None:
    """The stored result for this protocol, model and settings, or None.
    Returned as plain data so the caller can close its session before the
    long part of the run."""
    if not config.extraction_cache or refresh:
        return None
    hit = s.scalars(select(ExtractionCache)
                    .where(ExtractionCache.cache_key == cache_key(protocol_hash, backend))).first()
    if hit is None:
        return None
    return {"content": hit.content,
            "created_at": hit.created_at.isoformat() if hit.created_at else None}


def compute_draft(doc: ingest.Document, protocol_id: int, backend: str | None = None,
                  refresh: bool = False, hit: dict | None = None,
                  log=lambda *_: None) -> tuple[DraftECRF, str]:
    """Both passes, no human step, from a cached result if there is one.
    Holds no database session: the model calls take minutes, and the worker
    must not keep a transaction open across them. Returns the draft and the
    version note."""
    if hit:
        draft = DraftECRF.model_validate(hit["content"])
        draft.protocol_id = protocol_id
        draft.summary = {**draft.summary, "cache": "hit", "cached_from": hit["created_at"],
                         # No call was made, so this run cost nothing even
                         # where prices are not configured.
                         "seconds": 0, **Usage().summary(), "est_cost_usd": 0.0}
        log("cache hit: reused result, no model calls")
        return draft, "initial extraction (reused earlier result, $0)"
    # refresh also skips the per-call cache, so the model is really asked again.
    draft = pipeline.run("", protocol_id, backend=backend, doc=doc, force=refresh)
    draft.summary = {**draft.summary, "cache": "refresh" if refresh else "miss"}
    return draft, "initial extraction"


def compute_fields(doc: ingest.Document, plan: dict, protocol_id: int,
                   backend: str | None = None, refresh: bool = False) -> tuple[DraftECRF, str]:
    """Pass two on a visit list a person has confirmed. Like compute_draft it
    holds no session. The whole-run cache does not apply, because the visit
    list was edited by hand; each model call is still cached on its own, so
    a repeat costs nothing."""
    ex = get_extractor(backend)
    ex.begin_run(doc.hash, force=refresh)
    draft = pipeline.run_fields(
        doc, ExtractionPlan(visits=plan["visits"], forms=plan.get("forms", [])), ex, protocol_id,
        pass_one_usage=Usage.from_summary(plan.get("usage") or {}))
    return draft, "initial extraction"


def save_result(s: Session, p: Protocol, draft: DraftECRF, note: str, user: str,
                backend: str | None = None, cache_it: bool = False) -> ECRFVersion:
    """Append the version and, for a fresh whole run, remember the result.
    The caller commits."""
    # The version is written before the cache row. On SQLite, a transaction
    # that opens with the savepoint's read below cannot take the write lock
    # while another connection holds it, and fails with "database is
    # locked". Starting with this insert takes the lock first.
    v = db.save_version(s, p, draft.model_dump(), user, note=note)

    # A run that found no visits (e.g. the mock backend on a protocol other
    # than the sample) is not worth reusing. draft.forms is never empty,
    # because the Foundation form is always added, so count visits instead.
    if cache_it and config.extraction_cache and draft.summary.get("visits", 0) > 0:
        key = cache_key(p.text_hash, backend)
        b, m = backend_and_model(backend)
        content = draft.model_dump()
        try:
            with s.begin_nested():  # savepoint: a concurrent insert must not undo our work
                old = s.scalars(select(ExtractionCache)
                                .where(ExtractionCache.cache_key == key)).first()
                if old:
                    old.content, old.created_at = content, datetime.now(UTC).replace(tzinfo=None)
                else:
                    s.add(ExtractionCache(cache_key=key, protocol_hash=p.text_hash,
                                          backend=b, model=m, content=content,
                                          created_at=datetime.now(UTC).replace(tzinfo=None)))
        except IntegrityError:
            pass  # another run stored the same key a moment ago; keep theirs
    return v


def run_extraction(s: Session, p: Protocol, user: str, backend: str | None = None,
                   refresh: bool = False, log=lambda *_: None) -> tuple[ECRFVersion, DraftECRF]:
    """Run stages 1 to 3 on a stored protocol and append version N+1, all in
    the caller's session. Used by the API in inline mode (local development
    and tests); the worker calls the three steps itself so that no session
    is open while the model runs.

    If this exact protocol text was already extracted with the same model,
    prompt and settings, the earlier result is reused at no cost, unless
    refresh=True. The caller commits."""
    hit = cached_result(s, p.text_hash, backend, refresh)
    draft, note = compute_draft(document_from_protocol(p), p.id, backend=backend,
                                refresh=refresh, hit=hit, log=log)
    v = save_result(s, p, draft, note, user, backend=backend, cache_it=hit is None)
    return v, draft
