'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import DashboardLayout from '../components/dashboardlayout';
import { ArrowLeft, Beaker, Upload, FileCheck, Target, MessageSquare, ShieldAlert } from 'lucide-react';

export default function CriteriaPage() {
  const router = useRouter();
  const [isUploading, setIsUploading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);

  // Function to handle the navigation to the match report
  const handleGenerate = () => {
    setIsGenerating(true);

    // Simulate a brief delay for the "AI Matching" process before navigating
    setTimeout(() => {
      router.push('/match_report');
    }, 1200);
  };

  return (
    <DashboardLayout role="Sponsor">
      <button
        onClick={() => router.back()}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          background: 'none',
          border: 'none',
          cursor: 'pointer',
          color: '#6B7280',
          marginBottom: '20px',
        }}
      >
        <ArrowLeft size={18} /> Back to Dashboard
      </button>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '800' }}>Study Matching Criteria</h2>
        <p style={{ color: '#6B7280' }}>Upload your protocol for AI parsing or manually define site requirements.</p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* CONVEX FILE UPLOAD SECTION */}
          <section
            style={{
              backgroundColor: '#FFFFFF',
              padding: '32px',
              borderRadius: '20px',
              border: '2px dashed #FFBF65',
              textAlign: 'center',
            }}
          >
            <div
              style={{
                backgroundColor: '#FFF7ED',
                width: '56px',
                height: '56px',
                borderRadius: '15px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '0 auto 16px',
              }}
            >
              <Upload size={28} color="#FFBF65" />
            </div>
            <h3 style={{ fontSize: '18px', fontWeight: '700', marginBottom: '8px' }}>Upload Study Protocol</h3>
            <p
              style={{
                fontSize: '14px',
                color: '#6B7280',
                marginBottom: '20px',
                maxWidth: '300px',
                margin: '0 auto 20px',
              }}
            >
              Upload PDF or DOCX. Phoenix LLM will parse this for inclusion/exclusion data.
            </p>

            <label
              style={{
                display: 'inline-block',
                padding: '12px 24px',
                backgroundColor: '#FFBF65',
                color: 'black',
                borderRadius: '10px',
                fontWeight: '700',
                cursor: 'pointer',
              }}
            >
              {isUploading ? 'Uploading to Convex...' : 'Choose File'}
              <input
                type="file"
                data-testid="protocol-file-input"
                style={{ display: 'none' }}
                onChange={() => setIsUploading(true)}
              />
            </label>
          </section>

          <section
            style={{
              backgroundColor: 'white',
              padding: '32px',
              borderRadius: '20px',
              border: '1px solid #E5E7EB',
              boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
            }}
          >
            {/* 1. Protocol & Phase */}
            <div style={{ marginBottom: '32px' }}>
              <h3
                style={{
                  fontSize: '18px',
                  fontWeight: '700',
                  marginBottom: '20px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                }}
              >
                <Beaker size={20} color="#FFBF65" /> 1. Study Fundamentals
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                <div className="input-group">
                  <label style={labelStyle}>Protocol ID</label>
                  <input type="text" placeholder="PX-2026-ALPHA" style={inputStyle} />
                </div>
                <div className="input-group">
                  <label style={labelStyle}>Study Phase</label>
                  <select style={inputStyle}>
                    <option>Phase I</option>
                    <option>Phase II</option>
                    <option>Phase III</option>
                  </select>
                </div>
              </div>
            </div>

            {/* 2. Target Enrollment */}
            <div style={{ marginBottom: '32px' }}>
              <h3
                style={{
                  fontSize: '18px',
                  fontWeight: '700',
                  marginBottom: '20px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                }}
              >
                <Target size={20} color="#FFBF65" /> 2. Patient Eligibility
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <div className="input-group">
                  <label style={labelStyle}>Inclusion Keywords</label>
                  <textarea
                    placeholder="e.g. Stage III, Biopsy confirmed..."
                    style={{ ...inputStyle, height: '80px', resize: 'none' }}
                  />
                </div>
                <div className="input-group">
                  <label style={labelStyle}>Exclusion Keywords</label>
                  <textarea
                    placeholder="e.g. Prior immunotherapy..."
                    style={{ ...inputStyle, height: '80px', resize: 'none' }}
                  />
                </div>
              </div>
            </div>

            {/* 3. SPONSOR SPECIFICATIONS */}
            <div
              style={{
                marginBottom: '32px',
                padding: '20px',
                backgroundColor: '#F9FAFB',
                borderRadius: '12px',
                border: '1px solid #E5E7EB',
              }}
            >
              <h3
                style={{
                  fontSize: '18px',
                  fontWeight: '700',
                  marginBottom: '16px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                }}
              >
                <MessageSquare size={20} color="#FFBF65" /> 3. Additional Specifications
              </h3>
              <div className="input-group">
                <label style={labelStyle}>Sponsor Special Requirements</label>
                <textarea
                  placeholder="Type any additional site requirements here..."
                  style={{ ...inputStyle, height: '120px', resize: 'none', backgroundColor: 'white' }}
                />
              </div>
            </div>

            {/* UPDATED ACTION BUTTON */}
            <button
              onClick={handleGenerate}
              disabled={isGenerating}
              style={{
                width: '100%',
                backgroundColor: isGenerating ? '#E5E7EB' : '#FFBF65',
                color: 'black',
                padding: '16px',
                borderRadius: '12px',
                fontWeight: '800',
                border: 'none',
                cursor: isGenerating ? 'not-allowed' : 'pointer',
                display: 'flex',
                justifyContent: 'center',
                alignItems: 'center',
                gap: '10px',
                transition: 'all 0.2s ease',
              }}
            >
              {isGenerating ? (
                'Analyzing Study Criteria...'
              ) : (
                <>
                  <FileCheck size={20} /> Generate Site Match Report
                </>
              )}
            </button>
          </section>
        </div>

        {/* Sidebar Info */}
        <aside>
          <div
            style={{
              backgroundColor: '#FFF7ED',
              padding: '24px',
              borderRadius: '20px',
              border: '1px solid #FFEDD5',
              marginBottom: '20px',
            }}
          >
            <h4 style={{ fontWeight: '700', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldAlert size={18} /> Compliance Note
            </h4>
            <p style={{ fontSize: '13px', color: '#6B7280', lineHeight: '1.5' }}>
              All documents uploaded via Convex are encrypted. Phoenix LLM redacts PII before processing study criteria
              for matching.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

const labelStyle = {
  display: 'block',
  fontSize: '12px',
  fontWeight: '800',
  color: '#4B5563',
  textTransform: 'uppercase' as const,
  marginBottom: '8px',
  letterSpacing: '0.5px',
};

const inputStyle = {
  width: '100%',
  padding: '14px',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
  fontSize: '14px',
  outline: 'none',
  backgroundColor: '#F9FAFB',
  boxSizing: 'border-box' as const,
};
