'use client';

import { useState } from 'react';
import { mockDoctors } from '@/app/utils/store';
import { Search, SlidersHorizontal, ChevronRight, CheckCircle2, Clock, XCircle, FileText } from 'lucide-react';
import './FeasibilityTracking.css';

export default function FeasibilityTracking() {
  const [searchTerm, setSearchTerm] = useState('');

  // Filter for docs that actually have a feasibility in flight
  const feasibilityDocs = mockDoctors.filter((doc) => doc.feasibilitySent);

  const filteredDocs = feasibilityDocs.filter(
    (doc) =>
      doc.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      doc.hospital.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="page-container animate-fade-in">
      <header className="page-header">
        <h1>Feasibility Tracker</h1>
        <p className="mono meta">Monitor sent questionnaires and site responses.</p>
      </header>

      <div className="discovery-search-bar tracker-search">
        <Search size={20} className="search-icon" />
        <input
          type="text"
          placeholder="Search by investigator or site name..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="search-input"
        />
        <button className="action-btn icon-only ml-auto">
          <SlidersHorizontal size={18} />
        </button>
      </div>

      <div className="dashboard-content">
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Investigator / Site</th>
                <th>Status</th>
                <th>Sent Date</th>
                <th>Last Update</th>
                <th className="action-cell"></th>
              </tr>
            </thead>
            <tbody>
              {filteredDocs.map((doc) => (
                <tr key={doc.id} className="table-row actionable">
                  <td>
                    <div className="cell-primary">{doc.name}</div>
                    <div className="cell-secondary mono">{doc.hospital}</div>
                  </td>
                  <td>
                    <div className="flex-center gap-8">
                      {doc.feasibilityStatus === 'Submitted' && <CheckCircle2 size={16} className="text-ready" />}
                      {doc.feasibilityStatus === 'Pending' && <Clock size={16} className="text-pending" />}
                      {doc.feasibilityStatus === 'Rejected' && <XCircle size={16} className="text-danger" />}
                      <span
                        className={`status-badge ${
                          doc.feasibilityStatus === 'Submitted'
                            ? 'ready'
                            : doc.feasibilityStatus === 'Rejected'
                              ? 'blocked'
                              : 'active'
                        }`}
                      >
                        {doc.feasibilityStatus}
                      </span>
                    </div>
                    {doc.feasibilityStatus === 'Submitted' && (
                      <div className="cell-secondary text-ready mt-1">Review required</div>
                    )}
                  </td>
                  <td>
                    <div className="cell-primary mono">
                      Oct {doc.feasibilityStatus === 'Submitted' ? '15' : '22'}, 2026
                    </div>
                  </td>
                  <td>
                    <div className="cell-secondary mono">
                      {doc.feasibilityStatus === 'Submitted'
                        ? '2 days ago'
                        : doc.feasibilityStatus === 'Rejected'
                          ? '5 hours ago'
                          : 'No updates'}
                    </div>
                  </td>
                  <td className="action-cell">
                    {doc.feasibilityStatus === 'Submitted' ? (
                      <button className="icon-btn tooltip-parent">
                        <FileText size={18} />
                      </button>
                    ) : (
                      <ChevronRight size={18} className="row-action-icon" />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
