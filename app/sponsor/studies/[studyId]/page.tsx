'use client';

import { useState, use } from 'react';
import { useRouter } from 'next/navigation';
import { mockStudies } from '@/app/utils/store';
import {
  ChevronRight,
  Search,
  SlidersHorizontal,
  ArrowLeft,
  Plus,
  Settings2,
  GripVertical,
  FileText,
} from 'lucide-react';
import './SponsorDashboard.css';
import { formatDistanceToNow } from 'date-fns';

type Tab = 'sites' | 'form-builder';

export default function SponsorDashboard({ params }: { params: Promise<{ studyId: string }> }) {
  const { studyId } = use(params);
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<Tab>('sites');

  const study = mockStudies.find((s) => s.id === studyId) || mockStudies[0];

  const renderTabNavigation = () => (
    <nav className="detail-tabs mt-24">
      <button className={`tab-btn ${activeTab === 'sites' ? 'active' : ''}`} onClick={() => setActiveTab('sites')}>
        Enrolled Sites
      </button>
      <button
        className={`tab-btn ${activeTab === 'form-builder' ? 'active' : ''}`}
        onClick={() => setActiveTab('form-builder')}
      >
        Form Builder
      </button>
    </nav>
  );

  const renderSitesList = () => (
    <div className="tab-pane animate-fade-in">
      <div className="dashboard-content">
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Site ID / Name</th>
                <th>Principal Investigator</th>
                <th>Status</th>
                <th>Readiness</th>
                <th>Next Action</th>
                <th>Last Activity</th>
                <th className="action-cell"></th>
              </tr>
            </thead>
            <tbody>
              {study.sites.map((site) => (
                <tr
                  key={site.id}
                  className="table-row actionable"
                  onClick={() => router.push(`/sponsor/studies/${study.id}/site/${site.id}`)}
                >
                  <td>
                    <div className="cell-primary">{site.name}</div>
                    <div className="cell-secondary mono">{site.id.toUpperCase()}</div>
                  </td>
                  <td>
                    <div className="cell-primary">{site.piName}</div>
                  </td>
                  <td>
                    <span className={`status-badge ${site.status.toLowerCase()}`}>{site.status}</span>
                    {site.status === 'Blocked' && site.blockerReason && (
                      <div className="cell-secondary text-danger mt-1">{site.blockerReason}</div>
                    )}
                  </td>
                  <td>
                    <div className="readiness-metrics">
                      <div className={`metric-pill ${site.feasibilityComplete ? 'complete' : 'pending'}`}>
                        <span className="mono">Fes</span>
                      </div>
                      <div
                        className={`metric-pill ${site.documentsCompleted === site.documentsTotal ? 'complete' : 'pending'}`}
                      >
                        <span className="mono">
                          {site.documentsCompleted}/{site.documentsTotal} Doc
                        </span>
                      </div>
                    </div>
                  </td>
                  <td>
                    <div className="cell-primary">{site.nextAction}</div>
                  </td>
                  <td>
                    <div className="cell-secondary mono">
                      {formatDistanceToNow(site.lastActivityAt, { addSuffix: true })}
                    </div>
                  </td>
                  <td className="action-cell">
                    <ChevronRight size={18} className="row-action-icon" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderFormBuilder = () => (
    <div className="tab-pane animate-fade-in builder-pane">
      <div className="builder-layout">
        <div className="builder-canvas card">
          <div className="builder-header">
            <div>
              <h3>{study.protocolId} Feasibility Questionnaire</h3>
              <p className="mono meta mt-8">
                Drag components to arrange the standard questionnaire for all invited sites.
              </p>
            </div>
            <button className="btn-outline">Preview Form</button>
          </div>

          <div className="builder-questions">
            <div className="builder-item">
              <div className="drag-handle">
                <GripVertical size={16} />
              </div>
              <div className="item-content">
                <div className="item-type mono">Number Input</div>
                <h4>Estimated monthly patient enrollment</h4>
              </div>
              <button className="icon-btn">
                <Settings2 size={16} />
              </button>
            </div>

            <div className="builder-item">
              <div className="drag-handle">
                <GripVertical size={16} />
              </div>
              <div className="item-content">
                <div className="item-type mono">Single Select</div>
                <h4>Does the site have a -80°C freezer for sample storage?</h4>
              </div>
              <button className="icon-btn">
                <Settings2 size={16} />
              </button>
            </div>

            <div className="builder-item">
              <div className="drag-handle">
                <GripVertical size={16} />
              </div>
              <div className="item-content">
                <div className="item-type mono">Single Select</div>
                <h4>Primary IRB Type</h4>
                <div className="item-preview mono">Options: Local IRB, Central IRB</div>
              </div>
              <button className="icon-btn">
                <Settings2 size={16} />
              </button>
            </div>

            <div className="builder-add-area">
              <button className="btn-full dashed">
                <Plus size={16} /> Add New Question
              </button>
            </div>
          </div>
        </div>

        <aside className="builder-sidebar card">
          <h4 className="sidebar-title">Component Library</h4>
          <div className="component-list">
            <div className="component-pill">
              <FileText size={14} /> Text Input
            </div>
            <div className="component-pill">
              <FileText size={14} /> Number Input
            </div>
            <div className="component-pill">
              <FileText size={14} /> Single Select
            </div>
            <div className="component-pill">
              <FileText size={14} /> Multiple Choice
            </div>
            <div className="component-pill">
              <FileText size={14} /> File Upload
            </div>
            <div className="component-pill">
              <FileText size={14} /> Date Picker
            </div>
          </div>
        </aside>
      </div>
    </div>
  );

  return (
    <div className="page-container detail-page animate-fade-in">
      <header className="page-header sticky-header">
        <button className="back-link mono" onClick={() => router.push('/sponsor/studies')}>
          <ArrowLeft size={14} /> Back to Active Studies
        </button>
        <div className="detail-header-content">
          <div>
            <div className="header-breadcrumbs mono">{study.protocolId} / Dashboard</div>
            <div className="title-row">
              <h1>{study.name}</h1>
              <div className="dashboard-actions">
                <button className="action-btn icon-only">
                  <Search size={18} />
                </button>
                <button className="action-btn">
                  <SlidersHorizontal size={18} />
                  <span>Filter Sites</span>
                </button>
                <button className="recruit-btn" onClick={() => router.push(`/sponsor/discovery?studyId=${study.id}`)}>
                  <Plus size={16} /> Recruit Sites
                </button>
              </div>
            </div>
          </div>
          {renderTabNavigation()}
        </div>
      </header>

      <div className="detail-content">
        {activeTab === 'sites' && renderSitesList()}
        {activeTab === 'form-builder' && renderFormBuilder()}
      </div>
    </div>
  );
}
