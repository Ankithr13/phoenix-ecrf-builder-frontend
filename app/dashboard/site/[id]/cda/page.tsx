'use client';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../../components/dashboardlayout';
import { ArrowLeft, ShieldCheck, Download, CheckCircle } from 'lucide-react';
import { useState } from 'react';

export default function CDAPage() {
  const params = useParams();
  const router = useRouter();
  const [signed, setSigned] = useState(false);

  // In a real app, fetch site name based on params.id
  const siteName = params.id === '1' ? 'Mayo Clinic' : 'Clinical Site';

  return (
    <DashboardLayout role="Sponsor">
      <button onClick={() => router.back()} style={backBtnStyle}>
        <ArrowLeft size={18} /> Back to Profile
      </button>

      <div style={{ maxWidth: '900px', margin: '0 auto' }}>
        <header style={{ marginBottom: '32px', textAlign: 'center' }}>
          <ShieldCheck size={48} color="#FFBF65" style={{ marginBottom: '16px' }} />
          <h2 style={{ fontSize: '28px', fontWeight: '800' }}>Mutual Confidentiality Agreement</h2>
          <p style={{ color: '#6B7280' }}>
            Between Phoenix Clinical and <strong>{siteName}</strong>
          </p>
        </header>

        {/* Document Viewer Section */}
        <div style={docContainer}>
          <div style={docContent}>
            <h3 style={{ textAlign: 'center', textDecoration: 'underline' }}>CONFIDENTIAL DISCLOSURE AGREEMENT</h3>
            <p>
              <strong>1. Purpose:</strong> The parties wish to evaluate a potential clinical research collaboration
              regarding Protocol PX-2026 (the &quot;Authorized Purpose&quot;).
            </p>
            <p>
              <strong>2. Confidential Information:</strong> &quot;Confidential Information&quot; means all information
              disclosed by Phoenix Clinical to {siteName}, including but not limited to study protocols, investigator
              brochures, and drug formulations...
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
            <div
              style={{
                height: '200px',
                backgroundColor: '#F9FAFB',
                border: '1px dashed #D1D5DB',
                borderRadius: '8px',
                marginTop: '40px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <p style={{ color: '#9CA3AF', fontSize: '14px' }}>[Full Legal Boilerplate Continued...]</p>
            </div>
          </div>
        </div>

        {/* Actions Footer */}
        <div style={footerCard}>
          {!signed ? (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <p style={{ margin: 0, fontWeight: '700', fontSize: '14px' }}>Required Action</p>
                <p style={{ margin: 0, color: '#6B7280', fontSize: '13px' }}>
                  Please review the legal terms before signing.
                </p>
              </div>
              <div style={{ display: 'flex', gap: '12px' }}>
                <button style={secondaryBtn}>
                  <Download size={16} /> Download PDF
                </button>
                <button
                  style={primaryBtn}
                  onClick={() => {
                    setSigned(true);
                    alert('CDA Signed Successfully!');
                  }}
                >
                  Apply Digital Signature
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', color: '#10B981' }}>
              <CheckCircle size={24} />
              <span style={{ fontWeight: '800' }}>Document Executed Successfully. Protocol access granted.</span>
            </div>
          )}
        </div>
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
  marginBottom: '20px',
  fontWeight: '600',
};
const docContainer = {
  backgroundColor: 'white',
  padding: '60px',
  borderRadius: '4px',
  border: '1px solid #E5E7EB',
  boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1)',
  height: '600px',
  overflowY: 'scroll' as const,
};
const docContent = { fontSize: '14px', lineHeight: '1.8', color: '#374151', fontFamily: 'serif' };
const footerCard = {
  marginTop: '24px',
  backgroundColor: 'white',
  padding: '24px',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  boxShadow: '0 4px 6px -1px rgba(0,0,0,0.05)',
};
const primaryBtn = {
  backgroundColor: '#FFBF65',
  color: 'black',
  padding: '12px 24px',
  borderRadius: '10px',
  fontWeight: '800',
  border: 'none',
  cursor: 'pointer',
};
const secondaryBtn = {
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  padding: '12px 24px',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
};
