'use client';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../components/dashboardlayout';
import { ArrowLeft, FileText, Upload, Search, Download, MoreVertical } from 'lucide-react';

export default function TrialDetailPage() {
  const params = useParams();
  const router = useRouter();

  const trialFiles = [
    { name: 'Protocol_Final_V2.pdf', size: '2.4 MB', date: 'Oct 12, 2025' },
    { name: 'Investigator_Brochure.pdf', size: '5.1 MB', date: 'Oct 15, 2025' },
    { name: 'Informed_Consent_Template.docx', size: '800 KB', date: 'Nov 01, 2025' },
  ];

  const activeSites = [
    { id: '1', name: 'Mayo Clinic', pi: 'Dr. Sarah Jenkins', status: 'Active', patients: 42 },
    { id: '2', name: 'MD Anderson', pi: 'Dr. James Aris', status: 'Onboarding', patients: 0 },
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Back Navigation */}
      <button onClick={() => router.push('/dashboard/trials')} style={backBtnStyle}>
        <ArrowLeft size={18} /> Back to Portfolio
      </button>

      {/* Header Section */}
      <header
        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', marginBottom: '40px' }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '8px' }}>
            <h2 style={{ fontSize: '32px', fontWeight: '800', margin: 0 }}>{params.id}</h2>
            <span style={statusBadge}>Enrolling</span>
          </div>
          <p style={{ color: '#6B7280', fontSize: '18px', margin: 0 }}>Phase III Oncology: EGFR+ NSCLC</p>
        </div>
        <button onClick={() => router.push('/create_new_study')} style={addSiteBtn}>
          <Search size={18} /> Find New Sites
        </button>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: '32px' }}>
        {/* Left: Study Sites Table */}
        <section>
          <div style={tableCard}>
            <div style={{ padding: '24px', borderBottom: '1px solid #F3F4F6' }}>
              <h3 style={{ margin: 0, fontSize: '18px', fontWeight: '800' }}>Study Sites</h3>
            </div>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={tableHeader}>
                  <th style={thStyle}>Site Name</th>
                  <th style={thStyle}>Principal Investigator</th>
                  <th style={thStyle}>Status</th>
                  <th style={thStyle}>Patients</th>
                  <th style={thStyle}></th>
                </tr>
              </thead>
              <tbody>
                {activeSites.map((site) => (
                  <tr key={site.id} style={tableRow} onClick={() => router.push(`/dashboard/site/${site.id}`)}>
                    <td style={tdStyle}>
                      <strong>{site.name}</strong>
                    </td>
                    <td style={tdStyle}>{site.pi}</td>
                    <td style={tdStyle}>
                      <span
                        style={{
                          color: site.status === 'Active' ? '#10B981' : '#FFBF65',
                          fontWeight: '700',
                          backgroundColor: site.status === 'Active' ? '#10B98110' : '#FFBF6510',
                          padding: '4px 10px',
                          borderRadius: '6px',
                          fontSize: '12px',
                        }}
                      >
                        {site.status}
                      </span>
                    </td>
                    <td style={tdStyle}>{site.patients}</td>
                    <td style={tdStyle}>
                      <MoreVertical size={16} color="#9CA3AF" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Right: Sidebar */}
        <aside style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* Invite Section (Replaced the black box) */}
          <div style={cardStyle}>
            <h4 style={{ margin: '0 0 12px 0', fontSize: '16px', fontWeight: '800' }}>Direct Invite</h4>
            <p style={{ fontSize: '13px', color: '#6B7280', marginBottom: '16px', lineHeight: '1.4' }}>
              Enter a Phoenix Site ID to send an immediate protocol invitation.
            </p>
            <div style={{ display: 'flex', gap: '8px' }}>
              <input type="text" placeholder="PHX-ID" style={inputStyle} />
              <button style={inviteBtn}>Invite</button>
            </div>
          </div>

          {/* Trial Vault */}
          <div style={cardStyle}>
            <div
              style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}
            >
              <h4 style={{ margin: 0, fontSize: '16px', fontWeight: '800' }}>Trial Vault</h4>
              <button style={uploadBtn}>
                <Upload size={14} />
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {trialFiles.map((file, i) => (
                <div key={i} style={fileItem}>
                  <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
                    <div style={fileIconBg}>
                      <FileText size={16} color="#FFBF65" />
                    </div>
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: '700', color: '#111827' }}>{file.name}</div>
                      <div style={{ fontSize: '11px', color: '#9CA3AF' }}>{file.size}</div>
                    </div>
                  </div>
                  <Download size={14} color="#9CA3AF" style={{ cursor: 'pointer' }} />
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

// Styles
const backBtnStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#6B7280',
  marginBottom: '24px',
  fontWeight: '600',
};
const statusBadge = {
  backgroundColor: '#ECFDF5',
  color: '#10B981',
  padding: '4px 12px',
  borderRadius: '20px',
  fontSize: '12px',
  fontWeight: '800',
  textTransform: 'uppercase' as const,
};
const addSiteBtn = {
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  backgroundColor: '#FFBF65',
  border: 'none',
  padding: '12px 24px',
  borderRadius: '12px',
  fontWeight: '800',
  cursor: 'pointer',
};
const tableCard = { backgroundColor: 'white', borderRadius: '24px', border: '1px solid #E5E7EB', overflow: 'hidden' };
const tableHeader = { textAlign: 'left' as const, backgroundColor: '#F9FAFB' };
const thStyle = {
  padding: '16px 24px',
  fontSize: '11px',
  fontWeight: '800',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
  letterSpacing: '0.5px',
};
const tableRow = { borderTop: '1px solid #F3F4F6', cursor: 'pointer', transition: 'background 0.2s' };
const tdStyle = { padding: '20px 24px', fontSize: '14px', color: '#374151' };
const cardStyle = { backgroundColor: 'white', padding: '24px', borderRadius: '24px', border: '1px solid #E5E7EB' };
const fileItem = { display: 'flex', justifyContent: 'space-between', alignItems: 'center' };
const fileIconBg = {
  width: '32px',
  height: '32px',
  borderRadius: '8px',
  backgroundColor: '#FFF7ED',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const uploadBtn = {
  background: 'none',
  border: '1px solid #E5E7EB',
  borderRadius: '8px',
  padding: '6px',
  cursor: 'pointer',
  color: '#6B7280',
};
const inputStyle = {
  flex: 1,
  backgroundColor: '#F9FAFB',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  padding: '10px 14px',
  fontSize: '14px',
  outline: 'none',
};
const inviteBtn = {
  backgroundColor: '#111827',
  color: 'white',
  border: 'none',
  padding: '0 16px',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  fontSize: '14px',
};
