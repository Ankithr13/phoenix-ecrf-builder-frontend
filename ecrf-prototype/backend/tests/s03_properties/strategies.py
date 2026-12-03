"""Input generators shared by the property tests."""

from ecrf_testkit import libs

libs.need("hypothesis")

from hypothesis import strategies as st  # noqa: E402

from ecrf.schema import FieldDef, Source, VisitForm  # noqa: E402

FIELD_TYPES = ("integer", "decimal", "text", "date", "choice", "boolean")

# Text as it comes out of a PDF: words, line breaks, typographic characters.
pdf_text = st.text(
    alphabet=st.sampled_from([*"abcdefghij XYZ0123456789.,;:-\n\t", "\u2019", "\u201c", "\u201d", "\u2013", "\u00a0",
                              "\u2022", "\ufb01"]),
    max_size=200)
words = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=2, max_size=10)
sentences = st.lists(words, min_size=5, max_size=14).map(lambda ws: " ".join(ws).capitalize() + ".")
names = st.text(alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters=" -/()%"),
                min_size=1, max_size=40).filter(lambda s: s.strip())
quotes = st.text(alphabet="abcdefghijklmnopqrstuvwxyz ", min_size=20, max_size=120)
sources = st.builds(Source, section=st.from_regex(r"[1-9](\.[1-9]){0,2}", fullmatch=True), quote=quotes)

finite = st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6)
positive = st.floats(allow_nan=False, allow_infinity=False, min_value=0.1, max_value=1e4)
weights_kg = st.decimals(min_value=2, max_value=300, places=1).map(float)
heights_cm = st.decimals(min_value=50, max_value=250, places=1).map(float)
pressures = st.integers(min_value=30, max_value=260)
qt_ms = st.integers(min_value=200, max_value=700)
heart_rates = st.integers(min_value=30, max_value=220)
creatinine = st.decimals(min_value="0.2", max_value="15", places=2).map(float)
birth_years = st.integers(min_value=1930, max_value=2008)


@st.composite
def ranges(draw):
    lo = draw(st.integers(min_value=-100, max_value=1000))
    return lo, lo + draw(st.integers(min_value=1, max_value=1000))


@st.composite
def field_defs(draw, types=FIELD_TYPES):
    kind = draw(st.sampled_from(types))
    kw = {"name": draw(names), "type": kind, "required": draw(st.booleans()),
          "repeats": draw(st.integers(min_value=1, max_value=4)), "source": draw(sources)}
    if kind in ("integer", "decimal"):
        if draw(st.booleans()):
            kw["min"], kw["max"] = draw(ranges())
        kw["unit"] = draw(st.one_of(st.none(), st.sampled_from(["kg", "cm", "mmHg", "mg/dL", "%", "ms", "bpm"])))
    if kind == "choice":
        kw["choices"] = draw(st.lists(words, min_size=2, max_size=6, unique=True))
    return FieldDef(**kw)


@st.composite
def visit_forms(draw):
    fields = draw(st.lists(field_defs(), min_size=1, max_size=8, unique_by=lambda f: f.name))
    return VisitForm(visit=draw(st.sampled_from(["Screening", "Day 1", "Week 4", "Week 12"])), fields=fields)
