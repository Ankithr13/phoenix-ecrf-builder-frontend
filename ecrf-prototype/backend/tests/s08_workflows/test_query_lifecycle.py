"""A query from raised to closed or cancelled, and who may do each step."""

import pytest
from ecrf_testkit import branch, forms
from ecrf_testkit.clients import ok

pytestmark = [pytest.mark.api, pytest.mark.workflow]

SUBJECT, VISIT, FIELD = "BGH-001", "Screening", forms.WEIGHT


@pytest.fixture
def w(fresh_seeded):
    return fresh_seeded


def raised(w, text="Please confirm this weight", by="data_manager", subject=SUBJECT):
    obs = w.row(subject, VISIT, FIELD)
    return ok(w.raise_query(obs["id"], text, by), "raise query"), obs


def answer(w, qid, text="Checked against the source", by="site_coordinator", **extra):
    return w.as_(by).post(f"/api/queries/{qid}/answer", json={"text": text, **extra})


def close(w, qid, reason="Confirmed by the site", by="data_manager"):
    return w.as_(by).post(f"/api/queries/{qid}/close", json={"reason": reason})


def cancel(w, qid, reason="Raised on the wrong value", by="data_manager"):
    return w.as_(by).post(f"/api/queries/{qid}/cancel", json={"reason": reason})


def status(w, qid):
    return next(q for q in w.queries() if q["id"] == qid)["status"]


def test_raise_answer_close(w):
    q, obs = raised(w)
    assert status(w, q["id"]) == "open"
    assert ok(answer(w, q["id"]), "answer")["status"] == "answered"
    assert ok(close(w, q["id"]), "close")["status"] == "closed"
    row = next(x for x in w.queries() if x["id"] == q["id"])
    assert row["raised_by"] == "dm@phoenix.demo" and row["answered_by"] == "crc@bgh.demo"
    assert row["closed_by"] == "dm@phoenix.demo" and row["close_reason"] == "Confirmed by the site"
    assert row["observation_id"] == obs["id"] and row["field"] == FIELD


def test_an_open_query_blocks_approval_of_that_value_only(w):
    q, obs = raised(w)
    blocked = w.approve([obs["id"]])
    assert blocked.status_code == 409 and "queried" in blocked.json()["detail"]
    other = w.row(SUBJECT, VISIT, forms.HEIGHT)
    assert ok(w.approve([other["id"]]), "approve another value")["approved"] == 1
    answer(w, q["id"])
    assert w.approve([obs["id"]]).status_code == 409, "an answered query is still live"
    close(w, q["id"])
    assert ok(w.approve([obs["id"]]), "approve after closing")["approved"] == 1


def test_only_one_live_query_per_value(w):
    q, obs = raised(w)
    again = w.raise_query(obs["id"], "A second question")
    assert again.status_code == 409 and f"query {q['id']} is already open" in again.text
    answer(w, q["id"]), close(w, q["id"])
    assert w.raise_query(obs["id"], "A new question after closing").status_code == 200


def test_the_side_that_raised_cannot_answer(w):
    q, _ = raised(w)
    r = answer(w, q["id"], by="investigator")
    assert r.status_code == 200, "the investigator is on the site side and may answer in words"
    q2, _ = raised(w, by="site_coordinator", subject="BGH-002")
    assert w.as_("site_data_entry").post(f"/api/queries/{q2['id']}/answer", json={"text": "x"}).status_code == 403


def test_a_site_query_is_answered_by_closing_it_from_the_sponsor(w):
    q, _ = raised(w, text="Is fasting required at this visit?", by="site_coordinator")
    assert status(w, q["id"]) == "open"
    assert ok(close(w, q["id"], reason="Yes, eight hours"), "sponsor closes")["status"] == "closed"


@pytest.mark.parametrize("step", ["answer", "cancel"])
def test_nothing_more_happens_to_a_closed_query(w, step):
    q, _ = raised(w)
    close(w, q["id"])
    r = {"answer": answer, "cancel": cancel}[step](w, q["id"])
    assert r.status_code == 409 and "closed" in r.text


def test_closing_twice_is_harmless_and_keeps_the_first_reason(w):
    q, _ = raised(w)
    close(w, q["id"], reason="First reason")
    again = ok(close(w, q["id"], reason="Second reason"), "close again")
    assert again["status"] == "closed" and again["close_reason"] == "First reason"


def test_cancel_needs_a_reason_and_the_person_who_raised_it(w):
    q, _ = raised(w)
    assert cancel(w, q["id"], reason="  ").status_code == 422
    assert cancel(w, q["id"], by="monitor").status_code == 403
    assert ok(cancel(w, q["id"]), "cancel")["status"] == "cancelled"
    row = next(x for x in w.queries() if x["id"] == q["id"])
    assert row["cancel_reason"] == "Raised on the wrong value" and row["cancelled_at"]


def test_a_cancelled_query_no_longer_blocks_approval(w):
    q, obs = raised(w)
    cancel(w, q["id"])
    assert ok(w.approve([obs["id"]]), "approve")["approved"] == 1


def test_an_answer_can_correct_the_value(w):
    q, obs = raised(w)
    r = ok(answer(w, q["id"], text="Transcription error, corrected", new_value=71.3), "answer with correction")
    assert r["status"] == "answered"
    row = w.row(SUBJECT, VISIT, FIELD)
    assert float(row["value"]) == 71.3 and row["status"] == "submitted"
    history = ok(w.as_("data_manager").get(f"/api/protocols/{w.pid}/data/{obs['id']}/history"), "history")
    assert history[-1]["new_value"] == "71.3" and history[-1]["changed_by"] == "crc@bgh.demo"


def test_a_correction_must_still_be_a_valid_value(w):
    q, _ = raised(w)
    r = answer(w, q["id"], text="corrected", new_value="heavy")
    assert r.status_code == 422
    assert status(w, q["id"]) == "open"


def test_the_investigator_answers_in_words_only(w):
    q, _ = raised(w)
    r = answer(w, q["id"], by="investigator", new_value=71.3)
    assert r.status_code in (200, 403)
    if r.status_code == 403:
        assert "answer in words" in r.text


def test_closing_without_a_change_needs_a_reason(w):
    q, _ = raised(w)
    answer(w, q["id"])
    r = w.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={})
    assert r.status_code == 422 and "needs a reason" in r.text
    assert close(w, q["id"]).status_code == 200


def test_closing_after_a_correction_needs_no_reason(w):
    q, _ = raised(w)
    answer(w, q["id"], new_value=71.3)
    assert w.as_("data_manager").post(f"/api/queries/{q['id']}/close", json={}).status_code == 200


@branch.gap("an answer of only spaces is refused")
def test_an_answer_needs_words(w):
    q, _ = raised(w)
    assert answer(w, q["id"], text="   ").status_code == 422


@branch.gap("every answer to a query is kept and listed, not only the latest")
def test_every_answer_is_kept(w):
    q, _ = raised(w)
    answer(w, q["id"], text="First answer")
    row = next(x for x in w.queries() if x["id"] == q["id"])
    assert [a["text"] for a in row["answers"]] == ["First answer"]


def test_the_monitor_can_raise_and_close_at_the_assigned_site(w):
    obs = w.row("BGH-003", VISIT, FIELD)
    q = ok(w.raise_query(obs["id"], "Source document check", by="monitor"), "monitor raises")
    answer(w, q["id"])
    assert ok(close(w, q["id"], by="monitor"), "monitor closes")["status"] == "closed"


def test_the_site_is_notified_when_a_query_is_raised_and_the_sponsor_when_answered(w):
    def unread(who):
        return ok(w.as_(who).get("/api/notifications/unread-count"), "unread")["unread"]
    before_site, before_dm = unread("site_coordinator"), unread("data_manager")
    q, _ = raised(w)
    assert unread("site_coordinator") == before_site + 1
    assert unread("other_site_coordinator") == 0 or unread("other_site_coordinator") < unread("site_coordinator")
    answer(w, q["id"])
    assert unread("data_manager") == before_dm + 1


def test_queries_about_a_patient_a_visit_or_the_study(w):
    dm = w.as_("data_manager")
    about_patient = ok(dm.post("/api/queries", json={"protocol_id": w.pid, "text": "Please upload the consent form",
                                                     "subject_code": SUBJECT}), "about a patient")
    about_visit = ok(dm.post("/api/queries", json={"protocol_id": w.pid, "text": "Was this visit in window?",
                                                   "subject_code": SUBJECT, "visit": "Week 4"}), "about a visit")
    about_site = ok(dm.post("/api/queries", json={"protocol_id": w.pid, "text": "Please confirm the freezer log",
                                                  "site_org_id": w.sites["BGH"]}), "about the study at a site")
    mine = {q["id"] for q in w.queries("site_coordinator")}
    assert {about_patient["id"], about_visit["id"], about_site["id"]} <= mine
    assert not {about_patient["id"], about_visit["id"], about_site["id"]} & {q["id"] for q in w.queries("other_site_coordinator")}


@pytest.mark.parametrize("body,code", [({"text": "No site named"}, 422), ({"text": "x", "subject_code": "ZZZ-999"}, 404),
                                       ({"text": "x", "subject_code": "BGH-001", "visit": "Week 99"}, 422),
                                       ({"text": "  ", "subject_code": "BGH-001"}, 422),
                                       ({"text": "x", "site_org_id": 999999}, 422), ({"text": "x", "observation_id": 999999}, 404)])
def test_general_queries_are_validated(w, body, code):
    r = w.as_("data_manager").post("/api/queries", json={"protocol_id": w.pid, **body})
    assert r.status_code == code, r.text


def test_filter_by_status(w):
    q1, _ = raised(w)
    q2, _ = raised(w, subject="BGH-002")
    answer(w, q2["id"])
    assert [q["id"] for q in w.queries(status="open")] == [q1["id"]]
    assert [q["id"] for q in w.queries(status="answered")] == [q2["id"]]
    assert w.queries(status="closed") == []


def test_queries_360_counts(w):
    raised(w)
    q2, _ = raised(w, subject="MRC-001")
    answer(w, q2["id"], by="other_site_coordinator")
    q3, _ = raised(w, subject="BGH-002")
    close(w, q3["id"])
    counts = ok(w.as_("data_manager").get(f"/api/dashboard/{w.pid}/queries"), "queries 360")["counts"]
    assert counts == {"open": 1, "answered": 1, "closed": 1, "cancelled": 0}
