'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import DashboardLayout from '../../components/dashboardlayout';
import { Beaker, Users, Calendar, ArrowRight, Activity, Plus } from 'lucide-react';

export default function MyTrialsPage() {
  const router = useRouter();
  const [hoveredId, setHoveredId] = useState<string | null>(null);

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
      color: '#FFBF65',
    },
    {
      id: 'PX-4410',
      title: 'Phase I Safety: Rare Disease G-14',
      status: 'Completed',
      sites: 24,
      patients: 310,
      lastUpdated: '3 weeks ago',
      color: '#6B7280',
    },
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Page Header */}
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '40px' }}>
        <div>
          <h2 style={{ fontSize: '32px', fontWeight: '800', margin: 0 }}>Clinical Trials Portfolio</h2>
          <p style={{ color: '#6B7280', marginTop: '4px' }}>
            Manage oversight and site performance across all active protocols.
          </p>
        </div>
        <button onClick={() => router.push('/dashboard/criteria')} style={newTrialBtn}>
          <Plus size={20} /> Create New Protocol
        </button>
      </header>

      {/* Trials List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {trials.map((trial) => (
          <div
            key={trial.id}
            onClick={() => router.push(`/dashboard/trials/${trial.id}`)}
            onMouseEnter={() => setHoveredId(trial.id)}
            onMouseLeave={() => setHoveredId(null)}
            style={{
              ...trialCardStyle,
              transform: hoveredId === trial.id ? 'translateY(-2px)' : 'none',
              borderColor: hoveredId === trial.id ? '#FFBF65' : '#E5E7EB',
              boxShadow: hoveredId === trial.id ? '0 10px 15px -3px rgba(0,0,0,0.05)' : 'none',
            }}
          >
            {/* Trial Info */}
            <div style={{ flex: 2 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
                <span style={{ fontSize: '12px', fontWeight: '800', color: '#9CA3AF', letterSpacing: '0.5px' }}>
                  {trial.id}
                </span>
                <span
                  style={{
                    fontSize: '10px',
                    fontWeight: '900',
                    padding: '3px 10px',
                    borderRadius: '6px',
                    backgroundColor: `${trial.color}15`,
                    color: trial.color,
                    textTransform: 'uppercase',
                  }}
                >
                  {trial.status}
                </span>
              </div>
              <h3 style={{ fontSize: '22px', fontWeight: '700', margin: '0 0 16px 0', color: '#111827' }}>
                {trial.title}
              </h3>

              <div style={{ display: 'flex', gap: '24px' }}>
                <div style={statItem}>
                  <Beaker size={16} color="#9CA3AF" />
                  <span>
                    <strong>{trial.sites}</strong> Active Sites
                  </span>
                </div>
                <div style={statItem}>
                  <Users size={16} color="#9CA3AF" />
                  <span>
                    <strong>{trial.patients}</strong> Patients
                  </span>
                </div>
                <div style={statItem}>
                  <Calendar size={16} color="#9CA3AF" />
                  <span>Updated {trial.lastUpdated}</span>
                </div>
              </div>
            </div>

            {/* Action Buttons */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <button
                onClick={(e) => {
                  e.stopPropagation(); // Prevents clicking the card
                  router.push('/dashboard');
                }}
                style={secondaryBtn}
              >
                <Activity size={18} /> Analytics
              </button>
              <div
                style={{
                  ...iconCircle,
                  backgroundColor: hoveredId === trial.id ? '#FFBF65' : '#F3F4F6',
                  color: hoveredId === trial.id ? 'black' : '#6B7280',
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

// Reusable Styles
const trialCardStyle = {
  backgroundColor: 'white',
  padding: '30px 40px',
  borderRadius: '24px',
  border: '1px solid #E5E7EB',
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  cursor: 'pointer',
  transition: 'all 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
};

const statItem = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
  color: '#4B5563',
};

const newTrialBtn = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  backgroundColor: '#FFBF65',
  color: 'black',
  padding: '14px 28px',
  borderRadius: '14px',
  fontWeight: '800',
  border: 'none',
  cursor: 'pointer',
  boxShadow: '0 4px 6px -1px rgba(255, 191, 101, 0.2)',
};

const secondaryBtn = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  padding: '12px 20px',
  borderRadius: '12px',
  fontWeight: '700',
  fontSize: '14px',
  cursor: 'pointer',
  transition: 'background 0.2s',
};

const iconCircle = {
  width: '48px',
  height: '48px',
  borderRadius: '50%',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  transition: 'all 0.2s ease',
};
