import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { DraftResponse, GuidelineRow, LibraryRow, StandardsReport } from "../api/types";

/* The form checked against Phoenix's own standards: the eCRF Completion
   Guidelines (form by form) and the CRF library. Read only; it never changes
   the form. Loads when opened, because most visits to Review don't need it. */

const GUIDE_STATUS: Record<GuidelineRow["status"], { cls: string; label: string }> = {
  covered: { cls: "badge-teal", label: "covered by the system" },
  present: { cls: "badge-teal", label: "present" },
  partial: { cls: "badge-amber", label: "partly there" },
  missing: { cls: "badge-rust", label: "missing" },
  not_in_form: { cls: "badge-draft", label: "not on this form" },
};

const LIB_STATUS: Record<LibraryRow["result"], { cls: string; label: string }> = {
  matches: { cls: "badge-teal", label: "matches" },
  differs: { cls: "badge-amber", label: "differs" },
  not_in_library: { cls: "badge-draft", label: "not in library" },
};

type ReportState = { key: string; report: StandardsReport } | { key: string; error: string };

export default function StandardsPanel({ protocolId, version, state }: {
  protocolId: number;
  version: DraftResponse["version"];
  state: DraftResponse["state"];
}) {
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState<ReportState | null>(null);
  const [showAll, setShowAll] = useState(false);
  const reportKey = JSON.stringify([protocolId, version, state]);

  useEffect(() => {
    if (!open) return;
    let active = true;
    api.standards(protocolId).then(
      (report) => { if (active) setLoaded({ key: reportKey, report }); },
      (error) => { if (active) setLoaded({ key: reportKey, error: error instanceof Error ? error.message : String(error) }); },
    );
    return () => { active = false; };
  }, [open, protocolId, reportKey]);

  const current = loaded?.key === reportKey ? loaded : null;
  const report = current && "report" in current ? current.report : null;
  const error = current && "error" in current ? current.error : null;
  const s = report?.summary;
  const libRows = report ? report.library.filter((r) => showAll || r.result !== "matches") : [];

  return (
    <details className="panel mt-4" onToggle={(e) => {
      setOpen(e.currentTarget.open);
      if (!e.currentTarget.open) setLoaded(null);
    }}>
      <summary>Check against Phoenix's standards</summary>
      <div className="panel-body">
        {!report && !error && <p className="muted small">Checking…</p>}
        {error && <p className="error small">{error}</p>}
        {report && s && (
          <>
            <p className="small muted">
              Form version {report.version} ({report.state}) compared with {report.references.guidelines} and{" "}
              {report.references.library}. Nothing here changes the form.
            </p>
            <div className="row row-wrap mt-3" style={{ gap: "var(--s-5)" }}>
              <div>
                <div className="small muted">Completion Guidelines</div>
                <div className="strong">{s.guideline_percent ?? "—"}%</div>
                <div className="small muted">{s.guideline_found} of {s.guideline_items} expected items found</div>
              </div>
              <div>
                <div className="small muted">CRF library</div>
                <div className="strong">{s.library_match_percent ?? "—"}%</div>
                <div className="small muted">
                  {s.library_matches} of {s.in_library} library fields match exactly · {s.fields - s.in_library} fields are study-specific
                </div>
              </div>
            </div>

            <h3 className="mt-4">Completion Guidelines, form by form</h3>
            <table className="table mt-2">
              <thead><tr><th>Form</th><th>Status</th><th>Found</th><th>Missing</th></tr></thead>
              <tbody>
                {report.guidelines.map((g) => (
                  <tr key={g.form}>
                    <td>
                      <div className="strong">{g.form}</div>
                      <div className="small muted">{g.system ?? g.note}</div>
                    </td>
                    <td><span className={`badge ${GUIDE_STATUS[g.status].cls}`}>{GUIDE_STATUS[g.status].label}</span>
                      {g.status === "not_in_form" && <div className="small muted">only if the protocol needs it</div>}
                    </td>
                    <td className="small">{g.found.join(", ") || "—"}</td>
                    <td className="small">
                      {g.missing.length === 0 ? "—" : g.missing.map((item) => (
                        <div key={item}>
                          {item}
                          {g.missing_visits?.[item] && <div className="muted">{g.missing_visits[item].join(", ")}</div>}
                        </div>
                      ))}
                      {!g.missing_visits && g.visits_without && g.visits_without.length > 0 && (
                        <div className="muted">No visit date on: {g.visits_without.join(", ")}</div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="row row-wrap mt-4" style={{ justifyContent: "space-between" }}>
              <h3>CRF library, field by field</h3>
              <label className="small row" style={{ gap: "var(--s-1)" }}>
                <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} />
                show matching fields too
              </label>
            </div>
            <table className="table mt-2">
              <thead><tr><th>Field</th><th>Visits</th><th>Library field</th><th>Result</th></tr></thead>
              <tbody>
                {libRows.map((r) => (
                  <tr key={JSON.stringify([r.field, r.domain, r.library_field])}>
                    <td className="strong">{r.field}</td>
                    <td className="small muted">{r.visits.join(", ")}</td>
                    <td className="small">{r.library_field ? <>{r.library_field}<div className="muted">{r.domain}</div></> : "—"}</td>
                    <td>
                      <span className={`badge ${LIB_STATUS[r.result].cls}`}>{LIB_STATUS[r.result].label}</span>
                      {r.differences.map((d) => <div className="small" key={d}>{d}</div>)}
                    </td>
                  </tr>
                ))}
                {libRows.length === 0 && <tr><td colSpan={4} className="muted small">Every library field matches.</td></tr>}
              </tbody>
            </table>
          </>
        )}
      </div>
    </details>
  );
}
