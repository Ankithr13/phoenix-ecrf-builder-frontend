"""Differences between the two lines of the code base.

The suites run against both `staging` and `dev`. The two differ in places:
one has a fix or a helper the other does not have yet. These two helpers
keep one set of tests valid on both, and keep each difference written down
next to the test that found it.

    @branch.gap("a guess can cross a limit the field already has")
    def test_a_guess_never_crosses_an_existing_limit(): ...

    half_up = branch.needs(derive, "half_up")      # skips the module when absent
"""

import pytest


def gap(reason: str):
    """The behaviour the test describes is present on one branch only.
    Reported as an expected failure where it is missing and as a pass where
    it is present; never as an error on either."""
    return pytest.mark.xfail(strict=False, reason=f"Not on every branch yet: {reason}")


def has(obj, *names: str) -> bool:
    return all(hasattr(obj, n) for n in names)


def needs(obj, *names: str):
    """Skip the calling module unless `obj` has every attribute named."""
    missing = [n for n in names if not hasattr(obj, n)]
    if missing:
        where = getattr(obj, "__name__", repr(obj))
        pytest.skip(f"{where} has no {', '.join(missing)} on this branch", allow_module_level=True)
    return getattr(obj, names[0]) if len(names) == 1 else tuple(getattr(obj, n) for n in names)


def skip_unless(condition: bool, reason: str):
    return pytest.mark.skipif(not condition, reason=f"Not on this branch: {reason}")


def has_route(method: str, path: str) -> bool:
    """Whether the API on this branch has the route, e.g. ("POST", "/api/protocols/{protocol_id}/checks")."""
    from ecrf.api.app import app
    return method.lower() in app.openapi()["paths"].get(path, {})
