"""Writes the contract snapshots in cases/.

    python tests/s07_contract/make_cases.py

api_surface.json     every route: parameters, request body, response codes,
                     and every request/response model with its fields
response_shapes.json a JSON Schema for the body of each read route, taken
                     from a seeded study

These are snapshots of the application as it is, not independent
expectations: their job is to make a change to the API visible in review.
A frontend built against one shape breaks when a field is renamed; this
is where that rename shows up as a one-line difference.

The surface is a projection of the OpenAPI document rather than the
document itself, so upgrading FastAPI or pydantic (which reword the
document) does not change the snapshot, and renaming a field does.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parents[1]
CASES = HERE / "cases"

# Read routes whose bodies are worth pinning. {pid} is the seeded study.
READS = [
    "/api/health", "/api/auth/me", "/api/protocols", "/api/protocols/{pid}/draft", "/api/protocols/{pid}/versions",
    "/api/protocols/{pid}/checks", "/api/protocols/{pid}/sites", "/api/protocols/{pid}/data",
    "/api/protocols/{pid}/signoffs", "/api/protocols/{pid}/study-lock", "/api/protocols/{pid}/sap",
    "/api/protocols/{pid}/form-history", "/api/protocols/{pid}/comments", "/api/data/{pid}/subjects",
    "/api/dashboard/{pid}", "/api/dashboard/{pid}/page-status", "/api/dashboard/{pid}/queries",
    "/api/dashboard/calculations", "/api/queries", "/api/queries/pending-count", "/api/notifications", "/api/notifications/unread-count",
    "/api/listing/{pid}", "/api/listing/{pid}/Screening Assessments", "/api/admin/users", "/api/admin/orgs",
    "/api/admin/chain", "/api/admin/access-log", "/api/studies", "/api/studies/{pid}/subjects",
]
# Who to ask, in order: the first account that gets a 200 is used.
ASK = ["data_manager", "admin", "site_coordinator", "builder"]


def _prepare():
    if "ecrf" not in sys.modules:
        tmp = tempfile.mkdtemp(prefix="ecrf-contract-")
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{tmp}/contract.db")
        os.environ.setdefault("ECRF_BACKEND", "mock")
        os.environ.setdefault("ECRF_CONTEXT", "auto")
        os.environ.setdefault("ECRF_UPLOAD_DIR", f"{tmp}/uploads")
    for p in (str(BACKEND), str(BACKEND / "tests")):
        if p not in sys.path:
            sys.path.insert(0, p)


# ----------------------------------------------------------------- surface

def _ref(schema: dict | None) -> str | None:
    """A short, stable name for a schema: the model it refers to, or its type."""
    if not schema:
        return None
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema:
            return " | ".join(sorted({_ref(s) or "any" for s in schema[key]}))
    if schema.get("type") == "array":
        return f"array of {_ref(schema.get('items')) or 'any'}"
    return schema.get("type", "any")


def surface() -> dict:
    _prepare()
    from ecrf.api.app import app
    doc = app.openapi()
    routes = {}
    for path, item in sorted(doc["paths"].items()):
        for method, op in sorted(item.items()):
            body = op.get("requestBody", {}).get("content", {})
            routes[f"{method.upper()} {path}"] = {
                "parameters": sorted(
                    f"{p['in']}:{p['name']}:{'required' if p.get('required') else 'optional'}:{_ref(p.get('schema'))}"
                    for p in op.get("parameters", [])),
                "body": {kind: _ref(spec.get("schema")) for kind, spec in sorted(body.items())},
                "responses": sorted(op.get("responses", {})),
                "tags": op.get("tags", []),
            }
    models = {}
    for name, schema in sorted(doc.get("components", {}).get("schemas", {}).items()):
        models[name] = {
            "required": sorted(schema.get("required", [])),
            "fields": {field: _ref(spec) for field, spec in sorted(schema.get("properties", {}).items())},
        }
        if "enum" in schema:
            models[name]["enum"] = schema["enum"]
    return {"title": doc["info"]["title"], "routes": routes, "models": models}


# ------------------------------------------------------------------ shapes

def shape(value, depth: int = 0) -> dict:
    """A JSON Schema describing `value`: the keys an object has, and the
    types seen. Lists are described by merging their items, so an optional
    key is one that some items lack."""
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        return {"type": "string"}
    if isinstance(value, list):
        return {"type": "array", "items": merge([shape(v, depth + 1) for v in value]) if value else {}}
    keys = sorted(value)
    if depth >= 1 and len(keys) > 12 and all(_looks_like_data_key(k) for k in keys):
        # A map keyed by data (field ids, names): pin the value shape, not the keys.
        return {"type": "object", "additionalProperties": merge([shape(value[k], depth + 1) for k in keys])}
    return {"type": "object", "required": keys, "additionalProperties": False,
            "properties": {k: shape(value[k], depth + 1) for k in keys}}


def _looks_like_data_key(k: str) -> bool:
    return len(k) == 16 and all(c in "0123456789abcdef" for c in k)


def merge(shapes: list[dict]) -> dict:
    if not shapes:
        return {}
    types = sorted({t for s in shapes for t in ([s["type"]] if isinstance(s.get("type"), str) else s.get("type", []))})
    if "integer" in types and "number" in types:
        types.remove("integer")
    out: dict = {"type": types[0] if len(types) == 1 else types}
    objects = [s for s in shapes if s.get("type") == "object"]
    if objects:
        if any("properties" not in o for o in objects):
            extra = [o["additionalProperties"] for o in objects if isinstance(o.get("additionalProperties"), dict)]
            out["additionalProperties"] = merge(extra) if extra else {}
        else:
            keys = sorted({k for o in objects for k in o["properties"]})
            out["properties"] = {k: merge([o["properties"][k] for o in objects if k in o["properties"]]) for k in keys}
            out["required"] = sorted(k for k in keys if all(k in o["properties"] for o in objects))
            out["additionalProperties"] = False
    arrays = [s for s in shapes if s.get("type") == "array"]
    if arrays:
        out["items"] = merge([a["items"] for a in arrays if a.get("items")])
    return out


def response_shapes() -> dict:
    _prepare()
    from ecrf_testkit import worlds

    from ecrf.storage import migrate
    migrate.upgrade_head()
    out = {}
    with worlds.seeded() as w:
        # Give the study one of everything a read route can return.
        obs = w.row("BGH-001", "Screening", "Weight")
        w.raise_query(obs["id"], "Please confirm this weight")
        for path in READS:
            url = path.replace("{pid}", str(w.pid))
            for who in ASK:
                r = w.as_(who).get(url)
                if r.status_code == 200:
                    out[path] = {"asked_as": who, "schema": shape(r.json())}
                    break
    return out


TABLES = {"api_surface.json": surface, "response_shapes.json": response_shapes}


def dumps(value) -> str:
    return json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    CASES.mkdir(exist_ok=True)
    for name, make in TABLES.items():
        text = dumps(make())
        (CASES / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.splitlines())} lines")


if __name__ == "__main__":
    main()
