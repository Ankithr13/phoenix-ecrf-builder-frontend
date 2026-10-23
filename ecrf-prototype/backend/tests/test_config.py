"""Configuration loads with safe defaults and no API key."""

import os

os.environ["ECRF_BACKEND"] = "mock"

from ecrf.config import load


def test_defaults_need_no_key():
    cfg = load()
    assert cfg.backend == "mock"
    assert cfg.quote_match_threshold == 90
    assert cfg.context_mode in ("auto", "full", "sections")
    assert (cfg.data_dir / "cdash_library.yaml").name == "cdash_library.yaml"
