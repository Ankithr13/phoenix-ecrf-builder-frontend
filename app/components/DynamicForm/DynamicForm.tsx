'use client';

import React, { useState } from 'react';
import { ProtocolSchema } from './DynamicForm.types';

interface DynamicFormProps {
  schema: ProtocolSchema;
  onSave: (data: ProtocolSchema) => void;
  mode: 'view' | 'edit';
}

const DynamicForm: React.FC<DynamicFormProps> = ({ schema, onSave, mode = 'view' }) => {
  // Normalise: map `phase` → `trial_phase`, `required_specialties` → `required_physician_specialties`,
  // and join array criteria into summary strings for the textarea fields.
  const normalise = (s: ProtocolSchema): ProtocolSchema => ({
    ...s,
    trial_phase: s.trial_phase ?? s.phase ?? '',
    required_physician_specialties: s.required_physician_specialties ?? s.required_specialties ?? [],
    inclusion_criteria_summary: s.inclusion_criteria_summary ?? (s.inclusion_criteria ?? []).join('\n'),
    exclusion_criteria_summary: s.exclusion_criteria_summary ?? (s.exclusion_criteria ?? []).join('\n'),
  });

  const [formData, setFormData] = useState<ProtocolSchema>(normalise(schema));
  const [customSpecialty, setCustomSpecialty] = useState('');
  const [customCert, setCustomCert] = useState('');

  const handleInput = (field: keyof ProtocolSchema, value: string | string[]) =>
    setFormData((prev) => ({ ...prev, [field]: value }));

  // Specialties
  const addSpecialty = () => {
    if (!customSpecialty.trim()) return;
    setFormData((prev) => ({
      ...prev,
      required_physician_specialties: [...(prev.required_physician_specialties ?? []), customSpecialty.trim()],
    }));
    setCustomSpecialty('');
  };
  const removeSpecialty = (s: string) =>
    setFormData((prev) => ({
      ...prev,
      required_physician_specialties: (prev.required_physician_specialties ?? []).filter((x) => x !== s),
    }));

  // Certifications
  const addCert = () => {
    if (!customCert.trim()) return;
    setFormData((prev) => ({
      ...prev,
      required_certifications: [...(prev.required_certifications ?? []), customCert.trim()],
    }));
    setCustomCert('');
  };
  const removeCert = (c: string) =>
    setFormData((prev) => ({
      ...prev,
      required_certifications: (prev.required_certifications ?? []).filter((x) => x !== c),
    }));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave(formData);
  };

  const commonSpecialties = [
    'Cardiology',
    'Oncology',
    'Neurology',
    'Pediatrics',
    'Internal Medicine',
    'Family Medicine',
    'Surgery',
    'Psychiatry',
    'Radiology',
    'Anesthesiology',
  ];
  const commonCerts = ['Board Certified', 'BLS', 'ACLS', 'PALS', 'ATLS', 'Fellowship Trained', 'State License'];
  const phases = ['Phase I', 'Phase II', 'Phase III', 'Phase IV'];

  return (
    <form onSubmit={handleSubmit}>
      {/* ── Study Information ── */}
      <section style={sectionCard}>
        <h3 style={sectionTitle}>Study Information</h3>

        <Field label="Study Title">
          <input
            type="text"
            value={formData.study_title ?? ''}
            onChange={(e) => handleInput('study_title', e.target.value)}
            readOnly={mode === 'view'}
            style={mode === 'view' ? { ...inputStyle, backgroundColor: '#F3F4F6' } : inputStyle}
          />
        </Field>

        <Field label="Sponsor">
          <input
            type="text"
            value={formData.sponsor ?? ''}
            onChange={(e) => handleInput('sponsor', e.target.value)}
            readOnly={mode === 'view'}
            style={mode === 'view' ? { ...inputStyle, backgroundColor: '#F3F4F6' } : inputStyle}
          />
        </Field>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
          <Field label="Indication">
            <input
              type="text"
              value={formData.indication ?? ''}
              onChange={(e) => handleInput('indication', e.target.value)}
              readOnly={mode === 'view'}
              style={mode === 'view' ? { ...inputStyle, backgroundColor: '#F3F4F6' } : inputStyle}
            />
          </Field>

          <Field label="Trial Phase">
            {mode === 'view' ? (
              <input
                type="text"
                value={formData.trial_phase ?? ''}
                readOnly
                style={{ ...inputStyle, backgroundColor: '#F3F4F6' }}
              />
            ) : (
              <select
                value={formData.trial_phase ?? ''}
                onChange={(e) => handleInput('trial_phase', e.target.value)}
                style={inputStyle}
              >
                <option value="">Select phase…</option>
                {phases.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            )}
          </Field>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
          <Field label="Duration">
            <input
              type="text"
              value={formData.duration ?? ''}
              onChange={(e) => handleInput('duration', e.target.value)}
              readOnly={mode === 'view'}
              style={mode === 'view' ? { ...inputStyle, backgroundColor: '#F3F4F6' } : inputStyle}
            />
          </Field>
          <Field label="Number of Patients">
            <input
              type="number"
              value={formData.number_of_patients ?? ''}
              onChange={(e) => handleInput('number_of_patients', e.target.value)}
              readOnly={mode === 'view'}
              style={mode === 'view' ? { ...inputStyle, backgroundColor: '#F3F4F6' } : inputStyle}
            />
          </Field>
        </div>
      </section>

      {/* ── Physician Requirements ── */}
      <section style={{ ...sectionCard, marginTop: '20px' }}>
        <h3 style={sectionTitle}>Physician Requirements</h3>

        {/* Specialties */}
        <Field label="Required Specialties">
          <div style={tagsContainer}>
            {(formData.required_physician_specialties ?? []).map((s) => (
              <span key={s} style={tag}>
                {s}
                {mode === 'edit' && (
                  <button type="button" onClick={() => removeSpecialty(s)} style={tagRemoveBtn}>
                    ✕
                  </button>
                )}
              </span>
            ))}
          </div>

          {mode === 'edit' && (
            <>
              <div style={suggestionRow}>
                {commonSpecialties
                  .filter((s) => !(formData.required_physician_specialties ?? []).includes(s))
                  .map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() =>
                        setFormData((prev) => ({
                          ...prev,
                          required_physician_specialties: [...(prev.required_physician_specialties ?? []), s],
                        }))
                      }
                      style={suggestionBtn}
                    >
                      + {s}
                    </button>
                  ))}
              </div>
              <div style={customAddRow}>
                <input
                  type="text"
                  value={customSpecialty}
                  onChange={(e) => setCustomSpecialty(e.target.value)}
                  placeholder="Add custom specialty…"
                  style={{ ...inputStyle, flex: 1 }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addSpecialty();
                    }
                  }}
                />
                <button type="button" onClick={addSpecialty} style={addBtn}>
                  Add
                </button>
              </div>
            </>
          )}
        </Field>

        {/* Certifications */}
        <Field label="Required Certifications">
          <div style={tagsContainer}>
            {(formData.required_certifications ?? []).map((c) => (
              <span key={c} style={tag}>
                {c}
                {mode === 'edit' && (
                  <button type="button" onClick={() => removeCert(c)} style={tagRemoveBtn}>
                    ✕
                  </button>
                )}
              </span>
            ))}
          </div>

          {mode === 'edit' && (
            <>
              <div style={suggestionRow}>
                {commonCerts
                  .filter((c) => !(formData.required_certifications ?? []).includes(c))
                  .map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() =>
                        setFormData((prev) => ({
                          ...prev,
                          required_certifications: [...(prev.required_certifications ?? []), c],
                        }))
                      }
                      style={suggestionBtn}
                    >
                      + {c}
                    </button>
                  ))}
              </div>
              <div style={customAddRow}>
                <input
                  type="text"
                  value={customCert}
                  onChange={(e) => setCustomCert(e.target.value)}
                  placeholder="Add custom certification…"
                  style={{ ...inputStyle, flex: 1 }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addCert();
                    }
                  }}
                />
                <button type="button" onClick={addCert} style={addBtn}>
                  Add
                </button>
              </div>
            </>
          )}
        </Field>
      </section>

      {/* ── Criteria ── */}
      <section style={{ ...sectionCard, marginTop: '20px' }}>
        <h3 style={sectionTitle}>Criteria</h3>

        <Field label="Inclusion Criteria">
          <textarea
            value={formData.inclusion_criteria_summary ?? ''}
            onChange={(e) => handleInput('inclusion_criteria_summary', e.target.value)}
            readOnly={mode === 'view'}
            rows={4}
            style={mode === 'view' ? { ...textareaStyle, backgroundColor: '#F3F4F6' } : textareaStyle}
          />
        </Field>

        <Field label="Exclusion Criteria">
          <textarea
            value={formData.exclusion_criteria_summary ?? ''}
            onChange={(e) => handleInput('exclusion_criteria_summary', e.target.value)}
            readOnly={mode === 'view'}
            rows={4}
            style={mode === 'view' ? { ...textareaStyle, backgroundColor: '#F3F4F6' } : textareaStyle}
          />
        </Field>
      </section>

      {/* ── Save button (edit mode only) ── */}
      {mode === 'edit' && (
        <div style={{ marginTop: '24px' }}>
          <button type="submit" style={primaryBtn}>
            Save & Continue →
          </button>
        </div>
      )}
    </form>
  );
};

// ─── Small layout helper ───────────────────────────────────────────────────────
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: '20px' }}>
      <label style={labelStyle}>{label}</label>
      {children}
    </div>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────
const sectionCard: React.CSSProperties = {
  backgroundColor: 'white',
  padding: '28px 32px',
  borderRadius: '20px',
  border: '1px solid #E5E7EB',
  boxShadow: '0 1px 3px rgb(0 0 0 / 0.06)',
};
const sectionTitle: React.CSSProperties = {
  fontSize: '16px',
  fontWeight: '800',
  marginBottom: '20px',
  paddingBottom: '12px',
  borderBottom: '1px solid #F3F4F6',
  margin: '0 0 20px',
};
const labelStyle: React.CSSProperties = {
  display: 'block',
  fontSize: '12px',
  fontWeight: '800',
  color: '#4B5563',
  textTransform: 'uppercase',
  marginBottom: '8px',
  letterSpacing: '0.5px',
};
const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '12px 14px',
  borderRadius: '10px',
  border: '1px solid #E5E7EB',
  fontSize: '14px',
  outline: 'none',
  backgroundColor: '#F9FAFB',
  boxSizing: 'border-box',
};
const textareaStyle: React.CSSProperties = {
  ...inputStyle,
  resize: 'vertical' as const,
  fontFamily: 'inherit',
  lineHeight: '1.5',
};
const tagsContainer: React.CSSProperties = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: '8px',
  marginBottom: '10px',
};
const tag: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: '6px',
  backgroundColor: '#FFF7ED',
  border: '1px solid #FFEDD5',
  color: '#92400E',
  padding: '4px 12px',
  borderRadius: '20px',
  fontSize: '13px',
  fontWeight: '600',
};
const tagRemoveBtn: React.CSSProperties = {
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#92400E',
  fontSize: '11px',
  padding: '0',
};
const suggestionRow: React.CSSProperties = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: '6px',
  marginBottom: '10px',
};
const suggestionBtn: React.CSSProperties = {
  backgroundColor: '#F9FAFB',
  border: '1px solid #E5E7EB',
  color: '#374151',
  padding: '4px 12px',
  borderRadius: '20px',
  fontSize: '12px',
  fontWeight: '600',
  cursor: 'pointer',
};
const customAddRow: React.CSSProperties = { display: 'flex', gap: '10px' };
const addBtn: React.CSSProperties = {
  backgroundColor: '#FFBF65',
  border: 'none',
  color: 'black',
  padding: '10px 18px',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  fontSize: '14px',
  whiteSpace: 'nowrap',
};
const primaryBtn: React.CSSProperties = {
  backgroundColor: '#FFBF65',
  color: 'black',
  padding: '14px 28px',
  borderRadius: '12px',
  fontWeight: '800',
  border: 'none',
  cursor: 'pointer',
  fontSize: '15px',
};

export default DynamicForm;
