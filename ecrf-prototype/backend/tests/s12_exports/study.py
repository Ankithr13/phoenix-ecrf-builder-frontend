"""A small synthetic study, built the same way every time, for the golden exports."""

import random

from ecrf_testkit import builders as b

from ecrf import export

STUDY_NAME, STUDY_OID, CREATED = "SYN-0012 Synthetic Export Study", "S.SYN_0012", "2026-01-01T00:00:00"
VISITS = ["Screening", "Day 1", "Week 4", "Week 12"]


def draft():
    def vitals():
        return [
            b.date("Visit date", cdash="SVSTDTC", origin="foundation", allow_not_done=True),
            b.number("Systolic Blood Pressure", 60, 250, "mmHg", type="integer", repeats=3, cdash="SYSBP", domain="VS"),
            b.number("Diastolic Blood Pressure", 30, 150, "mmHg", type="integer", repeats=3, cdash="DIABP", domain="VS"),
            b.number("Heart Rate", 30, 220, "beats/min", type="integer", cdash="PULSE", domain="VS"),
            b.number("Weight", 2, 300, "kg", cdash="WEIGHT", domain="VS"),
            b.choice("Position", ("Seated", "Supine", "Standing"), cdash="VSPOS", domain="VS"),
        ]
    labs = [b.number("Fasting Plasma Glucose", 1.1, 44.4, "mmol/L", cdash="GLUC", domain="LB"),
            b.number("HbA1c", 3, 20, "%", cdash="HBA1C", domain="LB"),
            b.number("Serum Creatinine", 0.1, 20, "mg/dL", cdash="CREAT", domain="LB", required=False)]
    ecg = [b.boolean("ECG Performed"), b.choice("ECG Result", ("Normal", "Abnormal NCS", "Abnormal CS"), cdash="EGINTPR",
                                                 domain="EG", allow_not_done=True),
           b.number("QTcF Interval", 250, 700, "ms", type="integer", cdash="QTCF", domain="EG")]
    ae = [b.text("Adverse Event Term", cdash="AETERM", domain="AE", required=False),
          b.choice("AE Severity", ("Mild", "Moderate", "Severe"), cdash="AESEV", domain="AE", required=False)]
    dropped = b.number("Rejected Field", 0, 1, "mg", status="rejected")
    return b.draft([
        b.visit("Screening", [*vitals(), *labs, *ecg, dropped]),
        b.visit("Day 1", [*vitals(), *ae]),
        b.visit("Week 4", [*vitals(), labs[0].model_copy(deep=True), labs[1].model_copy(deep=True), *[x.model_copy(deep=True) for x in ae]]),
        b.visit("Week 12", [*vitals(), *[x.model_copy(deep=True) for x in labs], *[x.model_copy(deep=True) for x in ecg]]),
    ], version=3)


def values(subjects_per_site: int = 18) -> list[export.Value]:
    rng = random.Random(1200)
    d = draft()
    out = []
    for site in ("BGH", "MRC"):
        for n in range(1, subjects_per_site + 1):
            subject = f"{site}-{n:03d}"
            last = rng.choice([1, 2, 3, 4, 4, 4])          # some stop early
            for form in d.forms[:last]:
                for f in form.fields:
                    if f.status == "rejected":
                        continue
                    if not f.required and rng.random() < 0.7:
                        continue
                    for repeat in range(1, f.repeats + 1):
                        kw = {"subject": subject, "site": site, "visit": form.visit, "field_name": f.name, "repeat": repeat}
                        if f.allow_not_done and rng.random() < 0.15:
                            out.append(export.Value(**kw, completion="not_done", reason="Not performed at this visit"))
                        elif f.type == "integer":
                            out.append(export.Value(**kw, num=float(rng.randint(int(f.min) + 20, int(f.min) + 80))))
                        elif f.type == "decimal":
                            out.append(export.Value(**kw, num=round(rng.uniform(f.min + 1, f.min + 60), 1)))
                        elif f.type == "choice":
                            out.append(export.Value(**kw, text=rng.choice(f.choices)))
                        elif f.type == "boolean":
                            out.append(export.Value(**kw, text=rng.choice(["true", "false"])))
                        elif f.type == "date":
                            out.append(export.Value(**kw, text=f"2026-0{d.forms.index(form) + 1}-{rng.randint(10, 28)}"))
                        else:
                            out.append(export.Value(**kw, text=rng.choice(["Headache", "Nausea", "Dizziness", "Fatigue"])))
    return out
