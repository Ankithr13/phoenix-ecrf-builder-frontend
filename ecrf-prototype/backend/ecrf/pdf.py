"""The PDFs: a locked blank eCRF, a subject casebook and the traceability matrix. Built on the server
with reportlab, so nothing depends on a browser's print dialog.

Protocol text often holds characters the standard PDF fonts cannot draw, such
as the greater-or-equal sign, so these use the Vera font reportlab ships with.
Everything from the protocol or the database is escaped before it reaches a
Paragraph, which would otherwise read it as markup.
"""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from ecrf import derive
from ecrf.schema import DraftECRF, FieldDef

FONT, BOLD = "Vera", "VeraBd"
pdfmetrics.registerFont(TTFont(FONT, "Vera.ttf"))
pdfmetrics.registerFont(TTFont(BOLD, "VeraBd.ttf"))

INK = colors.HexColor("#1b2a33")
MUTED = colors.HexColor("#5f6d76")
LINE = colors.HexColor("#c9d1d6")
SHADE = colors.HexColor("#eef1f3")

H1 = ParagraphStyle("h1", fontName=BOLD, fontSize=14, leading=18, textColor=INK, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName=BOLD, fontSize=10.5, leading=14, textColor=INK, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("body", fontName=FONT, fontSize=9, leading=12, textColor=INK)
NAME = ParagraphStyle("name", fontName=BOLD, fontSize=9.5, leading=13, textColor=INK)
META = ParagraphStyle("meta", fontName=FONT, fontSize=8, leading=11, textColor=MUTED)
CELL = ParagraphStyle("cell", fontName=FONT, fontSize=7.5, leading=9.5, textColor=INK)
CELL_HEAD = ParagraphStyle("cellhead", fontName=BOLD, fontSize=7.5, leading=9.5, textColor=INK)


def _p(text, style=BODY) -> Paragraph:
    return Paragraph(escape(str(text)), style)


class _PagedCanvas(pdfcanvas.Canvas):
    """Holds every page until the end, so the footer can say "Page X of Y"."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self.saveState()
            self.setFont(FONT, 7.5)
            self.setFillColor(MUTED)
            width = self._pagesize[0]
            self.drawRightString(width - 0.75 * inch, 0.45 * inch, f"Page {self._pageNumber} of {total}")
            self.restoreState()
            super().showPage()
        super().save()


def _build(
    title: str,
    header: str,
    story: list,
    pagesize=letter,
    *,
    visit_headers: dict[str, list[Flowable]] | None = None,
) -> bytes:
    def draw_header(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT, 7.5)
        canvas.setFillColor(MUTED)
        width, height = pagesize
        canvas.drawString(0.75 * inch, height - 0.5 * inch, header[:125])
        canvas.setStrokeColor(LINE)
        canvas.line(0.75 * inch, height - 0.56 * inch, width - 0.75 * inch, height - 0.56 * inch)
        canvas.restoreState()

    out = BytesIO()
    doc = BaseDocTemplate(out, pagesize=pagesize, title=title, author="Phoenix eCRF Builder",
                          leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.8 * inch, bottomMargin=0.7 * inch)

    def page_template(name, heading):
        # Use the frame's default 6-point padding to align the header with the body.
        padding = 6
        width = doc.width - 2 * padding
        top = pagesize[1] - doc.topMargin - padding
        y = top
        positions = []
        for item in heading:
            item_width, height = item.wrap(width, doc.height)
            y -= height
            positions.append((item, y, width - item_width))
            y -= item.getSpaceAfter()

        def draw_page(canvas, doc):
            draw_header(canvas, doc)
            for item, baseline, extra_width in positions:
                item.drawOn(canvas, doc.leftMargin + padding, baseline, _sW=extra_width)

        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height - (top - y))
        return PageTemplate(id=name, frames=[frame], onPage=draw_page)

    doc.addPageTemplates(page_template("default", []))
    for name, heading in (visit_headers or {}).items():
        doc.addPageTemplates(page_template(name, heading))
    doc.build(story, canvasmaker=_PagedCanvas)
    return out.getvalue()


# ------------------------------------------------------------------ paper eCRF
#
# The blank eCRF is a form a site can print and fill in by hand. The protocol
# quotes and CDASH codes are how a field was checked during the build; they
# are kept in the system, not printed on the form. The annotated eCRF is the
# same pages with the names data management needs printed in blue: visit,
# form, field, CDASH code and domain, type, codelist, and SDV.

LABEL = ParagraphStyle("label", fontName=BOLD, fontSize=9, leading=11.5, textColor=INK)
HINT = ParagraphStyle("hint", fontName=FONT, fontSize=7.5, leading=9.5, textColor=MUTED)
OPTION = ParagraphStyle("option", fontName=FONT, fontSize=8.5, leading=10.5, textColor=INK)
SMALL = ParagraphStyle("small", fontName=FONT, fontSize=7.5, leading=10, textColor=INK)
ANNOTATION = ParagraphStyle("annotation", fontName=FONT, fontSize=7, leading=9, textColor=colors.HexColor("#1f4fa3"))
ANSWER_W = 4.25 * inch
LABEL_W = 2.75 * inch
INSTRUCTIONS = (
    "Write clearly in black ink. Use the patient code only, never a name or initials. "
    "Tick one box unless told otherwise. Write dates as DD/MMM/YYYY, for example 05/MAR/2026. "
    "Do not guess a value you do not have: tick Not done, Not applicable or Unknown where offered, and give the reason. "
    "To correct an entry, strike it through once so it stays readable, write the new value beside it, "
    "and add your initials, the date and the reason. * marks a required field."
)


class _Box(Flowable):
    """An empty tick box."""

    def __init__(self, size: float = 7.5):
        super().__init__()
        self.size = self.width = self.height = size

    def draw(self):
        self.canv.setStrokeColor(INK)
        self.canv.setLineWidth(0.6)
        self.canv.rect(0, 0, self.size, self.size)


def _tick_rows(options: list[str], columns: int) -> list[list[Flowable]]:
    """Tick boxes, laid out in a grid so long codelists still fit."""
    cells = [[_Box(), _p(o, OPTION)] for o in options]
    width = ANSWER_W / columns
    widths = [0.17 * inch, width - 0.17 * inch] * columns
    style = TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)])
    rows = []
    for i in range(0, len(cells), columns):
        group = cells[i:i + columns]
        row = []
        for pair in group:
            row += pair
        row += ["", ""] * (columns - len(group))
        rows.append([Table([row], colWidths=widths, style=style, hAlign="LEFT")])
    return rows


def _write_on(width: float, unit: str | None = None, label: str | None = None) -> Table:
    """A line to write on, with the unit after it."""
    cells = ([_p(label, SMALL)] if label else []) + ["", _p(unit or "", SMALL)]
    widths = ([0.8 * inch] if label else []) + [width, 0.9 * inch]
    table = Table([cells], colWidths=widths, rowHeights=[0.24 * inch], hAlign="LEFT")
    line_col = 1 if label else 0
    table.setStyle(TableStyle([("LINEBELOW", (line_col, 0), (line_col, 0), 0.6, INK), ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return table


def _date_boxes() -> list:
    """DD / MMM / YYYY as boxes, one per character."""
    box, slash = 0.19 * inch, 0.13 * inch
    cells = ["", "", "/", "", "", "", "/", "", "", "", ""]
    widths = [box, box, slash, box, box, box, slash, box, box, box, box]
    table = Table([cells], colWidths=widths, rowHeights=[0.22 * inch], hAlign="LEFT")
    style = [("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("FONTNAME", (0, 0), (-1, -1), FONT), ("FONTSIZE", (0, 0), (-1, -1), 9)]
    style += [("BOX", (i, 0), (i, 0), 0.6, INK) for i, c in enumerate(cells) if c != "/"]
    table.setStyle(TableStyle(style))
    return [table, _p("DD / MMM / YYYY", HINT)]


def _answer_rows(f: FieldDef) -> list[list[Flowable]]:
    if f.type in ("integer", "decimal"):
        if f.repeats > 1:
            return [[_write_on(1.4 * inch, f.unit, f"Reading {n}")] for n in range(1, f.repeats + 1)]
        return [[_write_on(1.4 * inch, f.unit)]]
    if f.type == "date":
        if f.repeats > 1:
            return [[_p(f"Entry {n}", SMALL), *_date_boxes()] for n in range(1, f.repeats + 1)]
        return [_date_boxes()]
    if f.type == "boolean":
        return _tick_rows(["Yes", "No"], 4)
    if f.type == "choice" and f.choices:
        longest = max(len(c) for c in f.choices)
        return _tick_rows(f.choices, 1 if longest > 28 else 2 if longest > 12 else 3)
    lines = Table([[""], [""]], colWidths=[ANSWER_W - 0.1 * inch], rowHeights=[0.26 * inch] * 2, hAlign="LEFT")
    lines.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.6, INK), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [[lines]]


def _not_given(f: FieldDef) -> list:
    """Not done, Not applicable and Unknown, only where the form allows them."""
    options = [label for allowed, label in ((f.allow_not_done, "Not done"), (f.allow_not_applicable, "Not applicable"),
                                            (f.allow_unknown, "Unknown")) if allowed]
    if not options:
        return []
    # Tick boxes and the reason line share one row, to keep each visit on as few pages as possible.
    tick_w = {"Not done": 0.62, "Not applicable": 0.9, "Unknown": 0.62}
    cells, widths = [], []
    for o in options:
        cells += [_Box(), _p(o, OPTION)]
        widths += [0.17 * inch, tick_w[o] * inch]
    cells += [_p("Reason", SMALL), ""]
    widths += [0.45 * inch, max(ANSWER_W - sum(widths) - 0.5 * inch, 1.0 * inch)]
    row = Table([cells], colWidths=widths, rowHeights=[0.24 * inch], hAlign="LEFT")
    row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
                             ("LINEBELOW", (-1, 0), (-1, 0), 0.6, INK)]))
    return [Spacer(1, 2), row]


def _annotation(f: FieldDef) -> str:
    parts = [f"Field: {f.name}", f.type]
    if f.cdash:
        parts.append(f"CDASH {f.cdash}" + (f" ({f.domain})" if f.domain else ""))
    if f.unit:
        parts.append(f"unit {f.unit}")
    if f.min is not None or f.max is not None:
        lo = "…" if f.min is None else f"{f.min:g}"
        hi = "…" if f.max is None else f"{f.max:g}"
        parts.append(f"range {lo} to {hi}")
    if f.choices:
        parts.append("codelist: " + " | ".join(f.choices))
    if f.origin == "manual":
        parts.append("added by hand")
    if f.sdv:
        parts.append("SDV")
    return " · ".join(parts)


def _paper_field(f: FieldDef, names: dict[str, str], *, sign_visit: bool, annotated: bool = False) -> Table:
    """`names` maps every live field id to how this page should name it."""
    label = [Paragraph(escape(f.name) + (' <font color="#b0413e">*</font>' if f.required else ""), LABEL)]
    if derive.role_of(f, derive.DERIVED):
        label.append(_p("Calculated from other answers on this form", HINT))
    elif f.repeats > 1:
        label.append(_p(f"Record {f.repeats} readings", HINT))
    if f.show_if and f.show_if.field_id in names:
        label.append(_p(f"Complete only if {names[f.show_if.field_id]} is {f.show_if.equals}", HINT))
    if annotated:
        label.append(_p(_annotation(f), ANNOTATION))
    answers = _answer_rows(f)
    answers[-1].extend(_not_given(f))
    rows = [[label, answers[0]], *[["", answer] for answer in answers[1:]]]
    last_answer = len(rows) - 1
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
             ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
             ("TOPPADDING", (0, 0), (-1, 0), 5), ("BOTTOMPADDING", (0, last_answer), (-1, last_answer), 6),
             ("LINEBELOW", (0, last_answer), (-1, last_answer), 0.3, LINE)]
    if sign_visit:
        rows.append([_signatures(), ""])
        style += [("SPAN", (0, -1), (-1, -1)), ("RIGHTPADDING", (0, -1), (-1, -1), 0),
                  ("NOSPLIT", (0, last_answer), (-1, -1))]
    return Table(rows, colWidths=[LABEL_W, ANSWER_W], style=TableStyle(style))


def _identification() -> Table:
    cells = [[_p("Site", LABEL), "", _p("Patient code", LABEL), ""]]
    table = Table(cells, colWidths=[0.6 * inch, 2.6 * inch, 1.1 * inch, 2.7 * inch], rowHeights=[0.32 * inch])
    table.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, INK), ("BACKGROUND", (0, 0), (-1, -1), SHADE),
                               ("BACKGROUND", (1, 0), (1, 0), colors.white), ("BACKGROUND", (3, 0), (3, 0), colors.white),
                               ("BOX", (1, 0), (1, 0), 0.6, INK), ("BOX", (3, 0), (3, 0), 0.6, INK),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return table


def _signatures() -> list:
    rows = [[_p("Completed by (name)", SMALL), "", _p("Date", SMALL), ""],
            [_p("Investigator signature", SMALL), "", _p("Date", SMALL), ""]]
    table = Table(rows, colWidths=[1.6 * inch, 2.9 * inch, 0.5 * inch, 2.0 * inch], rowHeights=[0.3 * inch] * 2)
    table.setStyle(TableStyle([("LINEBELOW", (1, 0), (1, -1), 0.6, INK), ("LINEBELOW", (3, 0), (3, -1), 0.6, INK),
                               ("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [Spacer(1, 6), _p("I confirm the data on this visit's pages are accurate and complete.", HINT), table]


def blank_ecrf(name: str, version: int, locked_at: str, draft: DraftECRF, annotated: bool = False,
               state: str | None = None) -> bytes:
    """The form as a paper eCRF to print and fill in by hand. Each visit
    starts on a new page, repeats its identification box on every page, and
    ends with the completed-by and investigator signature lines. Rejected
    fields are left off. `state` replaces "locked <date>" for a draft preview."""
    visits: dict[str, list] = {}
    for form in draft.forms:
        visits.setdefault(form.visit, []).append(form)
    stamp = state or f"locked {locked_at}"
    kind = "annotated case report form" if annotated else "case report form"
    story: list = [_p(f"{name}: {kind}", H1),
                   _p(f"Form version {version}, {stamp}.", META), Spacer(1, 4),
                   _p(INSTRUCTIONS, HINT)]
    if annotated:
        story += [Spacer(1, 4), _p("Blue text is the annotation for data management and is not part of the form a "
                                   "site fills in.", ANNOTATION)]
    live = [(fm.visit, f) for fm in draft.forms for f in fm.fields if f.collected and f.status != "rejected"]
    visit_headers = {}
    for index, (visit, forms) in enumerate(visits.items()):
        template = f"visit-{index}"
        header = [_p(visit, H1)]
        if annotated:
            header.append(_p(f"Visit: {visit} · Form: {', '.join(dict.fromkeys(f.form for f in forms))}", ANNOTATION))
        visit_headers[template] = [*header, _identification(), Spacer(1, 6)]
        story += [NextPageTemplate(template), PageBreak()]
        # A condition on another visit names that visit too.
        names = {f.field_id: f.name if at == visit else f"{f.name} at {at}" for at, f in live}
        sections = [(form.form, [f for f in form.fields if f.collected and f.status != "rejected"]) for form in forms]
        sections = [(title, fields) for title, fields in sections if fields]
        for section_index, (title, fields) in enumerate(sections):
            if title != visit:
                story.append(_p(title, H2))
            for field_index, field in enumerate(fields):
                sign_visit = section_index == len(sections) - 1 and field_index == len(fields) - 1
                story.append(_paper_field(field, names, sign_visit=sign_visit, annotated=annotated))
        if not sections:
            story.append(KeepTogether(_signatures()))
    title = "Annotated eCRF" if annotated else "Blank eCRF"
    return _build(f"{title}: {name}", f"{name} · form version {version} · {stamp} · {kind}",
                  story, visit_headers=visit_headers)


def casebook(name: str, version: int | None, subject: str, site: str, generated: str, visits: list[dict]) -> bytes:
    """Everything on file for one subject. Each visit dict holds rows (field,
    repeat, value, unit, status, completion, changes, queries), open_queries
    (their text) and signoff (who, when, undone) or None."""
    story: list = [_p(f"Casebook: {subject}", H1),
                   _p(f"{name}, form version {version}. Site {site}. Generated {generated}. Synthetic data only.", META),
                   Spacer(1, 6)]
    widths = [1.8, 0.4, 1.4, 0.6, 0.85, 0.75, 0.6, 0.6]
    head = ["Field", "Rep.", "Value", "Unit", "Status", "Answer", "Edits", "Open"]
    for visit in visits:
        story.append(_p(visit["visit"], H2))
        if visit["rows"]:
            rows = [[_p(h, CELL_HEAD) for h in head]]
            for r in visit["rows"]:
                rows.append([_p(x if x is not None else "", CELL) for x in (
                    r["field"], r["repeat"], r["value"], r["unit"], r["status"], r["completion"], r["changes"], r["queries"])])
            table = Table(rows, colWidths=[w * inch for w in widths], repeatRows=1)
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), SHADE),
                                       ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story.append(table)
        else:
            story.append(_p("Nothing entered.", META))
        for text in visit["open_queries"]:
            story.append(_p(f"Open query: {text}", META))
        sg = visit["signoff"]
        line = "Investigator sign-off: not signed."
        if sg:
            line = f"Investigator sign-off: signed by {sg['who']} on {sg['when']}. \"{sg['meaning']}\""
        story += [Spacer(1, 3), _p(line, BODY)]
        for undone in visit.get("undone", []):
            story.append(_p(f"An earlier sign-off by {undone['who']} on {undone['when']} was undone by a later change.", META))
    return _build(f"Casebook {subject}", f"{name} · {subject} · {site}", story)


def traceability(name: str, version: int, state: str, generated: str, columns: list[str], rows: list[list[str]]) -> bytes:
    """The eCRF-to-SAP traceability matrix: one row per result, in the client's
    eight columns. Landscape, so the eight fit across the page."""
    story: list = [_p("Traceability matrix", H1),
                   _p(f"{name}, form version {version} ({state}). Generated {generated}. "
                      "Each row is a result on the Dashboard, computed on approved values only.", META),
                   Spacer(1, 6)]
    if not rows:
        story.append(_p("No results yet.", META))
    else:
        widths = [1.0, 1.35, 1.0, 1.15, 1.05, 0.6, 2.0, 1.35]
        table = Table([[_p(h, CELL_HEAD) for h in columns], *[[_p(x, CELL) for x in r] for r in rows]],
                      colWidths=[w * inch for w in widths], repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), SHADE),
                                   ("GRID", (0, 0), (-1, -1), 0.25, LINE),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(table)
    return _build(f"Traceability matrix: {name}", f"{name} · form version {version} ({state}) · traceability matrix",
                  story, pagesize=landscape(letter))
