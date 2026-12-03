"""Optional test libraries.

The extended suites use libraries the application does not need, listed in
backend/requirements-test.txt. A machine without one of them skips the
tests that need it and stays green, so adding these suites cannot break
anyone's existing run.

    hypothesis = need("hypothesis")
"""

import importlib

import pytest

# import name -> the name to pip install
PACKAGES = {
    "hypothesis": "hypothesis",
    "schemathesis": "schemathesis",
    "pytest_benchmark": "pytest-benchmark",
    "freezegun": "freezegun",
    "faker": "faker",
    "factory": "factory_boy",
    "syrupy": "syrupy",
    "pytest_cov": "pytest-cov",
    "xdist": "pytest-xdist",
    "pytest_timeout": "pytest-timeout",
    "pytest_mock": "pytest-mock",
    "respx": "respx",
    "jsonschema": "jsonschema",
    "openapi_spec_validator": "openapi-spec-validator",
    "lxml": "lxml",
}


def need(module: str):
    """The module, or skip the calling test (or module) when it is missing."""
    package = PACKAGES.get(module.split(".")[0], module)
    return pytest.importorskip(module, reason=f"needs {package}: pip install -r requirements-test.txt")


def have(module: str) -> bool:
    try:
        importlib.import_module(module)
    except ImportError:
        return False
    return True


def installed() -> dict[str, bool]:
    """Which optional libraries this machine has, for the run header."""
    return {package: have(module) for module, package in PACKAGES.items()}
