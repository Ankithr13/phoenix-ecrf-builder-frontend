'use client';

import { useRouter } from 'next/navigation';
import { mockStudies } from '@/app/utils/store';
import { Activity, Beaker, Users } from 'lucide-react';
import './SponsorStudies.css';

export default function SponsorStudies() {
  const router = useRouter();

  return (
    <div className="page-container animate-fade-in">
      <header className="page-header">
        <h1>Active Studies</h1>
        <p className="mono meta">Showing all ongoing clinical trials.</p>
      </header>

      <div className="studies-grid">
        {mockStudies.map((study) => (
          <div key={study.id} className="study-card" onClick={() => router.push(`/sponsor/studies/${study.id}`)}>
            <div className="study-card-header">
              <span className="mono study-id">{study.protocolId}</span>
              <span className="status-badge ready">Actively Enrolling Sites</span>
            </div>

            <h2 className="study-title">{study.name}</h2>

            <div className="study-meta">
              <div className="meta-item">
                <Beaker size={14} />
                <span className="mono">{study.indication}</span>
              </div>
              <div className="meta-item">
                <Activity size={14} />
                <span className="mono">{study.phase}</span>
              </div>
              <div className="meta-item">
                <Users size={14} />
                <span className="mono">{study.sites.length} Participating Sites</span>
              </div>
            </div>

            <div className="study-metrics">
              <div className="metric">
                <span className="metric-value">{study.sites.filter((s) => s.status === 'Ready').length}</span>
                <span className="metric-label mono">Ready</span>
              </div>
              <div className="metric">
                <span className="metric-value">{study.sites.filter((s) => s.status === 'Active').length}</span>
                <span className="metric-label mono">Active</span>
              </div>
              <div className="metric">
                <span className="metric-value warning">{study.sites.filter((s) => s.status === 'Blocked').length}</span>
                <span className="metric-label mono">Blocked</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
