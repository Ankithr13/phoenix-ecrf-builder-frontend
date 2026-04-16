'use client';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../components/dashboardlayout';
import {
  ArrowLeft,
  FileText,
  Upload,
  Users,
  Search,
  Download,
  MoreVertical,
  Plus,
  ExternalLink,
  Globe,
  Activity,
  ShieldCheck,
  FolderLock,
  Send,
} from 'lucide-react';

export default function TrialDetailPage() {
  const params = useParams();
  const router = useRouter();

  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  const trialFiles = [
    { name: 'Protocol_Final_V2.pdf', size: '2.4 MB', date: 'Oct 12, 2025' },
    { name: 'Investigator_Brochure.pdf', size: '5.1 MB', date: 'Oct 15, 2025' },
    { name: 'Informed_Consent_Template.docx', size: '800 KB', date: 'Nov 01, 2025' },
  ];

  const activeSites = [
    { id: '1', name: 'Mayo Clinic', pi: 'Dr. Sarah Jenkins', status: 'Active', patients: 42, score: 94 },
    { id: '2', name: 'MD Anderson', pi: 'Dr. James Aris', status: 'Onboarding', patients: 0, score: 88 },
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Integrated Header System */}
      <header style={headerSection}>
        <div style={{ flex: 1 }}>
          <button onClick={() => router.push('/dashboard/trials')} style={backBtnStyle}>
            <ArrowLeft size={14} /> Back to Portfolio
          </button>
          <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
            <h1 style={siteTitle}>{params.id}</h1>
            <span style={statusBadge}>Enrolling</span>
          </div>
          <div style={metaGrid}>
            <div style={metaItem}>
              <Activity size={14} color={phoenixOrange} /> Phase III Oncology
            </div>
            <div style={metaItem}>
              <Globe size={14} color={phoenixOrange} /> EGFR+ NSCLC Indication
            </div>
            <div style={metaItem}>
              <ShieldCheck size={14} color={phoenixOrange} /> GXP Compliant
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: '12px' }}>
          <button onClick={() => router.push('/create_new_study')} style={outlineActionBtn}>
            Export Data
          </button>
          <button onClick={() => router.push('/create_new_study')} style={orangeActionBtn}>
            <Search size={18} /> Find New Sites
          </button>
        </div>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 340px', gap: '48px' }}>
        {/* Left: Study Sites Section */}
        <section>
          <div style={sectionHeader}>
            <h3 style={sectionTitleFixed}>Study Sites</h3>
            <span style={countBadge}>{activeSites.length} Sites</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {activeSites.map((site) => (
              <div key={site.id} style={siteRow} onClick={() => router.push(`/dashboard/site/${site.id}`)}>
                <div style={{ flex: 1 }}>
                  <div style={siteName}>{site.name}</div>
                  <div style={piText}>
                    <Users size={12} /> {site.pi}
                  </div>
                </div>

                <div style={statGroup}>
                  <div style={statLabel}>Patients</div>
                  <div style={statValue}>{site.patients}</div>
                </div>

                <div style={{ width: '120px' }}>
                  <span
                    style={{
                      ...statusTag,
                      backgroundColor: site.status === 'Active' ? '#10B98115' : '#FB923C15',
                      color: site.status === 'Active' ? '#10B981' : '#FB923C',
                    }}
                  >
                    {site.status}
                  </span>
                </div>

                <div style={scoreCircle}>{site.score}%</div>

                <MoreVertical size={18} color={phoenixGray} style={{ marginLeft: '12px' }} />
              </div>
            ))}
          </div>
        </section>

        {/* Right: Sidebar Infrastructure */}
        <aside style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
          {/* Quick Invite Tool */}
          <div style={sidebarCard}>
            <div style={cardHeader}>
              <Send size={16} color={phoenixOrange} /> Direct Invite
            </div>
            <p style={cardBody}>Bypass search and send an immediate protocol invitation via Phoenix ID.</p>
            <div style={{ display: 'flex', gap: '8px' }}>
              <input type="text" placeholder="PHX-772..." style={inputStyle} />
              <button style={inviteBtn}>Send</button>
            </div>
          </div>

          {/* Trial Vault */}
          <div style={sidebarCard}>
            <div style={{ ...cardHeader, justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <FolderLock size={16} color={phoenixOrange} /> Trial Vault
              </div>
              <button style={uploadIconBtn}>
                <Upload size={14} />
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', marginTop: '16px' }}>
              {trialFiles.map((file, i) => (
                <div key={i} style={fileItem}>
                  <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
                    <div style={fileIconBg}>
                      <FileText size={16} color={phoenixOrange} />
                    </div>
                    <div>
                      <div style={fileNameText}>{file.name}</div>
                      <div style={fileSizeText}>
                        {file.size} • {file.date}
                      </div>
                    </div>
                  </div>
                  <Download size={14} color={phoenixGray} style={{ cursor: 'pointer' }} />
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

// Reusable Phoenix Design System Styles
const headerSection = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-end',
  paddingBottom: '32px',
  borderBottom: '1px solid #F3F4F6',
  marginBottom: '32px',
};
const backBtnStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#9CA3AF',
  fontWeight: '750',
  fontSize: '11px',
  textTransform: 'uppercase' as const,
  letterSpacing: '1px',
  marginBottom: '12px',
  padding: 0,
};
const siteTitle = { fontSize: '36px', fontWeight: '750', color: '#111827', margin: 0, letterSpacing: '-1px' };
const metaGrid = { display: 'flex', gap: '24px', marginTop: '12px' };
const metaItem = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '13px',
  fontWeight: '700',
  color: '#4B5563',
};
const statusBadge = {
  backgroundColor: '#10B98115',
  color: '#10B981',
  padding: '4px 12px',
  borderRadius: '8px',
  fontSize: '11px',
  fontWeight: '750',
  textTransform: 'uppercase' as const,
  border: '1px solid #10B98130',
};

const orangeActionBtn = {
  backgroundColor: '#FB923C',
  color: '#111827',
  border: 'none',
  padding: '12px 24px',
  borderRadius: '12px',
  fontWeight: '750',
  fontSize: '14px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
};
const outlineActionBtn = {
  backgroundColor: 'white',
  color: '#111827',
  border: '1.5px solid #111827',
  padding: '12px 24px',
  borderRadius: '12px',
  fontWeight: '750',
  fontSize: '14px',
  cursor: 'pointer',
};

const sectionHeader = { display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '20px' };
const sectionTitleFixed = {
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
  letterSpacing: '1px',
  margin: 0,
};
const countBadge = {
  backgroundColor: '#F3F4F6',
  color: '#6B7280',
  padding: '2px 8px',
  borderRadius: '6px',
  fontSize: '10px',
  fontWeight: '750',
};

const siteRow = {
  display: 'flex',
  alignItems: 'center',
  padding: '20px 24px',
  backgroundColor: 'white',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  cursor: 'pointer',
  transition: 'all 0.2s ease',
};
const siteName = { fontSize: '16px', fontWeight: '750', color: '#111827', marginBottom: '4px' };
const piText = {
  fontSize: '13px',
  color: '#6B7280',
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  fontWeight: '600',
};
const statGroup = { textAlign: 'center' as const, width: '100px' };
const statLabel = { fontSize: '10px', fontWeight: '750', color: '#9CA3AF', textTransform: 'uppercase' as const };
const statValue = { fontSize: '18px', fontWeight: '750', color: '#111827' };
const statusTag = {
  fontSize: '10px',
  fontWeight: '750',
  padding: '4px 12px',
  borderRadius: '6px',
  textTransform: 'uppercase' as const,
};
const scoreCircle = {
  width: '40px',
  height: '40px',
  borderRadius: '50%',
  border: '2px solid #F3F4F6',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  fontSize: '12px',
  fontWeight: '750',
  color: '#10B981',
};

const sidebarCard = { backgroundColor: 'white', padding: '24px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const cardHeader = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
  fontWeight: '750',
  color: '#111827',
  marginBottom: '12px',
};
const cardBody = { fontSize: '12px', color: '#6B7280', lineHeight: '1.5', marginBottom: '16px' };
const inputStyle = {
  flex: 1,
  backgroundColor: '#F9FAFB',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  padding: '12px',
  fontSize: '14px',
  outline: 'none',
  fontWeight: '600',
};
const inviteBtn = {
  backgroundColor: '#111827',
  color: 'white',
  border: 'none',
  padding: '0 20px',
  borderRadius: '10px',
  fontWeight: '750',
  cursor: 'pointer',
};

const fileItem = { display: 'flex', justifyContent: 'space-between', alignItems: 'center' };
const fileIconBg = {
  width: '36px',
  height: '36px',
  borderRadius: '10px',
  backgroundColor: '#FFF7ED',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const fileNameText = { fontSize: '13px', fontWeight: '700', color: '#111827' };
const fileSizeText = { fontSize: '11px', color: '#9CA3AF', fontWeight: '600' };
const uploadIconBtn = {
  background: 'none',
  border: '1px solid #E5E7EB',
  borderRadius: '8px',
  padding: '6px',
  cursor: 'pointer',
  color: '#6B7280',
};
