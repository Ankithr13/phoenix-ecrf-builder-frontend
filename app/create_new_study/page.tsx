'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import DashboardLayout from '../components/dashboardlayout';
import { ArrowLeft, Beaker, Upload, Target, MessageSquare, ShieldAlert, Hash, ChevronDown, MapPin } from 'lucide-react';

export default function CriteriaPage() {
  const router = useRouter();
  const [isUploading, setIsUploading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setUploadError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const validExt = /\.(pdf|docx|doc)$/i.test(file.name);
    if (!validExt) {
      setUploadError('Please upload a PDF, DOCX, or DOC file.');
      return;
    }
    setSelectedFile(file);
  };

  const handleGenerate = async () => {
    if (!selectedFile) {
      setUploadError('Please upload a protocol file first.');
      return;
    }
    setIsGenerating(true);
    setIsUploading(true);
    setUploadError(null);
    try {
      const formData = new FormData();
      formData.append('file', selectedFile);
      const res = await fetch('/api/parse-protocol', { method: 'POST', body: formData });
      const data = await res.json();
      if (!res.ok || data.error) {
        setUploadError(data.error || `Upload failed (HTTP ${res.status})`);
        setIsGenerating(false);
        setIsUploading(false);
        return;
      }
      // Stash parsed summary + questionnaire for downstream pages
      sessionStorage.setItem('protocolData', JSON.stringify(data.full_questionnaire));
      // Clear any stale matched-sites cache so the next page regenerates
      sessionStorage.removeItem('matchedSites');
      sessionStorage.removeItem('sentToSiteIds');
      router.push('/match_report');
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed');
      setIsGenerating(false);
      setIsUploading(false);
    }
  };

  return (
    <DashboardLayout role="Sponsor">
      <button onClick={() => router.back()} style={backBtnStyle}>
        <ArrowLeft size={16} /> Back to Dashboard
      </button>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '750', letterSpacing: '-0.5px', margin: 0 }}>
          Study Matching Criteria
        </h2>
        <p style={{ color: phoenixGray, marginTop: '4px', fontSize: '16px' }}>
          Configure protocol parameters to initiate site identification and feasibility analysis.
        </p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '1.8fr 1fr', gap: '40px' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
          {/* UPLOAD SECTION */}
          <section style={uploadSection}>
            <div style={{ ...uploadIconCircle, backgroundColor: `${phoenixOrange}10` }}>
              <Upload size={24} color={phoenixOrange} />
            </div>
            <h3 style={{ fontSize: '18px', fontWeight: '750', marginBottom: '8px', color: phoenixBlack }}>
              Automated Protocol Parsing
            </h3>
            <p style={{ fontSize: '14px', color: phoenixGray, marginBottom: '24px' }}>
              Upload your study protocol for AI-driven requirement extraction.
            </p>

            <label htmlFor="protocol-upload" style={uploadActionBtn}>
              {isUploading ? 'Processing Document...' : selectedFile ? `✓ ${selectedFile.name}` : 'Upload Protocol'}
              <input
                id="protocol-upload"
                data-testid="protocol-file-input"
                type="file"
                accept=".pdf,.docx,.doc"
                style={{ display: 'none' }}
                onChange={handleFileChange}
              />
            </label>
            {uploadError && (
              <p style={{ marginTop: '12px', fontSize: '13px', color: '#DC2626', fontWeight: '600' }}>{uploadError}</p>
            )}
          </section>

          {/* CRITERIA FORM */}
          <section style={formCard}>
            {/* 1. Study Fundamentals */}
            <div style={{ marginBottom: '40px' }}>
              <h3 style={sectionHeading}>
                <Beaker size={18} color={phoenixOrange} /> 1. Study Fundamentals
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
                <div style={inputGroup}>
                  <label style={labelStyle}>Protocol ID</label>
                  <div style={inputWrapper}>
                    <Hash size={14} color="#9CA3AF" />
                    <input type="text" placeholder="PX-2026-ALPHA" style={inputStyle} />
                  </div>
                </div>
                <div style={inputGroup}>
                  <label style={labelStyle}>Study Phase</label>
                  <div style={{ ...inputWrapper, position: 'relative' }}>
                    <select style={selectStyle}>
                      <option>Phase I</option>
                      <option>Phase II</option>
                      <option>Phase III</option>
                    </select>
                    <ChevronDown size={16} color="#9CA3AF" style={selectArrow} />
                  </div>
                </div>
              </div>

              <div style={{ ...inputGroup, marginTop: '24px' }}>
                <label style={labelStyle}>Geographic Focus / Location Preference</label>
                <div style={inputWrapper}>
                  <MapPin size={14} color="#9CA3AF" />
                  <input type="text" placeholder="e.g. North America, EU, or specific states..." style={inputStyle} />
                </div>
              </div>
            </div>

            {/* 2. Eligibility */}
            <div style={{ marginBottom: '40px' }}>
              <h3 style={sectionHeading}>
                <Target size={18} color={phoenixOrange} /> 2. Patient Eligibility
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                <div style={inputGroup}>
                  <label style={labelStyle}>Inclusion Keywords</label>
                  <textarea placeholder="Specify core inclusion parameters..." style={textareaStyle} />
                </div>
                <div style={inputGroup}>
                  <label style={labelStyle}>Exclusion Keywords</label>
                  <textarea placeholder="Specify core exclusion parameters..." style={textareaStyle} />
                </div>
              </div>
            </div>

            {/* 3. Requirements */}
            <div style={{ marginBottom: '40px' }}>
              <h3 style={sectionHeading}>
                <MessageSquare size={18} color={phoenixOrange} /> 3. Site Specifications
              </h3>
              <div style={inputGroup}>
                <label style={labelStyle}>Additional Requirements</label>
                <textarea
                  placeholder="Detail specific equipment, certifications..."
                  style={{ ...textareaStyle, height: '100px' }}
                />
              </div>
            </div>

            <button
              onClick={handleGenerate}
              disabled={isGenerating}
              style={{
                ...generateBtn,
                backgroundColor: isGenerating ? '#F3F4F6' : phoenixOrange,
                color: isGenerating ? phoenixGray : phoenixBlack,
                cursor: isGenerating ? 'not-allowed' : 'pointer',
              }}
            >
              {isGenerating ? 'Analyzing Requirements...' : 'Generate Site Match Report'}
            </button>
          </section>
        </div>

        <aside>
          <div style={complianceCard}>
            <div style={iconBox}>
              <ShieldAlert size={20} color={phoenixBlack} />
            </div>
            <h4 style={{ fontWeight: '750', marginBottom: '12px', color: phoenixBlack }}>Security Protocol</h4>
            <p style={{ fontSize: '13px', color: phoenixGray, lineHeight: '1.6', margin: 0 }}>
              Phoenix utilizes enterprise-grade encryption. All protocol parsing is performed within a sandboxed
              environment to ensure data integrity.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

const backBtnStyle = {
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
  marginBottom: '20px',
};
const uploadSection = {
  backgroundColor: 'white',
  padding: '40px',
  borderRadius: '24px',
  border: '1px solid #E5E7EB',
  textAlign: 'center' as const,
};
const uploadIconCircle = {
  width: '52px',
  height: '52px',
  borderRadius: '16px',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  marginBottom: '16px',
  marginLeft: 'auto',
  marginRight: 'auto',
};
const uploadActionBtn = {
  display: 'inline-block',
  paddingTop: '12px',
  paddingBottom: '12px',
  paddingLeft: '24px',
  paddingRight: '24px',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  fontWeight: '700',
  fontSize: '14px',
  cursor: 'pointer',
  color: '#111827',
};
const formCard = { backgroundColor: 'white', padding: '40px', borderRadius: '24px', border: '1px solid #E5E7EB' };
const sectionHeading = {
  fontSize: '16px',
  fontWeight: '750',
  marginBottom: '24px',
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  color: '#111827',
};
const inputGroup = { display: 'flex', flexDirection: 'column' as const, gap: '8px' };
const labelStyle = {
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase' as const,
  letterSpacing: '0.5px',
};
const inputWrapper = {
  display: 'flex',
  alignItems: 'center',
  gap: '12px',
  backgroundColor: '#F9FAFB',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  paddingLeft: '14px',
  paddingRight: '14px',
};
const inputStyle = {
  width: '100%',
  paddingTop: '12px',
  paddingBottom: '12px',
  border: 'none',
  fontSize: '14px',
  outline: 'none',
  backgroundColor: 'transparent',
  color: '#111827',
  fontWeight: '600',
};
const selectStyle = {
  width: '100%',
  paddingTop: '12px',
  paddingBottom: '12px',
  border: 'none',
  fontSize: '14px',
  backgroundColor: 'transparent',
  fontWeight: '600',
  outline: 'none',
  appearance: 'none' as const,
  cursor: 'pointer',
  paddingRight: '30px',
};
const selectArrow = { position: 'absolute' as const, right: '14px', pointerEvents: 'none' as const };
const textareaStyle = {
  width: '100%',
  padding: '14px',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
  fontSize: '14px',
  backgroundColor: '#F9FAFB',
  fontWeight: '600',
  outline: 'none',
  resize: 'none' as const,
  height: '80px',
  fontFamily: 'inherit',
};
const generateBtn = {
  width: '100%',
  padding: '16px',
  borderRadius: '12px',
  fontWeight: '750',
  border: 'none',
  fontSize: '15px',
  transition: '0.2s ease-in-out',
};
const complianceCard = {
  backgroundColor: '#F9FAFB',
  padding: '32px',
  borderRadius: '24px',
  border: '1px solid #E5E7EB',
};
const iconBox = { marginBottom: '16px' };
