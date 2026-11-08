import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";
import { Link } from "react-router-dom";
import { api, isAbort } from "../api/client";
import type { JobStatus, ProtocolListItem, Summary } from "../api/types";
import { useAuth } from "../auth/useAuth";

const STATUS_LABEL: Record<JobStatus, string> = {
  queued: "Queued…", running: "Extracting…", done: "Done", failed: "Failed",
};

function costLabel(s: Summary | null): string | null {
  if (!s || s.estimated_cost_usd === undefined) return null;
  if (s.cache === "hit") return "reused, $0";
  return `$${s.estimated_cost_usd.toFixed(2)}`;
}

export default function Protocols() {
  const { can } = useAuth();
  const [items, setItems] = useState<ProtocolListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);       // "sample" | "upload"
  const [extracting, setExtracting] = useState<{ id: number; status: JobStatus } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  // Aborted when the user leaves the page: stops polling, not the job.
  const leaving = useRef<AbortController | null>(null);
  useEffect(() => {
    const c = new AbortController();
    leaving.current = c;
    return () => c.abort();
  }, []);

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
    if (!pending || extracting) return;
    let stopped = false;
    let t: ReturnType<typeof setTimeout>;
    const tick = async () => {
      await refresh();
      if (!stopped) t = setTimeout(tick, 3000);
    };
    t = setTimeout(tick, 3000);
    return () => { stopped = true; clearTimeout(t); };
  }, [pending, extracting, refresh]);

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

  const extract = async (id: number) => {
    const signal = leaving.current?.signal;
    setExtracting({ id, status: "queued" }); setError(null);
    try {
      await api.extract(id, { onStatus: (status) => setExtracting({ id, status }), signal });
      await refresh();
    }
    catch (e) { if (!isAbort(e)) setError((e as Error).message); }
    finally { if (!signal?.aborted) setExtracting(null); }
  };

  return (
    <div className="page">
      <h1 className="page-title">Protocols</h1>

      <div className="card">
        <div className="row row-top">
          {can("protocol.upload") && (
            <>
              <button type="button" className="btn btn-primary" onClick={loadSample} disabled={busy !== null}>
                {busy === "sample" ? "Loading…" : "Load sample protocol"}
              </button>
              <label className="drop">
                <input ref={fileRef} type="file" accept="application/pdf,.pdf" onChange={upload} disabled={busy !== null} />
                {busy === "upload" ? "Uploading…" : "Upload a protocol PDF"}
              </label>
            </>
          )}
        </div>
        <p className="muted small mt-3">
          Public protocols: run <span className="mono">backend/scripts/fetch_ctgov_protocol.py</span>
        </p>
      </div>
      {error && <p className="error mt-3">{error}</p>}

      <div className="mt-5 stack">
        {loading && <p className="muted">Loading…</p>}
        {!loading && items.length === 0 && (
          <div className="empty">No protocols yet. Load the sample or upload a PDF.</div>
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
                  {p.job?.status === "failed" && extracting?.id !== p.id && (
                    <span className="pill chip-rust" title={p.job.error ?? ""}>Last run failed</span>
                  )}
                  <button type="button" className="btn btn-primary" onClick={() => extract(p.id)}
                    disabled={extracting !== null || p.job?.status === "queued" || p.job?.status === "running"}>
                    {extracting?.id === p.id
                      ? STATUS_LABEL[extracting.status]
                      : p.job && (p.job.status === "queued" || p.job.status === "running")
                        ? STATUS_LABEL[p.job.status]
                        : "Extract"}
                  </button>
                </div>
              ) : (
                <div className="row row-wrap">
                  {p.summary && (
                    <>
                      <span className="pill chip-teal">{p.summary.fields_kept} kept</span>
                      <span className="pill chip-rust">{p.summary.rejected} rejected</span>
                      <span className="pill chip-amber">{p.summary.flagged} flagged</span>
                      {costLabel(p.summary) && (
                        <span className="pill" title="Estimated model cost of the extraction">{costLabel(p.summary)}</span>
                      )}
                    </>
                  )}
                  <span className="pill">v{p.latest_version}</span>
                  <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/review`}>Review</Link>
                  <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/data`}>Data</Link>
                  <Link className="btn btn-secondary btn-sm" to={`/sponsor/p/${p.id}/dashboard`}>Dashboard</Link>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
