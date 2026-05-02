'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../../components/dashboardlayout';
import QuestionnaireBuilder from '../../../../components/QuestionnaireBuilder/QuestionnaireBuilder';
import DynamicForm from '../../../../components/DynamicForm/DynamicForm';
import Questionnaire from '../../../../components/Questionnaire/Questionnaire';
import {
  ArrowLeft,
  Upload,
  FileCheck,
  ClipboardList,
  Eye,
  ChevronRight,
  CheckCircle2,
  Loader2,
  AlertCircle,
  Save,
} from 'lucide-react';
import { FullQuestionnaire, ProtocolSchema } from '../../../../components/DynamicForm/DynamicForm.types';

// ─── Types ────────────────────────────────────────────────────────────────────
type Step = 'upload' | 'review' | 'build' | 'preview';

const STEPS: { id: Step; label: string; icon: React.ReactNode }[] = [
  { id: 'upload', label: 'Upload Protocol', icon: <Upload size={14} /> },
  { id: 'review', label: 'Review Info', icon: <ClipboardList size={14} /> },
  { id: 'build', label: 'Build Questions', icon: <FileCheck size={14} /> },
  { id: 'preview', label: 'Preview', icon: <Eye size={14} /> },
];

// ─── Page ─────────────────────────────────────────────────────────────────────
export default function QuestionnairePage() {
  const params = useParams();
  const router = useRouter();
  const siteId = params.id as string;

  const [step, setStep] = useState<Step>('upload');
  const [questionnaire, setQuestionnaire] = useState<FullQuestionnaire | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  // ── On mount: check for existing saved questionnaire ──────────────────────
  useEffect(() => {
    const saved = localStorage.getItem(`questionnaire_${siteId}`);
    if (saved) {
      try {
        setQuestionnaire(JSON.parse(saved));
        setStep('build');
      } catch {
        localStorage.removeItem(`questionnaire_${siteId}`);
      }
    }
  }, [siteId]);

  // ── Upload & generate ─────────────────────────────────────────────────────
  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch('/api/upload_protocol', { method: 'POST', body: formData });
      const json = await res.json();

      if (!res.ok) {
        setUploadError(json.error || 'Something went wrong. Please try again.');
        return;
      }

      setQuestionnaire(json.full_questionnaire);
      setStep('review');
    } catch (e) {
      setUploadError((e as Error).message);
    } finally {
      setIsUploading(false);
    }
  };

  // ── Save to localStorage ──────────────────────────────────────────────────
  const handleSave = (updated?: FullQuestionnaire) => {
    const toSave = updated ?? questionnaire;
    if (!toSave) return;
    localStorage.setItem(`questionnaire_${siteId}`, JSON.stringify(toSave));
    setSaveSuccess(true);
    setTimeout(() => setSaveSuccess(false), 2500);
  };

  // ── DynamicForm onSave ────────────────────────────────────────────────────
  const handleReviewSave = (updatedSchema: ProtocolSchema) => {
    if (!questionnaire) return;
    const updated: FullQuestionnaire = {
      ...questionnaire,
      protocolSummary: updatedSchema,
    };
    setQuestionnaire(updated);
    setStep('build');
  };

  // ── QuestionnaireBuilder onUpdate ─────────────────────────────────────────
  const handleBuilderUpdate = (updated: FullQuestionnaire) => {
    setQuestionnaire(updated);
  };

  // ─────────────────────────────────────────────────────────────────────────
  return (
    <DashboardLayout role="Sponsor">
      {/* ── Back button ── */}
      <button onClick={() => router.back()} style={backBtnStyle}>
        <ArrowLeft size={18} /> Back to Site Profile
      </button>

      {/* ── Page header ── */}
      <header style={{ marginBottom: '32px' }}>
        <h2 style={{ fontSize: '28px', fontWeight: '750', margin: 0 }}>Site Feasibility Questionnaire</h2>
        <p style={{ color: '#6B7280', marginTop: '6px' }}>
          Upload a protocol to auto-generate a questionnaire, then review and customise it.
        </p>
      </header>

      {/* ── Step indicator ── */}
      <StepIndicator
        current={step}
        onNavigate={(s) => {
          // Only allow backwards navigation if questionnaire exists
          const idx = (s: Step) => STEPS.findIndex((x) => x.id === s);
          if (questionnaire && idx(s) <= idx(step)) setStep(s);
        }}
      />

      {/* ── Step content ── */}
      <div style={{ marginTop: '32px' }}>
        {/* STEP 1 — Upload */}
        {step === 'upload' && (
          <UploadStep
            file={file}
            isUploading={isUploading}
            uploadError={uploadError}
            onFileChange={setFile}
            onUpload={handleUpload}
          />
        )}

        {/* STEP 2 — Review protocol summary */}
        {step === 'review' && questionnaire && (
          <ReviewStep
            schema={questionnaire.protocolSummary}
            onSave={handleReviewSave}
            onBack={() => setStep('upload')}
          />
        )}

        {/* STEP 3 — Build / edit questions */}
        {step === 'build' && questionnaire && (
          <BuildStep
            questionnaire={questionnaire}
            saveSuccess={saveSuccess}
            onUpdate={handleBuilderUpdate}
            onSave={() => handleSave()}
            onPreview={() => {
              handleSave();
              setStep('preview');
            }}
            onBack={() => setStep('review')}
          />
        )}

        {/* STEP 4 — Preview */}
        {step === 'preview' && questionnaire && (
          <PreviewStep questionnaire={questionnaire} onBack={() => setStep('build')} />
        )}
      </div>
    </DashboardLayout>
  );
}

// ─── Step Indicator ───────────────────────────────────────────────────────────
function StepIndicator({ current, onNavigate }: { current: Step; onNavigate: (s: Step) => void }) {
  const currentIdx = STEPS.findIndex((s) => s.id === current);

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0' }}>
      {STEPS.map((step, idx) => {
        const isActive = step.id === current;
        const isCompleted = idx < currentIdx;
        const isClickable = isCompleted;

        return (
          <div key={step.id} style={{ display: 'flex', alignItems: 'center' }}>
            <button
              onClick={() => isClickable && onNavigate(step.id)}
              disabled={!isClickable && !isActive}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                padding: '10px 18px',
                borderRadius: '10px',
                border: isActive ? '2px solid #FB923C' : '2px solid transparent',
                backgroundColor: isActive ? '#FFF7ED' : isCompleted ? '#F9FAFB' : '#F3F4F6',
                color: isActive ? '#92400E' : isCompleted ? '#374151' : '#9CA3AF',
                fontWeight: isActive ? '800' : '600',
                fontSize: '13px',
                cursor: isClickable ? 'pointer' : 'default',
                transition: 'all 0.15s ease',
              }}
            >
              <span
                style={{
                  width: '22px',
                  height: '22px',
                  borderRadius: '50%',
                  backgroundColor: isActive ? '#FB923C' : isCompleted ? '#10B981' : '#E5E7EB',
                  color: isActive || isCompleted ? 'white' : '#9CA3AF',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '11px',
                  fontWeight: '750',
                  flexShrink: 0,
                }}
              >
                {isCompleted ? <CheckCircle2 size={13} /> : idx + 1}
              </span>
              {step.label}
            </button>

            {idx < STEPS.length - 1 && <ChevronRight size={16} color="#D1D5DB" style={{ margin: '0 4px' }} />}
          </div>
        );
      })}
    </div>
  );
}

// ─── Step 1: Upload ───────────────────────────────────────────────────────────
function UploadStep({
  file,
  isUploading,
  uploadError,
  onFileChange,
  onUpload,
}: {
  file: File | null;
  isUploading: boolean;
  uploadError: string | null;
  onFileChange: (f: File) => void;
  onUpload: () => void;
}) {
  return (
    <div style={{ maxWidth: '600px' }}>
      <section
        style={{
          backgroundColor: '#FFFFFF',
          padding: '40px 32px',
          borderRadius: '20px',
          border: '2px dashed #FB923C',
          textAlign: 'center',
          marginBottom: '20px',
        }}
      >
        <div
          style={{
            backgroundColor: '#FFF7ED',
            width: '64px',
            height: '64px',
            borderRadius: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 20px',
          }}
        >
          <Upload size={30} color="#FB923C" />
        </div>

        <h3 style={{ fontSize: '20px', fontWeight: '700', marginBottom: '8px' }}>Upload Study Protocol</h3>
        <p style={{ fontSize: '14px', color: '#6B7280', marginBottom: '24px', lineHeight: '1.6' }}>
          Upload a PDF or DOCX file. The AI will parse inclusion/exclusion criteria and auto-generate a site feasibility
          questionnaire.
        </p>

        <label
          style={{
            display: 'inline-block',
            padding: '12px 28px',
            backgroundColor: file ? '#F9FAFB' : '#FB923C',
            border: file ? '1px solid #E5E7EB' : 'none',
            color: file ? '#374151' : 'black',
            borderRadius: '10px',
            fontWeight: '700',
            cursor: 'pointer',
            fontSize: '14px',
          }}
        >
          {file ? `📄 ${file.name}` : 'Choose File'}
          <input
            type="file"
            accept=".pdf,.docx"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onFileChange(f);
            }}
          />
        </label>

        {file && (
          <p style={{ fontSize: '12px', color: '#9CA3AF', marginTop: '10px' }}>
            {(file.size / 1024).toFixed(1)} KB · {file.type || 'document'}
          </p>
        )}
      </section>

      {uploadError && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            backgroundColor: '#FEF2F2',
            border: '1px solid #FECACA',
            padding: '14px 18px',
            borderRadius: '12px',
            marginBottom: '16px',
            color: '#B91C1C',
            fontSize: '14px',
          }}
        >
          <AlertCircle size={18} /> {uploadError}
        </div>
      )}

      <button
        onClick={onUpload}
        disabled={!file || isUploading}
        style={{
          width: '100%',
          backgroundColor: !file || isUploading ? '#E5E7EB' : '#FB923C',
          color: !file || isUploading ? '#9CA3AF' : 'black',
          padding: '16px',
          borderRadius: '12px',
          fontWeight: '750',
          border: 'none',
          cursor: !file || isUploading ? 'not-allowed' : 'pointer',
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          gap: '10px',
          fontSize: '15px',
          transition: 'all 0.2s ease',
        }}
      >
        {isUploading ? (
          <>
            <Loader2 size={18} style={{ animation: 'spin 1s linear infinite' }} />
            Analysing Protocol…
          </>
        ) : (
          <>
            <FileCheck size={18} /> Generate Questionnaire
          </>
        )}
      </button>

      {/* Spin keyframe — injected once */}
      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}

// ─── Step 2: Review ───────────────────────────────────────────────────────────
function ReviewStep({
  schema,
  onSave,
  onBack,
}: {
  schema: ProtocolSchema;
  onSave: (updated: ProtocolSchema) => void;
  onBack: () => void;
}) {
  return (
    <div>
      <div
        style={{
          backgroundColor: '#FFF7ED',
          border: '1px solid #FFEDD5',
          borderRadius: '12px',
          padding: '14px 20px',
          fontSize: '13px',
          color: '#92400E',
          marginBottom: '24px',
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
        }}
      >
        <AlertCircle size={16} />
        Review the information the AI extracted from your protocol. Correct anything before proceeding.
      </div>

      {/* DynamicForm handles its own save button internally when mode='edit' */}
      <DynamicForm schema={schema} onSave={onSave} mode="edit" />

      <button onClick={onBack} style={{ ...ghostBtn, marginTop: '16px' }}>
        <ArrowLeft size={16} /> Back to Upload
      </button>
    </div>
  );
}

// ─── Step 3: Build ────────────────────────────────────────────────────────────
function BuildStep({
  questionnaire,
  saveSuccess,
  onUpdate,
  onSave,
  onPreview,
  onBack,
}: {
  questionnaire: FullQuestionnaire;
  saveSuccess: boolean;
  onUpdate: (q: FullQuestionnaire) => void;
  onSave: () => void;
  onPreview: () => void;
  onBack: () => void;
}) {
  return (
    <div>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: '24px',
          flexWrap: 'wrap',
          gap: '12px',
        }}
      >
        <div>
          <h3 style={{ fontSize: '20px', fontWeight: '750', margin: 0 }}>Edit Questions</h3>
          <p style={{ fontSize: '13px', color: '#6B7280', marginTop: '4px' }}>
            Add, remove, or reorder questions across sections.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          {saveSuccess && (
            <span
              style={{
                fontSize: '13px',
                color: '#10B981',
                fontWeight: '700',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
              }}
            >
              <CheckCircle2 size={15} /> Saved
            </span>
          )}
          <button onClick={onSave} style={secondaryBtnStyle}>
            <Save size={16} /> Save Edits
          </button>
          <button onClick={onPreview} style={primaryBtnStyle}>
            <Eye size={16} /> Save & Preview
          </button>
        </div>
      </div>

      <QuestionnaireBuilder questionnaire={questionnaire} onUpdate={onUpdate} />

      <button onClick={onBack} style={{ ...ghostBtn, marginTop: '24px' }}>
        <ArrowLeft size={16} /> Back to Review
      </button>
    </div>
  );
}

// ─── Step 4: Preview ──────────────────────────────────────────────────────────
function PreviewStep({ questionnaire, onBack }: { questionnaire: FullQuestionnaire; onBack: () => void }) {
  return (
    <div>
      <div
        style={{
          backgroundColor: '#F0FDF4',
          border: '1px solid #BBF7D0',
          borderRadius: '12px',
          padding: '14px 20px',
          fontSize: '13px',
          color: '#166534',
          marginBottom: '24px',
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
        }}
      >
        <CheckCircle2 size={16} />
        This is a read-only preview of how the questionnaire will appear to sites.
      </div>

      <Questionnaire fullQuestionnaire={questionnaire} onSubmit={() => {}} isPreview={true} />

      <button onClick={onBack} style={{ ...ghostBtn, marginTop: '24px' }}>
        <ArrowLeft size={16} /> Back to Edit
      </button>
    </div>
  );
}

// ─── Shared styles ────────────────────────────────────────────────────────────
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
  fontSize: '14px',
};

const primaryBtnStyle: React.CSSProperties = {
  backgroundColor: '#FB923C',
  color: 'black',
  padding: '12px 22px',
  borderRadius: '10px',
  fontWeight: '700',
  border: 'none',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
};

const secondaryBtnStyle: React.CSSProperties = {
  backgroundColor: 'white',
  color: '#111827',
  padding: '12px 22px',
  borderRadius: '10px',
  fontWeight: '700',
  border: '1px solid #D1D5DB',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
};

const ghostBtn: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#6B7280',
  fontWeight: '600',
  fontSize: '14px',
};
