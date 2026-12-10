/* The only file that knows URLs. Pages call these functions and nothing
   else. In dev, Vite proxies /api to the backend, so the session cookie is
   same-origin and travels with every request. When the frontend is
   deployed separately (Railway), VITE_API_BASE_URL is the API's address,
   set at build time, e.g. https://ecrf-api.up.railway.app */

import type {
  AccessEvent, AdminOrg, AdminUser, ApproverInfo, CdashEntry, ChainRow, CheckWarning, DashboardResponse, DataRow,
  DraftResponse, EditCheck, FieldChange, FieldComment, FormHistoryRow, Health, HistoryRow, Job,
  JobStatus, LabRange, ListingResponse, Me, NewField, NewQuery, NotificationRow, PageStatus, Plan,
  ProtocolListItem, Queries360, QueryPendingCount, QueryRow, Reading, Role, SapItem, SapItemIn, SapResponse, StandardsReport, Traceability,
  SignoffRow, SiteRow, StudyListItem, StudyLockState, SubjectCreate, SubjectRow, Summary,
  VersionRow,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");
const POLL_MS = 2000;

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

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown) {
    // Same message shape pages already parse: "422 {...}".
    super(`${status} ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
    this.status = status;
    this.detail = detail;
  }
}

/* The AuthProvider registers what to do on a 401 (send the user to the
   login page). Calls that expect a 401 as a normal answer opt out. */
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null) { onUnauthorized = fn; }

async function req<T>(path: string, init: RequestInit = {}, opts: { allow401?: boolean } = {}): Promise<T> {
  const r = await fetch(BASE + path, {
    credentials: "include",
    ...init,
    headers: { ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...(init.headers || {}) },
  });
  if (!r.ok) {
    let detail: unknown = r.statusText;
    try { detail = (await r.json()).detail; } catch { /* ignore */ }
    if (r.status === 401 && !opts.allow401 && onUnauthorized) onUnauthorized();
    throw new ApiError(r.status, detail);
  }
  return r.json() as Promise<T>;
}

/* A file from the server, saved through the browser. The session cookie goes
   with the fetch, which a plain link in a new tab cannot promise for errors. */
async function download(path: string, filename: string): Promise<void> {
  // BASE, like every other call: with the API on its own host, a bare path
  // would ask the frontend server, which answers with its HTML page.
  const r = await fetch(BASE + path, { credentials: "include" });
  if (!r.ok) {
    let detail: unknown = r.statusText;
    try { detail = (await r.json()).detail; } catch { /* ignore */ }
    if (r.status === 401 && onUnauthorized) onUnauthorized();
    throw new ApiError(r.status, detail);
  }
  const url = URL.createObjectURL(await r.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => req<Health>("/api/health"),

  me: () => req<Me>("/api/auth/me", {}, { allow401: true }),
  login: (email: string, password: string) => req<Me>("/api/auth/login", post({ email, password }), { allow401: true }),
  logout: () => req<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    req<Me>("/api/auth/change-password", post({ current_password, new_password })),

  adminOrgs: () => req<AdminOrg[]>("/api/admin/orgs"),
  adminUsers: (filters: { org_id?: string; role?: string; active?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => !!v) as [string, string][]);
    return req<AdminUser[]>(`/api/admin/users${q.toString() ? `?${q}` : ""}`);
  },
  adminCreateUser: (body: { email: string; name: string; org_id: number; role: Role; monitor_site_ids: number[] }) =>
    req<{ user: AdminUser; temporary_password: string }>("/api/admin/users", post(body)),
  adminEditUser: (id: number, body: { role?: Role; org_id?: number; monitor_site_ids?: number[]; data_entry_delegated?: boolean }) =>
    req<AdminUser>(`/api/admin/users/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  adminDeactivate: (id: number) => req<AdminUser>(`/api/admin/users/${id}/deactivate`, { method: "POST" }),
  adminReactivate: (id: number) => req<AdminUser>(`/api/admin/users/${id}/reactivate`, { method: "POST" }),
  adminResetPassword: (id: number) =>
    req<{ user: AdminUser; temporary_password: string }>(`/api/admin/users/${id}/reset-password`, { method: "POST" }),
  adminAccessLog: () => req<AccessEvent[]>("/api/admin/access-log"),
  adminChain: () => req<ChainRow[]>("/api/admin/chain"),
  adminSetChain: (id: number, body: Partial<ChainRow>) =>
    req<ChainRow>(`/api/admin/chain/${id}`, { method: "PUT", body: JSON.stringify(body) }),

  listProtocols: () => req<ProtocolListItem[]>("/api/protocols"),
  loadSample: () => req<{ id: number; name: string }>("/api/protocols/sample", { method: "POST" }),
  upload: (file: File) => {
    const fd = new FormData(); fd.append("file", file);
    return req<{ id: number; name: string; pages: number; already_loaded?: boolean }>("/api/protocols/upload", { method: "POST", body: fd });
  },
  /* One-shot extraction, for a server in queue mode (the UI itself uses
     the two-step routes below). Resolves when it has finished. On a server in
     queue mode the POST returns a job at once and this polls it; onStatus
     reports "queued" then "running". Rejects with the job's error if it
     fails. refresh=true skips the saved result and pays for a new run;
     force=true extracts again after a review (a new version, nothing lost).
     signal: the page aborts it when the user leaves. That only stops the
     polling (rejecting with an AbortError, see isAbort); the job itself
     carries on in the worker. */
  extract: async (id: number, opts: {
    refresh?: boolean; force?: boolean; onStatus?: (s: JobStatus) => void; signal?: AbortSignal;
  } = {}) => {
    const params = new URLSearchParams();
    if (opts.refresh) params.set("refresh", "true");
    if (opts.force) params.set("force", "true");
    const q = params.toString() ? `?${params}` : "";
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
  extractVisits: (id: number, force = false) =>
    req<Plan>(`/api/protocols/${id}/extract/visits${force ? "?force=true" : ""}`, { method: "POST" }),
  visits: (id: number) => req<Plan>(`/api/protocols/${id}/visits`),
  saveVisits: (id: number, visits: string[], renamed: Record<string, string> = {}) =>
    req<Plan>(`/api/protocols/${id}/visits`, { method: "PUT", body: JSON.stringify({ visits, renamed }) }),
  /** Pass two. In queue mode the server answers 202 with a job; this waits
      for it, reporting Queued / Running through onStatus, so callers get the
      new version either way. */
  extractFields: async (id: number, force = false,
                        opts: { onStatus?: (s: JobStatus) => void; signal?: AbortSignal } = {}) => {
    const r = await req<{ version: number; replaced_draft: boolean } | { job: Job; replaced_draft: boolean }>(
      `/api/protocols/${id}/extract/fields${force ? "?force=true" : ""}`, { method: "POST" });
    if (!("job" in r)) return { version: r.version };
    const job = await api.waitForJob(r.job, opts.onStatus, opts.signal);
    return { version: job.result_version as number };
  },
  draft: (id: number) => req<DraftResponse>(`/api/protocols/${id}/draft`),
  versions: (id: number) => req<VersionRow[]>(`/api/protocols/${id}/versions`),
  section: (id: number, n: string) => req<{ number: string; title: string; page: number; text: string }>(`/api/protocols/${id}/section/${encodeURIComponent(n)}`),
  review: (id: number, changes: FieldChange[], note?: string, action: "save" | "approve_all_remaining" | "approve_suggested" = "save", include_guesses = false) =>
    req<{ version: number; applied: number }>(`/api/protocols/${id}/review`, post({ changes, note, action, include_guesses })),

  comments: (id: number) => req<FieldComment[]>(`/api/protocols/${id}/comments`),
  addField: (id: number, body: NewField) =>
    req<{ version: number; field_id: string; new_visit: boolean }>(`/api/protocols/${id}/fields`, post(body)),
  approver: (id: number) => req<ApproverInfo>(`/api/protocols/${id}/approver`),
  setApprover: (id: number, user_id: number | null) =>
    req<{ approver: ApproverInfo["approver"] }>(`/api/protocols/${id}/approver`, { method: "PUT", body: JSON.stringify({ user_id }) }),
  addComment: (id: number, field_id: string, body: string) => req<FieldComment>(`/api/protocols/${id}/comments`, post({ field_id, body })),
  resolveComment: (id: number, commentId: number) => req<FieldComment>(`/api/protocols/${id}/comments/${commentId}/resolve`, { method: "POST" }),
  formHistory: (id: number, fieldId: string) => req<FormHistoryRow[]>(`/api/protocols/${id}/form-history?field_id=${encodeURIComponent(fieldId)}`),
  cdashLibrary: () => req<CdashEntry[]>("/api/protocols/library/cdash"),
  labRanges: () => req<LabRange[]>("/api/protocols/library/lab-ranges"),

  checks: (id: number) => req<EditCheck[]>(`/api/protocols/${id}/checks`),

  lock: (id: number) => req<{ version: number; state: string; locked_by: string }>(`/api/protocols/${id}/lock`, { method: "POST" }),

  sites: (id: number) => req<SiteRow[]>(`/api/protocols/${id}/sites`),
  assignSite: (id: number, site_org_id: number) => req<{ assigned: boolean }>(`/api/protocols/${id}/sites`, post({ site_org_id })),
  unassignSite: (id: number, site_org_id: number, force = false) =>
    req<{ assigned: boolean }>(`/api/protocols/${id}/sites/${site_org_id}${force ? "?force=true" : ""}`, { method: "DELETE" }),

  studies: () => req<StudyListItem[]>("/api/studies"),
  subjects: (id: number, filters: { visit?: string; status?: string; open_queries?: string; needs_signoff?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => !!v) as [string, string][]);
    return req<SubjectRow[]>(`/api/studies/${id}/subjects${q.toString() ? `?${q}` : ""}`);
  },
  createSubject: (id: number, body: SubjectCreate = {}) =>
    req<SubjectRow>(`/api/studies/${id}/subjects`, { method: "POST", body: JSON.stringify(body) }),

  dataRows: (id: number, filters: { site?: string; visit?: string; status?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => !!v) as [string, string][]);
    return req<DataRow[]>(`/api/protocols/${id}/data${q.toString() ? `?${q}` : ""}`);
  },
  // seen maps each id to the updated_at the reviewer was shown, so a value
  // changed since the page loaded is refused rather than approved unseen.
  approveData: (id: number, observation_ids: number[], seen: Record<number, string | null> = {}) =>
    req<{ approved: number }>(`/api/protocols/${id}/data/approve`, post({ observation_ids, seen })),

  history: (id: number, observationId: number) => req<HistoryRow[]>(`/api/protocols/${id}/data/${observationId}/history`),

  validate: (protocol_id: number, subject_id: string, visit: string, readings: Reading[]) =>
    req<{ ok: boolean; errors: Record<string, string>; warnings: CheckWarning[] }>("/api/data/validate", post({ protocol_id, subject_id, visit, readings })),
  enter: (protocol_id: number, subject_id: string, visit: string, readings: Reading[], reason?: string) =>
    req<{ saved: number; approved_unchanged: string[] }>("/api/data/enter", post({ protocol_id, subject_id, visit, readings, reason })),
  submit: (protocol_id: number, subject_id: string, visit: string) =>
    req<{ submitted: number; queries: { id: number; code: string; text: string }[] }>("/api/data/submit", post({ protocol_id, subject_id, visit })),
  seed: (id: number) => req<{ seeded: number; already: boolean }>(`/api/data/seed/${id}`, { method: "POST" }),

  dashboard: (id: number) => req<DashboardResponse>(`/api/dashboard/${id}`),
  queries360: (id: number, filters: { site?: string; raised_by?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => !!v) as [string, string][]);
    return req<Queries360>(`/api/dashboard/${id}/queries${q.toString() ? `?${q}` : ""}`);
  },
  pageStatus: (id: number) => req<PageStatus>(`/api/dashboard/${id}/page-status`),

  sap: (id: number) => req<SapResponse>(`/api/protocols/${id}/sap`),
  sapAdd: (id: number, body: SapItemIn) => req<SapItem>(`/api/protocols/${id}/sap`, post(body)),
  sapUpdate: (id: number, itemId: number, body: SapItemIn) =>
    req<SapItem>(`/api/protocols/${id}/sap/${itemId}`, { method: "PUT", body: JSON.stringify(body) }),
  sapDelete: (id: number, itemId: number) => req<{ deleted: number }>(`/api/protocols/${id}/sap/${itemId}`, { method: "DELETE" }),
  traceability: (id: number) => req<Traceability>(`/api/protocols/${id}/traceability`),
  traceabilityPdf: (id: number) => download(`/api/protocols/${id}/pdf/traceability`, `traceability_${id}.pdf`),
  standards: (id: number) => req<StandardsReport>(`/api/protocols/${id}/standards`),

  listingForms: (id: number) => req<{ forms: string[] }>(`/api/listing/${id}`),
  listing: (id: number, form: string) => req<ListingResponse>(`/api/listing/${id}/${encodeURIComponent(form)}`),
  listingExport: (id: number, form: string) => download(`/api/listing/${id}/${encodeURIComponent(form)}/export`, `listing_${id}_${form}.csv`),
  blankPdf: (id: number, opts: { annotated?: boolean; draft?: boolean } = {}) => {
    const q = new URLSearchParams(Object.entries(opts).filter(([, v]) => v).map(([k]) => [k, "true"]));
    const name = `${opts.annotated ? "annotated" : "blank"}_ecrf_${id}${opts.draft ? "_draft" : ""}.pdf`;
    return download(`/api/protocols/${id}/pdf/blank${q.toString() ? `?${q}` : ""}`, name);
  },
  casebookPdf: (subjectRef: number, code: string) => download(`/api/subjects/${subjectRef}/pdf`, `casebook_${code}.pdf`),

  queries: (status?: string) => req<QueryRow[]>(`/api/queries${status ? `?status=${status}` : ""}`),
  queriesPending: () => req<QueryPendingCount>("/api/queries/pending-count"),
  raiseQuery: (observationId: number, text: string) => req<QueryRow>(`/api/data/${observationId}/queries`, post({ text })),
  newQuery: (body: NewQuery) => req<QueryRow>("/api/queries", post(body)),
  answerQuery: (queryId: number, text: string, new_value?: string) =>
    req<QueryRow>(`/api/queries/${queryId}/answer`, post({ text, new_value: new_value === undefined || new_value === "" ? null : new_value })),
  closeQuery: (queryId: number, reason?: string) => req<QueryRow>(`/api/queries/${queryId}/close`, post({ reason: reason ?? null })),
  cancelQuery: (queryId: number, reason: string) => req<QueryRow>(`/api/queries/${queryId}/cancel`, post({ reason })),

  monitorReview: (id: number, subject_id: string, visit: string) =>
    req<{ reviewed: number }>(`/api/protocols/${id}/monitor-review`, post({ subject_id, visit })),
  signoffs: (id: number, subject_id?: string) =>
    req<{ meaning: string; rows: SignoffRow[] }>(`/api/protocols/${id}/signoffs${subject_id ? `?subject_id=${encodeURIComponent(subject_id)}` : ""}`),
  sign: (id: number, subject_id: string, visit: string, password: string) =>
    req<SignoffRow>(`/api/protocols/${id}/signoff`, post({ subject_id, visit, password })),
  studyLockState: (id: number) => req<StudyLockState>(`/api/protocols/${id}/study-lock`),
  studyLock: (id: number) => req<{ locked: boolean }>(`/api/protocols/${id}/study-lock`, { method: "POST" }),

  notifications: (filters: { protocol_id?: string; kind?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => !!v) as [string, string][]);
    return req<NotificationRow[]>(`/api/notifications${q.toString() ? `?${q}` : ""}`);
  },
  unreadNotifications: () => req<{ unread: number }>("/api/notifications/unread-count"),
  readNotification: (id: number) => req<{ read: number }>(`/api/notifications/${id}/read`, { method: "POST" }),
  readAllNotifications: (protocolId?: number) =>
    req<{ read: number }>(`/api/notifications/read-all${protocolId ? `?protocol_id=${protocolId}` : ""}`, { method: "POST" }),
};
