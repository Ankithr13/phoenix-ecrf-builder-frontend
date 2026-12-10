"""Stage 5: queries in both directions."""

from contextlib import contextmanager

from conftest import (
    ADMIN,
    APPROVER,
    AUDITOR,
    BGH,
    BUILDER,
    ENTRY,
    MONITOR,
    MRC,
    PI,
    fresh_client,
    login,
)
from sqlalchemy import event, select
from test_lock_sites_data import entry, lock_and_assign, people, site_client, sponsor_draft, submit

from ecrf.storage import db
from ecrf.storage.models import ObservationHistory


def _setup():
    """A locked protocol assigned to both sites, one BGH value entered."""
    pid = sponsor_draft()
    approver = lock_and_assign(pid, "BGH", "MRC")
    bgh = site_client(BGH)
    bgh.post(f"/api/studies/{pid}/subjects")
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 130)).status_code == 200
    submit(bgh, pid, "BGH-001")
    row = approver.get(f"/api/protocols/{pid}/data").json()[0]
    return pid, approver, bgh, row


def test_full_flow_raise_answer_with_correction_close_approve(client, demo_accounts):
    pid, approver, bgh, row = _setup()

    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "130 looks low for this patient, please check"}).json()
    assert q["status"] == "open" and q["observation_status"] == "submitted" and q["open_query_count"] == 1
    assert approver.post(f"/api/data/{row['id']}/queries", json={"text": "again"}).status_code == 409

    # Approval is blocked while the query is live.
    r = approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]})
    assert r.status_code == 409 and r.json()["detail"]["queried"] == [row["id"]]

    # The site sees it as an open item and answers with a corrected value.
    assert [x["id"] for x in people(bgh.get("/api/queries", params={"status": "open"}).json())] == [q["id"]]
    r = bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "transcription slip, it was 138", "new_value": 138})
    assert r.status_code == 200 and r.json()["status"] == "answered" and r.json()["value"] == "138"
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "x", "new_value": "abc"}).status_code == 422

    hist = approver.get(f"/api/protocols/{pid}/data/{row['id']}/history").json()
    assert hist[-1]["old_value"] == "130" and hist[-1]["new_value"] == "138"
    assert hist[-1]["reason"].startswith(f"query {q['id']}:")
    with db.session() as s:
        assert s.scalars(select(ObservationHistory)).first().reason

    # Still blocked while answered; the sponsor must close it first.
    assert approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).status_code == 409
    assert [x["id"] for x in people(approver.get("/api/queries", params={"status": "answered"}).json())] == [q["id"]]
    r = approver.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"})
    assert r.status_code == 200 and r.json()["status"] == "closed" and r.json()["open_query_count"] == 0

    assert approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]}).json() == {"approved": 1}
    final = approver.get(f"/api/protocols/{pid}/data").json()[0]
    assert final["status"] == "approved" and final["value"] == "138"
    assert people(bgh.get("/api/queries", params={"status": "open"}).json()) == []


def test_a_site_cannot_answer_another_sites_query(client, demo_accounts):
    _, approver, bgh, row = _setup()
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "check"}).json()
    mrc = site_client(MRC)
    assert people(mrc.get("/api/queries").json()) == []
    assert mrc.post(f"/api/queries/{q['id']}/answer", json={"text": "not mine"}).status_code == 404
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "mine"}).status_code == 200


def test_queried_value_can_be_corrected_through_data_entry_too(client, demo_accounts):
    pid, approver, bgh, row = _setup()
    approver.post(f"/api/protocols/{pid}/data/approve", json={"observation_ids": [row["id"]]})
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 135, reason="re-read")).status_code == 409, "approved is frozen"
    approver.post(f"/api/data/{row['id']}/queries", json={"text": "please re-check"})
    assert bgh.post("/api/data/enter", json=entry(pid, "BGH-001", 135, reason="re-read")).status_code == 200, "open query reopens it"


def test_monitor_can_raise_and_close_too(client, demo_accounts):
    _, _, _, row = _setup()
    monitor = fresh_client()
    monitor.__enter__()
    login(monitor, MONITOR)
    q = monitor.post(f"/api/data/{row['id']}/queries", json={"text": "unit?"}).json()
    assert monitor.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).json()["status"] == "closed"
    # The builder has no part in queries.
    builder = fresh_client()
    builder.__enter__()
    login(builder, BUILDER)
    assert builder.get("/api/queries").status_code == 403


def test_site_raises_sponsor_answers_sponsor_closes(client, demo_accounts):
    _, sponsor, bgh, row = _setup()
    q = bgh.post(f"/api/data/{row['id']}/queries", json={"text": "Form says mmHg but our device reports kPa. Which do you want?"}).json()
    assert q["raised_by_org"] == "site" and q["status"] == "open" and q["open_query_count"] == 1
    assert q["can_close"] is False and q["can_answer"] is False, "only the sponsor closes"
    # Not the site's turn to answer its own question.
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "me"}).status_code == 403
    # The sponsor sees it as waiting for them.
    mine = next(x for x in sponsor.get("/api/queries").json() if x["id"] == q["id"])
    assert mine["for_me"] is True and mine["can_answer"] is True and mine["can_close"] is True
    # A sponsor answers in words; it may not change the entered value.
    assert sponsor.post(f"/api/queries/{q['id']}/answer", json={"text": "x", "new_value": 120}).status_code == 403
    r = sponsor.post(f"/api/queries/{q['id']}/answer", json={"text": "mmHg, as on the form. Convert and re-enter."})
    assert r.status_code == 200 and r.json()["status"] == "answered"
    # The site cannot close, even a query it raised; the sponsor does.
    assert bgh.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).status_code == 403
    r = sponsor.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"})
    assert r.status_code == 200 and r.json()["status"] == "closed" and r.json()["open_query_count"] == 0
    # The other site cannot raise a query on a BGH value.
    assert site_client(MRC).post(f"/api/data/{row['id']}/queries", json={"text": "?"}).status_code == 404


def test_sponsor_raised_query_direction_is_unchanged(client, demo_accounts):
    _, sponsor, bgh, row = _setup()
    q = sponsor.post(f"/api/data/{row['id']}/queries", json={"text": "check"}).json()
    assert q["raised_by_org"] == "sponsor" and q["can_close"] and not q["can_answer"]
    assert sponsor.post(f"/api/queries/{q['id']}/answer", json={"text": "me"}).status_code == 403
    assert bgh.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).status_code == 403
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "ok", "new_value": 131}).status_code == 200
    assert sponsor.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).status_code == 200


def test_queries_about_a_study_a_patient_or_a_visit(client, demo_accounts):
    pid, sponsor, bgh, row = _setup()
    mrc = site_client(MRC)
    # Site asks about the study as a whole: no patient, no value.
    q = bgh.post("/api/queries", json={"protocol_id": pid, "text": "Which visit window applies to Week 4?"}).json()
    assert q["about"] == "study" and q["site"] == "BGH" and q["subject"] is None and q["value"] is None
    # Sponsor sees it, answers in words, cannot attach a value, and closes.
    assert any(x["id"] == q["id"] and x["for_me"] for x in sponsor.get("/api/queries").json())
    assert sponsor.post(f"/api/queries/{q['id']}/answer", json={"text": "x", "new_value": 1}).status_code == 403
    assert sponsor.post(f"/api/queries/{q['id']}/answer", json={"text": "Plus or minus 3 days."}).status_code == 200
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "ok", "new_value": 5}).status_code in (403, 422)
    assert sponsor.post(f"/api/queries/{q['id']}/close", json={"reason": "settled"}).status_code == 200
    # The other site never sees BGH's study-level question.
    assert all(x["id"] != q["id"] for x in mrc.get("/api/queries").json())
    assert mrc.post(f"/api/queries/{q['id']}/answer", json={"text": "?"}).status_code == 404

    # Sponsor asks about a patient: belongs to that patient's site.
    q2 = sponsor.post("/api/queries", json={"protocol_id": pid, "subject_code": "bgh-001", "text": "Consent date?"}).json()
    assert q2["about"] == "patient" and q2["site"] == "BGH" and q2["subject"] == "BGH-001"
    assert any(x["id"] == q2["id"] for x in bgh.get("/api/queries").json())
    assert all(x["id"] != q2["id"] for x in mrc.get("/api/queries").json())
    # ... about a visit of a patient.
    q3 = sponsor.post("/api/queries", json={"protocol_id": pid, "subject_code": "BGH-001", "visit": "Week 4", "text": "Was Week 4 in window?"}).json()
    assert q3["about"] == "visit" and q3["visit"] == "Week 4"
    assert sponsor.post("/api/queries", json={"protocol_id": pid, "subject_code": "BGH-001", "visit": "Week 99", "text": "?"}).status_code == 422
    # A sponsor asking the study as a whole must name the site, and an assigned one.
    assert sponsor.post("/api/queries", json={"protocol_id": pid, "text": "no site"}).status_code == 422
    bgh_org = next(o["org_id"] for o in sponsor.get(f"/api/protocols/{pid}/sites").json() if o["code"] == "BGH")
    q4 = sponsor.post("/api/queries", json={"protocol_id": pid, "site_org_id": bgh_org, "text": "Enrolment update please"}).json()
    assert q4["about"] == "study" and q4["site"] == "BGH"
    # A query about one value through the general endpoint still marks the value.
    q5 = sponsor.post("/api/queries", json={"protocol_id": pid, "observation_id": row["id"], "text": "check"}).json()
    assert q5["about"] == "value" and q5["open_query_count"] == 1 and q5["field"] == row["field"]
    # Sites cannot ask about another site's patient.
    assert mrc.post("/api/queries", json={"protocol_id": pid, "subject_code": "BGH-001", "text": "?"}).status_code == 404


# ------------------------------------------------- review round 2 fixes

def test_question_and_answer_lengths_match_the_columns(client, demo_accounts):
    """Run with DATABASE_URL set to PostgreSQL too: it refuses an overlong
    string where SQLite stores it, so this boundary only shows up there."""
    pid, approver, bgh, row = _setup()
    r = approver.post(f"/api/data/{row['id']}/queries", json={"text": "x" * 1001})
    assert r.status_code == 422
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "q" * 1000})
    assert q.status_code == 200, q.text
    qid = q.json()["id"]
    assert bgh.post(f"/api/queries/{qid}/answer", json={"text": "a" * 1001}).status_code == 422
    assert bgh.post(f"/api/queries/{qid}/answer", json={"text": "fine", "new_value": "9" * 501}).status_code == 422
    r = bgh.post(f"/api/queries/{qid}/answer", json={"text": "a" * 1000})
    assert r.status_code == 200 and len(r.json()["answers"][0]["text"]) == 1000
    assert approver.post("/api/queries", json={"protocol_id": pid, "text": "x", "subject_code": "BGH-001",
                                               "visit": "v" * 201}).status_code == 422


def test_the_database_allows_one_live_query_per_value_from_people(client, demo_accounts):
    import pytest
    from sqlalchemy.exc import IntegrityError

    from ecrf.storage.models import Query
    pid, approver, _bgh, row = _setup()
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "first"}).json()
    with db.session() as s:
        site = s.get(Query, q["id"]).site_org_id
    base = {"protocol_id": pid, "site_org_id": site, "observation_id": row["id"], "text": "x", "status": "open"}
    with db.session() as s:
        s.add(Query(**base, raised_by="someone@phoenix.demo"))
        with pytest.raises(IntegrityError, match=r"uq_query_one_live_per_value|UNIQUE constraint failed: query\.observation_id"):
            s.commit()
        s.rollback()
    # Once the person's query is closed, a new one may be opened.
    # (A reason, because later parts ask for one when the value did not change.)
    assert approver.post(f"/api/queries/{q['id']}/close", json={"reason": "checked with the site"}).status_code == 200
    assert approver.post(f"/api/data/{row['id']}/queries", json={"text": "second"}).status_code == 200
    # An edit check's own query on the same value is allowed alongside it.
    with db.session() as s:
        s.add(Query(**base, raised_by="system"))
        s.commit()


def test_an_answer_does_not_reopen_a_query_closed_meanwhile(client, demo_accounts, monkeypatch):
    from ecrf.api import queries
    from ecrf.storage.models import Observation, Query
    _pid, approver, bgh, row = _setup()
    q = approver.post(f"/api/data/{row['id']}/queries", json={"text": "check"}).json()
    real = queries._visible_query

    def read_then_closed_elsewhere(s, cu, query_id):
        found = real(s, cu, query_id)          # read as open
        with db.session() as other:            # the sponsor closes it in another request
            other.get(Query, query_id).status = "closed"
            other.commit()
        return found

    monkeypatch.setattr(queries, "_visible_query", read_then_closed_elsewhere)
    r = bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "it was 138", "new_value": 138})
    assert r.status_code == 409
    with db.session() as s:
        assert s.get(Query, q["id"]).status == "closed"
        assert s.get(Observation, row["id"]).value_num == 130, "the corrected value is rolled back with the answer"


# ------------------------------------------------- list cost and the badge

def _mixed_queries():
    """Queries in every state, both directions, at both sites, so the
    turn-to-act rules give each role a different count."""
    pid, sponsor, bgh, row = _setup()
    mrc = site_client(MRC)
    mrc.post(f"/api/studies/{pid}/subjects")
    assert mrc.post("/api/data/enter", json=entry(pid, "MRC-001", 125)).status_code == 200
    submit(mrc, pid, "MRC-001")
    mrc_row = next(r for r in sponsor.get(f"/api/protocols/{pid}/data").json() if r["subject"] == "MRC-001")

    def raised(c, body):
        r = c.post("/api/queries", json={"protocol_id": pid, **body})
        assert r.status_code == 200, r.text
        return r.json()["id"]

    raised(sponsor, {"observation_id": row["id"], "text": "open, BGH to answer"})
    answered = raised(sponsor, {"observation_id": mrc_row["id"], "text": "answered, sponsor to close"})
    assert mrc.post(f"/api/queries/{answered}/answer", json={"text": "checked"}).status_code == 200
    raised(bgh, {"text": "open, sponsor to answer"})
    raised(mrc, {"text": "open, sponsor to answer"})
    closed = raised(sponsor, {"subject_code": "BGH-001", "text": "closed"})
    assert bgh.post(f"/api/queries/{closed}/answer", json={"text": "done"}).status_code == 200
    assert sponsor.post(f"/api/queries/{closed}/close", json={"reason": "settled"}).status_code == 200
    return pid, sponsor, bgh


def test_pending_count_matches_the_list_for_every_role(client, demo_accounts):
    _mixed_queries()
    counts = {}
    for email in (ADMIN, BUILDER, APPROVER, MONITOR, AUDITOR, PI, BGH, ENTRY, MRC):
        c = site_client(email)
        listed, badge = c.get("/api/queries"), c.get("/api/queries/pending-count")
        # Same permission: whoever may not list may not count either.
        assert badge.status_code == listed.status_code, email
        if listed.status_code == 200:
            counts[email] = badge.json()["for_me"]
            assert badge.json() == {"for_me": sum(1 for q in listed.json() if q["for_me"])}, email
    # The counts mean something: both sides have queries waiting, and the
    # monitor, limited to BGH, misses the two MRC ones the data manager sees.
    assert counts[APPROVER] > 0 and counts[BGH] > 0 and counts[MRC] > 0
    assert counts[MONITOR] < counts[APPROVER], "the monitor does not see the MRC queries"


@contextmanager
def _statements():
    """Counts the SQL statements sent while the block runs."""
    seen = []

    def count(*_):
        seen.append(1)
    engine = db.engine()
    event.listen(engine, "before_cursor_execute", count)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", count)


def test_listing_queries_costs_the_same_statements_however_many_there_are(client, demo_accounts):
    pid, sponsor, bgh, row = _setup()
    bgh_org = next(o["org_id"] for o in sponsor.get(f"/api/protocols/{pid}/sites").json() if o["code"] == "BGH")

    def statements_for_list() -> tuple[int, int]:
        with _statements() as seen:
            r = sponsor.get("/api/queries")
        assert r.status_code == 200
        return len(r.json()), len(seen)

    # Start with queries of every kind (value, patient, study, answered),
    # so every related lookup is exercised, then add many more.
    q = sponsor.post(f"/api/data/{row['id']}/queries", json={"text": "value"}).json()
    assert bgh.post(f"/api/queries/{q['id']}/answer", json={"text": "ok"}).status_code == 200
    sponsor.post("/api/queries", json={"protocol_id": pid, "subject_code": "BGH-001", "text": "patient"})
    few, cost_few = statements_for_list()
    for i in range(12):
        sponsor.post("/api/queries", json={"protocol_id": pid, "site_org_id": bgh_org, "text": f"study {i}"})
        sponsor.post("/api/queries", json={"protocol_id": pid, "subject_code": "BGH-001", "text": f"patient {i}"})
    many, cost_many = statements_for_list()
    assert many >= few + 24
    assert cost_many == cost_few, f"{few} queries took {cost_few} statements, {many} took {cost_many}"
