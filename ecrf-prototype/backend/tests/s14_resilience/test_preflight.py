"""ecrf.preflight: every setting, and the command line."""

import json
from types import SimpleNamespace

import pytest
from ecrf_testkit import cases, dbtools

from ecrf import preflight
from ecrf.storage import migrate

pytestmark = [pytest.mark.unit, pytest.mark.feature]

ROWS = cases.load(__file__, "preflight.jsonl")
GEN = cases.generator(__file__)


def config(case, tmp_path):
    values = {k: v for k, v in case.items() if k not in ("expected", "secret")}
    return SimpleNamespace(**values, secret_key=GEN.SECRETS[case["secret"]], upload_dir=tmp_path / "uploads",
                           data_dir=tmp_path)


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "env", "secret", "backend"))
def test_settings(case, tmp_path):
    (tmp_path / "cdash_library.yaml").write_text("domains: {}\n", encoding="utf-8")
    checks = {c.name: c for c in preflight.run(config(case, tmp_path), dev_default=GEN.DEV_DEFAULT)}
    got = {name: checks[name].status for name in case["expected"]}
    assert got == case["expected"]
    assert checks["upload folder"].status == "pass" and checks["CDASH library"].status == "pass"
    worst_is_fail = "fail" in case["expected"].values()
    assert preflight.verdict(list(checks.values())) == (1 if worst_is_fail else 0)
    any_problem = set(case["expected"].values()) != {"pass"}
    assert preflight.verdict(list(checks.values()), strict=True) == (1 if any_problem else 0)


def test_tables_are_current():
    cases.assert_current(__file__, GEN.TABLES)


@pytest.mark.parametrize("case", ROWS[::25], ids=cases.ids(ROWS[::25], "env", "secret"))
def test_no_check_ever_prints_a_secret(case, tmp_path):
    cfg = config(case, tmp_path)
    text = preflight.render(preflight.run(cfg, dev_default=GEN.DEV_DEFAULT))
    for secret in (cfg.secret_key, cfg.llm_api_key, "u:p@host"):
        if secret and secret != GEN.DEV_DEFAULT and len(secret) > 6:
            assert secret not in text
    assert "postgresql+psycopg://" not in text


def test_an_unknown_environment_fails():
    assert preflight.check_environment(SimpleNamespace(env="staging")).status == "fail"


def test_database_check():
    def at(current, head="0019"):
        return preflight.check_database(object(), lambda _engine: (current, head))
    assert at("0019").status == "pass" and "0019" in at("0019").detail
    assert at(None).status == "fail" and "alembic upgrade head" in at(None).detail
    assert at("0018").status == "fail" and "0018" in at("0018").detail

    def broken(_engine):
        raise ConnectionError("password=hunter2 host=db.internal")
    result = preflight.check_database(object(), broken)
    assert result.status == "fail" and "hunter2" not in result.detail and "ConnectionError" in result.detail


def test_upload_folder_that_cannot_be_written(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    result = preflight.check_uploads(SimpleNamespace(upload_dir=blocker / "inside"))
    assert result.status == "fail"
    assert preflight.check_uploads(SimpleNamespace(upload_dir=None)).status == "fail"


def test_the_probe_file_is_removed(tmp_path):
    preflight.check_uploads(SimpleNamespace(upload_dir=tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_missing_library(tmp_path):
    assert preflight.check_data_files(SimpleNamespace(data_dir=tmp_path)).status == "fail"
    assert preflight.check_data_files(SimpleNamespace(data_dir=None)).status == "fail"


def test_render_lists_every_check_and_a_total():
    checks = [preflight.Check("a", "pass", "fine"), preflight.Check("longer name", "warn", "hmm"),
              preflight.Check("c", "fail", "broken")]
    lines = preflight.render(checks).splitlines()
    assert lines[0].startswith("ok  ") and lines[1].startswith("warn") and lines[2].startswith("FAIL")
    assert lines[-1] == "3 checks: 1 failed, 1 warning(s)"


@pytest.mark.api
class TestAgainstThisInstallation:
    def test_the_test_database_passes_the_database_check(self, schema):
        result = preflight.check_database(dbtools.engine(), migrate.schema_status)
        assert result.status == "pass" and dbtools.head_revision() in result.detail

    def test_command_line(self, schema, capsys):
        code = preflight.main([])
        out = capsys.readouterr().out
        assert "database" in out and "checks:" in out
        assert code == (1 if "FAIL" in out else 0)

    def test_command_line_json(self, schema, capsys):
        code = preflight.main(["--json"])
        data = json.loads(capsys.readouterr().out)
        assert data["ready"] is (code == 0)
        assert {c["name"] for c in data["checks"]} >= {"environment", "secret key", "database", "upload folder"}
        assert all(c["status"] in ("pass", "warn", "fail") for c in data["checks"])

    def test_strict_fails_on_the_development_secret(self, schema, capsys):
        assert preflight.main(["--strict"]) == 1
        assert "development default" in capsys.readouterr().out
