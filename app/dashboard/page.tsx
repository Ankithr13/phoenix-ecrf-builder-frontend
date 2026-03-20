'use client';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../components/dashboardlayout';
import { ClipboardList, FileText, CheckCircle2, PlusCircle, Search } from 'lucide-react';

export default function DashboardPage() {
  const router = useRouter();

  const tasks = [
    { id: 'st1', title: 'Review Feasibility: Dr. Sarah Jenkins', status: 'pending', icon: ClipboardList },
    { id: 'st2', title: 'Countersign CDA: Mayo Clinic', status: 'pending', icon: FileText },
    { id: 'st4', title: 'Review Feasibility: Dr. Elena Rostova', status: 'completed', icon: CheckCircle2 },
  ];

  return (
    <DashboardLayout role="Sponsor">
      <header style={{ marginBottom: '40px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: '32px', fontWeight: '650' }}>Welcome, Sponsor</h2>
          <p style={{ color: '#6B7280', marginTop: '4px' }}>Monitor your active trials and update criteria.</p>
        </div>
        {/* ACTION BUTTON: Direct entry for criteria */}
        <button 
          onClick={() => router.push('/create_new_study')}
          style={{ 
            display: 'flex', alignItems: 'center', gap: '8px', backgroundColor: '#FFBF65', 
            color: 'black', padding: '12px 24px', borderRadius: '12px', fontWeight: '700', border: 'none', cursor: 'pointer' 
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

      {/* NEW: CRITERIA QUICK START SECTION */}
      <section style={{ 
        backgroundColor: '#FFF7ED', padding: '24px', borderRadius: '16px', 
        border: '1px solid #FFEDD5', marginBottom: '32px', display: 'flex', 
        alignItems: 'center', justifyContent: 'space-between' 
      }}>
        <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
          <div style={{ backgroundColor: '#FFBF65', padding: '12px', borderRadius: '12px' }}>
            <Search size={24} color="white" />
          </div>
          <div>
            <h4 style={{ fontWeight: '700', fontSize: '18px' }}>Clinical Study Matching</h4>
            <p style={{ fontSize: '14px', color: '#6B7280' }}>Input patient demographics and clinical requirements to identify viable sites.</p>
          </div>
        </div>
        <button 
          onClick={() => router.push('/create_new_study')}
          style={{ padding: '10px 20px', backgroundColor: 'white', border: '1px solid #FFBF65', borderRadius: '8px', fontWeight: '600', cursor: 'pointer' }}
        >
          Enter Criteria
        </button>
      </section>

      {/* Main Grid: Task Management */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        <section style={{ backgroundColor: 'white', padding: '24px', borderRadius: '16px', border: '1px solid #E5E7EB' }}>
          <h3 style={{ marginBottom: '20px' }}>Task Queue</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {tasks.map((task) => (
              <div key={task.id} style={{ 
                display: 'flex', alignItems: 'center', padding: '16px', 
                backgroundColor: '#F9FAFB', borderRadius: '12px', border: '1px solid #E5E7EB' 
              }}>
                <div style={{ marginRight: '16px', color: task.status === 'pending' ? '#FFBF65' : '#10B981' }}>
                  <task.icon size={20} />
                </div>
                <div style={{ flex: 1 }}>
                  <p style={{ fontWeight: '600', fontSize: '14px' }}>{task.title}</p>
                </div>
                <button style={{ padding: '8px 12px', borderRadius: '8px', border: '1px solid #E5E7EB', fontSize: '12px' }}>
                  {task.status === 'pending' ? 'View' : 'Done'}
                </button>
              </div>
            ))}
          </div>
        </section>

        <aside style={{ backgroundColor: 'white', padding: '24px', borderRadius: '16px', border: '1px solid #E5E7EB' }}>
          <h3 style={{ marginBottom: '20px' }}>Site Communications</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <p style={{ fontSize: '14px', color: '#9CA3AF', textAlign: 'center', padding: '40px 0' }}>No new messages</p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

const MetricCard = ({ label, value }: { label: string, value: string }) => (
  <div style={{ padding: '24px', background: 'white', borderRadius: '16px', border: '1px solid #E5E7EB' }}>
    <p style={{ fontSize: '12px', color: '#6B7280', textTransform: 'uppercase' }}>{label}</p>
    <h3 style={{ fontSize: '28px', fontWeight: '900', marginTop: '8px' }}>{value}</h3>
  </div>
);