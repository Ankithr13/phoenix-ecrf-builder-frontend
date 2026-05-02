'use client';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../../components/dashboardlayout';
import { ArrowLeft, ShieldCheck, Download, CheckCircle, FileSignature, Globe, Building2 } from 'lucide-react';
import { useState } from 'react';

export default function CDAPage() {
  const params = useParams();
  const router = useRouter();
  const [signed, setSigned] = useState(false);

  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  const siteName = params.id === '1' ? 'Mayo Clinic' : 'Clinical Site';

  return (
    <DashboardLayout role="Sponsor">
      {/* Refined Navigation Header */}
      <header style={headerSection}>
        <div style={{ flex: 1 }}>
          <button onClick={() => router.back()} style={backBtnStyle}>
            <ArrowLeft size={14} /> Back to Profile
          </button>
          <h1 style={siteTitle}>Mutual Confidentiality Agreement</h1>
          <div style={metaGrid}>
            <div style={metaItem}>
              <ShieldCheck size={14} color={phoenixOrange} /> Governance Internal
            </div>
            <div style={metaItem}>
              <Building2 size={14} color={phoenixOrange} /> {siteName}
            </div>
            <div style={metaItem}>
              <Globe size={14} color={phoenixOrange} /> Global Protocol PX-2026
            </div>
          </div>
        </div>

        {!signed && <div style={statusBadge}>Pending Signature</div>}
      </header>

      <div style={{ maxWidth: '1000px', margin: '0 auto' }}>
        {/* Document Viewer */}
        <div style={docContainer}>
          <div style={docHeader}>
            <h3 style={docHeaderTitle}>CONFIDENTIAL DISCLOSURE AGREEMENT</h3>
            <p style={docSubtext}>Version 2.4 | Released Jan 2026</p>
          </div>

          <div style={docContent}>
            <p>
              <strong>1. Purpose:</strong> The parties wish to evaluate a potential clinical research collaboration
              regarding Protocol PX-2026 (the &quot;Authorized Purpose&quot;).
            </p>
            <p>
              <strong>2. Confidential Information:</strong> &quot;Confidential Information&quot; means all information
              disclosed disclosed disclosed disclosed by Phoenix Clinical to {siteName}, including but not limited to
              and drug formulations...
            </p>
            <p>
              <strong>3. Non-Use and Non-Disclosure:</strong> The Receiving Party shall use the Confidential Information
              solely for the Authorized Purpose and shall not disclose it to any third party without prior written
              consent.
            </p>
            <p>
              <strong>4. Term:</strong> This Agreement shall remain in effect for a period of five (5) years from the
              date of last disclosure.
            </p>

            <div style={boilerPlateBox}>
              <p>[Full Legal Boilerplate Continued...]</p>
              <p>
                Section 5.1: Governing Law. This Agreement shall be governed by and construed in accordance with the
                laws of the State of Delaware without regard to its conflict of law provisions.
              </p>
            </div>
          </div>
        </div>

        {/* Action Footer Bar */}
        <div style={footerCard}>
          {!signed ? (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                <div style={warningCircle}>
                  <FileSignature size={20} color={phoenixOrange} />
                </div>
                <div>
                  <p style={{ margin: 0, fontWeight: '750', fontSize: '15px', color: phoenixBlack }}>Required Action</p>
                  <p style={{ margin: 0, color: phoenixGray, fontSize: '13px' }}>
                    Verify the legal terms above. Your signature grants immediate access to site protocols.
                  </p>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '12px' }}>
                <button style={outlineBtn}>
                  <Download size={16} /> Save Draft
                </button>
                <button
                  style={orangeSubmitBtn}
                  onClick={() => {
                    setSigned(true);
                  }}
                >
                  Apply Digital Signature
                </button>
              </div>
            </div>
          ) : (
            <div style={successState}>
              <div style={successCircle}>
                <CheckCircle size={24} color="#10B981" />
              </div>
              <div>
                <span style={{ fontWeight: '750', fontSize: '16px', color: '#065F46', display: 'block' }}>
                  Document Executed Successfully
                </span>
                <span style={{ fontSize: '13px', color: '#065F46', opacity: 0.8 }}>
                  Access to Protocol PX-2026 has been provisioned for {siteName}.
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}

// Consistent Global Styling
const headerSection = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-end',
  paddingBottom: '24px',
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
  fontWeight: '700',
  fontSize: '11px',
  marginBottom: '12px',
  padding: 0,
};
const siteTitle = {
  fontSize: '32px',
  fontWeight: '750',
  color: '#111827',
  margin: '0 0 8px 0',
  letterSpacing: '-0.5px',
};
const metaGrid = { display: 'flex', gap: '20px' };
const metaItem = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  fontSize: '13px',
  fontWeight: '600',
  color: '#6B7280',
};

const statusBadge = {
  backgroundColor: '#FFF7ED',
  color: '#C2410C',
  padding: '6px 12px',
  borderRadius: '6px',
  fontSize: '11px',
  fontWeight: '750',
  textTransform: 'uppercase' as const,
  letterSpacing: '0.5px',
  border: '1px solid #FFEDD5',
};

const docContainer = {
  backgroundColor: 'white',
  borderRadius: '12px',
  border: '1px solid #E5E7EB',
  height: '550px',
  overflow: 'hidden',
  display: 'flex',
  flexDirection: 'column' as const,
  boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
};
const docHeader = {
  padding: '24px',
  borderBottom: '1px solid #F3F4F6',
  backgroundColor: '#F9FAFB',
  textAlign: 'center' as const,
};
const docHeaderTitle = { margin: 0, fontSize: '14px', fontWeight: '750', color: '#111827', letterSpacing: '0.5px' };
const docSubtext = {
  margin: '4px 0 0 0',
  fontSize: '11px',
  fontWeight: '700',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
};

const docContent = {
  padding: '40px 60px',
  overflowY: 'auto' as const,
  fontSize: '15px',
  lineHeight: '1.8',
  color: '#374151',
  fontFamily: 'serif',
};
const boilerPlateBox = {
  marginTop: '40px',
  padding: '24px',
  backgroundColor: '#F9FAFB',
  border: '1px dashed #E5E7EB',
  borderRadius: '8px',
  color: '#9CA3AF',
  fontSize: '13px',
  fontStyle: 'italic',
};

const footerCard = {
  marginTop: '24px',
  backgroundColor: 'white',
  padding: '20px 24px',
  borderRadius: '12px',
  border: '1px solid #E5E7EB',
  boxShadow: '0 4px 12px rgba(0,0,0,0.03)',
};
const warningCircle = {
  width: '40px',
  height: '40px',
  borderRadius: '10px',
  backgroundColor: '#FFF7ED',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};

const orangeSubmitBtn = {
  backgroundColor: '#FB923C',
  color: '#111827',
  border: 'none',
  padding: '12px 24px',
  borderRadius: '8px',
  fontWeight: '750',
  fontSize: '14px',
  cursor: 'pointer',
};
const outlineBtn = {
  backgroundColor: 'white',
  border: '1.5px solid #111827',
  padding: '12px 24px',
  borderRadius: '8px',
  fontWeight: '750',
  fontSize: '13px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
};

const successState = {
  display: 'flex',
  alignItems: 'center',
  gap: '16px',
  backgroundColor: '#ECFDF5',
  padding: '16px',
  borderRadius: '8px',
  border: '1px solid #D1FAE5',
};
const successCircle = {
  width: '44px',
  height: '44px',
  borderRadius: '50%',
  backgroundColor: 'white',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  boxShadow: '0 2px 4px rgba(0,0,0,0.05)',
};
