import { Link } from "react-router-dom";
import PendingDataTable from "../components/PendingDataTable";
import "../styles/pending-workflows.css";

export default function ClinicalDataReview() {
  return <div className="page pending-workspace">
    <div className="page-head">
      <p className="study-eyebrow">Submitted hospital forms</p>
      <h1 className="page-title">Clinical Data Review</h1>
      <p className="muted small">Verify completed eCRFs submitted by hospitals and follow up on answers that need clarification.</p>
    </div>
    <p className="pending-notice" role="note">The completed-form inbox is not connected yet. Forms still being filled in will be tracked in eCRF Status.</p>
    <PendingDataTable
      title="Completed forms awaiting review"
      description="Only forms explicitly completed and submitted by the hospital will appear in this inbox."
      searchLabel="Search hospital, patient, or protocol"
      statuses={["All review statuses", "Needs review", "Reviewed", "Clarification needed"]}
      columns={["Hospital", "Study / protocol", "Patient", "Visit", "Submitted", "Review status", "Action"]}
      empty="No completed submissions are loaded. Saved entries alone do not mark a hospital form complete."
    />
    <div className="row row-wrap mt-4">
      <Link className="btn btn-secondary btn-sm" to="/sponsor/ecrf-status">Track hospital progress</Link>
      <Link className="btn btn-secondary btn-sm" to="/sponsor/protocols">Open existing protocol workspace</Link>
    </div>
  </div>;
}
