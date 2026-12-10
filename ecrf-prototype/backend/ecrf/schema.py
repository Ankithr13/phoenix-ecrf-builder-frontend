"""The output contract.

One definition. It produces the JSON schema sent to the model AND the
validation the API applies, so the two cannot drift apart.
"""

import hashlib
from typing import Literal

from pydantic import BaseModel, Field, model_validator

FieldType = Literal["integer", "decimal", "text", "date", "choice", "boolean"]
Issue = Literal["none", "missing", "conflicting", "ambiguous", "unsupported"]
Status = Literal["draft", "approved", "flagged", "rejected"]
Verdict = Literal["exact", "approximate", "rejected", "unchecked"]


def make_field_id(visit: str, name: str) -> str:
    """Deterministic, so extracting again keeps the id, and with it the
    comments, for a field that comes back under the same visit and name."""
    return hashlib.sha256(f"{visit}\0{name}".encode()).hexdigest()[:16]


class Source(BaseModel):
    """Where a generated field came from. Verified in stage 3."""

    section: str = Field(description="Protocol section number, e.g. '7.3.2'")
    quote: str = Field(
        min_length=20,
        description=(
            "Verbatim fragment from the protocol, at least 20 characters. "
            "It will be searched for in the protocol text; if not found the "
            "field is discarded."
        ),
    )


class ShowIf(BaseModel):
    """Progressive display: the field is shown, and required, only while
    another field on the form, at this visit or another, has this answer.
    Booleans compare as the words Yes and No, which is how they are stored."""

    field_id: str
    equals: str


class FieldDef(BaseModel):
    """One box on one form."""

    name: str
    type: FieldType
    required: bool = True
    unit: str | None = None
    repeats: int = 1
    choices: list[str] | None = None
    min: float | None = None
    max: float | None = None
    source: Source
    issue: Issue = "none"
    issue_note: str | None = None

    # Filled by the pipeline, never by the model.
    status: Status = "draft"
    verdict: Verdict = "unchecked"
    match_score: float | None = None
    cdash: str | None = None
    domain: str | None = None
    # Attributes the CDASH library filled in because the protocol was
    # silent: any of "unit", "min", "max", "choices". A suggestion, never a
    # fact about the protocol; the field stays flagged until a person
    # approves it.
    suggested: list[str] = []
    # Where they came from, weakest source wins: "protocol" when code found
    # them stated in the protocol text, "library" when the CDASH library
    # supplied them, "heuristic" when a plausibility guess from the unit or
    # name did. None when nothing was filled in.
    suggested_from: Literal["protocol", "library", "heuristic"] | None = None
    # Stable across versions and renames, so comments and history stay attached.
    field_id: str = ""
    # "foundation" fields are put there by code, not proposed by the model.
    # "manual" fields were added by a reviewer for data the protocol reading
    # missed; their source holds the reason given, not a protocol quote. The
    # quote check skips both, by origin, which the model cannot set.
    origin: Literal["model", "foundation", "manual"] = "model"
    # False on a foundation field the study has chosen not to collect.
    collected: bool = True
    # Which answers other than a value this field accepts. Each needs a reason.
    allow_not_done: bool = False
    allow_not_applicable: bool = False
    allow_unknown: bool = False
    # Shown only while another field has a given answer, e.g. "Other,
    # specify" while Race is Other. None means always shown.
    show_if: ShowIf | None = None
    # The monitor checks this value against the source document.
    sdv: bool = False


class VisitForm(BaseModel):
    visit: str
    form: str = "Assessments"
    fields: list[FieldDef]


class VisitList(BaseModel):
    """Output of extraction pass one, per_visit strategy."""

    visits: list[str]


class FormPlan(BaseModel):
    """One assessment form and the visits it is collected at."""

    name: str
    visits: list[str]


class ExtractionPlan(BaseModel):
    """Output of pass one. per_visit fills only visits; per_form also fills
    forms, which is the schedule of assessments as a form x visit matrix."""

    visits: list[str]
    forms: list[FormPlan] = []


class FormFields(BaseModel):
    """Output of a per_form pass-two call: one form's fields, written once."""

    form: str
    fields: list[FieldDef]


class Rejection(BaseModel):
    visit: str
    name: str
    quote: str
    section: str
    score: float
    reason: str


class DraftECRF(BaseModel):
    protocol_id: int
    protocol_hash: str
    version: int = 1
    backend: str
    model: str
    forms: list[VisitForm]
    rejections: list[Rejection] = []
    summary: dict = {}

    @model_validator(mode="after")
    def _assign_field_ids(self):
        for form in self.forms:
            for f in form.fields:
                if not f.field_id:
                    f.field_id = make_field_id(form.visit, f.name)
                # EC-005: "Enter visit date or document visit not performed."
                # Also holds for a form locked before this option existed.
                if f.origin == "foundation" and f.cdash == "SVSTDTC":
                    f.allow_not_done = True
        return self


# Schemas handed to the model. Only the model-facing fields.
def model_field_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "visit": {"type": "string"},
            "form": {"type": "string"},
            "fields": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "type": {"type": "string",
                                 "enum": list(FieldType.__args__)},
                        "required": {"type": "boolean"},
                        "unit": {"type": ["string", "null"]},
                        "repeats": {"type": "integer"},
                        "choices": {"type": ["array", "null"],
                                    "items": {"type": "string"}},
                        "min": {"type": ["number", "null"]},
                        "max": {"type": ["number", "null"]},
                        "source": {
                            "type": "object",
                            "properties": {
                                "section": {"type": "string"},
                                "quote": {"type": "string"},
                            },
                            "required": ["section", "quote"],
                        },
                        "issue": {"type": "string",
                                  "enum": list(Issue.__args__)},
                        "issue_note": {"type": ["string", "null"]},
                    },
                    "required": ["name", "type", "required", "source", "issue"],
                },
            },
        },
        "required": ["visit", "fields"],
    }


def model_visits_schema() -> dict:
    return {
        "type": "object",
        "properties": {"visits": {"type": "array", "items": {"type": "string"}}},
        "required": ["visits"],
    }


def model_plan_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "visits": {"type": "array", "items": {"type": "string"}},
            "forms": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "visits": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["name", "visits"],
                },
            },
        },
        "required": ["visits", "forms"],
    }


def model_form_schema() -> dict:
    schema = model_field_schema()
    return {
        "type": "object",
        "properties": {"form": {"type": "string"}, "fields": schema["properties"]["fields"]},
        "required": ["form", "fields"],
    }
