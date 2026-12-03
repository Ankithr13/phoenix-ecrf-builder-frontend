# ruff: noqa: RUF001
"""Writes the case tables in cases/.

    python tests/s02_pipeline_units/make_cases.py

Expected values are produced here, by code that does not import `ecrf`, so
the tables are an independent statement of what the pipeline should do.
The output is deterministic; test_case_tables.py fails if a checked-in
table differs from what this script produces.
"""

import hashlib
import json
import random
import re
import string
from pathlib import Path

import yaml

HERE = Path(__file__).parent
CASES = HERE / "cases"
LIBRARY = HERE.parents[1] / "data" / "cdash_library.yaml"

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
    "Oxygen saturation will be measured by pulse oximetry while breathing room air.",
    "Body temperature will be taken orally and recorded in degrees Celsius.",
    "A urine pregnancy test will be performed for women of childbearing potential.",
    "The QT interval will be corrected for heart rate using the Fridericia formula.",
]
FABRICATED = [
    "Bone marrow biopsies are mandatory at each monthly follow-up appointment.",
    "Participants must wear the telemetry vest continuously for ninety days.",
    "Cerebrospinal fluid will be sampled twice weekly by lumbar puncture.",
    "Grip strength is measured with a calibrated hydraulic dynamometer.",
    "Retinal photographs are graded by two masked ophthalmologists.",
    "Stool samples are frozen within one hour of collection for sequencing.",
]


def write(name: str, rows: list[dict]) -> None:
    CASES.mkdir(exist_ok=True)
    with open(CASES / name, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


# ------------------------------------------------------------ normalise

SUBS = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-",
        "−": "-", " ": " ", "•": "-", "ﬁ": "fi", "ﬂ": "fl"}


def expected_normalise(text: str) -> str:
    """Written as a character scanner rather than as regular expressions,
    so it shares nothing with ingest.normalise but the specification."""
    text = "".join(SUBS.get(c, c) for c in text)
    # A hyphen at a line end between two word characters joins the word.
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if (c == "-" and 0 < i < len(text) - 2 and text[i + 1] == "\n" and _word(text[i - 1]) and _word(text[i + 2])):
            i += 2
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    # Runs of spaces and tabs become one space.
    out = []
    for c in text:
        if c in " \t":
            if out and out[-1] == " ":
                continue
            out.append(" ")
        else:
            out.append(c)
    text = "".join(out)
    # No spaces around a line break; at most one blank line.
    lines = [ln.strip(" ") for ln in text.split("\n")]
    kept: list[str] = []
    blank = 0
    for ln in lines:
        if ln == "":
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        kept.append(ln)
    return _strip("\n".join(kept))


def _word(c: str) -> bool:
    return c.isalnum() or c == "_"


def _strip(s: str) -> str:
    return s.strip()


def normalise_cases() -> list[dict]:
    rng = random.Random(202)
    rows = []
    fixed = [
        "plain text", "  leading and trailing  ", "two  spaces", "tab\tseparated", "line \n break",
        "hyphen-\nated word", "not hyphen -\n ated", "a\n\n\n\nb", "“quoted”", "it’s",
        "5–10 mg", "minus − 5", "non breaking", "• bullet", "ﬁnal ﬂow",
        "", "   ", "\n\n", "end-\n", "-\nstart", "co-\noperate-\nfully", "x - \ny", "a \t b",
        "ratio 1-\n2", "A—B–C", "trailing  \n  leading", "one\ntwo\n\nthree\n\n\nfour",
    ]
    for s in fixed:
        rows.append({"input": s, "expected": expected_normalise(s)})
    pieces = ["blood", "pressure", "-\n", "\n", "\n\n\n", "  ", "\t", "–", "“", "”", "’",
              " ", "mmHg", "5", "10", " ", " ", "week", "ﬁve", "•", "-", "kg", ".", ","]
    for _ in range(270):
        s = "".join(rng.choice(pieces) for _ in range(rng.randint(2, 14)))
        rows.append({"input": s, "expected": expected_normalise(s)})
    return rows


# --------------------------------------------------------------- quotes

def protocol(seed: int) -> str:
    rng = random.Random(seed)
    order = SENTENCES[:]
    rng.shuffle(order)
    parts = []
    for i, s in enumerate(order, 1):
        parts.append(f"{i}. Section {i}\n{s}")
    return "\n".join(parts)


def squash(s: str) -> str:
    return " ".join(s.lower().split())


def typo(s: str, rng: random.Random, edits: int) -> str:
    chars = list(s)
    spots = [i for i, c in enumerate(chars) if c.isalpha()]
    for i in rng.sample(spots, edits):
        chars[i] = rng.choice([c for c in string.ascii_lowercase if c != chars[i].lower()])
    return "".join(chars)


def quote_cases() -> list[dict]:
    rng = random.Random(303)
    rows = []
    for seed in range(8):
        text = protocol(seed)
        for n, s in enumerate(SENTENCES):
            variants = {
                "verbatim": s,
                "upper": s.upper(),
                "extra_spaces": s.replace(" ", "  "),
                "line_breaks": s.replace(" ", "\n", 3),
                "fragment": s[5:45],
                "labelled": f"[Section 7.{n}] {s}",
                "typo_1": typo(s, rng, 1),
                "typo_3": typo(s, rng, 3),
            }
            for kind, quote in variants.items():
                edits = {"typo_1": 1, "typo_3": 3}.get(kind, 0)
                stripped = re.sub(r"^\s*\[section[^\]]*\]\s*", "", quote, flags=re.IGNORECASE)
                exact = squash(stripped) in squash(text)
                # A substitution costs at most two indel operations out of 2n.
                floor = 100.0 if edits == 0 else round(100 * (1 - edits / len(squash(s))), 1)
                rows.append({"seed": seed, "kind": kind, "quote": quote, "exact": exact, "score_at_least": floor})
        for s in FABRICATED:
            rows.append({"seed": seed, "kind": "fabricated", "quote": s, "exact": False, "score_at_least": 0.0})
    return rows


# -------------------------------------------------------------- headings

def heading_cases() -> list[dict]:
    rng = random.Random(404)
    titles = ["Introduction", "Study Objectives", "Blood Pressure Measurement", "Schedule of Activities",
              "Statistical Considerations", "Adverse Events", "Inclusion Criteria", "ECG", "Vital Signs",
              "Laboratory Assessments", "Informed Consent Process", "Data Handling and Record Keeping"]
    rows = []

    def add(line: str, number: str | None, title: str | None, why: str) -> None:
        rows.append({"line": line, "is_heading": number is not None, "number": number, "title": title, "why": why})

    for _ in range(120):
        depth = rng.randint(1, 4)
        number = ".".join(str(rng.randint(1, 12)) for _ in range(depth))
        title = rng.choice(titles)
        style = rng.choice(["plain", "dot", "Section", "SECTION"])
        if style == "plain":
            add(f"{number} {title}", number, title, "number then title")
        elif style == "dot":
            add(f"{number}. {title}", number, title, "number with a full stop")
        else:
            add(f"{style} {number} {title}", number, title, f"prefixed with {style}")
    for _ in range(40):
        number = ".".join(str(rng.randint(1, 9)) for _ in range(5))
        add(f"{number} {rng.choice(titles)}", None, None, "five levels deep is not a heading")
    for _ in range(40):
        number = str(rng.randint(1, 12))
        add(f"{number} {rng.choice(titles).lower()}", None, None, "title starts in lower case")
    for t in titles:
        add(t, None, None, "no number")
        add(f"  {rng.randint(1, 9)} {t}", None, None, "indented")
        add(f"{rng.randint(1, 9)}{t}", None, None, "no space after the number")
        add(f"{rng.randint(1, 9)} Ab", None, None, "title shorter than three characters")
        add(f"{rng.randint(1, 9)} {'A' + 'b' * 95}", None, None, "title longer than ninety characters")
        add(f"section {rng.randint(1, 9)} {t}", None, None, "lower-case prefix")
    return rows


# ----------------------------------------------------------------- cdash

def cdash_cases() -> list[dict]:
    with open(LIBRARY, encoding="utf-8") as f:
        domains = yaml.safe_load(f)["domains"]
    owners: dict[str, list[tuple[str, str | None, str]]] = {}
    for dom, d in domains.items():
        for entry in d["fields"]:
            for name in [entry["name"], *entry.get("aliases", [])]:
                owners.setdefault(str(name).lower(), []).append((dom, entry.get("cdash"), entry["name"]))
    rows = []
    for key in sorted(owners):
        targets = {(dom, code) for dom, code, _ in owners[key]}
        if len(targets) != 1:
            continue  # a name two entries share is listed in the test, not here
        dom, code = next(iter(targets))
        for variant, text in (("as_written", key), ("upper", key.upper()), ("padded", f"  {key}  "),
                              ("title", key.title())):
            if text.strip().lower() != key:
                continue
            rows.append({"name": text, "variant": variant, "domain": dom, "cdash": code})
    return rows


# ------------------------------------------------------------- field ids

def field_id_cases() -> list[dict]:
    rng = random.Random(505)
    visits = ["Screening", "Day 1", "Week 4", "Week 12", "Early Termination", "Foundation", "Visit 2 (Day 8)",
              "Follow-up", "End of Treatment", "Cycle 1 Day 1", "", "Wk 24 ± 3 days"]
    names = ["Systolic Blood Pressure", "Weight", "HbA1c", "QTcF Interval", "Visit date", "AE Severity", "Sex",
             "Fasting Plasma Glucose", "Temp (°C)", "naïve T-cell count", "", "A" * 200, "x\ty", "x y"]
    rows = []
    for v in visits:
        for n in names:
            digest = hashlib.sha256(v.encode("utf-8") + b"\x00" + n.encode("utf-8")).hexdigest()[:16]
            rows.append({"visit": v, "name": n, "field_id": digest})
    for _ in range(200):
        v = "".join(rng.choice(string.ascii_letters + " 0123456789") for _ in range(rng.randint(1, 20)))
        n = "".join(rng.choice(string.ascii_letters + " -/%()") for _ in range(rng.randint(1, 40)))
        digest = hashlib.sha256(v.encode("utf-8") + b"\x00" + n.encode("utf-8")).hexdigest()[:16]
        rows.append({"visit": v, "name": n, "field_id": digest})
    return rows


TABLES = {
    "normalise.jsonl": normalise_cases,
    "quotes.jsonl": quote_cases,
    "headings.jsonl": heading_cases,
    "cdash_names.jsonl": cdash_cases,
    "field_ids.jsonl": field_id_cases,
}


def main() -> None:
    for name, make in TABLES.items():
        rows = make()
        write(name, rows)
        print(f"{name}: {len(rows)} cases")


if __name__ == "__main__":
    main()
