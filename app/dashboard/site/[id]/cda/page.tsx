'use client';

import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../../components/dashboardlayout';
import {
  ArrowLeft,
  ShieldCheck,
  FileText,
  Download,
  CheckCircle,
  Upload,
  Send,
  Loader2,
  AlertCircle,
  Clock,
  UserPlus,
  RefreshCw,
} from 'lucide-react';
import { useState, useEffect, useCallback } from 'react';

// ── Types ──────────────────────────────────────────────────────────────────

interface SiteData {
  id: number;
  name: string;
  pi_name: string;
  pi_email: string;
  cda_status: string;
  module2_status: string;
}

interface DocumentData {
  id: number;
  file_name: string;
  doc_type: string;
  envelope_id: string | null;
  status: string;
  tmf_path: string | null;
}

type CdaStep = 'upload' | 'configure' | 'sent' | 'completed';

// ── Mock site names (fallback if DB fetch fails) ───────────────────────────

const SITE_NAMES: Record<string, string> = {
  '1': 'Mayo Clinic',
  '2': 'MD Anderson',
  '3': 'Johns Hopkins',
};

// ── Page ───────────────────────────────────────────────────────────────────

export default function CDAPage() {
  const params = useParams();
  const router = useRouter();
  const siteId = params.id as string;

  // Site & doc state
  const [site, setSite] = useState<SiteData | null>(null);
  const [cdaDoc, setCdaDoc] = useState<DocumentData | null>(null);

  // UI state
  const [step, setStep] = useState<CdaStep>('upload');
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Signer config
  const [signerName, setSignerName] = useState('');
  const [signerEmail, setSignerEmail] = useState('');
  const [delegateName, setDelegateName] = useState('');
  const [delegateEmail, setDelegateEmail] = useState('');
  const [showDelegate, setShowDelegate] = useState(false);

  // Envelope tracking
  const [envelopeId, setEnvelopeId] = useState<string | null>(null);
  const [envelopeStatus, setEnvelopeStatus] = useState<string>('');

  const siteName = site?.name || SITE_NAMES[siteId] || 'Clinical Site';

  // ── Fetch site data on mount ──────────────────────────────────────────

  useEffect(() => {
    async function fetchSite() {
      try {
        const res = await fetch(`/api/docusign/site/${siteId}`);
        if (!res.ok) return;
        const data = await res.json();
        setSite(data.site);

        // Find existing CDA document
        const cda = data.documents?.find((d: DocumentData) => d.doc_type.toUpperCase() === 'CDA');
        if (cda) {
          setCdaDoc(cda);
          if (cda.status === 'completed') {
            setStep('completed');
            setEnvelopeId(cda.envelope_id);
            setEnvelopeStatus('completed');
          } else if (cda.status === 'sent' && cda.envelope_id) {
            setStep('sent');
            setEnvelopeId(cda.envelope_id);
            setEnvelopeStatus('sent');
          }
        }

        // Pre-fill signer from PI info
        if (data.site?.pi_name) setSignerName(data.site.pi_name);
        if (data.site?.pi_email) setSignerEmail(data.site.pi_email);
      } catch {
        // silently fall back to mock data
      }
    }
    fetchSite();
  }, [siteId]);

  // ── Upload CDA document ───────────────────────────────────────────────

  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('siteId', siteId);
      formData.append('docType', 'CDA');

      const res = await fetch('/api/docusign/upload', { method: 'POST', body: formData });
      const data = await res.json();

      if (!res.ok) throw new Error(data.error || 'Upload failed');

      setCdaDoc({
        id: data.documentId,
        file_name: data.fileName,
        doc_type: 'CDA',
        envelope_id: null,
        status: 'pending',
        tmf_path: null,
      });
      setStep('configure');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  };

  // ── Send for eSignature ───────────────────────────────────────────────

  const handleSend = async () => {
    if (!cdaDoc || !signerName || !signerEmail) return;
    setIsSending(true);
    setError(null);

    try {
      const signers = [{ name: signerName, email: signerEmail, routingOrder: 1 }];
      if (showDelegate && delegateName && delegateEmail) {
        signers.push({ name: delegateName, email: delegateEmail, routingOrder: 2 });
      }

      const res = await fetch('/api/docusign/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ siteId: Number(siteId), documentId: cdaDoc.id, signers }),
      });
      const data = await res.json();

      if (!res.ok) throw new Error(data.error || 'Send failed');

      setEnvelopeId(data.envelopeId);
      setEnvelopeStatus('sent');
      setStep('sent');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to send');
    } finally {
      setIsSending(false);
    }
  };

  // ── Poll envelope status ──────────────────────────────────────────────

  const pollStatus = useCallback(async () => {
    if (!envelopeId) return;
    setIsPolling(true);

    try {
      const res = await fetch(`/api/docusign/status/${envelopeId}`);
      const data = await res.json();
      setEnvelopeStatus(data.status || 'unknown');

      if (data.status === 'completed') {
        setStep('completed');
      }
    } catch {
      // silent
    } finally {
      setIsPolling(false);
    }
  }, [envelopeId]);

  // Auto-poll every 10s while on the 'sent' step
  useEffect(() => {
    if (step !== 'sent' || !envelopeId) return;
    const interval = setInterval(pollStatus, 10000);
    return () => clearInterval(interval);
  }, [step, envelopeId, pollStatus]);

  // ── Download signed PDF ───────────────────────────────────────────────

  const handleDownload = () => {
    if (!envelopeId) return;
    window.open(`/api/docusign/download/${envelopeId}`, '_blank');
  };

  // ── Render ────────────────────────────────────────────────────────────

  return (
    <DashboardLayout role="Sponsor">
      <button onClick={() => router.back()} style={backBtnStyle}>
        <ArrowLeft size={18} /> Back to Profile
      </button>

      <div style={{ maxWidth: '900px', margin: '0 auto' }}>
        {/* Header */}
        <header style={{ marginBottom: '32px', textAlign: 'center' }}>
          <ShieldCheck size={48} color="#FFBF65" style={{ marginBottom: '16px' }} />
          <h2 style={{ fontSize: '28px', fontWeight: '800' }}>Confidential Disclosure Agreement</h2>
          <p style={{ color: '#6B7280' }}>
            Between Phoenix Clinical and <strong>{siteName}</strong>
          </p>
        </header>

        {/* Step Progress */}
        <StepProgress current={step} />

        {/* Error banner */}
        {error && (
          <div style={errorBanner}>
            <AlertCircle size={18} /> {error}
          </div>
        )}

        {/* ── STEP 1: Upload CDA ── */}
        {step === 'upload' && (
          <section style={sectionCard}>
            <h3 style={sectionTitle}>
              <Upload size={20} /> Upload CDA Document
            </h3>
            <p style={sectionDesc}>
              Upload the CDA (PDF) that needs to be signed by the site&apos;s Principal Investigator.
            </p>

            <div style={dropZone}>
              <label
                style={{
                  ...fileLabel,
                  backgroundColor: file ? '#F9FAFB' : '#FFBF65',
                  border: file ? '1px solid #E5E7EB' : 'none',
                  color: file ? '#374151' : 'black',
                }}
              >
                {file ? `📄 ${file.name}` : 'Choose PDF File'}
                <input
                  type="file"
                  accept=".pdf"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) {
                      setFile(f);
                      setError(null);
                    }
                  }}
                />
              </label>
              {file && (
                <p style={{ fontSize: '12px', color: '#9CA3AF', marginTop: '8px' }}>
                  {(file.size / 1024).toFixed(1)} KB
                </p>
              )}
            </div>

            <button
              onClick={handleUpload}
              disabled={!file || isUploading}
              style={{ ...primaryBtn, width: '100%', opacity: !file || isUploading ? 0.5 : 1 }}
            >
              {isUploading ? (
                <>
                  <Loader2 size={18} style={{ animation: 'spin 1s linear infinite' }} /> Uploading…
                </>
              ) : (
                <>
                  <Upload size={18} /> Upload &amp; Continue
                </>
              )}
            </button>
          </section>
        )}

        {/* ── STEP 2: Configure Signers ── */}
        {step === 'configure' && (
          <section style={sectionCard}>
            <h3 style={sectionTitle}>
              <Send size={20} /> Configure Signers
            </h3>
            <p style={sectionDesc}>
              The CDA will be sent via DocuSign for electronic signature. Confirm the signer details below.
            </p>

            {cdaDoc && (
              <div style={docBadge}>
                <FileText size={16} /> {cdaDoc.file_name}
              </div>
            )}

            {/* Primary signer */}
            <div style={{ marginTop: '20px' }}>
              <label style={inputLabel}>Primary Signer (PI)</label>
              <input
                type="text"
                placeholder="Full Name"
                value={signerName}
                onChange={(e) => setSignerName(e.target.value)}
                style={inputStyle}
              />
              <input
                type="email"
                placeholder="Email Address"
                value={signerEmail}
                onChange={(e) => setSignerEmail(e.target.value)}
                style={inputStyle}
              />
            </div>

            {/* Delegate toggle */}
            <button onClick={() => setShowDelegate(!showDelegate)} style={ghostBtnStyle}>
              <UserPlus size={16} />
              {showDelegate ? 'Remove Delegate Signer' : 'Add Delegate Signer (optional)'}
            </button>

            {showDelegate && (
              <div style={{ marginTop: '12px', padding: '16px', backgroundColor: '#F9FAFB', borderRadius: '12px' }}>
                <label style={inputLabel}>Delegate Signer</label>
                <input
                  type="text"
                  placeholder="Delegate Name"
                  value={delegateName}
                  onChange={(e) => setDelegateName(e.target.value)}
                  style={inputStyle}
                />
                <input
                  type="email"
                  placeholder="Delegate Email"
                  value={delegateEmail}
                  onChange={(e) => setDelegateEmail(e.target.value)}
                  style={inputStyle}
                />
              </div>
            )}

            <div style={{ display: 'flex', gap: '12px', marginTop: '24px' }}>
              <button onClick={() => setStep('upload')} style={secondaryBtn}>
                <ArrowLeft size={16} /> Back
              </button>
              <button
                onClick={handleSend}
                disabled={!signerName || !signerEmail || isSending}
                style={{ ...primaryBtn, flex: 1, opacity: !signerName || !signerEmail || isSending ? 0.5 : 1 }}
              >
                {isSending ? (
                  <>
                    <Loader2 size={18} style={{ animation: 'spin 1s linear infinite' }} /> Sending to DocuSign…
                  </>
                ) : (
                  <>
                    <Send size={18} /> Send for eSignature
                  </>
                )}
              </button>
            </div>
          </section>
        )}

        {/* ── STEP 3: Sent / Awaiting Signature ── */}
        {step === 'sent' && (
          <section style={sectionCard}>
            <div style={{ textAlign: 'center', padding: '20px' }}>
              <div
                style={{
                  width: '72px',
                  height: '72px',
                  borderRadius: '50%',
                  backgroundColor: '#FFF7ED',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  margin: '0 auto 20px',
                }}
              >
                <Clock size={36} color="#FFBF65" />
              </div>
              <h3 style={{ fontSize: '22px', fontWeight: '800', marginBottom: '8px' }}>CDA Sent for Signature</h3>
              <p style={{ color: '#6B7280', marginBottom: '20px' }}>
                The CDA has been sent to the signer(s) via DocuSign. The status will update automatically when the
                document is signed.
              </p>

              {/* Status badge */}
              <div style={getStatusBadgeStyle(envelopeStatus)}>
                {envelopeStatus === 'sent' && '📨 Sent — Awaiting Signature'}
                {envelopeStatus === 'delivered' && '📬 Delivered — Viewed by Signer'}
                {envelopeStatus === 'completed' && '✅ Completed — Fully Signed'}
                {envelopeStatus === 'declined' && '❌ Declined by Signer'}
                {!['sent', 'delivered', 'completed', 'declined'].includes(envelopeStatus) &&
                  `Status: ${envelopeStatus}`}
              </div>

              {envelopeId && (
                <p style={{ fontSize: '12px', color: '#9CA3AF', marginTop: '12px' }}>Envelope ID: {envelopeId}</p>
              )}

              <button onClick={pollStatus} disabled={isPolling} style={{ ...secondaryBtn, margin: '20px auto 0' }}>
                <RefreshCw size={16} style={isPolling ? { animation: 'spin 1s linear infinite' } : {}} />
                {isPolling ? 'Checking…' : 'Check Status'}
              </button>
            </div>
          </section>
        )}

        {/* ── STEP 4: Completed ── */}
        {step === 'completed' && (
          <section style={sectionCard}>
            <div style={{ textAlign: 'center', padding: '20px' }}>
              <div
                style={{
                  width: '72px',
                  height: '72px',
                  borderRadius: '50%',
                  backgroundColor: '#F0FDF4',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  margin: '0 auto 20px',
                }}
              >
                <CheckCircle size={36} color="#10B981" />
              </div>
              <h3 style={{ fontSize: '22px', fontWeight: '800', color: '#166534', marginBottom: '8px' }}>
                CDA Fully Executed
              </h3>
              <p style={{ color: '#6B7280', marginBottom: '8px' }}>
                The Confidential Disclosure Agreement has been signed by all parties. Protocol access has been granted
                to <strong>{siteName}</strong>.
              </p>
              <p style={{ fontSize: '13px', color: '#9CA3AF', marginBottom: '24px' }}>
                The signed document has been saved to the Trial Master File (TMF).
              </p>

              <div style={{ display: 'flex', gap: '12px', justifyContent: 'center' }}>
                {envelopeId && (
                  <button onClick={handleDownload} style={secondaryBtn}>
                    <Download size={16} /> Download Signed PDF
                  </button>
                )}
                <button onClick={() => router.push(`/dashboard/site/${siteId}`)} style={primaryBtn}>
                  <CheckCircle size={16} /> Return to Site Profile
                </button>
              </div>
            </div>
          </section>
        )}
      </div>

      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
    </DashboardLayout>
  );
}

// ── Step Progress Indicator ────────────────────────────────────────────────

function StepProgress({ current }: { current: CdaStep }) {
  const steps: { id: CdaStep; label: string }[] = [
    { id: 'upload', label: 'Upload CDA' },
    { id: 'configure', label: 'Configure Signers' },
    { id: 'sent', label: 'Awaiting Signature' },
    { id: 'completed', label: 'Completed' },
  ];
  const currentIdx = steps.findIndex((s) => s.id === current);

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0', marginBottom: '32px' }}>
      {steps.map((s, idx) => {
        const isActive = s.id === current;
        const isDone = idx < currentIdx;
        return (
          <div key={s.id} style={{ display: 'flex', alignItems: 'center' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                padding: '8px 16px',
                borderRadius: '10px',
                backgroundColor: isActive ? '#FFF7ED' : isDone ? '#F0FDF4' : '#F3F4F6',
                border: isActive ? '2px solid #FFBF65' : isDone ? '2px solid #10B981' : '2px solid transparent',
              }}
            >
              <span
                style={{
                  width: '22px',
                  height: '22px',
                  borderRadius: '50%',
                  backgroundColor: isActive ? '#FFBF65' : isDone ? '#10B981' : '#E5E7EB',
                  color: 'white',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '11px',
                  fontWeight: '800',
                }}
              >
                {isDone ? '✓' : idx + 1}
              </span>
              <span
                style={{
                  fontSize: '13px',
                  fontWeight: isActive ? '800' : '600',
                  color: isActive ? '#92400E' : isDone ? '#166534' : '#9CA3AF',
                }}
              >
                {s.label}
              </span>
            </div>
            {idx < steps.length - 1 && (
              <div
                style={{
                  width: '24px',
                  height: '2px',
                  backgroundColor: isDone ? '#10B981' : '#E5E7EB',
                  margin: '0 4px',
                }}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── Status badge style helper ──────────────────────────────────────────────

function getStatusBadgeStyle(status: string): React.CSSProperties {
  const colors: Record<string, { bg: string; border: string; text: string }> = {
    sent: { bg: '#EFF6FF', border: '#BFDBFE', text: '#1E40AF' },
    delivered: { bg: '#FFF7ED', border: '#FED7AA', text: '#92400E' },
    completed: { bg: '#F0FDF4', border: '#BBF7D0', text: '#166534' },
    declined: { bg: '#FEF2F2', border: '#FECACA', text: '#991B1B' },
  };
  const c = colors[status] || { bg: '#F9FAFB', border: '#E5E7EB', text: '#6B7280' };
  return {
    display: 'inline-block',
    padding: '10px 24px',
    borderRadius: '12px',
    backgroundColor: c.bg,
    border: `1px solid ${c.border}`,
    color: c.text,
    fontWeight: '700',
    fontSize: '14px',
  };
}

// ── Styles ─────────────────────────────────────────────────────────────────

const backBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#6B7280',
  fontWeight: '600',
  marginBottom: '20px',
};

const sectionCard: React.CSSProperties = {
  backgroundColor: 'white',
  padding: '32px',
  borderRadius: '20px',
  border: '1px solid #E5E7EB',
  boxShadow: '0 4px 6px -1px rgba(0,0,0,0.05)',
};

const sectionTitle: React.CSSProperties = {
  fontSize: '20px',
  fontWeight: '800',
  marginBottom: '8px',
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
};

const sectionDesc: React.CSSProperties = {
  fontSize: '14px',
  color: '#6B7280',
  marginBottom: '24px',
  lineHeight: '1.6',
};

const dropZone: React.CSSProperties = {
  padding: '32px',
  border: '2px dashed #FFBF65',
  borderRadius: '16px',
  textAlign: 'center',
  marginBottom: '20px',
  backgroundColor: '#FFFBF5',
};

const fileLabel: React.CSSProperties = {
  display: 'inline-block',
  padding: '12px 28px',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  fontSize: '14px',
};

const primaryBtn: React.CSSProperties = {
  backgroundColor: '#FFBF65',
  color: 'black',
  padding: '14px 24px',
  borderRadius: '10px',
  fontWeight: '700',
  border: 'none',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '10px',
  fontSize: '15px',
};

const secondaryBtn: React.CSSProperties = {
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  padding: '12px 24px',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
};

const ghostBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  marginTop: '16px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#FFBF65',
  fontWeight: '700',
  fontSize: '14px',
};

const inputLabel: React.CSSProperties = {
  display: 'block',
  fontSize: '13px',
  fontWeight: '700',
  color: '#374151',
  marginBottom: '6px',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '12px',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
  fontSize: '14px',
  marginBottom: '10px',
  fontFamily: 'inherit',
};

const errorBanner: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  backgroundColor: '#FEF2F2',
  border: '1px solid #FECACA',
  padding: '14px 18px',
  borderRadius: '12px',
  marginBottom: '20px',
  color: '#B91C1C',
  fontSize: '14px',
};

const docBadge: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: '8px',
  padding: '8px 16px',
  backgroundColor: '#F9FAFB',
  borderRadius: '8px',
  fontSize: '13px',
  color: '#374151',
  fontWeight: '600',
  border: '1px solid #E5E7EB',
};
