import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { QueryRow, QueryStatus } from "../api/types";
import { useAuth } from "../auth/useAuth";
import NewQuery from "../components/NewQuery";
import PendingDataTable from "../components/PendingDataTable";
import "../styles/query-workspace.css";

const CHIP: Record<QueryStatus, string> = { open: "chip-rust", answered: "chip-amber", closed: "chip-teal", cancelled: "" };

type Filter = "mine" | "open" | "answered" | "closed" | "cancelled" | "";

/* One page for both portals. Queries run both ways: a sponsor questions a
   value a site entered, a site asks the sponsor about a value or the form.
   The other side answers; the sponsor closes, whichever side asked. The
   server says per row whose turn it is (can_answer / can_close / for_me), so this
   page never has to know which side it is on. */
export default function Queries() {
  const { can } = useAuth();
  const allowed = can("query.raise") || can("query.answer") || can("query.close");
  return allowed ? <LiveQueries /> : <div className="page">
    <div className="page-head"><h1 className="page-title">Queries</h1><p className="muted small">Your role does not have access to hospital query conversations.</p></div>
    <PendingDataTable title="Hospital queries" description="No protected conversations are loaded." availability="Role access required" columns={["Protocol", "Hospital", "Query", "Status", "Updated"]} empty="Query conversations will be available when your role is authorized." />
  </div>;
}

function LiveQueries() {
  const { me, can } = useAuth();
  const [rows, setRows] = useState<QueryRow[] | null>(null);
  const [filter, setFilter] = useState<Filter>("mine");
  const [answers, setAnswers] = useState<Record<number, { text: string; value: string }>>({});
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [composing, setComposing] = useState(false);
  const [fText, setFText] = useState("");
  const [fSite, setFSite] = useState("");
  const [fVisit, setFVisit] = useState("");
  const [fBy, setFBy] = useState("");
  const [fCode, setFCode] = useState("");
  const [closing, setClosing] = useState<Record<number, string>>({});
  const [cancelling, setCancelling] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    try { setRows(await api.queries()); setError(null); }
    catch (e) { setError((e as Error).message); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const isSite = me?.org.type === "site";
  const pass = (q: QueryRow, f: Filter) => (f === "mine" ? q.for_me : !f || q.status === f);
  const narrow = (q: QueryRow) => (!fSite || q.site === fSite) && (!fVisit || q.visit === fVisit)
    && (!fBy || (fBy === "system" ? q.raised_by === "system" : q.raised_by !== "system"))
    && (!fCode || q.check_code === fCode)
    && `${q.text} ${q.protocol_name ?? ""} ${q.site_name ?? ""} ${q.subject ?? ""} ${q.visit ?? ""}`.toLowerCase().includes(fText.trim().toLowerCase());
  const narrowed = (rows ?? []).filter(narrow);
  const shown = narrowed.filter((q) => pass(q, filter));
  const options = (pick: (q: QueryRow) => string | null) => Array.from(new Set((rows ?? []).map(pick).filter(Boolean) as string[])).sort();
  const draft = (id: number) => answers[id] ?? { text: "", value: "" };
  const setDraft = (id: number, patch: Partial<{ text: string; value: string }>) =>
    setAnswers((a) => ({ ...a, [id]: { ...draft(id), ...patch } }));

  const answer = async (q: QueryRow) => {
    const d = draft(q.id);
    if (!d.text.trim()) return;
    setBusy(q.id); setError(null);
    try {
      await api.answerQuery(q.id, d.text.trim(), can("data.enter") && d.value.trim() ? d.value.trim() : undefined);
      setAnswers((a) => { const n = { ...a }; delete n[q.id]; return n; });
      await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(null); }
  };

  const close = async (q: QueryRow) => {
    setBusy(q.id); setError(null);
    try { await api.closeQuery(q.id, closing[q.id]?.trim() || undefined); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(null); }
  };

  const cancel = async (q: QueryRow) => {
    setBusy(q.id); setError(null);
    try { await api.cancelQuery(q.id, cancelling[q.id]?.trim() ?? ""); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(null); }
  };

  const who = (org: "sponsor" | "site") => (org === "sponsor" ? "sponsor" : "site");

  if (!rows && !error) return <div className="page"><p className="muted">Loading…</p></div>;

  return (
    <div className="page query-workspace">
      <div className="page-head">
        <p className="study-eyebrow">Hospital communication</p>
        <h1 className="page-title">Queries</h1>
        <div className="row row-wrap">
          <div className="muted small">
            {isSite
              ? "Questions from the sponsor about values entered here, and questions this site has asked the sponsor"
              : "Questions raised about entered values, from either side. The sponsor closes each one once it is settled."}
          </div>
          {!composing && can("query.raise") && <button type="button" className="btn btn-primary" onClick={() => setComposing(true)}>New query</button>}
        </div>
      </div>

      {composing && (
        <div className="mb-3">
          <NewQuery onDone={() => { setComposing(false); setFilter(""); load(); }} onCancel={() => setComposing(false)} />
        </div>
      )}

      <div className="row row-wrap mb-3">
        {(["mine", "open", "answered", "closed", "cancelled", ""] as const).map((f) => (
          <button key={f || "all"} type="button" className={`tab${filter === f ? " active" : ""}`} onClick={() => setFilter(f)}>
            {f === "mine" ? "my turn" : f || "all"}
            <span className="tab-count">{narrowed.filter((q) => pass(q, f)).length}</span>
          </button>
        ))}
      </div>

      <div className="row row-wrap filters mb-3">
        <input className="input query-search" type="search" aria-label="Search queries" placeholder="Search queries, protocols or patients…" value={fText} onChange={(event) => setFText(event.target.value)} />
        <button className="btn btn-secondary btn-sm" type="button" onClick={() => void load()} disabled={busy !== null}>Refresh queries</button>
        <select className="input" value={fSite} onChange={(e) => setFSite(e.target.value)} aria-label="Site">
          <option value="">All sites</option>
          {options((q) => q.site).map((x) => <option key={x} value={x}>{x}</option>)}
        </select>
        <select className="input" value={fVisit} onChange={(e) => setFVisit(e.target.value)} aria-label="Visit">
          <option value="">All visits</option>
          {options((q) => q.visit).map((x) => <option key={x} value={x}>{x}</option>)}
        </select>
        <select className="input" value={fBy} onChange={(e) => setFBy(e.target.value)} aria-label="Raised by">
          <option value="">Raised by anyone</option>
          <option value="person">A person</option>
          <option value="system">An edit check</option>
        </select>
        <select className="input" value={fCode} onChange={(e) => setFCode(e.target.value)} aria-label="Check code">
          <option value="">Any check</option>
          {options((q) => q.check_code).map((x) => <option key={x} value={x}>{x}</option>)}
        </select>
      </div>

      {shown.length === 0 && <div className="card"><p className="muted small">Nothing here.</p></div>}

      {shown.map((q) => (
        <div className="card" key={q.id}>
          <div className="row row-between row-wrap">
            <div className="row row-wrap">
              <span className={`pill ${CHIP[q.status]}`}>{q.status}</span>
              <span className="pill">{q.raised_by === "system" ? "raised by an edit check" : `asked by ${who(q.raised_by_org)}`}</span>
              {q.check_code && <span className="pill mono">{q.check_code}</span>}
              <span className="pill chip-brand">about {q.about === "value" ? "a value" : q.about === "study" ? "the study" : `a ${q.about}`}</span>
              {q.subject && <span className="mono">{q.subject}</span>}
              {q.visit && <><span className="muted">·</span><span>{q.visit}</span></>}
              {q.field && (
                <>
                  <span className="muted">·</span>
                  <span className="strong">{q.field}{(q.repeat ?? 1) > 1 ? ` · ${q.repeat}` : ""}</span>
                  <span className="muted">=</span>
                  <span className="mono">{q.value ?? "—"}</span>
                </>
              )}
            </div>
            <div className="small muted">{q.protocol_name}{q.site ? ` · ${q.site}` : ""}</div>
          </div>

          <div className="query-thread mt-3">
            <div className="query-msg">
              <div className="xs muted">{q.raised_by} · {new Date(q.raised_at).toLocaleString()}</div>
              <div>{q.text}</div>
            </div>
            {q.answers.map((a, i) => (
              <div className="query-msg query-answer" key={i}>
                <div className="xs muted">{a.answered_by} · {new Date(a.answered_at).toLocaleString()}</div>
                <div>{a.text}</div>
                {a.new_value !== null && <div className="xs muted">corrected value: {a.new_value}</div>}
              </div>
            ))}
            {q.status === "closed" && (
              <div className="xs muted">closed by {q.closed_by}{q.closed_at && ` · ${new Date(q.closed_at).toLocaleString()}`}{q.close_reason ? `: ${q.close_reason}` : ""}</div>
            )}
            {q.status === "cancelled" && (
              <div className="xs muted">cancelled{q.cancelled_at && ` · ${new Date(q.cancelled_at).toLocaleString()}`}: {q.cancel_reason}</div>
            )}
          </div>

          {q.can_answer && (
            <div className="row row-wrap mt-3 query-reply">
              <input className="input grow" placeholder="Your answer" maxLength={1000} value={draft(q.id).text} onChange={(e) => setDraft(q.id, { text: e.target.value })} />
              {can("data.enter") && q.about === "value" && (
                <input className="input input-mono query-value" placeholder="Corrected value (optional)" maxLength={500} value={draft(q.id).value} onChange={(e) => setDraft(q.id, { value: e.target.value })} />
              )}
              <button type="button" className="btn btn-primary btn-sm" onClick={() => answer(q)} disabled={busy === q.id || !draft(q.id).text.trim()}>
                {busy === q.id ? "Sending…" : q.status === "answered" ? "Answer again" : "Answer"}
              </button>
            </div>
          )}
          {q.can_close && (
            <div className="row row-wrap mt-3">
              {q.needs_close_reason && (
                <input className="input input-sm grow" placeholder="The value has not changed. Why close this?" aria-label="Reason for closing" maxLength={500}
                       value={closing[q.id] ?? ""} onChange={(e) => setClosing((m) => ({ ...m, [q.id]: e.target.value }))} />
              )}
              <button type="button" className="btn btn-teal btn-sm" onClick={() => close(q)}
                      disabled={busy === q.id || (q.needs_close_reason && !closing[q.id]?.trim())}>
                {busy === q.id ? "Closing…" : "Close query"}
              </button>
              <span className="small muted">
                {q.status === "open" && !q.can_answer ? "Waiting for the other side to answer. " : ""}
                {q.about === "value" ? "The value cannot be approved until this is closed." : "Close it once the answer settles the question."}
              </span>
            </div>
          )}
          {q.can_cancel && (
            <div className="row row-wrap mt-2">
              <input className="input input-sm grow" placeholder="Raised by mistake? Say why, then cancel." aria-label="Reason for cancelling" maxLength={500}
                     value={cancelling[q.id] ?? ""} onChange={(e) => setCancelling((m) => ({ ...m, [q.id]: e.target.value }))} />
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => cancel(q)} disabled={busy === q.id || !cancelling[q.id]?.trim()}>Cancel query</button>
            </div>
          )}
        </div>
      ))}

      {error && <p className="error mt-3">{error}</p>}
    </div>
  );
}
