import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { useWorkspaceOverview, type WorkspaceCounts } from "../hooks/useWorkspaceOverview";
import ProtocolOverviewTable from "../components/ProtocolOverviewTable";
import { protocolFilter } from "../workspace/protocolPresentation";
import Icon, { type IconName } from "../components/Icon";
import "../styles/workspace.css";

const METRICS: { key: keyof WorkspaceCounts; label: string; note: string; icon: IconName; tone: string; to: string }[] = [
  { key: "protocols", label: "Total protocols", note: "Protocol documents in your workspace", icon: "protocols", tone: "blue", to: "/sponsor/protocols" },
  { key: "unextracted_protocols", label: "Awaiting extraction", note: "Protocols without an extracted form", icon: "forms", tone: "teal", to: "/sponsor/ecrfs?stage=not_extracted" },
  { key: "pending_reviews", label: "Pending eCRF reviews", note: "Protocols awaiting form review or lock", icon: "visits", tone: "amber", to: "/sponsor/ecrfs?stage=draft" },
  { key: "queries_for_me", label: "Queries needing you", note: "Your organisation’s turn to respond", icon: "queries", tone: "blue", to: "/sponsor/queries" },
];

export default function WorkspaceDashboard() {
  const { can } = useAuth();
  const { overview, refreshing, error, refresh } = useWorkspaceOverview();
  const [params, setParams] = useSearchParams();
  const filter = protocolFilter(params.get("stage"));
  const search = params.get("search") ?? "";
  const update = (name: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value && !(name === "stage" && value === "all")) next.set(name, value); else next.delete(name);
    setParams(next, { replace: true });
  };
  const today = new Date().toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });

  return (
    <div className="workspace-dashboard">
      <header className="workspace-topbar"><nav className="workspace-breadcrumb" aria-label="Breadcrumb"><span>Workspace</span><Icon name="chevron" className="workspace-icon" /><strong aria-current="page">Dashboard</strong></nav>
        <div className="workspace-tools">
          <label className="workspace-search"><Icon name="search" className="workspace-icon" /><input type="search" aria-label="Search protocols" placeholder="Search protocols…" value={search} onChange={(event) => update("search", event.target.value)} /></label>
          <button className="workspace-refresh" type="button" onClick={refresh} disabled={refreshing} aria-label="Refresh dashboard" title="Refresh dashboard"><Icon name="refresh" className="workspace-icon" /></button>
        </div>
      </header>
      <div className="workspace-body" aria-busy={refreshing}>
        <div className="workspace-heading">
          <div><p className="study-eyebrow"><span aria-hidden="true">●</span> Workspace overview</p><h1>Protocol overview</h1><p>Track your protocols, review forms, and follow up on the work that needs you.</p></div>
          <div className="workspace-actions"><span className="workspace-date"><Icon name="visits" className="workspace-icon" />{today}</span>{can("protocol.upload") && <Link className="workspace-create" to="/sponsor/upload"><Icon name="upload" className="workspace-icon" />Upload Protocol</Link>}</div>
        </div>
        {error && <div className="workspace-error" role="alert"><strong>Couldn’t load your overview.</strong><p>{error}</p><button type="button" className="btn btn-secondary btn-sm mt-3" onClick={refresh} disabled={refreshing}>Try again</button></div>}
        <div className="workspace-metrics">
          {METRICS.map((metric) => (
            <Link className="workspace-metric" to={metric.to} key={metric.key}>
              <div className="workspace-metric-heading"><span>{metric.label}</span><span className={`workspace-metric-icon ${metric.tone}`}><Icon name={metric.icon} className="workspace-icon" /></span></div>
              <strong className="workspace-metric-value">{overview?.counts[metric.key]?.toLocaleString() ?? "—"}</strong>
              <span className="workspace-metric-note">{metric.key === "queries_for_me" && !(can("query.raise") || can("query.answer") || can("query.close")) ? "Not available for your role" : metric.note}</span>
            </Link>
          ))}
        </div>
        <ProtocolOverviewTable protocols={overview?.protocols ?? null} loading={refreshing} filter={filter} search={search} onFilter={(value) => update("stage", value)} />
        {overview && <div className="workspace-footer"><span>{overview.counts.locked_protocols} protocol{overview.counts.locked_protocols === 1 ? " has" : "s have"} locked forms · {overview.counts.unextracted_protocols} awaiting extraction</span><Link to={can("protocol.upload") ? "/sponsor/upload" : "/sponsor/protocols"}><Icon name="upload" className="workspace-icon" />{can("protocol.upload") ? "Upload Protocol" : "View protocols"}</Link></div>}
      </div>
    </div>
  );
}
