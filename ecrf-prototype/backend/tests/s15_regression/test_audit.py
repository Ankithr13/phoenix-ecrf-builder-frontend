# ruff: noqa: RUF001
"""ecrf.audit: the seal, what breaks it, and the trail of a real study."""

import copy
import json
from itertools import pairwise

import pytest
from ecrf_testkit import dbtools, forms
from ecrf_testkit.clients import ok

from ecrf import audit
from ecrf.storage import db

pytestmark = [pytest.mark.feature]


def events(n=6):
    return [{"at": f"2026-01-{i + 1:02d}T09:00:00", "actor": f"user{i % 2}@x.demo", "kind": "value.changed",
             "subject": f"BGH-00{i % 3 + 1}", "visit": "Screening", "detail": {"field": "Weight", "old": str(70 + i),
                                                                              "new": str(71 + i), "reason": "typo"}}
            for i in range(n)]


@pytest.fixture
def sealed():
    return audit.seal(events())


class TestSeal:
    def test_events_are_numbered_and_linked(self, sealed):
        assert [r["seq"] for r in sealed] == [1, 2, 3, 4, 5, 6]
        assert sealed[0]["prev_hash"] == audit.GENESIS
        for a, b in pairwise(sealed):
            assert b["prev_hash"] == a["hash"]
        assert len({r["hash"] for r in sealed}) == 6 and all(len(r["hash"]) == 64 for r in sealed)

    def test_the_hash_is_sha256_of_the_previous_hash_and_the_canonical_event(self, sealed):
        import hashlib
        r = sealed[2]
        body = json.dumps({k: r[k] for k in audit.FIELDS}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        assert r["hash"] == hashlib.sha256((r["prev_hash"] + "\n" + body).encode()).hexdigest()

    def test_sealing_is_repeatable_and_leaves_the_input_alone(self):
        original = events()
        before = copy.deepcopy(original)
        assert audit.seal(original) == audit.seal(original)
        assert original == before

    def test_an_untouched_trail_verifies(self, sealed):
        assert audit.verify(sealed) == {"ok": True, "count": 6, "head": sealed[-1]["hash"], "broken_at": None, "reason": None}

    def test_an_empty_trail_verifies(self):
        assert audit.seal([]) == []
        assert audit.verify([]) == {"ok": True, "count": 0, "head": audit.GENESIS, "broken_at": None, "reason": None}

    def test_it_survives_a_round_trip_through_a_file(self, sealed, tmp_path):
        path = tmp_path / "trail.jsonl"
        path.write_text(audit.dumps(sealed), encoding="utf-8")
        assert audit.loads(path.read_text(encoding="utf-8")) == sealed
        assert audit.verify(audit.loads(path.read_text(encoding="utf-8")))["ok"]

    def test_non_ascii_text_is_sealed_as_typed(self):
        e = events(1)
        e[0]["detail"]["reason"] = "patient naïve – café"
        sealed = audit.seal(e)
        assert audit.verify(audit.loads(audit.dumps(sealed)))["ok"]


TAMPERING = {
    "a value is edited": lambda r: r[2]["detail"].__setitem__("new", "999"),
    "the actor is changed": lambda r: r[3].__setitem__("actor", "someone.else@x.demo"),
    "the time is changed": lambda r: r[1].__setitem__("at", "2025-01-01T00:00:00"),
    "the subject is changed": lambda r: r[4].__setitem__("subject", "MRC-009"),
    "the kind is changed": lambda r: r[0].__setitem__("kind", "value.approved"),
    "a reason is blanked": lambda r: r[5]["detail"].__setitem__("reason", None),
    "an event is deleted": lambda r: r.pop(2),
    "the first event is deleted": lambda r: r.pop(0),
    "two events are swapped": lambda r: r.__setitem__(slice(1, 3), [r[2], r[1]]),
    "an event is inserted": lambda r: r.insert(3, {**r[3], "detail": {"field": "Weight", "new": "1"}}),
    "an event is duplicated": lambda r: r.insert(4, copy.deepcopy(r[4])),
    "a hash is replaced": lambda r: r[2].__setitem__("hash", "f" * 64),
    "the chain is restarted": lambda r: r[3].__setitem__("prev_hash", audit.GENESIS),
}


@pytest.mark.parametrize("what", sorted(TAMPERING))
def test_tampering_is_detected(sealed, what):
    records = copy.deepcopy(sealed)
    TAMPERING[what](records)
    result = audit.verify(records)
    assert result["ok"] is False and result["head"] is None
    assert 1 <= result["broken_at"] <= len(records) and result["reason"].startswith(f"event {result['broken_at']} ")


def test_cutting_off_the_end_verifies_but_the_head_differs(sealed):
    """A seal cannot know what was never shown; the head hash can. Keep it
    somewhere else and compare."""
    short = audit.verify(sealed[:4])
    assert short["ok"] and short["count"] == 4 and short["head"] != sealed[-1]["hash"]


def test_resealing_after_an_edit_gives_a_different_head(sealed):
    edited = events()
    edited[2]["detail"]["new"] = "999"
    assert audit.seal(edited)[-1]["hash"] != sealed[-1]["hash"]
    assert audit.seal(edited)[1]["hash"] == sealed[1]["hash"], "events before the edit are unchanged"


def test_summary(sealed):
    s = audit.summary(sealed)
    assert s == {"events": 6, "by_kind": {"value.changed": 6}, "first": "2026-01-01T09:00:00",
                 "last": "2026-01-06T09:00:00", "head": sealed[-1]["hash"]}
    assert audit.summary([])["head"] == audit.GENESIS


@pytest.fixture(scope="class")
def study(schema):
    from ecrf_testkit import worlds
    with worlds.seeded() as w:
        obs = w.row("BGH-001", "Screening", forms.WEIGHT)
        q = ok(w.raise_query(obs["id"], "Please confirm this weight"), "raise")
        ok(w.as_("site_coordinator").post(f"/api/queries/{q['id']}/answer", json={"text": "Corrected", "new_value": 80.4}), "answer")
        ok(w.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={}), "close")
        w.approve_everything()
        ok(w.sign("BGH-002", "Screening"), "sign")
        yield w


@pytest.mark.api
class TestTheTrailOfAStudy:
    def trail(self, w):
        with db.session() as s:
            return audit.seal(audit.collect(s, w.pid))

    def test_it_contains_every_kind_of_event_that_happened(self, study):
        kinds = audit.summary(self.trail(study))["by_kind"]
        assert kinds["value.entered"] == 731 and kinds["value.approved"] == 731
        assert kinds["value.changed"] == 1 and kinds["visit.signed"] == 1
        assert kinds["query.raised"] >= 1 and kinds["query.answered"] == 1 and kinds["query.closed"] >= 1
        assert kinds["form.edit"] > 0

    def test_it_verifies_and_is_in_time_order(self, study):
        trail = self.trail(study)
        assert audit.verify(trail)["ok"]
        times = [r["at"] for r in trail if r["at"]]
        assert times == sorted(times)

    def test_the_correction_is_recorded_with_who_what_and_why(self, study):
        change = next(r for r in self.trail(study) if r["kind"] == "value.changed")
        assert (change["actor"], change["subject"], change["visit"]) == ("crc@bgh.demo", "BGH-001", "Screening")
        assert change["detail"]["field"] == forms.WEIGHT and change["detail"]["new"] == "80.4"

    def test_the_same_database_gives_the_same_trail(self, study):
        assert self.trail(study) == self.trail(study)

    def test_a_new_event_extends_the_trail_without_changing_what_came_before(self, study):
        before = self.trail(study)
        ok(study.sign("BGH-003", "Screening"), "another signature")
        after = self.trail(study)
        assert len(after) == len(before) + 1
        assert after[-1]["kind"] == "visit.signed" and after[:len(before)] == before

    def test_collecting_writes_nothing(self, study):
        counts = dbtools.table_counts()
        self.trail(study)
        assert dbtools.table_counts() == counts

    def test_no_password_material_is_in_the_trail(self, study):
        text = audit.dumps(self.trail(study))
        assert "password" not in text.lower() and "scrypt" not in text

    def test_command_line_export_then_verify(self, study, tmp_path, capsys):
        out = tmp_path / "trail.jsonl"
        assert audit.main(["export", "--protocol", str(study.pid), "--out", str(out)]) == 0
        summary = json.loads(capsys.readouterr().out)
        assert summary["events"] == len(out.read_text(encoding="utf-8").splitlines())
        assert audit.main(["verify", str(out)]) == 0
        assert json.loads(capsys.readouterr().out)["head"] == summary["head"]

    def test_command_line_verify_fails_on_an_edited_file(self, study, tmp_path, capsys):
        out = tmp_path / "trail.jsonl"
        audit.main(["export", "--protocol", str(study.pid), "--out", str(out)])
        lines = out.read_text(encoding="utf-8").splitlines()
        lines[10] = lines[10].replace("seed", "somebody", 1) if "seed" in lines[10] else lines[10].replace("demo", "evil", 1)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        capsys.readouterr()
        assert audit.main(["verify", str(out)]) == 1
        assert json.loads(capsys.readouterr().out)["broken_at"] == 11

    def test_command_line_refusals(self, study, tmp_path, capsys):
        assert audit.main(["export", "--protocol", "999999"]) == 1
        assert audit.main(["verify", str(tmp_path / "missing.jsonl")]) == 2
        bad = tmp_path / "bad.jsonl"
        bad.write_text("not json\n", encoding="utf-8")
        assert audit.main(["verify", str(bad)]) == 2
        assert "error" in capsys.readouterr().err
