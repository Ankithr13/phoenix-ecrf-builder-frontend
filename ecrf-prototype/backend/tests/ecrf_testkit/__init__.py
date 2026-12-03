"""Shared helpers for the extended test suites under tests/s*/.

The original tests in tests/test_*.py build a fresh study for every test,
which keeps them independent but makes each one cost about half a second.
The extended suites hold thousands of cases, so they share a *world*: a
study built once per test module through the real API, then read by every
test in that module.

    from ecrf_testkit import worlds

    @pytest.fixture(scope="module")
    def world():
        with worlds.seeded() as w:
            yield w

Nothing in this package changes the application or the original tests. It
only calls the same public API a browser would, plus read-only database
queries for assertions.

Modules:
    accounts    the demo accounts, one per role
    clients     signed-in HTTP clients
    worlds      studies at each stage of the workflow
    forms       finding fields and visits in a form
    entry       building data-entry requests
    oracles     independent arithmetic for expected values
    builders    synthetic forms and protocol text, no database
    dbtools     read-only database helpers for assertions
    libs        optional test libraries, skipped when missing
    plugin      the pytest fixtures and markers each suite imports
"""

from ecrf_testkit import (
    accounts,
    builders,
    cases,
    clients,
    dbtools,
    entry,
    forms,
    libs,
    oracles,
    worlds,
)

__all__ = ["accounts", "branch", "builders", "cases", "clients", "dbtools", "entry", "forms", "libs", "oracles", "worlds"]
