import { useId } from "react";

interface Props {
  title: string;
  description: string;
  columns: string[];
  empty: string;
  statuses?: string[];
  searchLabel?: string;
  availability?: string;
}
export default function PendingDataTable({ title, description, columns, empty, statuses, searchLabel, availability = "Not connected yet" }: Props) {
  const id = useId();
  return <section className="workspace-study-panel" aria-labelledby={id}>
    <div className="workspace-panel-heading">
      <div><h2 id={id}>{title}</h2><p>{description}</p></div>
      <span className="pill">{availability}</span>
    </div>
    {(searchLabel || statuses) && <div className="pending-table-filters">
      {searchLabel && <label><span className="label">{searchLabel}</span><input className="input" type="search" placeholder="Search…" disabled /></label>}
      {statuses && <label><span className="label">Status</span><select className="input" disabled>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>}
    </div>}
    <div className="workspace-table-wrap">
      <table className="workspace-table">
        <caption className="workspace-visually-hidden">{title} — no records loaded</caption>
        <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
        <tbody><tr><td colSpan={columns.length}><div className="workspace-empty"><h3>No updates to display</h3><p>{empty}</p></div></td></tr></tbody>
      </table>
    </div>
  </section>;
}
