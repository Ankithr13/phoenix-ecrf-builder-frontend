import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { JobStatus, ProtocolListItem } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { costText } from "../format";

const STATUS_LABEL: Record<JobStatus, string> = {
  queued: "Queued…", running: "Extracting…", done: "Done", failed: "Failed",
};

export default function Protocols() {
  const { can } = useAuth();
  const [items, setItems] = useState<ProtocolListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);       // "sample" | "upload"
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const refresh = useCallback(async () => {
    try {
      setItems(await api.listProtocols());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  // A job started earlier (another tab, or before a reload) is still
  // running on the worker: keep the list fresh until it finishes.
  const pending = items.some((p) => p.job && (p.job.status === "queued" || p.job.status === "running"));
  // The next refresh is scheduled only after the current one has finished,
  // so a slow API never gets overlapping requests.
  useEffect(() => {
    if (!pending) return;
    let stopped = false;
    let t: ReturnType<typeof setTimeout>;
    const tick = async () => {
      await refresh();
      if (!stopped) t = setTimeout(tick, 3000);
    };
    t = setTimeout(tick, 3000);
    return () => { stopped = true; clearTimeout(t); };
  }, [pending, refresh]);

  const loadSample = async () => {
    setBusy("sample"); setError(null);
    try { await api.loadSample(); await refresh(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(null); }
  };

  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setBusy("upload"); setError(null);
    try { await api.upload(f); await refresh(); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(null); if (fileRef.current) fileRef.current.value = ""; }
  };

  return (
    <div className="page">
      <h1 className="page-title">Protocols</h1>

      {/* Only roles that can upload get this card; for everyone else it would be an empty box. */}
      {can("protocol.upload") && (
        <div className="card">
          <div className="row row-top">
            <button type="button" className="btn btn-primary" onClick={loadSample} disabled={busy !== null}>
              {busy === "sample" ? "Loading…" : "Load sample protocol"}
            </button>
            <label className="drop">
              <input ref={fileRef} type="file" accept="application/pdf,.pdf" onChange={upload} disabled={busy !== null} />
              {busy === "upload" ? "Uploading…" : "Upload a protocol PDF"}
            </label>
          </div>
          <p className="muted small mt-3">
            The sample is a short made-up study for practice. A real protocol is read by the AI after you click Extract.
          </p>
        </div>
      )}
      {error && <p className="error mt-3">{error}</p>}

      <div className="mt-5 stack">
        {loading && <p className="muted">Loading…</p>}
        {!loading && items.length === 0 && (
          <div className="empty">No protocols yet.{can("protocol.upload") ? " Load the sample or upload a PDF." : ""}</div>
        )}
        {items.map((p) => (
          <div className="card card-hover" key={p.id} style={{ marginTop: 0 }}>
            <div className="row row-between row-top">
              <div className="grow">
                <div className="row">
                  <span className="strong">{p.name}</span>
                  {p.state === "locked" && <span className="pill chip-teal">locked</span>}
                </div>
                <div className="mono small muted mt-2">
                  {p.pages} pages · ~{p.tokens_estimate.toLocaleString()} tokens · by {p.uploaded_by}
                </div>
              </div>
              {p.latest_version === null ? (
                can("protocol.extract") && <div className="row row-wrap">
                  {p.job?.status === "failed" && (
                    <span className="pill chip-rust" title={p.job.error ?? ""}>Last run failed</span>
                  )}
                  {p.job && (p.job.status === "queued" || p.job.status === "running") ? (
                    <span className="pill">{STATUS_LABEL[p.job.status]}</span>
                  ) : (
                    <Link className="btn btn-primary" to={`/sponsor/p/${p.id}/visits`}>
                      {p.plan && p.plan.visits.length ? "Continue extraction" : "Extract"}
                    </Link>
                  )}
                </div>
              ) : (
                <div className="row row-wrap">
                  {p.summary && p.summary.est_cost_usd !== undefined && (
                    <span className="mono xs muted">
                      {p.summary.llm_calls_made} call{p.summary.llm_calls_made === 1 ? "" : "s"}
                      {p.summary.llm_calls_from_cache ? ` + ${p.summary.llm_calls_from_cache} from cache` : ""} · {costText(p.summary.est_cost_usd)}
                      {p.summary.cache === "hit" ? " · reused earlier result" : ""}
                    </span>
                  )}
                  {p.summary && (
                    <>
                      <span className="pill chip-teal">{p.summary.fields_kept} kept</span>
                      <span className="pill chip-rust">{p.summary.rejected} rejected</span>
                      <span className="pill chip-amber">{p.summary.flagged} flagged</span>
                    </>
                  )}
                  <span className="pill">v{p.latest_version}</span>
                  <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/review`}>Review</Link>
                  {can("listing.view") && <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/data`}>Data</Link>}
                  {can("dashboard.view") && <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/dashboard`}>Dashboard</Link>}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
