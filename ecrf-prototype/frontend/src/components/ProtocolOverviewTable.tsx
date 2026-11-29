import { Link } from "react-router-dom";
import type { ProtocolListItem } from "../api/types";
import { useAuth } from "../auth/useAuth";
import { matchesProtocol, nextProtocolAction, PROTOCOL_FILTERS, PROTOCOL_STAGE_LABELS, protocolStage, protocolUploadDate, type ProtocolFilter } from "../workspace/protocolPresentation";
import Icon from "./Icon";

export default function ProtocolOverviewTable({ protocols, loading, filter, search, onFilter }: {
  protocols: ProtocolListItem[] | null;
  loading: boolean;
  filter: ProtocolFilter;
  search: string;
  onFilter: (value: ProtocolFilter) => void;
}) {
  const { can } = useAuth();
  const matching = (protocols ?? []).filter((protocol) => matchesProtocol(protocol, filter, search));
  const recent = matching.slice().sort((a, b) => (Date.parse(b.uploaded_at) || 0) - (Date.parse(a.uploaded_at) || 0) || b.id - a.id).slice(0, 5);
  const destination = new URLSearchParams({ stage: filter, search });
  const empty = loading ? "Loading protocols…" : protocols === null ? "Protocol records unavailable" : protocols.length === 0 ? "No protocols yet" : "No matching protocols";
  return <section className="workspace-study-panel" aria-labelledby="workspace-protocols-title">
    <div className="workspace-panel-heading"><div><h2 id="workspace-protocols-title">Recent protocols</h2><p>Your latest uploads and their current form status.</p></div><Link to={`/sponsor/protocols?${destination}`}>View all protocols <span aria-hidden="true">→</span></Link></div>
    <div className="workspace-filters" role="group" aria-label="Filter protocols">{PROTOCOL_FILTERS.map((item) => <button key={item.value} type="button" aria-pressed={filter === item.value} className={filter === item.value ? "selected" : ""} onClick={() => onFilter(item.value)}>{item.label}<span>{protocols === null ? "—" : protocols.filter((protocol) => matchesProtocol(protocol, item.value, search)).length}</span></button>)}</div>
    <div className="workspace-table-wrap"><table className="workspace-table"><caption className="workspace-visually-hidden">Five most recent matching protocol uploads</caption>
      <thead><tr><th scope="col">Protocol</th><th scope="col">Pages</th><th scope="col">Form status</th><th scope="col">Uploaded</th><th scope="col" className="workspace-table-action">Action</th></tr></thead>
      <tbody>{recent.map((protocol) => {
        const action = nextProtocolAction(protocol, can);
        const stage = protocolStage(protocol);
        const extracting = protocol.job?.status === "queued" || protocol.job?.status === "running";
        return <tr key={protocol.id}>
          <th scope="row"><div className="workspace-study-name"><span className="workspace-study-symbol"><Icon name="forms" className="workspace-icon" /></span><Link to={action.to}>{protocol.name}<span className="workspace-cell-note">Protocol #{protocol.id}</span></Link></div></th>
          <td>{protocol.pages}</td><td><span className={`workspace-status ${stage}`}>{extracting ? protocol.job?.status === "queued" ? "Queued for extraction" : "Extracting…" : PROTOCOL_STAGE_LABELS[stage]}</span>{protocol.latest_version !== null && <span className="workspace-cell-note">Version {protocol.latest_version}</span>}</td>
          <td>{protocolUploadDate(protocol.uploaded_at)}</td><td className="workspace-table-action">{extracting ? <span role="status">Extraction in progress</span> : <Link to={action.to}>{action.label} <span aria-hidden="true">›</span></Link>}</td>
        </tr>;
      })}{!recent.length && <tr><td colSpan={5}><div className="workspace-empty" role="status"><h3>{empty}</h3><p>{loading ? "Fetching your workspace records." : protocols === null ? "Refresh the dashboard to retry." : protocols.length === 0 ? "Upload a protocol PDF to begin." : "Try a different search or form status."}</p>{protocols?.length === 0 && can("protocol.upload") && <Link className="btn btn-secondary btn-sm" to="/sponsor/upload">Upload Protocol</Link>}</div></td></tr>}</tbody>
    </table></div>
    {matching.length > recent.length && <p className="workspace-protocol-count">Showing {recent.length} of {matching.length} matching protocols. Open View all protocols for the complete list.</p>}
  </section>;
}
