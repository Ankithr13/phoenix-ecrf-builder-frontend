'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import DashboardLayout from '../../components/dashboardlayout';
import { Users, ArrowRight, Activity, PlusCircle, Search, Layers } from 'lucide-react';

export default function MyTrialsPage() {
  const router = useRouter();
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const phoenixOrange = '#FB923C';
  const phoenixGray = '#6B7280';

  const trials = [
    {
      id: 'PX-8821',
      title: 'Phase III Oncology: EGFR+ NSCLC',
      status: 'Enrolling',
      sites: 12,
      patients: 142,
      lastUpdated: '2 hours ago',
      color: '#10B981',
    },
    {
      id: 'PX-9902',
      title: 'Phase II Immunotherapy: Renal Cell',
      status: 'Setup',
      sites: 5,
      patients: 0,
      lastUpdated: '1 day ago',
      color: phoenixOrange,
    },
    {
      id: 'PX-4410',
      title: 'Phase I Safety: Rare Disease G-14',
      status: 'Completed',
      sites: 24,
      patients: 310,
      lastUpdated: '3 weeks ago',
      color: phoenixGray,
    },
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Integrated Header System */}
      <header style={headerSection}>
        <div style={{ flex: 1 }}>
          <div style={breadcrumb}>Phoenix Clinical Intelligence</div>
          <h1 style={siteTitle}>Trials Portfolio</h1>
          <div style={metaGrid}>
            <div style={metaItem}>
              <Layers size={14} color={phoenixOrange} /> {trials.length} Active Protocols
            </div>
            <div style={metaItem}>
              <Users size={14} color={phoenixOrange} /> 452 Enrolled Patients
            </div>
            <div style={metaItem}>
              <Activity size={14} color={phoenixOrange} /> 94% Retention Avg.
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <div style={searchWrapper}>
            <Search size={16} color={phoenixGray} />
            <input type="text" placeholder="Search ID or Indication..." style={searchField} />
          </div>
          <button onClick={() => router.push('/dashboard/create_new_study')} style={orangeActionBtn}>
            <PlusCircle size={18} /> New Protocol
          </button>
        </div>
      </header>

      {/* Trial List Labels */}
      <div style={tableHeaderRow}>
        <div style={{ flex: 2 }}>Protocol Details</div>
        <div style={{ flex: 1 }}>Metrics</div>
        <div style={{ width: '150px' }}>Last Updated</div>
        <div style={{ width: '120px', textAlign: 'right' }}>Actions</div>
      </div>

      {/* Trials List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {trials.map((trial) => (
          <div
            key={trial.id}
            onClick={() => router.push(`/dashboard/trials/${trial.id}`)}
            onMouseEnter={() => setHoveredId(trial.id)}
            onMouseLeave={() => setHoveredId(null)}
            style={{
              ...trialRowStyle,
              borderColor: hoveredId === trial.id ? phoenixOrange : '#E5E7EB',
              backgroundColor: hoveredId === trial.id ? '#FFFBF9' : 'white',
            }}
          >
            {/* Left: Info */}
            <div style={{ flex: 2 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                <span style={idBadge}>{trial.id}</span>
                <span
                  style={{
                    ...statusTag,
                    backgroundColor: `${trial.color}15`,
                    color: trial.color,
                    border: `1px solid ${trial.color}30`,
                  }}
                >
                  {trial.status}
                </span>
              </div>
              <h3 style={trialTitleText}>{trial.title}</h3>
            </div>

            {/* Middle: Stats */}
            <div style={{ flex: 1, display: 'flex', gap: '24px' }}>
              <div style={statColumn}>
                <span style={statLabel}>Sites</span>
                <span style={statValue}>{trial.sites}</span>
              </div>
              <div style={statColumn}>
                <span style={statLabel}>Enrolled</span>
                <span style={statValue}>{trial.patients}</span>
              </div>
            </div>

            {/* Right: Meta & Actions */}
            <div style={{ width: '150px', fontSize: '13px', color: phoenixGray, fontWeight: '600' }}>
              {trial.lastUpdated}
            </div>

            <div style={{ width: '120px', display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  router.push('/dashboard');
                }}
                style={iconCircleBtn}
                title="Analytics"
              >
                <Activity size={16} />
              </button>
              <div
                style={{
                  ...navIcon,
                  color: hoveredId === trial.id ? phoenixOrange : phoenixGray,
                }}
              >
                <ArrowRight size={20} />
              </div>
            </div>
          </div>
        ))}
      </div>
    </DashboardLayout>
  );
}

// Design System Constants
const headerSection = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-end',
  paddingBottom: '32px',
  borderBottom: '1px solid #F3F4F6',
  marginBottom: '24px',
};
const siteTitle = {
  fontSize: '36px',
  fontWeight: '750',
  color: '#111827',
  margin: '0 0 12px 0',
  letterSpacing: '-1px',
};
const breadcrumb = {
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
  letterSpacing: '1px',
  marginBottom: '8px',
};
const metaGrid = { display: 'flex', gap: '24px' };
const metaItem = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '13px',
  fontWeight: '700',
  color: '#4B5563',
};

const searchWrapper = {
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  backgroundColor: '#F3F4F6',
  padding: '10px 16px',
  borderRadius: '12px',
  border: '1px solid #E5E7EB',
};
const searchField = {
  background: 'none',
  border: 'none',
  outline: 'none',
  fontSize: '14px',
  fontWeight: '600',
  color: '#111827',
  width: '200px',
};

const orangeActionBtn = {
  backgroundColor: '#FB923C',
  color: '#111827',
  border: 'none',
  padding: '14px 24px',
  borderRadius: '12px',
  fontWeight: '750',
  fontSize: '14px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
};

const tableHeaderRow = {
  display: 'flex',
  padding: '0 32px 16px 32px',
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
  letterSpacing: '1px',
};

const trialRowStyle = {
  backgroundColor: 'white',
  padding: '24px 32px',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  display: 'flex',
  alignItems: 'center',
  cursor: 'pointer',
  transition: 'all 0.2s ease-in-out',
};

const idBadge = {
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  backgroundColor: '#F3F4F6',
  padding: '2px 8px',
  borderRadius: '4px',
};
const statusTag = {
  fontSize: '10px',
  fontWeight: '750',
  padding: '3px 10px',
  borderRadius: '6px',
  textTransform: 'uppercase' as const,
};
const trialTitleText = { fontSize: '20px', fontWeight: '750', margin: 0, color: '#111827', letterSpacing: '-0.3px' };

const statColumn = { display: 'flex', flexDirection: 'column' as const, gap: '2px' };
const statLabel = { fontSize: '10px', fontWeight: '750', color: '#9CA3AF', textTransform: 'uppercase' as const };
const statValue = { fontSize: '18px', fontWeight: '750', color: '#111827' };

const iconCircleBtn = {
  width: '36px',
  height: '36px',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
  backgroundColor: 'white',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  cursor: 'pointer',
  transition: 'background 0.2s',
};
const navIcon = { transition: 'transform 0.2s ease', marginLeft: '12px' };
