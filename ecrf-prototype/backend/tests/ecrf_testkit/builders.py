"""Synthetic forms and protocol text, with no database.

Unit tests need FieldDef, VisitForm and DraftECRF objects and protocol-like
text to search. These builders make them deterministically from a seed, so
a failing case can be reproduced from its seed alone. No patient data is
involved anywhere: everything here is invented.
"""

import random
import string

from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm

QUOTE = "Vital signs will be measured after five minutes of rest in the seated position."

# name, type, unit, min, max, cdash
VITALS = [
    ("Systolic Blood Pressure", "integer", "mmHg", 60, 250, "SYSBP"),
    ("Diastolic Blood Pressure", "integer", "mmHg", 30, 150, "DIABP"),
    ("Heart Rate", "integer", "beats/min", 30, 220, "PULSE"),
    ("Weight", "decimal", "kg", 2, 300, "WEIGHT"),
    ("Height", "decimal", "cm", 50, 250, "HEIGHT"),
    ("Temperature", "decimal", "C", 30, 43, "TEMP"),
    ("Respiratory Rate", "integer", "breaths/min", 4, 60, "RESP"),
    ("Oxygen Saturation", "integer", "%", 50, 100, "OXYSAT"),
]
LABS = [
    ("Haemoglobin", "decimal", "g/dL", 3, 25, "HGB"),
    ("Serum Creatinine", "decimal", "mg/dL", 0.1, 20, "CREAT"),
    ("Fasting Plasma Glucose", "decimal", "mmol/L", 1.1, 44.4, "GLUC"),
    ("HbA1c", "decimal", "%", 3, 20, "HBA1C"),
    ("ALT", "integer", "U/L", 0, 5000, "ALT"),
    ("Platelets", "integer", "10^9/L", 1, 2000, "PLAT"),
]
VISIT_NAMES = ["Screening", "Baseline", "Day 1", "Week 2", "Week 4", "Week 8", "Week 12", "Week 24",
               "End of Treatment", "Follow-up", "Early Termination"]


def source(quote: str = QUOTE, section: str = "7.1") -> Source:
    return Source(section=section, quote=quote)


def field(name: str = "Systolic Blood Pressure", type: str = "integer", **kw) -> FieldDef:
    """One field. Anything FieldDef accepts can be overridden."""
    kw.setdefault("source", source())
    return FieldDef(name=name, type=type, **kw)


def number(name: str = "Weight", lo: float | None = 2, hi: float | None = 300, unit: str | None = "kg",
           type: str = "decimal", **kw) -> FieldDef:
    return field(name, type, min=lo, max=hi, unit=unit, **kw)


def choice(name: str = "Position", choices: tuple[str, ...] = ("Seated", "Supine"), **kw) -> FieldDef:
    return field(name, "choice", choices=list(choices), **kw)


def date(name: str = "Assessment Date", **kw) -> FieldDef:
    return field(name, "date", **kw)


def text(name: str = "Comments", **kw) -> FieldDef:
    return field(name, "text", **kw)


def boolean(name: str = "Fasting", **kw) -> FieldDef:
    return field(name, "boolean", **kw)


def from_row(row: tuple, **kw) -> FieldDef:
    name, type_, unit, lo, hi, cdash = row
    return field(name, type_, unit=unit, min=lo, max=hi, cdash=cdash, **kw)


def vitals(**kw) -> list[FieldDef]:
    return [from_row(r, **kw) for r in VITALS]


def labs(**kw) -> list[FieldDef]:
    return [from_row(r, **kw) for r in LABS]


def visit(name: str = "Screening", fields: list[FieldDef] | None = None, form: str = "Assessments") -> VisitForm:
    return VisitForm(visit=name, form=form, fields=fields if fields is not None else vitals())


def draft(forms: list[VisitForm] | None = None, protocol_id: int = 1, **kw) -> DraftECRF:
    kw.setdefault("protocol_hash", "0" * 64)
    kw.setdefault("backend", "test")
    kw.setdefault("model", "none")
    return DraftECRF(protocol_id=protocol_id, forms=forms if forms is not None else [visit()], **kw)


def random_field(rng: random.Random, index: int = 0) -> FieldDef:
    kind = rng.choice(["integer", "decimal", "text", "date", "choice", "boolean"])
    name = f"{rng.choice(['Lab', 'Vital', 'Exam', 'Score', 'Sample'])} {index:03d} {kind}"
    kw: dict = {"required": rng.random() < 0.7, "repeats": rng.choice([1, 1, 1, 2, 3])}
    if kind in ("integer", "decimal"):
        lo = rng.randint(0, 50)
        hi = lo + rng.randint(1, 200)
        if rng.random() < 0.8:
            kw.update(min=lo, max=hi)
        if rng.random() < 0.6:
            kw["unit"] = rng.choice(["mg/dL", "mmHg", "kg", "cm", "%", "U/L", "ms"])
    if kind == "choice":
        kw["choices"] = [f"Option {c}" for c in string.ascii_uppercase[: rng.randint(2, 6)]]
    return field(name, kind, **kw)


def random_draft(seed: int, visits: int = 4, fields_per_visit: int = 8) -> DraftECRF:
    """A structurally valid form with no meaning. Same seed, same form."""
    rng = random.Random(seed)
    names = rng.sample(VISIT_NAMES, k=min(visits, len(VISIT_NAMES)))
    n = 0
    forms = []
    for v in names:
        fs = []
        for _ in range(fields_per_visit):
            fs.append(random_field(rng, n))
            n += 1
        forms.append(visit(v, fs))
    return draft(forms)


# ---------------------------------------------------------- protocol text

SENTENCES = [
    "Blood pressure will be measured in triplicate after the participant has rested for five minutes.",
    "Body weight will be recorded in kilograms to one decimal place at every scheduled visit.",
    "Height will be measured in centimetres at Screening only, without shoes.",
    "A 12-lead electrocardiogram will be obtained in the supine position before dosing.",
    "Fasting plasma glucose will be drawn after an overnight fast of at least eight hours.",
    "HbA1c will be analysed by the central laboratory at Screening and at Week 12.",
    "Adverse events will be collected from the time of informed consent until the final visit.",
    "Concomitant medications taken within thirty days before Screening will be recorded.",
    "Serum creatinine will be used to estimate the glomerular filtration rate.",
    "Participants who discontinue early will complete the Early Termination assessments.",
    "The investigator will assess the severity of each adverse event as mild, moderate or severe.",
    "Heart rate will be recorded in beats per minute after the blood pressure readings.",
]


def protocol_text(seed: int = 0, sections: int = 6, sentences_per_section: int = 4) -> str:
    """Numbered sections of plausible sentences. Deterministic."""
    rng = random.Random(seed)
    parts = [f"Protocol SYN-{seed:04d}: A Synthetic Study\n"]
    for i in range(1, sections + 1):
        parts.append(f"{i}. Section {i} Heading")
        for j in range(1, 3):
            parts.append(f"{i}.{j} Subsection {i}.{j}")
            parts.append(" ".join(rng.choice(SENTENCES) for _ in range(sentences_per_section)))
    return "\n".join(parts) + "\n"


def typo(s: str, rng: random.Random, edits: int = 1) -> str:
    """Change `edits` letters, keeping the length. For near-miss quotes."""
    chars = list(s)
    spots = [i for i, c in enumerate(chars) if c.isalpha()]
    for i in rng.sample(spots, k=min(edits, len(spots))):
        chars[i] = rng.choice([c for c in string.ascii_lowercase if c != chars[i].lower()])
    return "".join(chars)
