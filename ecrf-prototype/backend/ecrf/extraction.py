"""Run the extraction pipeline for a stored protocol and save the result.

Shared by the web API (inline mode) and the background worker (queue
mode), so both paths produce exactly the same version row.
"""

from sqlalchemy.orm import Session

from ecrf import ingest, pipeline
from ecrf.schema import DraftECRF
from ecrf.storage import db
from ecrf.storage.models import ECRFVersion, Protocol


def document_from_protocol(p: Protocol) -> ingest.Document:
    """Rebuild a Document from stored text + sections, no re-parse.

    Each section's body is sliced back out of the stored normalised text
    using the offsets recorded at upload. Leaving it empty (as an earlier
    version did) silently breaks ECRF_CONTEXT=sections: section selection
    scores sections by their body, so with empty bodies it either picks a
    section on its title alone and sends the model a heading with no
    content, or finds nothing and falls back to the whole document. Both
    look like success from outside.
    """
    doc = ingest.Document(text=p.normalised, pages=p.pages, hash=p.text_hash,
                          tokens_estimate=p.tokens_estimate)
    doc.sections = [ingest.Section(s["number"], s["title"], s["page"],
                                   p.normalised[s["start"]:s["end"]],
                                   s["start"], s["end"]) for s in p.sections]
    return doc


def run_extraction(s: Session, p: Protocol, user: str, backend: str | None = None,
                   log=lambda *_: None) -> tuple[ECRFVersion, DraftECRF]:
    """Run stages 1 to 3 on a stored protocol and append version N+1.
    The caller commits."""
    draft = pipeline.run("", p.id, backend=backend, doc=document_from_protocol(p), log=log)
    v = db.save_version(s, p, draft.model_dump(), user, note="initial extraction")
    return v, draft
