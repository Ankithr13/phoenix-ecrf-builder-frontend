import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { ApproverInfo, CdashEntry, DraftResponse, FieldChange, FieldComment, FieldDef, FieldType, LabRange, Status, VersionRow } from "../api/types";
import FieldCard from "../components/FieldCard";
import HistoryDrawer, { type HistoryLine } from "../components/HistoryDrawer";
import StandardsPanel from "../components/StandardsPanel";
import Stat from "../components/Stat";
import { useAuth } from "../auth/useAuth";
import { costText } from "../format";

type SectionView = { number: string; title: string; page: number | null; text: string; located_by?: "number" | "title" | "text" };

/* PDF text comes hard-wrapped with running headers and footers in it.
   Rebuild paragraphs: a bullet ("o ", "•", "-") or a numbered line starts
   a new block, a short line ending in a full stop ends one, and footer
   lines like "9 | P a g e 26 Feb 2019" or "Confidential Page 31" go. */
function formatSection(text: string): { kind: "p" | "li" | "h"; text: string }[] {
  const junk = /^(\d+\s*\|\s*P\s*a\s*g\s*e.*|.*\bPage\s*\d+\s*(of\s*\d+)?\s*$|Confidential.*|Version\s*Date.*|CONFIDENTIAL.*)$/i;
  const bullet = /^\s*(?:[o•\-–▪■]|\(?[a-z0-9]{1,3}[.)])\s+(.*)$/;
  const heading = /^[A-Z][A-Za-z /&-]{2,60}$/;
  const out: { kind: "p" | "li" | "h"; text: string }[] = [];
  let buf = "";
  const flush = () => { if (buf.trim()) out.push({ kind: "p", text: buf.trim() }); buf = ""; };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || junk.test(line)) continue;
    const b = bullet.exec(line);
    if (b) { flush(); out.push({ kind: "li", text: b[1] }); continue; }
    if (heading.test(line) && line.split(" ").length <= 8 && !/[.:;]$/.test(line)) { flush(); out.push({ kind: "h", text: line }); continue; }
    const last = out[out.length - 1];
    if (!buf && last && last.kind === "li" && /^[a-z(]/.test(line)) { last.text += " " + line; continue; }
    buf += (buf ? " " : "") + line;
    if (/[.!?]$/.test(line) && line.length < 70) flush();
  }
  flush();
  return out;
}

const key = (visit: string, name: string) => `${visit}\u0000${name}`;

/* Fields sit in groups by what they still need. */
const GROUPS: { title: string; has: (s: Status) => boolean }[] = [
  { title: "Needs a decision", has: (s) => s === "draft" || s === "flagged" },
  { title: "Approved", has: (s) => s === "approved" },
  { title: "Rejected", has: (s) => s === "rejected" },
];
const FLASH_MS = 1000;
// The tab that lists every visit at once.
const ALL = "\u0000all";
const FIELD_TYPES: FieldType[] = ["text", "integer", "decimal", "date", "choice", "boolean"];
type AddForm = { visit: string; newVisit: string; name: string; type: FieldType; unit: string; min: string; max: string; choices: string; required: boolean; reason: string };
const EMPTY_ADD: AddForm = { visit: "", newVisit: "", name: "", type: "text", unit: "", min: "", max: "", choices: "", required: true, reason: "" };
const MOVE_MS = 350;

export default function Review() {
  const id = Number(useParams().id);
  const { can, me } = useAuth();
  const [resp, setResp] = useState<DraftResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<string | null>(null);
  const [changes, setChanges] = useState<Record<string, FieldChange>>({});
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [section, setSection] = useState<{ loading: boolean; data: SectionView | null; error: string | null } | null>(null);
  const [versions, setVersions] = useState<VersionRow[] | null>(null);
  const [locking, setLocking] = useState(false);
  const [fStatus, setFStatus] = useState<"all" | "needs" | "draft" | "flagged" | "approved" | "rejected">("all");
  const [fIssue, setFIssue] = useState<string>("");
  const [fSuggest, setFSuggest] = useState<"" | "protocol" | "library" | "heuristic" | "none">("");
  const [fText, setFText] = useState("");
  const [fOrigin, setFOrigin] = useState<"" | "model" | "foundation" | "manual">("");
  const [approverInfo, setApproverInfo] = useState<ApproverInfo | null>(null);
  const [adding, setAdding] = useState<AddForm | null>(null);
  const [addError, setAddError] = useState<string | null>(null);
  const [comments, setComments] = useState<FieldComment[]>([]);
  const [library, setLibrary] = useState<CdashEntry[] | undefined>(undefined);
  const [labRanges, setLabRanges] = useState<LabRange[]>([]);
  const [drawer, setDrawer] = useState<{ title: string; lines: HistoryLine[] | null } | null>(null);
  // A decision flashes on the card for a second while it stays where it is;
  // settling holds its old status so it does not jump, then moved slides it in.
  const [flash, setFlash] = useState<Record<string, Status>>({});
  const [settling, setSettling] = useState<Record<string, Status>>({});
  const [moved, setMoved] = useState<Record<string, boolean>>({});

  const load = useCallback(async () => {
    try {
      const r = await api.draft(id);
      setResp(r);
      setError(null);
      setActive((a) => (a && (a === ALL || r.draft?.forms.some((f) => f.visit === a)) ? a : r.draft?.forms[0]?.visit ?? null));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const loadApprover = useCallback(() => { api.approver(id).then(setApproverInfo).catch(() => setApproverInfo(null)); }, [id]);
  useEffect(() => { loadApprover(); }, [loadApprover]);

  const changeApprover = async (value: string) => {
    setError(null);
    try { await api.setApprover(id, value ? Number(value) : null); loadApprover(); await load(); }
    catch (e) { setError((e as Error).message); }
  };

  const preview = async (annotated: boolean) => {
    setError(null);
    try { await api.blankPdf(id, { draft: true, annotated }); } catch (e) { setError((e as Error).message); }
  };

  const addField = async () => {
    if (!adding) return;
    setAddError(null);
    const visit = adding.visit === "__new" ? adding.newVisit.trim() : adding.visit;
    const numeric = adding.type === "integer" || adding.type === "decimal";
    const num = (x: string) => (x.trim() === "" ? null : Number(x));
    if (!visit) { setAddError("Pick a visit, or name the new one."); return; }
    if (!adding.name.trim()) { setAddError("The field needs a name."); return; }
    if (adding.reason.trim().length < 5) { setAddError("Say why it is needed, so the decision can be explained later."); return; }
    if (numeric && [adding.min, adding.max].some((x) => x.trim() !== "" && !Number.isFinite(Number(x)))) { setAddError("Min and max must be numbers."); return; }
    try {
      await api.addField(id, {
        visit, name: adding.name.trim(), type: adding.type, reason: adding.reason.trim(), required: adding.required,
        unit: numeric ? adding.unit.trim() || null : null, min: numeric ? num(adding.min) : null, max: numeric ? num(adding.max) : null,
        choices: adding.type === "choice" ? adding.choices.split(",").map((c) => c.trim()).filter(Boolean) : null,
      });
      setAdding(null);
      await load();
      setActive(visit);
      if (versions) await loadVersions();
    } catch (e) { setAddError((e as Error).message); }
  };

  const loadComments = useCallback(() => { api.comments(id).then(setComments).catch(() => setComments([])); }, [id]);
  useEffect(() => { loadComments(); }, [loadComments]);
  useEffect(() => {
    if (can("form.edit")) {
      api.cdashLibrary().then(setLibrary).catch(() => setLibrary(undefined));
      api.labRanges().then(setLabRanges).catch(() => setLabRanges([]));
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const showHistory = async (f: FieldDef) => {
    setDrawer({ title: `${f.name} · history`, lines: null });
    try {
      const rows = await api.formHistory(id, f.field_id);
      setDrawer({ title: `${f.name} · history`, lines: rows.map((h) => ({ key: h.id, label: `${h.attribute}, v${h.version}`, old_value: h.old_value, new_value: h.new_value, who: h.by, when: h.at, reason: h.reason })) });
    } catch (e) { setDrawer(null); setError((e as Error).message); }
  };

  const decided = (k: string, before: Status, next: Status) => {
    setFlash((m) => ({ ...m, [k]: next }));
    setSettling((m) => ({ ...m, [k]: m[k] ?? before }));
    window.setTimeout(() => {
      setFlash((m) => { const n = { ...m }; delete n[k]; return n; });
      setSettling((m) => { const n = { ...m }; delete n[k]; return n; });
      setMoved((m) => ({ ...m, [k]: true }));
      window.setTimeout(() => setMoved((m) => { const n = { ...m }; delete n[k]; return n; }), MOVE_MS);
    }, FLASH_MS);
  };

  const loadVersions = async () => {
    try { setVersions(await api.versions(id)); }
    catch (e) { setError((e as Error).message); }
  };

  const onChange = (visit: string, name: string, change: Partial<FieldChange>) => {
    setChanges((prev) => {
      const k = key(visit, name);
      return { ...prev, [k]: { ...(prev[k] ?? { visit, name }), ...change } };
    });
  };

  const save = async (action: "save" | "approve_all_remaining" | "approve_suggested", includeGuesses = false) => {
    setSaving(true); setError(null);
    try {
      await api.review(id, Object.values(changes), note.trim() || undefined, action, includeGuesses);
      setChanges({});
      setNote("");
      await load();
      if (versions) await loadVersions();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const lock = async () => {
    setLocking(true); setError(null);
    try { await api.lock(id); await load(); if (versions) await loadVersions(); }
    catch (e) { setError((e as Error).message); }
    finally { setLocking(false); }
  };

  const showSection = async (n: string) => {
    setSection({ loading: true, data: null, error: null });
    try { setSection({ loading: false, data: await api.section(id, n), error: null }); }
    catch (e) { setSection({ loading: false, data: null, error: (e as Error).message }); }
  };

  const draft = resp?.draft ?? null;
  const form = useMemo(() => (active === ALL ? null : draft?.forms.find((f) => f.visit === active) ?? null), [draft, active]);
  const shownForms = useMemo(() => (active === ALL ? draft?.forms ?? [] : form ? [form] : []), [draft, form, active]);
  const pending = Object.keys(changes).length;

  // Merge pending local edits into the field so the card reflects them.
  const merged = (f: FieldDef, visit: string): FieldDef => {
    const c = changes[key(visit, f.name)];
    if (!c) return f;
    return {
      ...f,
      name: c.new_name ?? f.name,
      type: c.type ?? f.type,
      unit: c.unit !== undefined ? c.unit : f.unit,
      status: c.status ?? f.status,
      collected: c.collected ?? f.collected,
      cdash: c.cdash ?? f.cdash,
      min: c.min !== undefined ? c.min : f.min,
      max: c.max !== undefined ? c.max : f.max,
      required: c.required ?? f.required,
      repeats: c.repeats ?? f.repeats,
      choices: c.choices !== undefined ? c.choices : f.choices,
      allow_not_done: c.allow_not_done ?? f.allow_not_done,
      allow_not_applicable: c.allow_not_applicable ?? f.allow_not_applicable,
      allow_unknown: c.allow_unknown ?? f.allow_unknown,
      sdv: c.sdv ?? f.sdv,
      show_if: c.show_if !== undefined ? (c.show_if.field_id ? c.show_if : null) : f.show_if,
    };
  };

  if (!resp && !error) return <div className="page"><p className="muted">Loading…</p></div>;

  if (resp && !draft) {
    return (
      <div className="page">
        <h1 className="page-title">{resp.protocol.name}</h1>
        <div className="card">
          <p className="strong">Not extracted yet</p>
          <p className="muted small mt-2">Run the extraction pipeline to produce a draft eCRF for review.</p>
          {can("protocol.extract") && <Link className="btn btn-primary mt-4" to={`/sponsor/p/${id}/visits`}>Find visits and extract</Link>}
        </div>
        {error && <p className="error mt-3">{error}</p>}
      </div>
    );
  }

  if (!resp || !draft) {
    return <div className="page">{error && <p className="error">{error}</p>}</div>;
  }

  const s = draft.summary;
  const sugg = resp.library_suggestions ?? {};
  const locked = resp.state === "locked";
  const pendingSuggested = (from: "library" | "heuristic") => draft.forms.reduce(
    (n, f) => n + f.fields.filter((x) => x.status === "flagged" && x.issue === "missing" && x.suggested?.length && x.suggested_from === from).length, 0);
  // The boxes describe the whole form, so they agree with the tabs below.
  // What the model did on the first read (kept / flagged of generated) is the sub-line.
  const formFields = draft.forms.reduce((n, f) => n + f.fields.length, 0);
  const stillFlagged = draft.forms.reduce((n, f) => n + f.fields.filter((x) => x.status === "flagged").length, 0);
  const suggestedCount = pendingSuggested("library");
  const guessedCount = pendingSuggested("heuristic");

  // The filter bar works on the active visit's fields, after pending
  // local edits are merged in, so a field you just approved moves out of
  // "needs a decision" immediately.
  const shownStatus = (visit: string, original: string, f: FieldDef): Status => settling[key(visit, original)] ?? f.status;
  const matches = (f: FieldDef, st: Status = f.status): boolean => {
    if (fStatus === "needs" && st !== "draft" && st !== "flagged") return false;
    if (fStatus !== "all" && fStatus !== "needs" && st !== fStatus) return false;
    if (fIssue && f.issue !== fIssue) return false;
    if (fSuggest === "none" && f.suggested?.length) return false;
    if ((fSuggest === "protocol" || fSuggest === "library" || fSuggest === "heuristic") && f.suggested_from !== fSuggest) return false;
    if (fOrigin && f.origin !== fOrigin) return false;
    if (fText && !`${f.name} ${f.cdash ?? ""} ${f.source.quote}`.toLowerCase().includes(fText.toLowerCase())) return false;
    return true;
  };
  const rows = shownForms.flatMap((fm) => fm.fields.map((f) => ({ visit: fm.visit, original: f.name, field: merged(f, fm.visit) })));
  const visible = rows.filter((x) => matches(x.field, shownStatus(x.visit, x.original, x.field)));
  const countBy = (pred: (f: FieldDef) => boolean) => rows.filter((x) => pred(x.field)).length;
  const everyField = draft.forms.flatMap((fm) => fm.fields.map((f) => ({ visit: fm.visit, field: merged(f, fm.visit) })));
  const allFields = everyField.map((x) => x.field);
  const visitOf = Object.fromEntries(everyField.map((x) => [x.field.field_id, x.visit]));
  const approver = resp.approver ?? null;
  const editable = !locked && can("form.edit");
  const mayDecide = !locked && (approver ? approver.id === me?.user.id : can("form.edit"));
  const decideNote = approver && approver.id !== me?.user.id ? `Only ${approver.name} approves or rejects` : undefined;
  const blockers = resp.lock_blockers ?? { draft: 0, flagged: 0 };
  const left = blockers.draft + blockers.flagged;

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">{resp.protocol.name}</h1>
        <div className="row row-wrap row-between">
          <div className="mono small muted">
            v{resp.version} · {draft.backend} · {draft.model} · hash {resp.protocol.hash} · threshold {s.threshold}
            {s.est_cost_usd !== undefined && (
              <> · {s.llm_calls_made} call{s.llm_calls_made === 1 ? "" : "s"}{s.llm_calls_from_cache ? ` + ${s.llm_calls_from_cache} cached` : ""} · {costText(s.est_cost_usd)}{s.strategy ? ` · ${s.strategy}` : ""}{s.cache === "hit" ? " · reused earlier result" : ""}</>
            )}
          </div>
          {!locked && can("protocol.lock") && (
            <div className="row">
              {left > 0 && (
                <span className="small muted">
                  {blockers.draft > 0 && `${blockers.draft} draft`}
                  {blockers.draft > 0 && blockers.flagged > 0 && ", "}
                  {blockers.flagged > 0 && `${blockers.flagged} flagged`} still need a decision
                </span>
              )}
              <button
                type="button" className="btn btn-teal btn-sm" onClick={lock}
                disabled={locking || left > 0 || pending > 0}
                title={pending > 0 ? "Save your pending changes first" : left > 0 ? "Every field must be approved or rejected first" : "Freeze this version for sites"}
              >
                {locking ? "Locking…" : "Lock form"}
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="card mb-4">
        <div className="row row-wrap row-between">
          <div className="row row-wrap">
            <span className="label">Approver</span>
            {approverInfo?.can_set && !locked ? (
              <select className="input input-sm input-auto" value={approver?.id ?? ""} onChange={(e) => changeApprover(e.target.value)} aria-label="Approver">
                <option value="">Any form builder</option>
                {approverInfo.candidates.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.role.replace("_", " ")})</option>)}
              </select>
            ) : (
              <span className="strong">{approver ? approver.name : "Any form builder"}</span>
            )}
            <span className="small muted">
              {approver
                ? `Only ${approver.id === me?.user.id ? "you" : approver.name} can approve, reject or restore. Everyone else can edit, flag, add fields and comment.`
                : "Name one person to make the decisions, for example in the CRF review meeting."}
            </span>
          </div>
          <div className="row">
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => preview(false)} title="This version as a site would print it">Preview form (PDF)</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => preview(true)} title="With visit, form, field, CDASH code and codelist names">Annotated (PDF)</button>
          </div>
        </div>
      </div>

      {!locked && can("protocol.lock") && (resp.lock_warnings ?? []).length > 0 && (
        <div className="card warn-card">
          <p className="strong">Before you lock</p>
          <p className="muted small">These will not stop the lock, but a site will run into them. Edit the field, or lock anyway if it is deliberate.</p>
          <ul className="warn-list">
            {(resp.lock_warnings ?? []).map((w) => (
              <li key={w.kind}>
                <span className="strong">{w.count}</span> {w.text}
                <details className="inline-details"><summary className="btn-link small">which</summary>
                  <div className="small muted mono">{w.fields.join(" · ")}</div>
                </details>
              </li>
            ))}
          </ul>
        </div>
      )}

      {locked && (
        <div className="lock-banner">
          <span className="strong">Locked</span>
          <span>by {resp.locked_by}{resp.locked_at && <> on {new Date(resp.locked_at).toLocaleString()}</>}. This version is frozen; sites enter data against it and nothing here can change.</span>
        </div>
      )}

      <div className="grid-3">
        <Stat label="Fields on the form" value={formFields}
              sub={`${s.fields_kept} of ${s.fields_generated} the AI proposed were kept; the rest are Foundation or added by hand`} />
        <Stat label="Dropped by verification" value={s.rejected} tone={s.rejected > 0 ? "rust" : "default"} sub="quote not found in protocol" />
        <Stat label="Flagged, still to decide" value={stillFlagged} tone={stillFlagged > 0 ? "amber" : "default"}
              sub={`the AI flagged ${s.flagged} when it read the protocol`} />
      </div>

      {draft.rejections.length > 0 && (
        <div className="card card-rust mt-4">
          <div className="section-title">Dropped by verification</div>
          <p className="small mb-3">
            These quotes were not found in the protocol. The fields were deleted before review.
            This is the grounding check working.
          </p>
          {draft.rejections.map((r, i) => (
            <div className="reject-row" key={i}>
              <div className="mono">{r.visit}</div>
              <div className="strong">{r.name}</div>
              <div>
                <div className="italic">"{r.quote}"</div>
                <div className="row row-wrap mt-2 xs">
                  <span className="mono">§{r.section}</span>
                  <span className="mono">{r.score}%</span>
                  <span className="muted">{r.reason}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="mt-5">
        <div className="tabs" role="tablist">
          <button type="button" role="tab" aria-selected={active === ALL} className={`tab${active === ALL ? " active" : ""}`} onClick={() => setActive(ALL)}>
            All visits<span className="tab-count">{formFields}</span>
          </button>
          {draft.forms.map((f) => (
            <button
              key={f.visit}
              type="button"
              role="tab"
              aria-selected={f.visit === active}
              className={`tab${f.visit === active ? " active" : ""}`}
              onClick={() => setActive(f.visit)}
            >
              {f.visit}<span className="tab-count">{f.fields.length}</span>
            </button>
          ))}
          {editable && (
            <button type="button" className="tab" onClick={() => { setAdding({ ...EMPTY_ADD, visit: form && form.visit !== draft.forms[0]?.visit ? form.visit : "" }); setAddError(null); }}>
              + Add field or visit
            </button>
          )}
        </div>

        {adding && (
          <div className="card mb-4">
            <div className="section-title">Add a field the protocol reading missed</div>
            <p className="small muted mb-3">
              It starts as a draft and needs a decision like any other field. It quotes nothing from the protocol, so it is marked
              as added by hand and carries your reason instead. Picking a new visit adds that visit, with its visit date.
            </p>
            <div className="field-editor">
              <label className="ctl">
                visit
                <select className="input input-sm input-auto" value={adding.visit} onChange={(e) => setAdding({ ...adding, visit: e.target.value })} aria-label="Visit">
                  <option value="">choose…</option>
                  {draft.forms.slice(1).map((f) => <option key={f.visit} value={f.visit}>{f.visit}</option>)}
                  <option value="__new">New visit…</option>
                </select>
              </label>
              {adding.visit === "__new" && (
                <label className="ctl">
                  new visit name
                  <input className="input input-sm" value={adding.newVisit} onChange={(e) => setAdding({ ...adding, newVisit: e.target.value })} placeholder="e.g. Week 24" aria-label="New visit name" />
                </label>
              )}
              <label className="ctl ctl-wide">
                name
                <input className="input input-sm input-grow" value={adding.name} onChange={(e) => setAdding({ ...adding, name: e.target.value })} aria-label="Field name" />
              </label>
              <label className="ctl">
                type
                <select className="input input-sm" value={adding.type} onChange={(e) => setAdding({ ...adding, type: e.target.value as FieldType })} aria-label="Field type">
                  {FIELD_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </label>
              {(adding.type === "integer" || adding.type === "decimal") && (
                <>
                  <label className="ctl">unit<input className="input input-sm" value={adding.unit} onChange={(e) => setAdding({ ...adding, unit: e.target.value })} aria-label="Unit" /></label>
                  <label className="ctl">min<input className="input input-sm input-mono" type="number" value={adding.min} onChange={(e) => setAdding({ ...adding, min: e.target.value })} aria-label="Minimum" /></label>
                  <label className="ctl">max<input className="input input-sm input-mono" type="number" value={adding.max} onChange={(e) => setAdding({ ...adding, max: e.target.value })} aria-label="Maximum" /></label>
                </>
              )}
              {adding.type === "choice" && (
                <label className="ctl ctl-wide">
                  choices
                  <input className="input input-sm input-grow" value={adding.choices} onChange={(e) => setAdding({ ...adding, choices: e.target.value })} placeholder="Negative, Positive, Not done" aria-label="Choices, comma separated" />
                </label>
              )}
              <label className="ctl">
                <input type="checkbox" checked={adding.required} onChange={(e) => setAdding({ ...adding, required: e.target.checked })} aria-label="Required" />
                required
              </label>
              <label className="ctl ctl-wide">
                reason
                <input className="input input-sm input-grow" value={adding.reason} onChange={(e) => setAdding({ ...adding, reason: e.target.value })} placeholder="e.g. Sponsor standard; agreed in the CRF review meeting" aria-label="Reason" />
              </label>
              <span className="grow" />
              {addError && <span className="error small">{addError}</span>}
              <button type="button" className="btn btn-primary btn-sm" onClick={addField}>Add</button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setAdding(null)}>Cancel</button>
            </div>
          </div>
        )}

        {shownForms.length > 0 && (
          <>
            {rows.length === 0 && <p className="muted">No fields survived verification for this visit.</p>}
            {rows.length > 0 && (
              <div className="filter-bar">
                <div className="row row-wrap">
                  {([
                    ["all", "All", () => true],
                    ["needs", "Needs a decision", (f: FieldDef) => f.status === "draft" || f.status === "flagged"],
                    ["flagged", "Flagged", (f: FieldDef) => f.status === "flagged"],
                    ["draft", "Draft", (f: FieldDef) => f.status === "draft"],
                    ["approved", "Approved", (f: FieldDef) => f.status === "approved"],
                    ["rejected", "Rejected", (f: FieldDef) => f.status === "rejected"],
                  ] as const).map(([key, label, pred]) => (
                    <button key={key} type="button" className={`tab${fStatus === key ? " active" : ""}`} onClick={() => setFStatus(key)}>
                      {label}<span className="tab-count">{countBy(pred)}</span>
                    </button>
                  ))}
                </div>
                <div className="row row-wrap mt-2">
                  <select className="input filter-select" value={fOrigin} onChange={(e) => setFOrigin(e.target.value as typeof fOrigin)} aria-label="Where the field came from">
                    <option value="">Any origin</option>
                    <option value="model">proposed by the AI</option>
                    <option value="foundation">foundation</option>
                    <option value="manual">added by hand</option>
                  </select>
                  <select className="input filter-select" value={fIssue} onChange={(e) => setFIssue(e.target.value)} aria-label="Issue">
                    <option value="">Any issue</option>
                    <option value="missing">missing</option>
                    <option value="conflicting">conflicting</option>
                    <option value="ambiguous">ambiguous</option>
                    <option value="unsupported">unsupported</option>
                    <option value="none">no issue</option>
                  </select>
                  <select className="input filter-select" value={fSuggest} onChange={(e) => setFSuggest(e.target.value as typeof fSuggest)} aria-label="Suggestion">
                    <option value="">Any source</option>
                    <option value="protocol">found in protocol</option>
                    <option value="library">suggested by library</option>
                    <option value="heuristic">range guessed</option>
                    <option value="none">nothing suggested</option>
                  </select>
                  <input className="input filter-text" placeholder="Search name, code or quote" value={fText} onChange={(e) => setFText(e.target.value)} />
                  <span className="small muted">{visible.length} of {rows.length}{active === ALL ? " across all visits" : ""}</span>
                  {(fStatus !== "all" || fIssue || fSuggest || fText || fOrigin) && (
                    <button type="button" className="btn-link" onClick={() => { setFStatus("all"); setFIssue(""); setFSuggest(""); setFText(""); setFOrigin(""); }}>clear</button>
                  )}
                </div>
              </div>
            )}
            {rows.length > 0 && visible.length === 0 && <p className="muted small">No fields match the filter.</p>}
            {GROUPS.map((group) => {
              const members = visible.filter((x) => group.has(shownStatus(x.visit, x.original, x.field)));
              if (members.length === 0) return null;
              return (
                <div className="field-group" key={group.title}>
                  <div className="field-group-title">{group.title} <span className="tab-count">{members.length}</span></div>
                  {members.map(({ visit, original, field: f }) => {
                    const k = key(visit, original);
                    return (
                      <FieldCard
                        key={`${visit}-${original}`}
                        field={f}
                        onChange={(c) => {
                          if (c.status && c.status !== f.status) decided(k, f.status, c.status);
                          onChange(visit, original, c);
                        }}
                        onShowSection={showSection}
                        readOnly={!editable}
                        canDecide={mayDecide}
                        canFlag={editable || mayDecide}
                        decideNote={decideNote}
                        siblings={allFields}
                        visitOf={visitOf}
                        ownVisit={visit}
                        visitLabel={active === ALL ? visit : undefined}
                        comments={comments.filter((c) => c.field_id === f.field_id)}
                        onComment={can("form.edit") || can("protocol.lock")
                          ? async (body) => { await api.addComment(id, f.field_id, body); loadComments(); }
                          : undefined}
                        onResolve={can("form.edit") || can("protocol.lock")
                          ? async (commentId) => { await api.resolveComment(id, commentId); loadComments(); }
                          : undefined}
                        onHistory={() => showHistory(f)}
                        library={library}
                        labRanges={labRanges}
                        flash={flash[k] ?? null}
                        moved={!!moved[k]}
                      />
                    );
                  })}
                </div>
              );
            })}

            {form && (
              <details className="panel mt-4">
                <summary>Library also defines… <span className="mono muted-2">{(sugg[form.visit] ?? []).length}</span></summary>
                <div className="panel-body">
                  <p className="muted small mb-3">
                    Standard fields from the CDASH library not found in this protocol. Not grounded. Shown for reference only.
                  </p>
                  <div className="row row-wrap">
                    {(sugg[form.visit] ?? []).map((x) => (
                      <span className="pill" key={x.cdash}>{x.name} · {x.cdash}</span>
                    ))}
                    {(sugg[form.visit] ?? []).length === 0 && <span className="muted small">Nothing further.</span>}
                  </div>
                </div>
              </details>
            )}
          </>
        )}
      </div>

      <StandardsPanel protocolId={id} version={resp.version} state={resp.state} />

      <details className="panel mt-4" onToggle={(e) => { if ((e.target as HTMLDetailsElement).open && !versions) loadVersions(); }}>
        <summary>Version history</summary>
        <div className="panel-body">
          {!versions && <p className="muted small">Loading…</p>}
          {versions && versions.map((v) => (
            <div className="mono small row row-wrap" key={v.version} style={{ padding: "var(--s-1) 0" }}>
              <span>v{v.version}</span>
              <span className="muted">·</span>
              <span>{v.note ?? "—"}</span>
              <span className="muted">·</span>
              <span>{v.created_by}</span>
              <span className="muted">·</span>
              <span className="muted">{new Date(v.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </details>

      {error && <p className="error mt-3">{error}</p>}

      {(editable || mayDecide) && <div className="sticky-bar">
        <span className="small muted">
          <span className="mono">{pending}</span> pending change{pending === 1 ? "" : "s"}
        </span>
        <input
          className="input grow"
          placeholder="Review note (optional)"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <button type="button" className="btn btn-primary" onClick={() => save("save")} disabled={saving || pending === 0}>
          {saving ? "Saving…" : "Save review"}
        </button>
        {mayDecide && suggestedCount > 0 && (
          <button
            type="button" className="btn btn-secondary" onClick={() => save("approve_suggested")} disabled={saving}
            title="Flagged only because the protocol gave no unit, range or choices and the CDASH library has a standard one. Approving accepts the library's values."
          >
            Accept {suggestedCount} library suggestion{suggestedCount === 1 ? "" : "s"}
          </button>
        )}
        {mayDecide && guessedCount > 0 && (
          <button
            type="button" className="btn btn-secondary" onClick={() => save("approve_suggested", true)} disabled={saving}
            title="Also approves fields whose range was guessed from the unit or name. Look at them first: they are plausibility limits, not clinical ranges."
          >
            Accept {guessedCount} guessed range{guessedCount === 1 ? "" : "s"} too
          </button>
        )}
        {mayDecide && (
          <button type="button" className="btn btn-secondary" onClick={() => save("approve_all_remaining")} disabled={saving}>
            Approve all remaining
          </button>
        )}
      </div>}

      {drawer && <HistoryDrawer title={drawer.title} lines={drawer.lines} onClose={() => setDrawer(null)} />}

      {section && (
        <aside className="side-panel" aria-label="Protocol section">
          <div className="row row-between mb-3">
            <div className="section-title" style={{ marginBottom: 0 }}>
              {section.data
                ? (section.data.number === section.data.title || !/^[\d.]+$/.test(section.data.number)
                    ? section.data.title
                    : `§${section.data.number} ${section.data.title}`)
                : "Section"}
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSection(null)}>Close</button>
          </div>
          {section.loading && <p className="muted small">Loading…</p>}
          {section.error && <p className="error">{section.error}</p>}
          {section.data && (
            <>
              <div className="mono xs muted mb-3">
                {section.data.page ? `page ${section.data.page}` : ""}
                {section.data.located_by === "text" && (section.data.page ? " · " : "") + "passage found by searching the protocol text for this phrase"}
                {section.data.located_by === "title" && (section.data.page ? " · " : "") + "matched by heading"}
              </div>
              <div className="section-body">
                {formatSection(section.data.text).map((b, i) =>
                  b.kind === "h" ? <h4 key={i}>{b.text}</h4>
                  : b.kind === "li" ? <li key={i}>{b.text}</li>
                  : <p key={i}>{b.text}</p>)}
              </div>
            </>
          )}
        </aside>
      )}
    </div>
  );
}
