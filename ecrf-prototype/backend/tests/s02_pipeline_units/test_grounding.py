"""The grounding check: a quote is found in the protocol or the field goes."""

import pytest
from ecrf_testkit import builders, cases

from ecrf import verify
from ecrf.ingest import Document

pytestmark = pytest.mark.unit

ROWS = cases.load(__file__, "quotes.jsonl")
GEN = cases.generator(__file__)
TEXTS = {seed: GEN.protocol(seed) for seed in range(8)}


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "kind"))
def test_locate(case):
    quote = verify.clean_quote(case["quote"])
    verdict, score, offset = verify.locate(quote, TEXTS[case["seed"]])
    assert 0 <= score <= 100
    if case["exact"]:
        assert verdict == "exact" and score == 100 and offset >= 0
    else:
        assert verdict == "approximate"
        assert score >= case["score_at_least"] - 0.05
    if case["kind"] == "fabricated":
        assert score < 90, "an invented sentence must not clear the default threshold"
    if case["kind"] in ("typo_1", "typo_3"):
        assert score < 100
    if case["kind"] == "labelled":
        # The label is ours, not the protocol's: left in, the quote no longer matches word for word.
        assert verify.locate(case["quote"], TEXTS[case["seed"]])[0] == "approximate"


@pytest.mark.parametrize("case", [r for r in ROWS if r["kind"] in ("fabricated", "verbatim", "typo_3")][::4],
                         ids=lambda c: c["kind"])
def test_check_field_decides_on_the_rounded_score(case):
    doc = Document(text=TEXTS[case["seed"]])
    for threshold in (0, 50, 80, 90, 95, 100):
        f = verify.check_field(builders.field(source=builders.source(case["quote"])), doc, threshold)
        assert f.match_score == round(f.match_score, 1)
        assert (f.verdict == "rejected") == (f.match_score < threshold)
        assert (f.status == "rejected") == (f.verdict == "rejected")


@pytest.mark.parametrize("label", ["[Section 7.3] ", "[section 1]", "  [SECTION 2.1.4]   ", "[Section] ",
                                   "[Section 7.3 Blood Pressure] "])
def test_clean_quote_removes_one_leading_label(label):
    assert verify.clean_quote(label + "the quoted words") == "the quoted words"


@pytest.mark.parametrize("quote", ["no label here", "mid [Section 7] label stays", "[Table 3] is not a section label",
                                   "[Section 7] first [Section 8] second"])
def test_clean_quote_leaves_everything_else(quote):
    out = verify.clean_quote(quote)
    if quote.startswith("[Section 7] first"):
        assert out == "first [Section 8] second"
    else:
        assert out == quote


def test_clean_quote_keeps_a_title_that_follows_the_label():
    # Only the bracketed label is ours; words after it may be protocol text.
    assert verify.clean_quote("[Section 7.3] Blood Pressure the quoted words") == "Blood Pressure the quoted words"


def test_empty_text_rejects():
    verdict, score, offset = verify.locate("any quote of sufficient length", "")
    assert score == 0.0 and offset in (-1, 0)
    assert verdict in ("rejected", "approximate")


def test_offset_points_at_the_match():
    text = TEXTS[0]
    sentence = GEN.SENTENCES[3]
    _, _, offset = verify.locate(sentence, text)
    normalised = " ".join(text.split()).lower()
    assert normalised[offset:offset + len(sentence)] == sentence.lower()


def test_foundation_fields_are_not_checked():
    f = builders.field(origin="foundation", source=builders.source("this quote is nowhere in the document"))
    out = verify.check_field(f, Document(text="unrelated"), 90)
    assert out.verdict == "unchecked" and out.status == "draft" and out.match_score is None


def test_a_model_cannot_claim_the_exemption_by_quoting_the_foundation_text():
    f = builders.field(source=builders.source("Standard foundation field requested by sponsor"))
    out = verify.check_field(f, Document(text=TEXTS[0]), 90)
    assert out.verdict == "rejected"


@pytest.mark.parametrize("issue,status", [("none", "draft"), ("missing", "flagged"), ("conflicting", "flagged"),
                                          ("ambiguous", "flagged"), ("unsupported", "flagged")])
def test_a_grounded_field_with_an_issue_is_flagged(issue, status):
    f = builders.field(source=builders.source(GEN.SENTENCES[0]), issue=issue)
    assert verify.check_field(f, Document(text=TEXTS[0]), 90).status == status


def test_rejection_wins_over_an_issue():
    f = builders.field(source=builders.source(GEN.FABRICATED[0]), issue="missing")
    assert verify.check_field(f, Document(text=TEXTS[0]), 90).status == "rejected"


def test_filter_fields_logs_every_rejection():
    doc = Document(text=TEXTS[1])
    good = [builders.field(f"Good {i}", source=builders.source(s)) for i, s in enumerate(GEN.SENTENCES[:5])]
    bad = [builders.field(f"Bad {i}", source=builders.source(s, section="9.9")) for i, s in enumerate(GEN.FABRICATED)]
    kept, rejected = verify.filter_fields("Week 4", [*good, *bad], doc, 90)
    assert [f.name for f in kept] == [f.name for f in good]
    assert [r.name for r in rejected] == [f.name for f in bad]
    for r, f in zip(rejected, bad, strict=True):
        assert r.visit == "Week 4" and r.quote == f.source.quote and r.section == "9.9"
        assert r.score < 90 and r.reason == "quote not found in protocol text"


def test_filter_fields_keeps_order_and_handles_nothing():
    assert verify.filter_fields("V", [], Document(text="x"), 90) == ([], [])


@pytest.mark.parametrize("threshold", [0, 60, 90, 100])
def test_kept_plus_rejected_is_everything(threshold):
    doc = Document(text=TEXTS[2])
    quotes = [*GEN.SENTENCES, *GEN.FABRICATED, GEN.SENTENCES[0][:30] + " and something else entirely"]
    fields = [builders.field(f"F{i}", source=builders.source(q)) for i, q in enumerate(quotes)]
    kept, rejected = verify.filter_fields("V", fields, doc, threshold)
    assert len(kept) + len(rejected) == len(quotes)
    assert all(f.match_score >= threshold for f in kept)
    assert all(r.score < threshold for r in rejected)
