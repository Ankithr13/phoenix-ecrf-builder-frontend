"""Extraction cache and cost tracking."""

from dataclasses import replace

import pytest
from conftest import BUILDER, login
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from ecrf import extraction
from ecrf.api.app import app
from ecrf.config import config
from ecrf.extract import base
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, ExtractionCache, Protocol


@pytest.fixture
def client(demo_accounts):
    with TestClient(app) as c:
        login(c, BUILDER)  # loading and extracting a protocol is the builder's job
        yield c


@pytest.fixture
def sample_id(client):
    with db.session() as s:  # each test starts with an empty cache
        s.execute(delete(ExtractionCache))
    return client.post("/api/protocols/sample").json()["id"]


def _cache_rows() -> int:
    with db.session() as s:
        return s.scalar(select(func.count()).select_from(ExtractionCache))


def test_cost_estimate_uses_cached_rate_for_cached_tokens(monkeypatch):
    monkeypatch.setattr(base, "config", replace(
        config, price_input_per_m=1.25, price_cached_input_per_m=0.125, price_output_per_m=10))
    usage = base.Usage(input_tokens=1_000_000, cached_input_tokens=400_000, output_tokens=100_000)
    # 600k * 1.25 + 400k * 0.125 + 100k * 10, per million
    assert usage.cost_usd() == pytest.approx(0.75 + 0.05 + 1.0)
    assert base.Usage().cost_usd() == 0


def test_first_run_misses_second_run_reuses_for_free(client, sample_id):
    first = client.post(f"/api/protocols/{sample_id}/extract").json()
    # The mock makes no paid calls, so a miss shows as the status and a new row.
    assert first["summary"]["cache"] == "miss"
    assert _cache_rows() == 1

    second = client.post(f"/api/protocols/{sample_id}/extract").json()
    assert second["summary"]["cache"] == "hit"
    assert second["summary"]["est_cost_usd"] == 0
    assert second["summary"]["llm_calls_made"] == 0
    assert second["version"] == first["version"] + 1  # still a new audit row
    assert second["summary"]["fields_kept"] == first["summary"]["fields_kept"]


def test_same_text_uploaded_again_hits_the_cache(client, sample_id):
    client.post(f"/api/protocols/{sample_id}/extract")
    with db.session() as s:  # the same PDF uploaded again under another name
        src = s.get(Protocol, sample_id)
        copy = Protocol(name="re-upload", filename="copy.pdf", text_hash=src.text_hash,
                        normalised=src.normalised, sections=src.sections, pages=src.pages,
                        tokens_estimate=src.tokens_estimate, uploaded_by="test",
                        org_id=src.org_id)
        s.add(copy)
        s.flush()
        other = copy.id
    r = client.post(f"/api/protocols/{other}/extract").json()
    assert r["summary"]["cache"] == "hit"
    with db.session() as s:
        v = s.scalars(select(ECRFVersion).where(ECRFVersion.protocol_id == other)).one()
        assert v.content["protocol_id"] == other


def test_refresh_forces_a_new_run(client, sample_id):
    client.post(f"/api/protocols/{sample_id}/extract")
    r = client.post(f"/api/protocols/{sample_id}/extract?refresh=true").json()
    assert r["summary"]["cache"] == "refresh"
    assert _cache_rows() == 1  # refreshed in place, not duplicated


def test_cache_can_be_switched_off(client, sample_id, monkeypatch):
    monkeypatch.setattr(extraction, "config", replace(config, extraction_cache=False))
    client.post(f"/api/protocols/{sample_id}/extract")
    r = client.post(f"/api/protocols/{sample_id}/extract").json()
    assert r["summary"]["cache"] == "miss"
    assert _cache_rows() == 0


def test_key_changes_with_settings(monkeypatch):
    a = extraction.cache_key("abc", "mock")
    monkeypatch.setattr(extraction, "config", replace(config, quote_match_threshold=80))
    assert extraction.cache_key("abc", "mock") != a
    assert extraction.cache_key("abd", "mock") != extraction.cache_key("abc", "mock")


def test_job_and_cache_timestamps_default_to_the_app_clock_in_naive_utc(client, sample_id):
    """Like every other timestamp in the schema: naive UTC from ecrf.clock,
    never an aware datetime that the database then treats differently."""
    from datetime import datetime

    from ecrf import clock
    from ecrf.storage.models import ExtractionJob
    at = datetime(2026, 3, 1, 12, 0, 0)
    clock.set_to(at)
    try:
        with db.session() as s:
            job = ExtractionJob(protocol_id=sample_id, requested_by="test")
            row = ExtractionCache(cache_key="t" * 64, protocol_hash="h", backend="mock", model="m", content={})
            s.add_all([job, row])
            s.flush()
            assert job.created_at == at and row.created_at == at
            assert job.created_at.tzinfo is None and row.created_at.tzinfo is None
            s.rollback()
    finally:
        clock.set_to(None)
