'use client';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../components/dashboardlayout';
import { ClipboardList, FileText, CheckCircle2, PlusCircle, Search, MapPin, Building2 } from 'lucide-react';

export default function DashboardPage() {
  const router = useRouter();

  const mySites = [
    { id: 1, name: 'Mayo Clinic', location: 'Rochester, MN', status: 'Active', color: '#10B981', progress: 100 },
    {
      id: 2,
      name: 'MD Anderson Cancer Center',
      location: 'Houston, TX',
      status: 'Onboarding',
      color: '#FFBF65',
      progress: 65,
    },
    {
      id: 3,
      name: 'Johns Hopkins Hospital',
      location: 'Baltimore, MD',
      status: 'Active',
      color: '#10B981',
      progress: 100,
    },
    {
      id: 4,
      name: 'Cleveland Clinic',
      location: 'Cleveland, OH',
      status: 'Pending CDA',
      color: '#6B7280',
      progress: 15,
    },
  ];

  const tasks = [
    { id: 'st1', title: 'Review Feasibility: Dr. Sarah Jenkins', status: 'pending', icon: ClipboardList },
    { id: 'st2', title: 'Countersign CDA: Mayo Clinic', status: 'pending', icon: FileText },
    { id: 'st4', title: 'Review Feasibility: Dr. Elena Rostova', status: 'completed', icon: CheckCircle2 },
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Header Section */}
      <header style={{ marginBottom: '40px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: '32px', fontWeight: '800' }}>Welcome, Sponsor</h2>
          <p style={{ color: '#6B7280', marginTop: '4px' }}>Monitor your active trials and update criteria.</p>
        </div>
        <button
          onClick={() => router.push('/create_new_study')}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            backgroundColor: '#FFBF65',
            color: 'black',
            padding: '12px 24px',
            borderRadius: '12px',
            fontWeight: '800',
            border: 'none',
            cursor: 'pointer',
          }}
        >
          <PlusCircle size={20} />
          New Study Criteria
        </button>
      </header>

      {/* Stats Row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '20px', marginBottom: '40px' }}>
        <MetricCard label="Active Tasks" value="2" />
        <MetricCard label="Active Trials" value="12" />
        <MetricCard label="Pending Sites" value="8" />
      </div>

      {/* Clinical Study Matching Banner */}
      <section
        style={{
          backgroundColor: '#FFF7ED',
          padding: '24px',
          borderRadius: '16px',
          border: '1px solid #FFEDD5',
          marginBottom: '32px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
          <div style={{ backgroundColor: '#FFBF65', padding: '12px', borderRadius: '12px' }}>
            <Search size={24} color="white" />
          </div>
          <div>
            <h4 style={{ fontWeight: '800', fontSize: '18px' }}>Clinical Study Matching</h4>
            <p style={{ fontSize: '14px', color: '#6B7280' }}>
              Input patient demographics and clinical requirements to identify viable sites.
            </p>
          </div>
        </div>
        <button
          onClick={() => router.push('/create_new_study')}
          style={{
            padding: '10px 20px',
            backgroundColor: 'white',
            border: '1px solid #FFBF65',
            borderRadius: '8px',
            fontWeight: '700',
            cursor: 'pointer',
          }}
        >
          Enter Criteria
        </button>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        {/* PRIMARY: My Sites List */}
        <section
          style={{ backgroundColor: 'white', padding: '24px', borderRadius: '16px', border: '1px solid #E5E7EB' }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
            <h3 style={{ fontSize: '20px', fontWeight: '800', margin: 0 }}>My Clinical Sites</h3>
            <span style={{ fontSize: '13px', fontWeight: '700', color: '#FFBF65', cursor: 'pointer' }}>
              View All Sites
            </span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {mySites.map((site) => (
              <div
                key={site.id}
                onClick={() => router.push(`/dashboard/site/${site.id}`)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  padding: '16px',
                  backgroundColor: '#FFFFFF',
                  borderRadius: '12px',
                  border: '1px solid #F3F4F6',
                  transition: 'all 0.2s ease',
                  cursor: 'pointer',
                }}
                onMouseEnter={(e) => (e.currentTarget.style.borderColor = '#FFBF65')}
                onMouseLeave={(e) => (e.currentTarget.style.borderColor = '#F3F4F6')}
              >
                <div style={{ backgroundColor: '#F9FAFB', padding: '10px', borderRadius: '10px', marginRight: '16px' }}>
                  <Building2 size={20} color="#6B7280" />
                </div>

                <div style={{ flex: 1 }}>
                  <p style={{ fontWeight: '700', fontSize: '15px', margin: 0 }}>{site.name}</p>
                  <div
                    style={{ display: 'flex', alignItems: 'center', gap: '4px', marginTop: '2px', marginBottom: '8px' }}
                  >
                    <MapPin size={12} color="#9CA3AF" />
                    <span style={{ fontSize: '12px', color: '#9CA3AF' }}>{site.location}</span>
                  </div>

                  {/* Progress Bar Component */}
                  <div style={{ width: '160px' }}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        fontSize: '10px',
                        marginBottom: '4px',
                        fontWeight: '700',
                        color: '#9CA3AF',
                        textTransform: 'uppercase',
                      }}
                    >
                      <span>Trial Setup</span>
                      <span>{site.progress}%</span>
                    </div>
                    <div
                      style={{
                        width: '100%',
                        height: '6px',
                        backgroundColor: '#F3F4F6',
                        borderRadius: '10px',
                        overflow: 'hidden',
                      }}
                    >
                      <div
                        style={{
                          width: `${site.progress}%`,
                          height: '100%',
                          backgroundColor: site.color,
                          transition: 'width 1s ease-in-out',
                        }}
                      />
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <span
                    style={{
                      fontSize: '11px',
                      fontWeight: '800',
                      textTransform: 'uppercase',
                      padding: '4px 10px',
                      borderRadius: '20px',
                      backgroundColor: `${site.color}15`,
                      color: site.color,
                    }}
                  >
                    {site.status}
                  </span>
                  <button
                    onClick={(e) => {
                      e.stopPropagation(); // Stops the "Manage" click from hitting the background div
                      router.push(`/dashboard/site/${site.id}`); // Navigates to the same profile page
                    }}
                    style={{
                      padding: '8px 16px',
                      borderRadius: '8px',
                      border: '1px solid #E5E7EB',
                      fontSize: '13px',
                      fontWeight: '600',
                      backgroundColor: 'white',
                      cursor: 'pointer',
                    }}
                  >
                    Manage
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* ASIDE: Task Queue */}
        <aside style={{ backgroundColor: 'white', padding: '24px', borderRadius: '16px', border: '1px solid #E5E7EB' }}>
          <h3 style={{ fontSize: '18px', fontWeight: '800', marginBottom: '20px' }}>Task Queue</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {tasks.map((task) => (
              <div
                key={task.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  padding: '16px',
                  backgroundColor: '#F9FAFB',
                  borderRadius: '12px',
                }}
              >
                <div style={{ marginRight: '12px', color: task.status === 'pending' ? '#FFBF65' : '#10B981' }}>
                  <task.icon size={18} />
                </div>
                <div style={{ flex: 1 }}>
                  <p style={{ fontWeight: '600', fontSize: '13px', margin: 0, lineHeight: '1.4' }}>{task.title}</p>
                </div>
              </div>
            ))}
          </div>
          <button
            style={{
              width: '100%',
              marginTop: '20px',
              padding: '12px',
              borderRadius: '10px',
              border: '1px solid #E5E7EB',
              backgroundColor: 'transparent',
              color: '#6B7280',
              fontSize: '13px',
              fontWeight: '700',
              cursor: 'pointer',
            }}
          >
            View Full Agenda
          </button>
        </aside>
      </div>
    </DashboardLayout>
  );
}

const MetricCard = ({ label, value }: { label: string; value: string }) => (
  <div style={{ padding: '24px', background: 'white', borderRadius: '16px', border: '1px solid #E5E7EB' }}>
    <p
      style={{
        fontSize: '12px',
        color: '#6B7280',
        textTransform: 'uppercase',
        fontWeight: '700',
        letterSpacing: '0.5px',
      }}
    >
      {label}
    </p>
    <h3 style={{ fontSize: '32px', fontWeight: '900', marginTop: '8px', margin: 0 }}>{value}</h3>
  </div>
);
