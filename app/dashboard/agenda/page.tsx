'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../../components/dashboardlayout';
import {
  ArrowLeft,
  CheckCircle2,
  AlertCircle,
  Clock,
  Hash,
  User,
  Building2,
  CalendarDays,
  ChevronDown,
  Layers,
} from 'lucide-react';

// --- Types & Interfaces ---
interface AgendaTask {
  id: number;
  site: string;
  pi: string;
  task: string;
  status: 'blocked' | 'pending' | 'completed';
  date: string;
  trial: string;
  siteNote?: string;
}

interface ColorPalette {
  phoenixBlack: string;
  phoenixOrange: string;
  phoenixGray: string;
}

interface AgendaCardProps {
  task: AgendaTask;
  isBlocked?: boolean;
  colors: ColorPalette;
}

export default function AgendaPage() {
  const router = useRouter();
  const [viewFilter, setViewFilter] = useState<'all' | 'study'>('all');

  // Unified Branding Constants
  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';
  const colors: ColorPalette = { phoenixBlack, phoenixOrange, phoenixGray };

  const fullAgenda: AgendaTask[] = [
    {
      id: 1,
      site: 'Mayo Clinic',
      pi: 'Dr. Jenkins',
      task: 'CDA Countersignature',
      status: 'blocked',
      date: 'Oct 12',
      trial: 'PX-8821',
      siteNote: 'Awaiting legal dept signature. Expected by Wednesday.',
    },
    {
      id: 2,
      site: 'MD Anderson',
      pi: 'Dr. Aris',
      task: 'Feasibility Survey',
      status: 'pending',
      date: 'Oct 14',
      trial: 'PX-8821',
    },
    {
      id: 3,
      site: 'Cleveland Clinic',
      pi: 'Dr. Rostova',
      task: 'Initial Outreach',
      status: 'completed',
      date: 'Oct 10',
      trial: 'PX-4410',
    },
    {
      id: 4,
      site: 'Johns Hopkins',
      pi: 'Dr. Wu',
      task: 'Pharmacy Manual Review',
      status: 'blocked',
      date: 'Oct 15',
      trial: 'PX-9902',
      siteNote: 'Investigator meeting conflicted. Rescheduled review for Friday.',
    },
    {
      id: 5,
      site: 'Mayo Clinic',
      pi: 'Dr. Jenkins',
      task: 'Lab Kit Shipment',
      status: 'pending',
      date: 'Oct 18',
      trial: 'PX-8821',
    },
  ];

  const displayTasks = viewFilter === 'study' ? fullAgenda.filter((t) => t.trial === 'PX-8821') : fullAgenda;

  const columns = {
    blocked: displayTasks.filter((t) => t.status === 'blocked'),
    pending: displayTasks.filter((t) => t.status === 'pending'),
    completed: displayTasks.filter((t) => t.status === 'completed'),
  };

  return (
    <DashboardLayout role="Sponsor">
      <header style={{ marginBottom: '40px' }}>
        <button onClick={() => router.push('/dashboard')} style={backBtnStyle}>
          <ArrowLeft size={16} /> Dashboard
        </button>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '12px' }}>
          <div>
            <h2 style={{ fontSize: '32px', fontWeight: '750', letterSpacing: '-0.5px', margin: 0 }}>Full Agenda</h2>

            <div style={filterToggleContainer}>
              <button
                onClick={() => setViewFilter('all')}
                style={{
                  ...toggleBtn,
                  backgroundColor: viewFilter === 'all' ? 'white' : 'transparent',
                  color: viewFilter === 'all' ? phoenixBlack : phoenixGray,
                  boxShadow: viewFilter === 'all' ? '0 2px 4px rgba(0,0,0,0.05)' : 'none',
                }}
              >
                <Layers size={14} /> All Tasks
              </button>
              <button
                onClick={() => setViewFilter('study')}
                style={{
                  ...toggleBtn,
                  backgroundColor: viewFilter === 'study' ? 'white' : 'transparent',
                  color: viewFilter === 'study' ? phoenixBlack : phoenixGray,
                  boxShadow: viewFilter === 'study' ? '0 2px 4px rgba(0,0,0,0.05)' : 'none',
                }}
              >
                <Hash size={14} /> Study PX-8821
              </button>
            </div>
          </div>

          <div style={legendStrip}>
            <LegendItem icon={<AlertCircle size={14} color="#EF4444" />} label="Blocked" />
            <LegendItem icon={<Clock size={14} color={phoenixOrange} />} label="Pending" />
            <LegendItem icon={<CheckCircle2 size={14} color="#10B981" />} label="Completed" />
          </div>
        </div>
      </header>

      <div style={boardGrid}>
        <div style={columnWrap}>
          <div style={{ ...columnHeader, color: '#EF4444', borderColor: '#EF4444' }}>
            <AlertCircle size={18} /> Blocked <span style={countBadge}>{columns.blocked.length}</span>
          </div>
          <div style={taskScroll}>
            {columns.blocked.map((task) => (
              <AgendaCard key={task.id} task={task} isBlocked colors={colors} />
            ))}
          </div>
        </div>

        <div style={columnWrap}>
          <div style={{ ...columnHeader, color: phoenixBlack, borderColor: '#D1D5DB' }}>
            <Clock size={18} color={phoenixOrange} /> Pending Site{' '}
            <span style={countBadge}>{columns.pending.length}</span>
          </div>
          <div style={taskScroll}>
            {columns.pending.map((task) => (
              <AgendaCard key={task.id} task={task} colors={colors} />
            ))}
          </div>
        </div>

        <div style={columnWrap}>
          <div style={{ ...columnHeader, color: '#10B981', borderColor: '#10B981' }}>
            <CheckCircle2 size={18} /> Completed <span style={countBadge}>{columns.completed.length}</span>
          </div>
          <div style={taskScroll}>
            {columns.completed.map((task) => (
              <AgendaCard key={task.id} task={task} colors={colors} />
            ))}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

const AgendaCard = ({ task, isBlocked, colors }: AgendaCardProps) => {
  const [isHovered, setIsHovered] = useState(false);

  return (
    <div
      style={{
        ...cardStyle,
        borderColor: isHovered && isBlocked ? '#EF4444' : '#E5E7EB',
      }}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <div style={{ padding: '16px' }}>
        <div
          style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}
        >
          <h4
            style={{
              margin: 0,
              fontSize: '15px',
              fontWeight: '750',
              color: colors.phoenixBlack,
              flex: 1,
              lineHeight: '1.3',
            }}
          >
            {task.task}
          </h4>
          <div style={trialBadge}>
            <Hash size={11} color="#9CA3AF" /> {task.trial}
          </div>
        </div>

        <div style={{ display: 'flex', gap: '12px', marginBottom: '16px', fontSize: '13px', color: '#4B5563' }}>
          <div style={infoGroup}>
            <User size={14} color="#D1D5DB" /> {task.pi}
          </div>
          <div style={infoGroup}>
            <Building2 size={14} color="#D1D5DB" /> {task.site}
          </div>
        </div>

        <div style={{ ...cardFooter, borderTop: isBlocked ? '1px solid #FEE2E2' : '1px solid #F3F4F6' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '12px',
              color: isBlocked ? '#EF4444' : colors.phoenixGray,
            }}
          >
            <CalendarDays size={14} /> Due {task.date}
          </div>
          {isBlocked && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                fontSize: '10px',
                color: '#EF4444',
                fontWeight: '750',
              }}
            >
              REASON{' '}
              <ChevronDown
                size={12}
                style={{ transform: isHovered ? 'rotate(180deg)' : 'rotate(0deg)', transition: '0.2s' }}
              />
            </div>
          )}
        </div>
      </div>

      <div
        style={{
          maxHeight: isHovered && isBlocked ? '200px' : '0px',
          opacity: isHovered && isBlocked ? 1 : 0,
          overflow: 'hidden',
          transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
          backgroundColor: '#FFF5F5',
          borderTop: isHovered && isBlocked ? '1px solid #FEE2E2' : 'none',
        }}
      >
        <div style={{ padding: '12px 16px' }}>
          <p style={{ margin: 0, fontSize: '12px', color: colors.phoenixBlack, lineHeight: '1.5', fontWeight: '600' }}>
            <span style={{ color: '#EF4444', fontWeight: '750', marginRight: '4px' }}>SITE NOTE:</span>
            {task.siteNote || 'No specific reason provided.'}
          </p>
        </div>
      </div>
    </div>
  );
};

// --- Styles & Static Components ---

const filterToggleContainer: React.CSSProperties = {
  display: 'flex',
  backgroundColor: '#F3F4F6',
  padding: '4px',
  borderRadius: '12px',
  marginTop: '12px',
  width: 'fit-content',
  gap: '4px',
};

const toggleBtn: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  border: 'none',
  padding: '8px 16px',
  borderRadius: '8px',
  fontSize: '13px',
  fontWeight: '700',
  cursor: 'pointer',
  transition: 'all 0.2s ease',
};

const LegendItem = ({ icon, label }: { icon: React.ReactNode; label: string }) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: '600' }}>
    {icon} {label}
  </div>
);

const backBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#9CA3AF',
  fontWeight: '700',
  fontSize: '13px',
  padding: 0,
};

const legendStrip: React.CSSProperties = {
  display: 'flex',
  gap: '20px',
  padding: '8px 16px',
  backgroundColor: 'white',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
};

const boardGrid: React.CSSProperties = {
  display: 'grid',
  gridTemplateColumns: 'repeat(3, 1fr)',
  gap: '24px',
  height: 'calc(100vh - 240px)',
  alignItems: 'start',
};

const columnWrap: React.CSSProperties = {
  backgroundColor: '#F9FAFB',
  borderRadius: '20px',
  padding: '12px',
  height: '100%',
  display: 'flex',
  flexDirection: 'column',
  border: '1px solid #E5E7EB',
};

const columnHeader: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  padding: '12px',
  fontSize: '15px',
  fontWeight: '750',
  textTransform: 'uppercase',
  letterSpacing: '0.5px',
};

const countBadge: React.CSSProperties = {
  backgroundColor: 'white',
  color: '#6B7280',
  fontSize: '11px',
  padding: '2px 8px',
  borderRadius: '6px',
  marginLeft: 'auto',
  border: '1px solid #E5E7EB',
};

const taskScroll: React.CSSProperties = {
  flex: 1,
  overflowY: 'auto',
  display: 'flex',
  flexDirection: 'column',
  gap: '12px',
  padding: '12px 4px',
};

const cardStyle: React.CSSProperties = {
  position: 'relative',
  backgroundColor: 'white',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  cursor: 'pointer',
  transition: 'border-color 0.2s ease',
  overflow: 'hidden',
};

const trialBadge: React.CSSProperties = {
  backgroundColor: '#F3F4F6',
  color: '#4B5563',
  padding: '4px 8px',
  borderRadius: '6px',
  fontSize: '10px',
  fontWeight: '700',
  display: 'flex',
  alignItems: 'center',
  gap: '4px',
};

const infoGroup: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '6px', fontWeight: '600' };

const cardFooter: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  marginTop: '12px',
  paddingTop: '10px',
};
