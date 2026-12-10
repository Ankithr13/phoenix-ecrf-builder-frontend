"""The two cross-form checks from the client's feedback: a lab collection date
that does not match the visit date (XF-001), and an adverse event that starts
before the first treatment date (XF-002)."""

from ecrf.checks import builtin
from ecrf.checks.engine import Answer, Context, evaluate
from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm


def _f(name, type_, code=None) -> FieldDef:
    return FieldDef(name=name, type=type_, cdash=code, status="approved", field_id=name,
                    source=Source(section="1", quote="a quote long enough to pass"))


class _Check:
    def __init__(self, spec):
        self.code, self.type, self.logic, self.field_ids, self.message, self.severity = (
            spec.code, spec.type, spec.logic, spec.field_ids, spec.message, spec.severity)


def _draft(*forms: VisitForm) -> DraftECRF:
    return DraftECRF(protocol_id=1, protocol_hash="x", backend="mock", model="m", forms=list(forms))


def test_cross_form_checks_from_the_feedback():
    draft = _draft(
        VisitForm(visit="Day 1", fields=[_f("Visit date", "date", "SVSTDTC"), _f("Date of first dose", "date"),
                                         _f("Lab collection date", "date")]),
        VisitForm(visit="Adverse events", fields=[_f("AE start date", "date", "AESTDTC")]),
    )
    by_code = {c.code: c for c in builtin.specs(draft)}
    lab, ae = by_code["XF-001"], by_code["XF-002"]
    assert lab.logic["op"] == "same_day" and lab.form == "Day 1"
    assert ae.logic["op"] == "on_or_after" and ae.form is None

    ids = {f.name: f.field_id for form in draft.forms for f in form.fields}
    ctx = Context(answers={ids["Visit date"]: [Answer("2026-03-02")], ids["Lab collection date"]: [Answer("2026-03-03")],
                           ids["Date of first dose"]: [Answer("2026-03-02")], ids["AE start date"]: [Answer("2026-03-01")]})
    assert evaluate(_Check(lab), ctx) is not None and evaluate(_Check(ae), ctx) is not None
    ctx.answers[ids["Lab collection date"]] = [Answer("2026-03-02")]
    ctx.answers[ids["AE start date"]] = [Answer("2026-03-05")]
    assert evaluate(_Check(lab), ctx) is None and evaluate(_Check(ae), ctx) is None


def test_no_first_dose_field_means_no_ae_check():
    draft = _draft(VisitForm(visit="Day 1", fields=[_f("Visit date", "date", "SVSTDTC")]),
                   VisitForm(visit="Adverse events", fields=[_f("AE start date", "date", "AESTDTC")]))
    assert "XF-002" not in {c.code for c in builtin.specs(draft)}


def test_a_lab_date_that_is_not_a_date_field_is_left_alone():
    draft = _draft(VisitForm(visit="Day 1", fields=[_f("Visit date", "date", "SVSTDTC"),
                                                    _f("Lab collection date", "text")]))
    assert "XF-001" not in {c.code for c in builtin.specs(draft)}
