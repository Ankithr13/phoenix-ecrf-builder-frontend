# ruff: noqa: RUF001
"""Rules the text steps must obey for any input."""

import hashlib

import pytest
from ecrf_testkit import oracles
from hypothesis import assume, given
from hypothesis import strategies as st

from ecrf import ingest, schema, verify

from . import strategies as gen

pytestmark = [pytest.mark.unit, pytest.mark.property]


@given(gen.pdf_text)
def test_normalised_text_is_clean(text):
    out = ingest.normalise(text)
    assert out == out.strip()
    assert "\t" not in out and "  " not in out and "\n\n\n" not in out
    assert " \n" not in out and "\n " not in out
    for c in "’“”– •ﬁ":
        assert c not in out


@given(gen.pdf_text)
def test_normalising_never_adds_length(text):
    # The only substitution that grows is a ligature (one character to two).
    assert len(ingest.normalise(text)) <= len(text) + text.count("ﬁ") + text.count("ﬂ")


@given(gen.pdf_text)
def test_normalising_keeps_every_letter_and_digit(text):
    def letters(s):
        return [c for c in s.replace("ﬁ", "fi") if c.isalnum()]
    assert letters(ingest.normalise(text)) == letters(text)


@given(gen.pdf_text)
def test_normalising_twice_is_stable_unless_a_hyphen_ends_a_line(text):
    once = ingest.normalise(text)
    assume("-\n" not in once)
    assert ingest.normalise(once) == once


@given(st.text(max_size=300))
def test_text_hash_matches_sha256(text):
    assert ingest.text_hash(text) == hashlib.sha256(text.encode()).hexdigest()


@given(st.lists(gen.sentences, min_size=1, max_size=12), st.data())
def test_sections_always_tile_the_text(sentences, data):
    lines = []
    for i, s in enumerate(sentences, 1):
        if data.draw(st.booleans()):
            lines.append(f"{i}.{data.draw(st.integers(1, 9))} {s[:-1]}")
        lines.append(s)
    text = "\n".join(lines)
    out = ingest.split_sections(text, lambda _off: 1)
    assert "".join(s.text for s in out) == text
    assert out[0].start == 0 and out[-1].end == len(text)
    assert all(text[s.start:s.end] == s.text for s in out)
    assert [s.start for s in out] == sorted(s.start for s in out)


@given(st.lists(st.lists(st.one_of(st.none(), st.text(alphabet="ab \n|", max_size=8)), min_size=1, max_size=5),
                min_size=1, max_size=6))
def test_rendered_table_has_one_line_per_row_and_one_cell_per_column(rows):
    out = ingest.render_table(rows).split("\n")
    assert len(out) == len(rows)
    for line, row in zip(out, rows, strict=True):
        assert line.startswith("|") and line.endswith("|")
        if not any("|" in (c or "") for c in row):
            assert line.count("|") == len(row) + 1


@given(st.lists(gen.sentences, min_size=2, max_size=10, unique=True), st.data())
def test_any_sentence_of_the_text_is_found_exactly(sentences, data):
    text = "\n".join(sentences)
    quote = data.draw(st.sampled_from(sentences))
    verdict, score, offset = verify.locate(quote, text)
    assert (verdict, score) == ("exact", 100.0) and offset >= 0
    assert oracles.contains_verbatim(text, quote)


@given(st.lists(gen.sentences, min_size=2, max_size=10, unique=True), st.data())
def test_case_and_spacing_do_not_matter(sentences, data):
    text = "\n".join(sentences)
    quote = data.draw(st.sampled_from(sentences))
    mangled = quote.upper().replace(" ", data.draw(st.sampled_from(["  ", "\n", " \t "])))
    assert verify.locate(mangled, text)[0] == "exact"


@given(gen.quotes, st.text(alphabet="abcdefghij \n", max_size=300))
def test_locate_agrees_with_plain_containment(quote, text):
    verdict, score, _ = verify.locate(quote, text)
    assert 0.0 <= score <= 100.0
    assert (verdict == "exact") == oracles.contains_verbatim(text, quote) or not text.strip()


@given(gen.quotes, st.text(alphabet="abcdefghij \n", min_size=1, max_size=300), st.integers(0, 100))
def test_rejection_is_exactly_score_below_threshold(quote, text, threshold):
    from ecrf_testkit import builders

    from ecrf.ingest import Document
    f = verify.check_field(builders.field(source=builders.source(quote)), Document(text=text), threshold)
    assert (f.verdict == "rejected") == (f.match_score < threshold)
    assert (f.status == "rejected") == (f.verdict == "rejected")


@given(st.text(max_size=40), st.text(max_size=40))
def test_field_id_is_a_stable_sixteen_hex_digest(visit, name):
    fid = schema.make_field_id(visit, name)
    assert fid == schema.make_field_id(visit, name)
    assert len(fid) == 16 and set(fid) <= set("0123456789abcdef")
    assert fid == hashlib.sha256(f"{visit}\0{name}".encode()).hexdigest()[:16]


@given(st.text(alphabet="ab", min_size=1, max_size=6), st.text(alphabet="ab", min_size=1, max_size=6),
       st.text(alphabet="ab", min_size=1, max_size=6), st.text(alphabet="ab", min_size=1, max_size=6))
def test_different_visit_or_name_gives_a_different_id(v1, n1, v2, n2):
    assume((v1, n1) != (v2, n2))
    assert schema.make_field_id(v1, n1) != schema.make_field_id(v2, n2)


@given(st.from_regex(r"\[[Ss]ection [0-9.]{1,6}\] ?", fullmatch=True), gen.quotes)
def test_a_leading_section_label_is_always_removed(label, quote):
    assume(not quote.startswith(" "))
    assert verify.clean_quote(label + quote) == quote


@given(gen.quotes)
def test_a_quote_without_a_label_is_untouched(quote):
    assert verify.clean_quote(quote) == quote
