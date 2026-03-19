'use client';

import { useState, useRef } from 'react';

type Signer = { name: string; email: string };
type DocStatus = 'pending' | 'sent' | 'completed';

interface Document {
  id: number;
  file_name: string;
  doc_type: string;
  status: DocStatus;
  tmf_path: string | null;
  envelope_id: string | null;
}

interface SiteData {
  site: {
    name: string;
    pi_name: string;
    pi_email: string;
    module2_status: 'pending' | 'in_progress' | 'complete';
  };
  documents: Document[];
}

export default function DocuSignTestPage() {
  const [activeTab, setActiveTab] = useState<'upload' | 'send' | 'profile'>('upload');
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState('CDA');
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{ success: boolean; documentId: number } | null>(null);

  const [docId, setDocId] = useState('');
  const [signers, setSigners] = useState<Signer[]>([{ name: '', email: '' }]);
  const [sending, setSending] = useState(false);
  const [sendResult, setSendResult] = useState<{ success: boolean; envelopeId: string } | null>(null);
  const [sendError, setSendError] = useState('');

  const [siteData, setSiteData] = useState<SiteData | null>(null);
  const [loadingProfile, setLoadingProfile] = useState(false);

  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function handleUpload() {
    if (!file) return;
    setUploading(true);
    setUploadResult(null);
    const form = new FormData();
    form.append('file', file);
    form.append('docType', docType);
    form.append('studyId', '1');
    const res = await fetch('/api/documents', { method: 'POST', body: form });
    const data = await res.json();
    setUploadResult(data);
    if (data.documentId) setDocId(String(data.documentId));
    setUploading(false);
  }

  async function handleSend() {
    if (!docId) return;
    const validSigners = signers.filter(s => s.name && s.email);
    if (!validSigners.length) return;
    setSending(true);
    setSendResult(null);
    setSendError('');
    const res = await fetch('/api/documents/send', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ documentId: Number(docId), siteId: 1, signers: validSigners.map((s, i) => ({ ...s, routingOrder: i + 1 })) }),
    });
    const data = await res.json();
    if (data.error) setSendError(data.error);
    else setSendResult(data);
    setSending(false);
  }

  async function loadProfile() {
    setLoadingProfile(true);
    const res = await fetch('/api/sites/1');
    const data = await res.json();
    setSiteData(data);
    setLoadingProfile(false);
  }

  function addSigner() {
    setSigners([...signers, { name: '', email: '' }]);
  }

  function updateSigner(index: number, field: keyof Signer, value: string) {
    const updated = [...signers];
    updated[index][field] = value;
    setSigners(updated);
  }

  function removeSigner(index: number) {
    setSigners(signers.filter((_, i) => i !== index));
  }

  const statusColors: Record<DocStatus, string> = {
    pending: '#f59e0b',
    sent: '#3b82f6',
    completed: '#10b981',
  };

  const module2Labels: Record<string, string> = {
    pending: '⚪ Not Started',
    in_progress: '🟡 In Progress',
    complete: '✅ Complete',
  };

  const module2Bg: Record<string, string> = {
    pending: '#1e2330',
    in_progress: '#2a2200',
    complete: '#0a2a1a',
  };

  const module2Color: Record<string, string> = {
    pending: '#6b7280',
    in_progress: '#f59e0b',
    complete: '#10b981',
  };

  return (
    <div style={{ minHeight: '100vh', background: '#080b10', color: '#e2e8f0', fontFamily: "'DM Mono', 'Fira Code', monospace", padding: '0' }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@300;400;500&family=Syne:wght@700;800&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; }
        input, select, textarea { font-family: 'DM Mono', monospace; }
        ::-webkit-scrollbar { width: 4px; } ::-webkit-scrollbar-track { background: #080b10; } ::-webkit-scrollbar-thumb { background: #1e2330; border-radius: 2px; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }
        .fade-in { animation: fadeIn 0.3s ease forwards; }
        .tab-btn { background: none; border: none; cursor: pointer; padding: 10px 20px; font-family: 'DM Mono', monospace; font-size: 12px; color: #6b7280; border-radius: 6px; transition: all 0.15s; }
        .tab-btn:hover { color: #e2e8f0; background: #111827; }
        .tab-btn.active { color: #10b981; background: rgba(16,185,129,0.1); border: 1px solid rgba(16,185,129,0.2); }
        .input-field { width: 100%; background: #0d1117; border: 1px solid #1e2330; border-radius: 8px; padding: 10px 14px; color: #e2e8f0; font-size: 13px; outline: none; transition: border-color 0.15s; font-family: 'DM Mono', monospace; }
        .input-field:focus { border-color: #10b981; }
        .input-field::placeholder { color: #374151; }
        .btn-primary { background: #10b981; color: #000; border: none; padding: 11px 24px; border-radius: 8px; font-family: 'DM Mono', monospace; font-size: 13px; font-weight: 500; cursor: pointer; transition: all 0.15s; display: inline-flex; align-items: center; gap: 8px; }
        .btn-primary:hover { background: #059669; box-shadow: 0 0 20px rgba(16,185,129,0.3); }
        .btn-primary:disabled { background: #1e2330; color: #4b5563; cursor: not-allowed; box-shadow: none; }
        .btn-secondary { background: #111827; color: #9ca3af; border: 1px solid #1e2330; padding: 8px 16px; border-radius: 8px; font-family: 'DM Mono', monospace; font-size: 12px; cursor: pointer; transition: all 0.15s; }
        .btn-secondary:hover { background: #1e2330; color: #e2e8f0; }
        .btn-danger { background: rgba(239,68,68,0.1); color: #ef4444; border: 1px solid rgba(239,68,68,0.2); padding: 6px 12px; border-radius: 6px; font-family: 'DM Mono', monospace; font-size: 11px; cursor: pointer; transition: all 0.15s; }
        .btn-danger:hover { background: rgba(239,68,68,0.2); }
        .card { background: #0d1117; border: 1px solid #1e2330; border-radius: 12px; padding: 24px; }
        .label { font-size: 10px; color: #6b7280; letter-spacing: 0.1em; text-transform: uppercase; margin-bottom: 6px; display: block; }
        .drop-zone { border: 2px dashed #1e2330; border-radius: 10px; padding: 36px; text-align: center; cursor: pointer; transition: all 0.2s; }
        .drop-zone:hover, .drop-zone.over { border-color: #10b981; background: rgba(16,185,129,0.03); }
        .result-box { background: #050709; border: 1px solid #1e2330; border-radius: 8px; padding: 16px; font-size: 12px; line-height: 1.8; margin-top: 16px; }
        .spinner { width: 14px; height: 14px; border: 2px solid rgba(16,185,129,0.3); border-top-color: #10b981; border-radius: 50%; animation: spin 0.7s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }
        .status-dot { width: 6px; height: 6px; border-radius: 50%; animation: pulse 2s infinite; }
        .doc-row { display: grid; grid-template-columns: 1fr 80px 90px 1fr; gap: 12px; align-items: center; padding: 12px 0; border-bottom: 1px solid #0d1117; font-size: 12px; }
        .doc-row:last-child { border-bottom: none; }
        .badge { padding: 3px 10px; border-radius: 20px; font-size: 10px; font-weight: 500; display: inline-block; }
      `}</style>

      {/* Header */}
      <div style={{ borderBottom: '1px solid #1e2330', padding: '20px 40px', display: 'flex', alignItems: 'center', gap: 16 }}>
        <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#10b981', boxShadow: '0 0 10px #10b981', animation: 'pulse 2s infinite' }}/>
        <span style={{ fontFamily: 'Syne, sans-serif', fontWeight: 800, fontSize: 16, letterSpacing: '0.05em' }}>PHOENIX</span>
        <span style={{ color: '#374151', fontSize: 12 }}>/</span>
        <span style={{ color: '#6b7280', fontSize: 12 }}>DocuSign Integration Test</span>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 4 }}>
          {(['upload', 'send', 'profile'] as const).map(tab => (
            <button key={tab} className={`tab-btn ${activeTab === tab ? 'active' : ''}`} onClick={() => { setActiveTab(tab); if (tab === 'profile') loadProfile(); }}>
              {tab === 'upload' ? '↑ Upload' : tab === 'send' ? '✉ Send' : '◈ Site Profile'}
            </button>
          ))}
        </div>
      </div>

      <div style={{ maxWidth: 780, margin: '40px auto', padding: '0 24px' }}>

        {/* UPLOAD TAB */}
        {activeTab === 'upload' && (
          <div className="fade-in">
            <div style={{ marginBottom: 28 }}>
              <h1 style={{ fontFamily: 'Syne, sans-serif', fontSize: 26, fontWeight: 800, marginBottom: 6 }}>Upload Document</h1>
              <p style={{ color: '#6b7280', fontSize: 13 }}>Upload a PDF to the study profile for signing</p>
            </div>

            <div className="card" style={{ marginBottom: 16 }}>
              <div
                className={`drop-zone ${dragOver ? 'over' : ''}`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={e => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={e => { e.preventDefault(); setDragOver(false); const f = e.dataTransfer.files[0]; if (f) setFile(f); }}
              >
                <div style={{ fontSize: 32, marginBottom: 12 }}>📄</div>
                {file ? (
                  <div>
                    <div style={{ color: '#10b981', fontWeight: 500, fontSize: 13 }}>✓ {file.name}</div>
                    <div style={{ color: '#6b7280', fontSize: 11, marginTop: 4 }}>{(file.size / 1024).toFixed(1)} KB</div>
                  </div>
                ) : (
                  <div>
                    <div style={{ color: '#9ca3af', fontSize: 13 }}>Drop PDF here or <span style={{ color: '#10b981' }}>browse</span></div>
                    <div style={{ color: '#374151', fontSize: 11, marginTop: 4 }}>PDF only · max 25MB</div>
                  </div>
                )}
              </div>
              <input ref={fileInputRef} type="file" accept=".pdf" style={{ display: 'none' }} onChange={e => setFile(e.target.files?.[0] || null)}/>

              <div style={{ marginTop: 20 }}>
                <label className="label">Document Type</label>
                <select className="input-field" value={docType} onChange={e => setDocType(e.target.value)}>
                  <option>CDA</option>
                  <option>1572</option>
                  <option>Delegation</option>
                  <option>Budget</option>
                  <option>Protocol</option>
                  <option>General</option>
                </select>
              </div>

              <div style={{ marginTop: 20, display: 'flex', alignItems: 'center', gap: 12 }}>
                <button className="btn-primary" onClick={handleUpload} disabled={!file || uploading}>
                  {uploading ? <><span className="spinner"/>&nbsp;Uploading...</> : '↑ Upload to Study'}
                </button>
                {file && <button className="btn-secondary" onClick={() => { setFile(null); setUploadResult(null); }}>Clear</button>}
              </div>
            </div>

            {uploadResult && (
              <div className="result-box fade-in">
                <div style={{ color: '#10b981', marginBottom: 8 }}>✓ Upload successful</div>
                <div><span style={{ color: '#60a5fa' }}>"documentId"</span>: <span style={{ color: '#34d399' }}>{uploadResult.documentId}</span></div>
                <div style={{ marginTop: 12, color: '#6b7280', fontSize: 11 }}>
                  → Switch to the <span style={{ color: '#10b981', cursor: 'pointer' }} onClick={() => setActiveTab('send')}>Send tab</span> to send this document for signature
                </div>
              </div>
            )}
          </div>
        )}

        {/* SEND TAB */}
        {activeTab === 'send' && (
          <div className="fade-in">
            <div style={{ marginBottom: 28 }}>
              <h1 style={{ fontFamily: 'Syne, sans-serif', fontSize: 26, fontWeight: 800, marginBottom: 6 }}>Send for Signature</h1>
              <p style={{ color: '#6b7280', fontSize: 13 }}>Route document to site signers via DocuSign</p>
            </div>

            <div className="card" style={{ marginBottom: 16 }}>
              <div style={{ marginBottom: 20 }}>
                <label className="label">Document ID</label>
                <input className="input-field" placeholder="e.g. 1  (from upload step)" value={docId} onChange={e => setDocId(e.target.value)}/>
              </div>

              <div style={{ marginBottom: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                  <label className="label" style={{ margin: 0 }}>Signers</label>
                  <button className="btn-secondary" onClick={addSigner}>+ Add Signer</button>
                </div>

                {signers.map((signer, i) => (
                  <div key={i} style={{ background: '#080b10', border: '1px solid #1e2330', borderRadius: 8, padding: 14, marginBottom: 10 }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
                      <span style={{ fontSize: 11, color: '#10b981' }}>Signer #{i + 1}</span>
                      {signers.length > 1 && <button className="btn-danger" onClick={() => removeSigner(i)}>✕ Remove</button>}
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                      <div>
                        <label className="label">Full Name</label>
                        <input className="input-field" placeholder="Dr. Jane Smith" value={signer.name} onChange={e => updateSigner(i, 'name', e.target.value)}/>
                      </div>
                      <div>
                        <label className="label">Email</label>
                        <input className="input-field" type="email" placeholder="jane@hospital.com" value={signer.email} onChange={e => updateSigner(i, 'email', e.target.value)}/>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <button className="btn-primary" onClick={handleSend} disabled={!docId || signers.every(s => !s.name || !s.email) || sending}>
                {sending ? <><span className="spinner"/>&nbsp;Sending...</> : '✉ Send for eSignature'}
              </button>
            </div>

            {sendError && (
              <div className="result-box fade-in" style={{ borderColor: 'rgba(239,68,68,0.3)' }}>
                <span style={{ color: '#ef4444' }}>✗ Error: {sendError}</span>
              </div>
            )}

            {sendResult && (
              <div className="result-box fade-in">
                <div style={{ color: '#10b981', marginBottom: 8 }}>✓ Envelope sent — check your email to sign</div>
                <div><span style={{ color: '#60a5fa' }}>"envelopeId"</span>: <span style={{ color: '#34d399' }}>"{sendResult.envelopeId}"</span></div>
                <div style={{ marginTop: 12, color: '#6b7280', fontSize: 11 }}>
                  → After signing, check the <span style={{ color: '#10b981', cursor: 'pointer' }} onClick={() => { setActiveTab('profile'); loadProfile(); }}>Site Profile tab</span> for green light
                </div>
              </div>
            )}
          </div>
        )}

        {/* PROFILE TAB */}
        {activeTab === 'profile' && (
          <div className="fade-in">
            <div style={{ marginBottom: 28, display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
              <div>
                <h1 style={{ fontFamily: 'Syne, sans-serif', fontSize: 26, fontWeight: 800, marginBottom: 6 }}>Site Profile</h1>
                <p style={{ color: '#6b7280', fontSize: 13 }}>Module 2 status and document TMF tracking</p>
              </div>
              <button className="btn-secondary" onClick={loadProfile} style={{ marginTop: 4 }}>
                {loadingProfile ? '↺ Loading...' : '↺ Refresh'}
              </button>
            </div>

            {siteData ? (
              <>
                {/* Status box */}
                <div style={{ background: module2Bg[siteData.site.module2_status], border: `1px solid ${module2Color[siteData.site.module2_status]}33`, borderRadius: 12, padding: '20px 24px', marginBottom: 20, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <div>
                    <div style={{ fontFamily: 'Syne, sans-serif', fontSize: 18, fontWeight: 800, color: module2Color[siteData.site.module2_status] }}>
                      {module2Labels[siteData.site.module2_status]}
                    </div>
                    <div style={{ fontSize: 11, color: '#6b7280', marginTop: 4 }}>Module 2 — Regulatory Documents</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: 13, color: '#e2e8f0' }}>{siteData.site.name}</div>
                    <div style={{ fontSize: 11, color: '#6b7280', marginTop: 2 }}>{siteData.site.pi_name} · {siteData.site.pi_email}</div>
                  </div>
                </div>

                {/* Documents */}
                <div className="card">
                  <div style={{ fontSize: 12, fontWeight: 500, color: '#9ca3af', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                    Documents
                    <span style={{ background: '#1e2330', padding: '1px 8px', borderRadius: 20, fontSize: 10 }}>{siteData.documents.length}</span>
                  </div>

                  {siteData.documents.length === 0 ? (
                    <div style={{ textAlign: 'center', padding: '32px 0', color: '#374151', fontSize: 13 }}>No documents assigned yet</div>
                  ) : (
                    <>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 80px 90px 1fr', gap: 12, padding: '0 0 8px', borderBottom: '1px solid #1e2330', marginBottom: 4 }}>
                        {['File', 'Type', 'Status', 'TMF Path'].map(h => (
                          <div key={h} style={{ fontSize: 10, color: '#4b5563', textTransform: 'uppercase', letterSpacing: '0.08em' }}>{h}</div>
                        ))}
                      </div>
                      {siteData.documents.map(doc => (
                        <div key={doc.id} className="doc-row">
                          <div style={{ fontSize: 12, color: '#e2e8f0', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{doc.file_name}</div>
                          <div><span className="badge" style={{ background: '#1e2330', color: '#9ca3af' }}>{doc.doc_type}</span></div>
                          <div>
                            <span className="badge" style={{ background: `${statusColors[doc.status]}18`, color: statusColors[doc.status] }}>
                              {doc.status}
                            </span>
                          </div>
                          <div style={{ fontSize: 11, color: '#4b5563', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {doc.tmf_path ? doc.tmf_path.split('/').slice(-1)[0] : '—'}
                          </div>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              </>
            ) : (
              <div style={{ textAlign: 'center', padding: '60px 0', color: '#374151', fontSize: 13 }}>
                {loadingProfile ? 'Loading site profile...' : 'Click Refresh to load'}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}