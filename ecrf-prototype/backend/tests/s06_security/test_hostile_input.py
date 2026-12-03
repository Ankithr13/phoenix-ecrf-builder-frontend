"""Input written to break things: injection strings, markup, huge values,
odd Unicode, wrong shapes. The API must answer with a refusal or store the
text as text, and must never answer 500."""

import pytest
from ecrf_testkit import dbtools, entry
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.security]

NASTY = [
    "' OR '1'='1", "'; DROP TABLE observation; --", '" OR ""="', "1; SELECT * FROM user", "admin'--",
    "<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "javascript:alert(1)", "{{7*7}}", "${7*7}",
    "%00", "..\\..\\windows\\system32", "../../../etc/passwd", "\u202eevil", "\u0000", "A" * 5000,
    "😀" * 50, "\r\nSet-Cookie: x=1", "%0d%0aX-Injected: 1", "NaN", "null", "undefined", "-1e400",
]
IDS = [f"{i:02d}" for i in range(len(NASTY))]


@pytest.mark.parametrize("text", NASTY, ids=IDS)
def test_nasty_text_in_a_text_field_is_stored_as_typed(seeded_world, text):
    w = seeded_world
    r = w.enter_one("BGH-010", "Day 1", "Adverse Event Term", text, reason="hostile input test")
    assert r.status_code in (200, 422), r.text
    if r.status_code == 200 and "\u0000" not in text:
        row = w.row("BGH-010", "Day 1", "Adverse Event Term", as_="site_coordinator")
        assert row["value"] == text
    assert dbtools.table_counts()["observation"] >= 731, "the table is still there"


@pytest.mark.parametrize("text", NASTY, ids=IDS)
def test_nasty_text_is_never_a_number_date_or_choice(seeded_world, text):
    w = seeded_world
    for field in ("Weight", "Visit date", "Position"):
        r = w.enter_one("BGH-009", "Day 1", field, text, reason="hostile input test")
        assert r.status_code == 422, f"{field}: {r.status_code}"


@pytest.mark.parametrize("text", NASTY, ids=IDS)
def test_nasty_identifiers_find_nothing(seeded_world, text):
    w = seeded_world
    body = entry.one(w.pid, text, "Day 1", "Weight", 70)
    assert w.as_("site_coordinator").post("/api/data/enter", json=body).status_code in (404, 422)
    body = entry.one(w.pid, "BGH-001", text, "Weight", 70)
    assert w.as_("site_coordinator").post("/api/data/enter", json=body).status_code in (404, 422)
    body = entry.one(w.pid, "BGH-001", "Day 1", text, 70)
    assert w.as_("site_coordinator").post("/api/data/enter", json=body).status_code == 422


@pytest.mark.parametrize("text", NASTY, ids=IDS)
def test_nasty_query_filters_are_harmless(seeded_world, text):
    w = seeded_world
    for params in ({"site": text}, {"visit": text}, {"status": text}):
        r = w.as_("data_manager").get(f"/api/protocols/{w.pid}/data", params=params)
        assert r.status_code in (200, 422)
        if r.status_code == 200 and "status" not in params:
            assert r.json() == []
    assert w.as_("data_manager").get("/api/queries", params={"status": text}).status_code in (200, 422)


@pytest.mark.parametrize("text", NASTY, ids=IDS)
def test_nasty_sign_in_details_are_just_wrong(seeded_world, text):
    r = seeded_world.as_("anonymous").post("/api/auth/login", json={"email": text, "password": text})
    assert r.status_code in (401, 429)


@pytest.mark.xfail(strict=True, raises=OverflowError, reason="Finding: an id larger than a 64-bit integer reaches the "
                   "database driver and the request ends in a server error instead of 404. Seen on SQLite. A path "
                   "parameter bound (le=2**63-1) or a 404 for out-of-range ids would close it.")
def test_an_id_too_large_for_the_database_is_not_found(seeded_world):
    r = seeded_world.as_("data_manager").get("/api/protocols/99999999999999999999/draft")
    assert r.status_code in (404, 422)


@pytest.mark.parametrize("path", ["/api/protocols/abc/draft", "/api/protocols/1.5/draft", "/api/protocols/-1/draft",
                                  "/api/protocols/9223372036854775807/draft", "/api/protocols/0/draft",
                                  "/api/protocols/1%20OR%201=1/draft", "/api/jobs/not-a-job", "/api/subjects/abc/pdf"])
def test_malformed_ids_in_the_path(seeded_world, path):
    r = seeded_world.as_("data_manager").get(path)
    assert r.status_code in (404, 422)


@pytest.mark.parametrize("body", [None, [], "text", 5, {"readings": "none"}, {"protocol_id": "x"},
                                  {"protocol_id": 1, "subject_id": "BGH-001", "visit": "Day 1", "readings": [{}]},
                                  {"protocol_id": 1, "subject_id": "BGH-001", "visit": "Day 1",
                                   "readings": [{"field_name": "Weight", "repeat_num": "two", "value": 1}]}])
def test_wrongly_shaped_entry_bodies_are_validation_errors(seeded_world, body):
    r = seeded_world.as_("site_coordinator").post("/api/data/enter", json=body)
    assert r.status_code == 422


def test_a_body_that_is_not_json_is_refused(seeded_world):
    r = seeded_world.as_("site_coordinator").post("/api/data/enter", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_ten_thousand_readings_in_one_request_do_not_crash(seeded_world):
    w = seeded_world
    readings = [entry.reading("Weight", 70, repeat=n) for n in range(1, 10_001)]
    r = w.enter("BGH-008", "Day 1", readings, reason="load")
    assert r.status_code in (200, 413, 422)


class TestResponsesDoNotLeak:
    def test_errors_do_not_show_stack_traces_or_sql(self, seeded_world):
        w = seeded_world
        for r in (w.as_("data_manager").get("/api/protocols/abc/draft"),
                  w.as_("site_coordinator").post("/api/data/enter", json={}),
                  w.as_("anonymous").get("/api/protocols")):
            assert "Traceback" not in r.text and "sqlalchemy" not in r.text.lower() and "SELECT" not in r.text

    def test_user_listing_never_includes_password_material(self, seeded_world):
        text = seeded_world.as_("admin").get("/api/admin/users").text
        assert "password_hash" not in text and "scrypt" not in text and "token" not in text

    def test_health_says_nothing_secret(self, seeded_world):
        body = ok(seeded_world.as_("anonymous").get("/api/health"), "health")
        allowed = {"ok", "version", "backend", "model", "context_mode", "quote_match_threshold", "extract_mode",
                   "database", "database_ok"}
        assert {"ok", "version", "backend"} <= set(body) <= allowed
        assert "key" not in str(body).lower() and "sqlite:///" not in str(body) and "postgres://" not in str(body)

    def test_cors_does_not_allow_any_origin(self, seeded_world):
        r = seeded_world.as_("anonymous").get("/api/health", headers={"Origin": "https://evil.example"})
        assert r.headers.get("access-control-allow-origin") not in ("*", "https://evil.example")
        r = seeded_world.as_("anonymous").get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert r.headers.get("access-control-allow-credentials") in (None, "true")
