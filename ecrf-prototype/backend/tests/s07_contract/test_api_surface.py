"""The API's surface is what the snapshot says it is.

When this fails, a route, a parameter or a model field was added, removed
or renamed. If that was intended, regenerate the snapshot and check the
frontend's src/api/types.ts against the difference:

    python tests/s07_contract/make_cases.py
"""

import json
import re

import pytest
from ecrf_testkit import cases

from ecrf.api.app import app

pytestmark = [pytest.mark.unit, pytest.mark.contract, pytest.mark.golden]

GEN = cases.generator(__file__)
SNAPSHOT = cases.read_json(__file__, "api_surface.json")
NOW = json.loads(GEN.dumps(GEN.surface()))
ROUTES = sorted(set(SNAPSHOT["routes"]) | set(NOW["routes"]))
MODELS = sorted(set(SNAPSHOT["models"]) | set(NOW["models"]))


def test_no_route_was_added_or_removed():
    added = sorted(set(NOW["routes"]) - set(SNAPSHOT["routes"]))
    removed = sorted(set(SNAPSHOT["routes"]) - set(NOW["routes"]))
    assert not added and not removed, f"added: {added}; removed: {removed}"


@pytest.mark.parametrize("route", ROUTES)
def test_route_is_unchanged(route):
    assert NOW["routes"].get(route) == SNAPSHOT["routes"].get(route)


def test_no_model_was_added_or_removed():
    assert sorted(NOW["models"]) == sorted(SNAPSHOT["models"])


@pytest.mark.parametrize("model", MODELS)
def test_model_is_unchanged(model):
    assert NOW["models"].get(model) == SNAPSHOT["models"].get(model)


# --------------------------------------------------------------- conventions

@pytest.mark.parametrize("route", sorted(NOW["routes"]))
def test_route_conventions(route):
    method, path = route.split(" ", 1)
    spec = NOW["routes"][route]
    assert path.startswith("/api/"), "every route lives under /api"
    assert not path.endswith("/"), "no trailing slash"
    assert path == path.lower() or "{" in path, "paths are lower case"
    assert re.fullmatch(r"[a-z0-9_{}/\-]+", path), "paths use letters, digits, hyphens and {parameters}"
    in_path = set(re.findall(r"\{(\w+)\}", path))
    declared = {p.split(":")[1] for p in spec["parameters"] if p.startswith("path:")}
    assert in_path == declared
    assert all(p.split(":")[2] == "required" for p in spec["parameters"] if p.startswith("path:"))
    if method == "GET":
        assert spec["body"] == {}, "a read takes no body"
    assert "200" in spec["responses"]
    if spec["parameters"] or spec["body"]:
        assert "422" in spec["responses"], "a route with input documents its validation error"
    if path != "/api/health":
        assert spec["tags"], "every route belongs to a group in the documentation"


@pytest.mark.parametrize("route", sorted(r for r in NOW["routes"] if "{protocol_id}" in r or "_id}" in r))
def test_identifiers_in_paths_are_integers(route):
    for p in NOW["routes"][route]["parameters"]:
        where, name, _, kind = p.split(":")
        if where == "path" and name.endswith(("_id", "_ref")):
            assert kind == "integer", f"{name} is {kind}"


def test_every_body_model_is_documented():
    named = {kind for spec in NOW["routes"].values() for kind in spec["body"].values()}
    for name in named:
        base = name.replace("array of ", "")
        assert base in NOW["models"] or base in ("object", "string", "any") or " | " in base, name


def test_error_models_are_the_standard_pair():
    assert {"HTTPValidationError", "ValidationError"} <= set(NOW["models"])


def test_openapi_document_is_valid():
    validator = pytest.importorskip("openapi_spec_validator", reason="needs openapi-spec-validator")
    validator.validate(app.openapi())


def test_openapi_is_served_and_matches_the_app(empty_world):
    r = empty_world.as_("anonymous").get("/openapi.json")
    assert r.status_code == 200 and r.json()["paths"].keys() == app.openapi()["paths"].keys()


def test_operation_ids_are_unique():
    ids = [op["operationId"] for item in app.openapi()["paths"].values() for op in item.values()]
    assert len(ids) == len(set(ids))


def test_frontend_calls_only_routes_that_exist():
    """src/api/client.ts is the only frontend file that knows URLs. Every
    /api/... path it mentions must be a route here."""
    from pathlib import Path
    client = Path(__file__).parents[3] / "frontend" / "src" / "api" / "client.ts"
    if not client.exists():
        pytest.skip("frontend sources are not in this checkout")
    text = client.read_text(encoding="utf-8")
    called = set()
    for raw in re.findall(r"[`'\"](/api/[^`'\"\n]*)", text):
        url = re.sub(r"\$\{[\w.]+\}", "\x00", raw)       # ${id} is a path segment
        url = re.split(r"[?$ ]", url)[0].rstrip("/")        # anything after that builds a query string
        url = re.sub(r"(?<=[^/])\x00+$", "", url)                # a variable glued to a word is a query suffix
        called.add(url)
    known = [re.sub(r"\{\w+\}", "\x00", path) for path in app.openapi()["paths"]]

    def matches(url: str) -> bool:
        for k in known:
            a, b = url.split("/"), k.split("/")
            if len(a) == len(b) and all(x == y or "\x00" in (x, y) for x, y in zip(a, b, strict=True)):
                return True
        return any(k.startswith(url + "/") for k in known)

    unknown = sorted(u for u in called if not matches(u))
    assert unknown == [], f"the frontend calls routes the API does not have: {unknown}"
