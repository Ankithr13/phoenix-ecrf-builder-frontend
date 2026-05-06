'use client';

import { useState, use } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { mockStudies } from '@/app/utils/store';
import { ArrowLeft, CheckCircle2, Clock, UploadCloud, FileSignature, Download } from 'lucide-react';
import './StudySiteDetail.css';

type Tab = 'overview' | 'tasks' | 'feasibility' | 'documents' | 'activity';

export default function StudySiteDetail({ params }: { params: Promise<{ studyId: string; siteId: string }> }) {
  const { studyId, siteId } = use(params);
  const router = useRouter();
  const pathname = usePathname();
  const isSponsor = pathname.startsWith('/sponsor');

  const [activeTab, setActiveTab] = useState<Tab>('overview');

  const study = mockStudies.find((s) => s.id === studyId) || mockStudies[0];
  const site = study.sites.find((s) => s.id === siteId) || study.sites[0];

  const goBack = () => {
    if (isSponsor) router.push(`/sponsor/studies/${study.id}`);
    else router.push('/site/tasks');
  };

  const renderTabNavigation = () => (
    <nav className="detail-tabs">
      {(['overview', 'tasks', 'feasibility', 'documents', 'activity'] as Tab[]).map((tab) => (
        <button key={tab} className={`tab-btn ${activeTab === tab ? 'active' : ''}`} onClick={() => setActiveTab(tab)}>
          {tab}
        </button>
      ))}
    </nav>
  );

  const renderOverview = () => (
    <div className="tab-pane animate-fade-in">
      <div className="overview-grid">
        <div className="card stat-card">
          <span className="mono label">Current Status</span>
          <div className="stat-value">
            <span className={`status-badge ${site.status.toLowerCase()}`}>{site.status}</span>
          </div>
          {site.blockerReason && <p className="text-danger mt-12">{site.blockerReason}</p>}
        </div>

        <div className="card stat-card">
          <span className="mono label">Next Action</span>
          <div className="stat-value text">{site.nextAction}</div>
        </div>

        <div className="card stat-card">
          <span className="mono label">Readiness</span>
          <div className="progress-metrics">
            <div className="metric-row">
              <span className="mono">Feasibility</span>
              {site.feasibilityComplete ? (
                <CheckCircle2 size={16} className="text-ready" />
              ) : (
                <Clock size={16} className="text-pending" />
              )}
            </div>
            <div className="metric-row">
              <span className="mono">Documents</span>
              <span className="mono">
                {site.documentsCompleted} / {site.documentsTotal}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  const [feasibilitySubmitted, setFeasibilitySubmitted] = useState(site.feasibilityComplete);

  const renderFeasibility = () => (
    <div className="tab-pane animate-fade-in">
      <div className="card document-card">
        <div className="card-header">
          <h3>Site Feasibility Questionnaire</h3>
          <span className={`status-badge ${feasibilitySubmitted ? 'ready' : 'active'}`}>
            {feasibilitySubmitted ? 'Submitted' : 'Pending'}
          </span>
        </div>

        <form className="feasibility-form">
          <div className="form-group">
            <label>1. Estimated monthly patient enrollment</label>
            <input
              type="number"
              disabled={feasibilitySubmitted}
              defaultValue={feasibilitySubmitted ? 12 : undefined}
              placeholder="e.g. 10"
            />
          </div>
          <div className="form-group">
            <label>2. Does the site have a -80°C freezer for sample storage?</label>
            <select disabled={feasibilitySubmitted} defaultValue={feasibilitySubmitted ? 'yes' : ''}>
              <option value="" disabled>
                Select option
              </option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </select>
          </div>
          <div className="form-group">
            <label>3. Primary IRB Type</label>
            <select disabled={feasibilitySubmitted} defaultValue={feasibilitySubmitted ? 'central' : ''}>
              <option value="" disabled>
                Select option
              </option>
              <option value="local">Local IRB</option>
              <option value="central">Central IRB (e.g. WCG, Advarra)</option>
            </select>
          </div>

          {!feasibilitySubmitted && !isSponsor && (
            <div className="form-actions mt-24">
              <button type="button" className="btn-outline">
                Save Draft
              </button>
              <button type="button" className="btn-full" onClick={() => setFeasibilitySubmitted(true)}>
                Submit to Sponsor
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  );

  const renderDocuments = () => {
    const docs = [
      { name: 'Confidentiality Agreement (CDA)', status: 'Executed', date: 'Oct 12, 2026', version: 'v2.0' },
      { name: 'Principal Investigator CV', status: 'Approved', date: 'Oct 14, 2026', version: 'v1.0' },
      { name: 'Clinical Trial Agreement (CTA)', status: 'Needs Signature', date: 'Oct 18, 2026', version: 'v1.2' },
      { name: 'Site Budget', status: 'Under Review', date: 'Oct 20, 2026', version: 'v3.1' },
      { name: 'IRB Approval Letter', status: 'Missing', date: '--', version: '--' },
    ];

    return (
      <div className="tab-pane animate-fade-in">
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Document Name</th>
                <th>Status</th>
                <th>Version</th>
                <th>Last Updated</th>
                <th className="action-cell"></th>
              </tr>
            </thead>
            <tbody>
              {docs.map((doc) => (
                <tr key={doc.name}>
                  <td>
                    <div className="cell-primary">{doc.name}</div>
                  </td>
                  <td>
                    <span
                      className={`status-badge ${
                        doc.status === 'Executed' || doc.status === 'Approved'
                          ? 'ready'
                          : doc.status === 'Missing'
                            ? 'blocked'
                            : 'active'
                      }`}
                    >
                      {doc.status}
                    </span>
                  </td>
                  <td>
                    <div className="mono cell-secondary">{doc.version}</div>
                  </td>
                  <td>
                    <div className="mono cell-secondary">{doc.date}</div>
                  </td>
                  <td className="action-cell">
                    {doc.status === 'Needs Signature' ? (
                      <button className="icon-btn">
                        <FileSignature size={18} />
                      </button>
                    ) : doc.status === 'Missing' ? (
                      <button className="icon-btn">
                        <UploadCloud size={18} />
                      </button>
                    ) : (
                      <button className="icon-btn">
                        <Download size={18} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  };

  const renderActivity = () => {
    const events = [
      {
        date: 'Oct 22, 2026 14:30',
        user: 'System',
        action: 'Status changed to Blocked - Contract Negotiation Stalled',
      },
      { date: 'Oct 20, 2026 09:15', user: 'James Chen (Site)', action: 'Uploaded new version: Site Budget v3.1' },
      { date: 'Oct 18, 2026 11:00', user: 'Sponsor Admin', action: 'Sent CTA for PI Signature' },
      { date: 'Oct 15, 2026 16:45', user: 'James Chen (Site)', action: 'Submitted Feasibility Questionnaire' },
      { date: 'Oct 10, 2026 10:00', user: 'Sponsor Admin', action: 'Site Invited to participate' },
    ];

    return (
      <div className="tab-pane animate-fade-in">
        <div className="timeline">
          {events.map((evt, idx) => (
            <div key={idx} className="timeline-item">
              <div className="timeline-marker"></div>
              <div className="timeline-content">
                <div className="timeline-header">
                  <span className="timeline-user">{evt.user}</span>
                  <span className="mono timeline-date">{evt.date}</span>
                </div>
                <p className="timeline-action">{evt.action}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="page-container detail-page animate-fade-in">
      <header className="page-header sticky-header">
        <button className="back-link mono" onClick={goBack}>
          <ArrowLeft size={14} /> Back
        </button>
        <div className="detail-header-content">
          <div>
            <div className="header-breadcrumbs mono">
              {study.protocolId} / Sites / {site.id.toUpperCase()}
            </div>
            <h1>{site.name}</h1>
            <p className="mono meta">PI: {site.piName}</p>
          </div>
          {renderTabNavigation()}
        </div>
      </header>

      <div className="detail-content">
        {activeTab === 'overview' && renderOverview()}
        {activeTab === 'tasks' && (
          <div className="tab-pane">Tasks view not implemented in this prototype step. See overview/documents.</div>
        )}
        {activeTab === 'feasibility' && renderFeasibility()}
        {activeTab === 'documents' && renderDocuments()}
        {activeTab === 'activity' && renderActivity()}
      </div>
    </div>
  );
}
