'use client';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../components/dashboardlayout';
import { ClipboardList, PlusCircle, Building2, ChevronRight, Briefcase, Activity, Globe } from 'lucide-react';

export default function DashboardPage() {
  const router = useRouter();

  // Updated Branding Colors
  const phoenixOrange = '#FB923C'; // Golden-orange (less red)
  const phoenixBlack = '#111827'; // Deep charcoal

  const mySites = [
    {
      id: 1,
      name: 'Mayo Clinic',
      piName: 'Dr. Sarah Jenkins',
      piNumber: 'PI-99201',
      piAddress: '200 First St SW, Rochester, MN',
      specialty: 'Oncology',
      experience: '12+ Years',
      pricePerPatient: 12500,
      status: 'Active',
      color: '#10B981',
      progress: 100,
    },
    {
      id: 2,
      name: 'MD Anderson',
      piName: 'Dr. James Aris',
      piNumber: 'PI-44502',
      piAddress: '1515 Holcombe Blvd, Houston, TX',
      specialty: 'Immunotherapy',
      experience: '8 Years',
      pricePerPatient: 14200,
      status: 'Onboarding',
      color: phoenixOrange,
      progress: 65,
    },
  ];

  const tasks = [
    { id: 'st1', title: 'Review Feasibility: Dr. Sarah Jenkins', status: 'pending', icon: ClipboardList },
    { id: 'st2', title: 'Countersign CDA: Mayo Clinic', status: 'blocked', icon: ClipboardList },
  ];

  return (
    <DashboardLayout role="Sponsor">
      <header
        style={{ marginBottom: '32px', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}
      >
        <div>
          <h2 style={{ fontSize: '32px', fontWeight: '750', letterSpacing: '-0.5px', margin: 0 }}>
            Welcome back, Sponsor
          </h2>
          <p style={{ color: '#6B7280', marginTop: '4px', fontSize: '16px' }}>
            View your active trials or submit new study criteria.
          </p>
        </div>
        <button
          onClick={() => router.push('/create_new_study')}
          style={{
            ...topActionBtn,
            backgroundColor: phoenixOrange,
            color: phoenixBlack, // Explicitly using the black here
          }}
        >
          <PlusCircle size={18} color={phoenixBlack} /> New Study Criteria
        </button>
      </header>

      {/* Stats bar */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '24px', marginBottom: '48px' }}>
        <MetricCard label="Active Tasks" value="3" icon={<Activity size={24} />} color={phoenixOrange} />
        <MetricCard label="Trials" value="12" icon={<Globe size={24} />} color="#60A5FA" />
        <MetricCard label="Active Sites" value="8" icon={<Building2 size={24} />} color="#10B981" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.8fr 1.2fr', gap: '40px' }}>
        <section>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
            <h3 style={{ fontSize: '20px', fontWeight: '750' }}>Site Performance</h3>
            <button style={{ ...textBtn, color: phoenixOrange }}>Analyze All Sites</button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
            {mySites.map((site) => (
              <div key={site.id} style={siteBar} onClick={() => router.push(`/dashboard/site/${site.id}`)}>
                <div style={{ display: 'flex', alignItems: 'center', width: '100%', padding: '24px' }}>
                  <div style={{ width: '40%' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <div style={{ ...statusDot, backgroundColor: site.color }} />
                      <span style={{ fontWeight: '750', fontSize: '16px', color: phoenixBlack }}>{site.name}</span>
                    </div>
                    <div style={{ marginLeft: '18px', marginTop: '4px' }}>
                      <div style={{ fontSize: '13px', fontWeight: '600', color: '#374151' }}>{site.piName}</div>
                      <div style={{ fontSize: '11px', color: '#9CA3AF' }}>{site.piAddress}</div>
                    </div>
                  </div>

                  <div style={{ width: '30%', borderLeft: '1px solid #F3F4F6', paddingLeft: '24px' }}>
                    <span style={specialtyBadge}>{site.specialty}</span>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '6px',
                        fontSize: '12px',
                        marginTop: '6px',
                        color: '#6B7280',
                      }}
                    >
                      <Briefcase size={14} /> {site.experience} exp.
                    </div>
                  </div>

                  <div style={{ width: '25%', textAlign: 'right' }}>
                    <div style={{ fontSize: '10px', color: '#9CA3AF', fontWeight: '700', textTransform: 'uppercase' }}>
                      Price-per-patient
                    </div>
                    <div style={{ fontSize: '20px', fontWeight: '750', color: phoenixBlack }}>
                      ${site.pricePerPatient.toLocaleString()}
                    </div>
                  </div>
                  <ChevronRight size={20} color="#D1D5DB" style={{ marginLeft: '12px' }} />
                </div>
                <div style={progressContainer}>
                  <div style={{ ...progressFill, width: `${site.progress}%`, backgroundColor: site.color }} />
                </div>
              </div>
            ))}
          </div>
        </section>

        <aside>
          <div style={taskCard}>
            <h3 style={{ fontSize: '18px', fontWeight: '750', marginBottom: '20px' }}>Urgent Actions</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {tasks.map((task) => (
                <div
                  key={task.id}
                  style={{ ...taskItem, backgroundColor: task.status === 'blocked' ? '#FEF2F2' : '#F9FAFB' }}
                >
                  <div style={{ color: task.status === 'blocked' ? '#EF4444' : phoenixOrange }}>
                    <task.icon size={18} />
                  </div>
                  <p
                    style={{
                      fontWeight: '600',
                      fontSize: '13px',
                      margin: 0,
                      color: task.status === 'blocked' ? '#991B1B' : phoenixBlack,
                    }}
                  >
                    {task.title}
                  </p>
                </div>
              ))}
            </div>
            <button onClick={() => router.push('/dashboard/agenda')} style={fullAgendaBtn}>
              Open Full Agenda
            </button>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

interface MetricProps {
  label: string;
  value: string;
  icon: React.ReactNode;
  color: string;
}

const MetricCard = ({ label, value, icon, color }: MetricProps) => (
  <div style={metricWrap}>
    <div style={{ ...metricIconBg, backgroundColor: `${color}12`, color: color }}>{icon}</div>
    <div>
      <div style={{ fontSize: '12px', color: '#6B7280', fontWeight: '700', textTransform: 'uppercase' }}>{label}</div>
      <div style={{ fontSize: '28px', fontWeight: '750', color: '#111827' }}>{value}</div>
    </div>
  </div>
);

const topActionBtn = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  padding: '14px 24px',
  borderRadius: '14px',
  fontWeight: '750',
  border: 'none',
  cursor: 'pointer',
};
const metricWrap = {
  position: 'relative' as const,
  overflow: 'hidden',
  padding: '24px',
  backgroundColor: 'white',
  borderRadius: '24px',
  border: '1px solid #E5E7EB',
  display: 'flex',
  alignItems: 'center',
  gap: '20px',
};
const metricIconBg = {
  width: '56px',
  height: '56px',
  borderRadius: '16px',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const siteBar = {
  position: 'relative' as const,
  display: 'flex',
  flexDirection: 'column' as const,
  backgroundColor: 'white',
  borderRadius: '20px',
  border: '1px solid #E5E7EB',
  cursor: 'pointer',
  transition: 'all 0.2s ease',
  overflow: 'hidden',
};
const statusDot = { width: '8px', height: '8px', borderRadius: '50%' };
const specialtyBadge = {
  fontSize: '10px',
  fontWeight: '750',
  backgroundColor: '#F3F4F6',
  color: '#4B5563',
  padding: '4px 10px',
  borderRadius: '6px',
  textTransform: 'uppercase' as const,
};
const textBtn = { background: 'none', border: 'none', fontWeight: '700', cursor: 'pointer', fontSize: '14px' };
const taskCard = { backgroundColor: 'white', padding: '28px', borderRadius: '28px', border: '1px solid #E5E7EB' };
const taskItem = { display: 'flex', alignItems: 'center', gap: '14px', padding: '16px', borderRadius: '16px' };
const fullAgendaBtn = {
  width: '100%',
  marginTop: '20px',
  padding: '14px',
  borderRadius: '12px',
  border: '1px solid #E5E7EB',
  backgroundColor: 'transparent',
  color: '#111827',
  fontSize: '14px',
  fontWeight: '700',
  cursor: 'pointer',
};
const progressContainer = {
  width: '100%',
  height: '4px',
  backgroundColor: '#F3F4F6',
  position: 'absolute' as const,
  bottom: 0,
  left: 0,
};
const progressFill = { height: '100%', transition: 'width 1s ease-in-out' };
