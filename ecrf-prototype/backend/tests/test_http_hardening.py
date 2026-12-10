"""Which browser origins may send the session cookie, and the security
headers on every response."""

from pathlib import Path

from ecrf.api.app import DEV_ORIGINS, SECURITY_HEADERS, cors_origins

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def test_dev_origins_are_allowed_outside_production():
    assert cors_origins("dev", "") == list(DEV_ORIGINS)
    assert cors_origins("dev", " https://web.example/ ,") == [*DEV_ORIGINS, "https://web.example"]


def test_production_allows_only_the_listed_origins():
    """A credentialed localhost origin in production would let any page on a
    visitor's machine at that port call the API with their session."""
    assert cors_origins("prod", "") == []
    assert cors_origins("prod", "https://web.example, https://b.example/") == [
        "https://web.example", "https://b.example"]


def _preflight(client, origin):
    return client.options("/api/auth/me", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET"})


def test_the_running_app_uses_the_dev_list(client):
    """The suite runs with ECRF_ENV unset, so dev: the Vite origin may call,
    an unknown one may not."""
    ok = _preflight(client, "http://localhost:5173")
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert ok.headers.get("access-control-allow-credentials") == "true"
    assert "access-control-allow-origin" not in _preflight(client, "https://evil.example").headers


def test_a_production_app_refuses_localhost(monkeypatch):
    """Build the CORS layer the way app.py does under ECRF_ENV=prod."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.testclient import TestClient

    prod = FastAPI()
    prod.add_middleware(CORSMiddleware, allow_origins=cors_origins("prod", "https://web.example"),
                        allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    @prod.get("/api/auth/me")
    def me():
        return {}

    c = TestClient(prod)
    assert "access-control-allow-origin" not in _preflight(c, "http://localhost:5173").headers
    assert _preflight(c, "https://web.example").headers["access-control-allow-origin"] == "https://web.example"


def test_security_headers_are_on_every_response(client, demo_accounts):
    for r in (client.get("/api/health"),                       # open route
              client.get("/api/auth/me"),                      # 401
              client.get("/api/no-such-route"),                # 404
              _preflight(client, "http://localhost:5173")):    # CORS preflight
        for name, value in SECURITY_HEADERS.items():
            assert r.headers.get(name) == value, (r.request.url, name)
    assert SECURITY_HEADERS == {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                                "Referrer-Policy": "strict-origin-when-cross-origin"}


def test_the_nginx_layout_sends_the_same_headers():
    """The three-service layout serves the pages from nginx, not FastAPI.
    nginx drops inherited add_header lines in a block with its own, so each
    location must carry every header."""
    conf = (FRONTEND / "deploy" / "nginx.conf.template").read_text()
    locations = conf.split("location ")[1:]
    assert len(locations) == 2
    for block in locations:
        for name, value in SECURITY_HEADERS.items():
            assert f'add_header {name} "{value}" always;' in block, (block.split("{")[0], name)
