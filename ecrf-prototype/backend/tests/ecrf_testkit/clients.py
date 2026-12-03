"""Signed-in HTTP clients, one per account.

A TestClient keeps its cookies, so each client is one browser. Clients are
made lazily and reused within a world, because signing in hashes a password
and thousands of tests should not each pay for that."""

from fastapi.testclient import TestClient

from ecrf.api.app import app
from ecrf_testkit import accounts


def anonymous() -> TestClient:
    """A browser that has not signed in."""
    return TestClient(app)


def signed_in(email: str, password: str = accounts.PASSWORD) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"login as {email} failed: {r.status_code} {r.text}"
    return c


class Clients:
    """clients["monitor"] is a browser signed in as the demo monitor."""

    def __init__(self) -> None:
        self._open: dict[str, TestClient] = {}

    def __getitem__(self, key: str) -> TestClient:
        if key == "anonymous":
            return self._open.setdefault(key, anonymous())
        if key not in self._open:
            self._open[key] = signed_in(accounts.email(key))
        return self._open[key]

    def fresh(self, key: str) -> TestClient:
        """A second, separate browser for the same account."""
        return signed_in(accounts.email(key))

    def close(self) -> None:
        for c in self._open.values():
            c.close()
        self._open.clear()


def ok(response, what: str = "request"):
    """The JSON body of a 200 response, or a failure that shows the body."""
    assert response.status_code == 200, f"{what}: {response.status_code} {response.text[:500]}"
    return response.json()


def status_class(code: int) -> str:
    """Collapses a status code to the family a permission test cares about."""
    if code == 401:
        return "unauthenticated"
    if code == 403:
        return "forbidden"
    if code == 404:
        return "not_found"
    if code == 405:
        return "method_not_allowed"
    if 200 <= code < 300:
        return "ok"
    if code in (409, 422, 400):
        return "refused"
    if code >= 500:
        return "server_error"
    return f"other_{code}"
