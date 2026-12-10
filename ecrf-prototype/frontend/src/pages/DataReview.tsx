import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { DataRow, ObservationStatus, StudyLockState } from "../api/types";
import { useAuth } from "../auth/useAuth";
import HistoryDrawer, { HistoryButton, type HistoryLine } from "../components/HistoryDrawer";
import { dateTimeText } from "../format";

const STATUS_CHIP: Record<ObservationStatus, string> = {
  draft: "", submitted: "chip-amber", monitor_reviewed: "chip-amber", approved: "chip-teal",
};

/* The sponsor's view of everything sites have entered. Approving moves a
   value into the statistics; until then it is a submission, not data. */
export default function DataReview() {
  const id = Number(useParams().id);
  const { can } = useAuth();
  const [rows, setRows] = useState<DataRow[] | null>(null);
  const [site, setSite] = useState("");
  const [visit, setVisit] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [asking, setAsking] = useState<{ id: number; text: string } | null>(null);
  const [drawer, setDrawer] = useState<{ title: string; lines: HistoryLine[] | null } | null>(null);
  const [needsMonitor, setNeedsMonitor] = useState(false);
  const [lockState, setLockState] = useState<StudyLockState | null>(null);
  const [params, setParams] = useSearchParams();
  const subject = params.get("subject");

  const load = useCallback(async () => {
    try {
      setRows(await api.dataRows(id));
      setNeedsMonitor(!!(await api.draft(id)).monitor_review_required);
      if (can("study.lock")) setLockState(await api.studyLockState(id));
      setError(null);
    } catch (e) { setError((e as Error).message); }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const sites = useMemo(() => Array.from(new Set((rows ?? []).map((r) => r.site ?? ""))).filter(Boolean).sort(), [rows]);
  const visits = useMemo(() => Array.from(new Set((rows ?? []).map((r) => r.visit))), [rows]);
  const subjects = useMemo(() => Array.from(new Set((rows ?? []).filter((r) => !site || r.site === site).map((r) => r.subject))).sort(), [rows, site]);
  const pickSubject = (s: string) => setParams(s ? { subject: s } : {});
  const shown = useMemo(() => (rows ?? []).filter((r) =>
    (!subject || r.subject === subject) && (!site || r.site === site) && (!visit || r.visit === visit) && (!status || (status === "queried" ? r.open_query_count > 0 : r.status === status))), [rows, subject, site, visit, status]);
  const counts = useMemo(() => {
    const c = { waiting: 0, approved: 0, queried: 0 };
    for (const r of rows ?? []) {
      if (r.status === "approved") c.approved += 1; else c.waiting += 1;
      if (r.open_query_count > 0) c.queried += 1;
    }
    return c;
  }, [rows]);

  const toggle = (rid: number) => setSelected((prev) => {
    const n = new Set(prev); if (n.has(rid)) n.delete(rid); else n.add(rid); return n;
  });
  const canApprove = (r: DataRow) => r.status !== "approved" && r.open_query_count === 0 && (!needsMonitor || r.status === "monitor_reviewed");
  const toReview = useMemo(() => Array.from(new Set((rows ?? []).filter((r) => r.status === "submitted").map((r) => `${r.subject}\u0000${r.visit}`)))
    .map((k) => k.split("\u0000") as [string, string]), [rows]);
  const review = async (subject: string, v: string) => {
    setBusy(true); setError(null);
    try { await api.monitorReview(id, subject, v); setMessage(`${subject} ${v} marked reviewed`); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  const lockStudy = async () => {
    if (!window.confirm("Lock this study? After this, no data on it can change.")) return;
    setBusy(true); setError(null);
    try { await api.studyLock(id); setMessage("Study locked"); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  const selectable = shown.filter(canApprove);
  const allSelected = selectable.length > 0 && selectable.every((r) => selected.has(r.id));
  const toggleAll = () => setSelected(allSelected ? new Set() : new Set(selectable.map((r) => r.id)));

  const approve = async () => {
    setBusy(true); setError(null); setMessage(null);
    try {
      const ids = Array.from(selected);
      const seen = Object.fromEntries((rows ?? []).filter((x) => selected.has(x.id)).map((x) => [x.id, x.updated_at]));
      const r = await api.approveData(id, ids, seen);
      setMessage(`${r.approved} value${r.approved === 1 ? "" : "s"} approved`);
      setSelected(new Set());
      await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };

  const showHistory = async (r: DataRow) => {
    const title = `${r.subject} · ${r.field} · history`;
    setDrawer({ title, lines: null });
    try {
      const rows = await api.history(id, r.id);
      setDrawer({ title, lines: rows.map((h, i) => ({ key: i, old_value: h.old_value, new_value: h.new_value, who: h.changed_by, when: h.changed_at, reason: h.reason })) });
    } catch (e) { setDrawer(null); setError((e as Error).message); }
  };

  const raise_ = async () => {
    if (!asking || !asking.text.trim()) return;
    setBusy(true); setError(null); setMessage(null);
    try {
      await api.raiseQuery(asking.id, asking.text.trim());
      setMessage("Query raised; the site will see it in its portal");
      setAsking(null);
      await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };

  const seed = async () => {
    setBusy(true); setError(null);
    try { await api.seed(id); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };

  if (!rows && !error) return <div className="page"><p className="muted">Loading…</p></div>;

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">Data review</h1>
        <div className="muted small">
          <span className="mono">{counts.approved}</span> approved · <span className="mono">{counts.waiting}</span> awaiting review
          {counts.queried > 0 && <> · <span className="mono">{counts.queried}</span> queried</>}
        </div>
      </div>

      {lockState && (
        <div className={`card${lockState.locked ? " lock-banner" : ""}`}>
          {lockState.locked
            ? <p className="small"><span className="strong">Study locked</span> by {lockState.locked_by}{lockState.locked_at && ` on ${dateTimeText(lockState.locked_at)}`}. No data on it can change.</p>
            : (
              <div className="row row-wrap row-between">
                <div>
                  <p className="strong">Study lock</p>
                  {lockState.blockers.length > 0
                    ? <ul className="warn-list">{lockState.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
                    : <p className="muted small">Everything is approved, signed and closed.</p>}
                </div>
                <button type="button" className="btn btn-teal btn-sm" onClick={lockStudy} disabled={busy || lockState.blockers.length > 0}>Lock study</button>
              </div>
            )}
        </div>
      )}

      {can("data.monitor_review") && toReview.length > 0 && (
        <div className="card">
          <p className="strong">Visits waiting for monitor review</p>
          <div className="row row-wrap mt-2">
            {toReview.map(([subject, v]) => (
              <button type="button" className="btn btn-secondary btn-sm" key={`${subject}-${v}`} onClick={() => review(subject, v)} disabled={busy}>
                Mark {subject} {v} reviewed
              </button>
            ))}
          </div>
        </div>
      )}

      {rows && rows.length === 0 && (
        <div className="card">
          <p className="strong">Nothing entered yet</p>
          <p className="muted small mt-2">Sites enter data through their own portal once the form is locked and they are assigned.</p>
          {can("data.approve") && (
            <button type="button" className="btn btn-secondary btn-sm mt-3" onClick={seed} disabled={busy}>
              {busy ? "Seeding…" : "Seed 20 synthetic subjects"}
            </button>
          )}
        </div>
      )}

      {subject && (
        <p className="small mb-3">Showing {subject} only. <button type="button" className="btn-link small" onClick={() => setParams({})}>Show everyone</button></p>
      )}
      {rows && rows.length > 0 && (
        <div className="card">
          <div className="row row-wrap filters mb-3">
            <select className="input" value={site} onChange={(e) => { setSite(e.target.value); if (subject) pickSubject(""); }} aria-label="Site">
              <option value="">All sites</option>
              {sites.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <select className="input" value={subject ?? ""} onChange={(e) => pickSubject(e.target.value)} aria-label="Patient">
              <option value="">All patients</option>
              {subjects.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <select className="input" value={visit} onChange={(e) => setVisit(e.target.value)} aria-label="Visit">
              <option value="">All visits</option>
              {visits.map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
            <select className="input" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
              <option value="">All statuses</option>
              <option value="submitted">Awaiting review</option>
              <option value="approved">Approved</option>
              <option value="monitor_reviewed">Monitor reviewed</option>
              <option value="queried">Has an open query</option>
            </select>
            <span className="grow" />
            {can("data.approve") && (
              <button type="button" className="btn btn-teal btn-sm" onClick={approve} disabled={busy || selected.size === 0}>
                {busy ? "Approving…" : `Approve selected (${selected.size})`}
              </button>
            )}
          </div>

          <table className="table">
            <thead>
              <tr>
                {can("data.approve") && (
                  <th className="chk"><input type="checkbox" checked={allSelected} onChange={toggleAll} aria-label="Select all awaiting review" /></th>
                )}
                <th>Site</th><th>Subject</th><th>Visit</th><th>Field</th><th className="num">Value</th><th>Status</th><th>Entered by</th>{can("query.raise") && <th />}
              </tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.id}>
                  {can("data.approve") && (
                    <td className="chk">
                      {canApprove(r) && (
                        <input type="checkbox" checked={selected.has(r.id)} onChange={() => toggle(r.id)} aria-label={`Select ${r.field} for ${r.subject}`} />
                      )}
                    </td>
                  )}
                  <td className="mono">{r.site ?? "—"}</td>
                  <td className="mono">{r.subject}</td>
                  <td>{r.visit}</td>
                  <td>{r.field}{r.repeat > 1 ? <span className="muted"> · {r.repeat}</span> : null}</td>
                  <td className="num mono">
                    {r.value ?? "—"} <HistoryButton onClick={() => showHistory(r)} label={`History of ${r.field} for ${r.subject}`} />
                  </td>
                  <td>
                    <span className={`pill ${STATUS_CHIP[r.status]}`}>{r.status === "submitted" ? "awaiting review" : r.status.replace("_", " ")}</span>
                    {r.open_query_count > 0 && <span className="pill chip-rust entry-status">{r.open_query_count} open query</span>}
                  </td>
                  <td className="small muted">{r.entered_by}</td>
                  {can("query.raise") && (
                    <td className="num">
                      {r.open_query_count === 0 && (
                        <button type="button" className="btn-link" onClick={() => setAsking({ id: r.id, text: "" })}>Raise query</button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
              {shown.length === 0 && <tr><td colSpan={9} className="muted small">No rows match these filters.</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {asking && (
        <div className="card card-amber mt-4">
          <div className="section-title">Raise a query</div>
          {(() => { const r = rows?.find((x) => x.id === asking.id); return r ? (
            <p className="small mb-3"><span className="mono">{r.subject}</span> · {r.visit} · <span className="strong">{r.field}</span> = <span className="mono">{r.value ?? "—"}</span></p>
          ) : null; })()}
          <div className="row row-wrap">
            <input className="input grow" placeholder="What should the site check or explain?" maxLength={1000} value={asking.text} onChange={(e) => setAsking({ ...asking, text: e.target.value })} autoFocus />
            <button type="button" className="btn btn-primary btn-sm" onClick={raise_} disabled={busy || !asking.text.trim()}>Send to site</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setAsking(null)}>Cancel</button>
          </div>
        </div>
      )}

      {drawer && <HistoryDrawer title={drawer.title} lines={drawer.lines} onClose={() => setDrawer(null)} />}
      {message && <p className="ok mt-3">{message}</p>}
      {error && <p className="error mt-3">{error}</p>}
    </div>
  );
}
