"""Requests generated from the OpenAPI document (schemathesis).

For every read route the library invents parameters that fit the declared
types and sends them. Whatever it sends, the API must answer deliberately:
never a 5xx. The same is done for every writing route with no session, to
check that nothing is reachable without signing in."""

import pytest
from ecrf_testkit import libs

schemathesis = libs.need("schemathesis")
hypothesis = libs.need("hypothesis")

from ecrf.api.app import app  # noqa: E402
from ecrf.auth import sessions  # noqa: E402

pytestmark = [pytest.mark.api, pytest.mark.contract, pytest.mark.property, pytest.mark.slow]



@pytest.fixture(scope="module")
def api_schema(schema):
    """Loaded after the test database has been migrated: loading starts the
    application, and the application checks its schema on start-up."""
    return schemathesis.openapi.from_asgi("/openapi.json", app)


api = schemathesis.pytest.from_fixture("api_schema")
SETTINGS = hypothesis.settings(max_examples=12, deadline=None, derandomize=True,
                               suppress_health_check=list(hypothesis.HealthCheck))
OPEN = {("POST", "/api/auth/login"), ("POST", "/api/auth/logout"), ("GET", "/api/health")}
BIGGEST_ID = 2**63 - 1


def _too_big(value) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return abs(int(value)) > BIGGEST_ID
    except (TypeError, ValueError, OverflowError):
        return False


def clamp_ids(case):
    """Ids beyond a 64-bit integer are a recorded finding (see
    s06_security/test_hostile_input.py); keep them out of this sweep."""
    for params in (case.path_parameters, case.query):
        for name, value in list((params or {}).items()):
            if _too_big(value):
                params[name] = BIGGEST_ID


@api.include(method="GET").parametrize()
@SETTINGS
def test_reads_never_fail_on_the_server(seeded_world, case):
    clamp_ids(case)
    cookie = seeded_world.as_("data_manager").cookies.get(sessions.COOKIE)
    response = case.call(cookies={sessions.COOKIE: cookie})
    assert response.status_code < 500, f"{case.method} {case.path} -> {response.status_code}"


@api.include(method="GET").parametrize()
@SETTINGS
def test_reads_as_a_site_never_fail_on_the_server(seeded_world, case):
    clamp_ids(case)
    cookie = seeded_world.as_("site_coordinator").cookies.get(sessions.COOKIE)
    response = case.call(cookies={sessions.COOKIE: cookie})
    assert response.status_code < 500, f"{case.method} {case.path} -> {response.status_code}"


@api.parametrize()
@SETTINGS
def test_nothing_works_without_signing_in(seeded_world, case):
    clamp_ids(case)
    if case.operation.path in {path for _, path in OPEN}:
        return
    response = case.call()
    # 401 for a request the route understands. The library also sends methods
    # and bodies the route does not declare; those are turned away earlier
    # (405, 404, 415, 422). What must never happen is a success.
    assert response.status_code in (400, 401, 404, 405, 406, 415, 422), f"{case.method} {case.path} -> {response.status_code}"
