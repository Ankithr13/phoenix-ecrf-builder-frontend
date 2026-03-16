'use client';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../components/dashboardlayout';
import { ArrowLeft, Save, Beaker } from 'lucide-react';

export default function CriteriaPage() {
  const router = useRouter();

  return (
    <DashboardLayout role="Sponsor">
      {/* Back Button */}
      <button 
        onClick={() => router.back()}
        style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'none', border: 'none', cursor: 'pointer', color: '#6B7280', marginBottom: '20px' }}
      >
        <ArrowLeft size={18} /> Back to Dashboard
      </button>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '650' }}>Study Matching Criteria</h2>
        <p style={{ color: '#6B7280' }}>Define the parameters for Phoenix to find your ideal clinical sites.</p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        
        {/* Form Section */}
        <section style={{ backgroundColor: 'white', padding: '32px', borderRadius: '20px', border: '1px solid #E5E7EB', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}>
          
          <div style={{ marginBottom: '32px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: '700', marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '10px' }}>
              <Beaker size={20} color="#FFBF65" /> 1. Protocol Details
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
              <div className="input-group">
                <label style={labelStyle}>Protocol ID</label>
                <input type="text" placeholder="PX-2026-ALPHA" style={inputStyle} />
              </div>
              <div className="input-group">
                <label style={labelStyle}>Therapeutic Area</label>
                <select style={inputStyle}>
                  <option>Oncology</option>
                  <option>Neurology</option>
                  <option>Cardiology</option>
                </select>
              </div>
            </div>
          </div>

          <div style={{ marginBottom: '32px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: '700', marginBottom: '20px' }}>2. Patient Eligibility</h3>
            <div className="input-group" style={{ marginBottom: '20px' }}>
              <label style={labelStyle}>Inclusion Criteria Keywords</label>
              <textarea placeholder="e.g. Stage III, Biopsy confirmed, 18-65 years old..." style={{ ...inputStyle, height: '100px', resize: 'none' }} />
            </div>
          </div>

          <button style={{ width: '100%', backgroundColor: '#FFBF65', color: 'black', padding: '14px', borderRadius: '12px', fontWeight: '700', border: 'none', cursor: 'pointer', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '10px' }}>
            <Save size={20} /> Generate Match Report
          </button>
        </section>

        {/* Info Sidebar */}
        <aside>
          <div style={{ backgroundColor: '#FFF7ED', padding: '24px', borderRadius: '20px', border: '1px solid #FFEDD5' }}>
            <h4 style={{ fontWeight: '700', marginBottom: '12px' }}>Innovative Matching</h4>
            <p style={{ fontSize: '14px', color: '#6B7280', lineHeight: '1.6' }}>
              Our AI engine analyzes site historical data against your inclusion/exclusion keywords to provide a "Confidence Score" for each site.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

/* Styles for a cleaner look */
const labelStyle = {
  display: 'block',
  fontSize: '12px',
  fontWeight: '700',
  color: '#4B5563',
  textTransform: 'uppercase' as const,
  marginBottom: '8px'
};

const inputStyle = {
  width: '100%',
  padding: '12px',
  borderRadius: '8px',
  border: '1px solid #E5E7EB',
  fontSize: '14px',
  outline: 'none',
  backgroundColor: '#F9FAFB'
};