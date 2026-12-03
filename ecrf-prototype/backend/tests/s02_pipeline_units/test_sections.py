"""Section splitting and per-visit section selection."""

from itertools import pairwise

import pytest
from ecrf_testkit import builders, cases

from ecrf import ingest, sections
from ecrf.ingest import Document, Section

pytestmark = pytest.mark.unit

ROWS = cases.load(__file__, "headings.jsonl")


def _page(_offset):
    return 1


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "why"))
def test_heading_recognition(case):
    text = f"Front matter line\n{case['line']}\nBody text under the line."
    found = [s for s in ingest.split_sections(text, _page) if s.number]
    if case["is_heading"]:
        assert [(s.number, s.title) for s in found] == [(case["number"], case["title"])]
    else:
        assert found == []


def test_text_without_headings_is_one_document_section():
    out = ingest.split_sections("no headings here\nat all", _page)
    assert len(out) == 1 and out[0].title == "Document" and out[0].number == ""
    assert out[0].start == 0 and out[0].end == len("no headings here\nat all")


def test_front_matter_is_kept():
    text = "Title page\n1 Introduction\nbody"
    out = ingest.split_sections(text, _page)
    assert [s.title for s in out] == ["Front matter", "Introduction"]
    assert out[0].text == "Title page\n"


def test_heading_on_the_first_line_has_no_front_matter():
    out = ingest.split_sections("1 Introduction\nbody", _page)
    assert [s.title for s in out] == ["Introduction"]


@pytest.mark.parametrize("seed", range(20))
def test_sections_tile_the_text_exactly(seed):
    text = builders.protocol_text(seed)
    out = ingest.split_sections(text, _page)
    assert out[0].start == 0 and out[-1].end == len(text)
    for a, b in pairwise(out):
        assert a.end == b.start
    assert "".join(s.text for s in out) == text
    for s in out:
        assert text[s.start:s.end] == s.text


@pytest.mark.parametrize("seed", range(20))
def test_every_numbered_heading_is_found_in_order(seed):
    out = [s.number for s in ingest.split_sections(builders.protocol_text(seed), _page) if s.number]
    expected = [n for i in range(1, 7) for n in (str(i), f"{i}.1", f"{i}.2")]
    assert out == expected


def test_page_numbers_come_from_the_callback():
    text = "1 One\nbody\n2 Two\nbody"
    out = ingest.split_sections(text, lambda off: 1 if off < 10 else 7)
    assert [s.page_start for s in out] == [1, 7]


# ------------------------------------------------------------ selection

def _sec(number, title, text, start=0):
    return Section(number, title, 1, text, start, start + len(text))


def _doc(*secs):
    return Document(text="\n".join(s.text for s in secs), sections=list(secs))


def test_schedule_section_always_scores_highest():
    schedule = _sec("1.3", "Schedule of Activities", "table of visits")
    other = _sec("7", "Week 4 assessments", "Week 4 blood pressure weight ecg Week 4")
    assert sections.score_section(schedule, "Week 4") >= 100
    assert sections.score_section(schedule, "Week 4") > sections.score_section(other, "Week 4")


@pytest.mark.parametrize("phrase", ["schedule of activities", "Schedule of Events", "SCHEDULE OF ACTIVITIES"])
def test_schedule_words_in_body_start_count(phrase):
    s = _sec("2", "Overview", f"The {phrase} is shown below.")
    assert sections.score_section(s, "Day 1") >= 100


def test_schedule_words_deep_in_the_body_do_not_count():
    s = _sec("2", "Overview", "x" * 500 + " schedule of activities")
    assert sections.score_section(s, "Day 1") < 100


def test_visit_mentions_add_twenty_each_and_thirty_in_the_title():
    body = _sec("5", "Procedures", "Day 1 then again Day 1")
    titled = _sec("5", "Day 1 Procedures", "nothing else")
    assert sections.score_section(body, "Day 1") == 40
    assert sections.score_section(titled, "Day 1") == 30


def test_visit_matching_ignores_case_and_spacing():
    s = _sec("5", "Procedures", "at WEEK   12 the participant returns")
    assert sections.score_section(s, "Week 12") == 20


def test_unrelated_section_scores_zero():
    assert sections.score_section(_sec("9", "Publication Policy", "authorship rules"), "Week 4") == 0


def test_select_keeps_document_order_and_labels_sections():
    a = _sec("3", "Day 1", "Day 1 dosing", 0)
    b = _sec("7", "Other", "Day 1 Day 1 Day 1 weight", 100)
    out = sections.select(_doc(a, b), "Day 1")
    assert out.index("[Section 3] Day 1") < out.index("[Section 7] Other")


def test_select_leaves_out_sections_that_score_nothing():
    a = _sec("3", "Day 1", "Day 1 dosing", 0)
    z = _sec("9", "Publication Policy", "authorship", 50)
    assert "Publication" not in sections.select(_doc(a, z), "Day 1")


def test_select_falls_back_to_the_start_of_the_document():
    doc = _doc(_sec("9", "Publication Policy", "authorship " * 50))
    assert sections.select(doc, "Week 4", token_budget=10) == doc.text[:40]


def test_select_respects_the_budget_but_always_takes_one_section():
    big = _sec("1", "Schedule of Activities", "Day 1 " * 1000, 0)
    small = _sec("2", "Day 1", "Day 1 weight", 7000)
    out = sections.select(_doc(big, small), "Day 1", token_budget=100)
    assert "[Section 1]" in out and "[Section 2]" not in out


def test_unnumbered_section_is_not_labelled():
    s = _sec("", "Front matter", "Schedule of Activities Day 1")
    assert sections.select(_doc(s), "Day 1") == s.text
