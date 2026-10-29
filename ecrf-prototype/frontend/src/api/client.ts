/* The only file that knows URLs. Pages call these functions and nothing
   else. In dev, Vite proxies /api to the backend. When the frontend is
   deployed separately (Railway), VITE_API_BASE_URL is the API's address,
   set at build time, e.g. https://ecrf-api.up.railway.app */

import type {
  DashboardResponse, DraftResponse, FieldChange, Health, Job, JobStatus,
  ProtocolListItem, Reading, Summary, VersionRow,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");
const POLL_MS = 2000;

const USER = "demo-reviewer"; // stand-in for Phoenix auth

/** True for the error thrown when a page cancels its own polling. */
export const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((ok, fail) => {
    if (signal?.aborted) return fail(new DOMException("aborted", "AbortError"));
    const t = setTimeout(ok, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      fail(new DOMException("aborted", "AbortError"));
    }, { once: true });
  });
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(BASE + path, {
    ...init,
    headers: { "X-User": USER, ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...(init.headers || {}) },
  });
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = JSON.stringify((await r.json()).detail); } catch { /* ignore */ }
    throw new Error(`${r.status} ${detail}`);
  }
  return r.json() as Promise<T>;
}

export const api = {
  health: () => req<Health>("/api/health"),

  listProtocols: () => req<ProtocolListItem[]>("/api/protocols"),
  loadSample: () => req<{ id: number; name: string }>("/api/protocols/sample", { method: "POST" }),
  upload: (file: File) => {
    const fd = new FormData(); fd.append("file", file);
    return req<{ id: number; name: string; pages: number }>("/api/protocols/upload", { method: "POST", body: fd });
  },
  /* Starts an extraction and resolves when it has finished. On a server in
     queue mode the POST returns a job at once and this polls it; onStatus
     reports "queued" then "running". Rejects with the job's error if it
     fails. refresh=true skips the saved result and pays for a new run.
     signal: the page aborts it when the user leaves. That only stops the
     polling (rejecting with an AbortError, see isAbort); the job itself
     carries on in the worker. */
  extract: async (id: number, opts: {
    refresh?: boolean; onStatus?: (s: JobStatus) => void; signal?: AbortSignal;
  } = {}) => {
    const q = opts.refresh ? "?refresh=true" : "";
    const r = await req<{ version: number; summary: Summary } | { job: Job }>(
      `/api/protocols/${id}/extract${q}`, { method: "POST" });
    if (!("job" in r)) return { version: r.version };
    const job = await api.waitForJob(r.job, opts.onStatus, opts.signal);
    return { version: job.result_version as number };
  },
  job: (jobId: number, signal?: AbortSignal) => req<Job>(`/api/jobs/${jobId}`, { signal }),
  waitForJob: async (job: Job, onStatus?: (s: JobStatus) => void, signal?: AbortSignal): Promise<Job> => {
    let j = job;
    // Each poll starts only after the previous one has answered.
    while (j.status === "queued" || j.status === "running") {
      onStatus?.(j.status);
      await sleep(POLL_MS, signal);
      j = await api.job(j.id, signal);
    }
    if (j.status === "failed") throw new Error(j.error || "extraction failed");
    return j;
  },
  draft: (id: number) => req<DraftResponse>(`/api/protocols/${id}/draft`),
  versions: (id: number) => req<VersionRow[]>(`/api/protocols/${id}/versions`),
  section: (id: number, n: string) => req<{ number: string; title: string; page: number; text: string }>(`/api/protocols/${id}/section/${encodeURIComponent(n)}`),
  review: (id: number, changes: FieldChange[], note?: string, action: "save" | "approve_all_remaining" = "save") =>
    req<{ version: number; applied: number }>(`/api/protocols/${id}/review`, {
      method: "POST", body: JSON.stringify({ changes, note, action }),
    }),

  validate: (protocol_id: number, subject_id: string, visit: string, readings: Reading[]) =>
    req<{ ok: boolean; errors: Record<string, string> }>("/api/data/validate", {
      method: "POST", body: JSON.stringify({ protocol_id, subject_id, visit, readings }),
    }),
  enter: (protocol_id: number, subject_id: string, visit: string, readings: Reading[]) =>
    req<{ saved: number }>("/api/data/enter", {
      method: "POST", body: JSON.stringify({ protocol_id, subject_id, visit, readings }),
    }),
  seed: (id: number) => req<{ seeded: number; already: boolean }>(`/api/data/seed/${id}`, { method: "POST" }),

  dashboard: (id: number) => req<DashboardResponse>(`/api/dashboard/${id}`),
};
