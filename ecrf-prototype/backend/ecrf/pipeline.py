"""End to end orchestration for stages 1 to 3.

    ingest  ->  pass one (visits, or visits + forms)
            ->  pass two (per visit, or per form)  ->  verify quotes
            ->  CDASH enrich ->  save version

Pass one is sent alone first so it writes the provider's prompt cache; the
pass-two calls then hit it. The two passes are separate functions so a
person can correct the visit list between them, which is where most of the
cost and most of the instability live.
"""

import logging
import re
import time

from ecrf import cdash, foundation, guess, hints, sections, verify
from ecrf.config import config
from ecrf.extract import get_extractor
from ecrf.extract.base import Extractor, Usage
from ecrf.ingest import Document, load
from ecrf.schema import DraftECRF, ExtractionPlan, FieldDef, Rejection, VisitForm

log = logging.getLogger("ecrf.pipeline")

# A procedure can legitimately not happen at a visit, so "Not done" is allowed
# on these by default. A builder can change it field by field.
_PROCEDURE = re.compile(
    r"\b(exam|examination|ecg|electrocardiogram|echocardiogram|mri|x-?ray|biopsy|collection|sample|"
    r"test|assessment|procedure|questionnaire|scan|spirometry|performed)\b", re.IGNORECASE)


def _context_for(doc: Document, key: str) -> str:
    mode = config.context_mode
    if mode == "sections":
        return sections.select(doc, key)
    if mode == "full":
        return doc.text
    # auto
    if doc.tokens_estimate > config.context_token_limit:
        return sections.select(doc, key)
    return doc.text


def _enrich(f: FieldDef, doc: Document) -> FieldDef:
    """Fill what the model left blank, most trustworthy source first: the
    protocol's own text, then the CDASH library, then a plausibility guess.
    Only the first can clear a flag; the other two leave it for a person."""
    return guess.fill(cdash.enrich(hints.fill(f, doc)))


def _invalid(ex: Extractor, visit: str) -> list[Rejection]:
    """Fields the model wrote that did not fit the schema. Logged with the
    rest of the rejections so the drop is visible, never silent."""
    bad = getattr(ex, "invalid_fields", None) or []
    out = [Rejection(visit=visit, name=b["name"], quote=b["quote"], section=b["section"], score=0.0,
                     reason=f"model gave an invalid field: {b['reason']}") for b in bad]
    bad.clear()
    return out


def _strategy(strategy: str | None) -> str:
    s = strategy or config.extract_strategy
    if s not in ("per_visit", "per_form"):
        raise ValueError(f"unknown EXTRACT_STRATEGY: {s}")
    return s


def plan(doc: Document, ex: Extractor, strategy: str | None = None) -> ExtractionPlan:
    """Pass one only. Full text, this is the backbone."""
    strategy = _strategy(strategy)
    log.info("[pipeline] pass one backend=%s model=%s tokens~%s strategy=%s",
             ex.name, ex.model, doc.tokens_estimate, strategy)
    if strategy == "per_form":
        p = ex.plan(doc.text)
    else:
        p = ExtractionPlan(visits=ex.list_visits(doc.text).visits, forms=[])
    log.info("[pipeline] visits: %s forms: %s", p.visits, [f.name for f in p.forms])
    return p


def uncovered_visits(p: ExtractionPlan) -> list[str]:
    """Visits no form is scheduled at, such as one a reviewer added on the
    Visits page. per_form gives each of them a per-visit call so none comes
    back empty."""
    covered = {v for f in p.forms for v in f.visits}
    return [v for v in p.visits if v not in covered]


def estimated_calls(p: ExtractionPlan, strategy: str | None = None) -> int:
    if _strategy(strategy) == "per_form" and p.forms:
        return len(p.forms) + len(uncovered_visits(p))
    return len(p.visits)


def run_fields(doc: Document, p: ExtractionPlan, ex: Extractor, protocol_id: int,
               strategy: str | None = None, pass_one_usage: Usage | None = None,
               t0: float | None = None) -> DraftECRF:
    """Pass two on a confirmed plan, then verification and enrichment."""
    strategy = _strategy(strategy)
    t0 = t0 or time.time()
    threshold = config.quote_match_threshold
    rejections: list[Rejection] = []
    by_visit: dict[str, list[FieldDef]] = {v: [] for v in p.visits}
    form_names: dict[str, list[str]] = {v: [] for v in p.visits}

    per_form = strategy == "per_form" and bool(p.forms)
    if per_form:
        for form in p.forms:
            ctx = _context_for(doc, form.name)
            ff = ex.fields_for_form(ctx, form.name, form.visits, p.visits)
            kept, rej = verify.filter_fields(form.name, ff.fields, doc, threshold)
            rej = [*_invalid(ex, form.name), *rej]
            kept = [_enrich(f, doc) for f in kept]
            rejections.extend(rej)
            for v in form.visits:
                if v not in by_visit:
                    continue
                form_names[v].append(form.name)
                have = {f.name for f in by_visit[v]}
                by_visit[v].extend(f.model_copy(deep=True) for f in kept if f.name not in have)
            log.info("[pipeline] form %s: kept %s, rejected %s, at %s visits",
                     form.name, len(kept), len(rej), len(form.visits))
    for v in (uncovered_visits(p) if per_form else p.visits):
        ctx = _context_for(doc, v)
        form = ex.fields_for_visit(ctx, v, p.visits)
        kept, rej = verify.filter_fields(v, form.fields, doc, threshold)
        rej = [*_invalid(ex, v), *rej]
        by_visit[v] = [_enrich(f, doc) for f in kept]
        form_names[v] = [form.form]
        rejections.extend(rej)
        log.info("[pipeline] %s: kept %s, rejected %s", v, len(kept), len(rej))

    forms = [VisitForm(visit=v, form="; ".join(form_names[v]) or "Assessments", fields=by_visit[v])
             for v in p.visits]
    counts = {"exact": 0, "approximate": 0, "rejected": len(rejections), "flagged": 0}
    for f in forms:
        for fld in f.fields:
            # The model may not set origin; it is filled by the pipeline only.
            fld.origin = "model"
            # Nor what only a reviewer decides: conditions and SDV.
            fld.show_if, fld.sdv = None, False
            fld.allow_not_done = bool(_PROCEDURE.search(fld.name))
            counts[fld.verdict] += 1
            if fld.issue != "none":
                counts["flagged"] += 1
    total = sum(len(f.fields) for f in forms) + len(rejections)
    base = foundation.form()
    for f in forms:
        f.fields.insert(0, foundation.visit_date())
    forms.insert(0, base)

    usage = Usage()
    if pass_one_usage:
        usage.add(pass_one_usage)
    usage.add(ex.usage)
    summary = {
        "visits": len(p.visits),
        "fields_generated": total,
        "fields_kept": total - len(rejections),
        **counts,
        "threshold": threshold,
        "seconds": round(time.time() - t0, 2),
        "strategy": strategy,
        "forms": len(p.forms),
        "foundation_fields": len(base.fields),
        **usage.summary(),
    }
    log.info("[pipeline] done: %s", summary)
    return DraftECRF(protocol_id=protocol_id, protocol_hash=doc.hash, version=1,
                     backend=ex.name, model=ex.model, forms=forms, rejections=rejections,
                     summary=summary)


def run(pdf_path: str, protocol_id: int, backend: str | None = None,
        doc: Document | None = None, force: bool = False,
        strategy: str | None = None) -> DraftECRF:
    """Both passes with no human step in between. Used by the tests and
    the mock; the API's two-step route is what a person uses."""
    t0 = time.time()
    doc = doc or load(pdf_path)
    ex = get_extractor(backend)
    ex.begin_run(doc.hash, force=force)
    p = plan(doc, ex, strategy)
    pass_one = Usage()
    pass_one.add(ex.usage)
    ex.begin_run(doc.hash, force=force)
    return run_fields(doc, p, ex, protocol_id, strategy, pass_one_usage=pass_one, t0=t0)
