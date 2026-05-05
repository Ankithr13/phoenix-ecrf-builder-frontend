'use client';

import React, { useState, useEffect } from 'react';
import { FullQuestionnaire, QuestionnaireQuestion } from '../DynamicForm/DynamicForm.types';
import { ChevronDown, ChevronRight, Trash2, Plus } from 'lucide-react';

interface QuestionnaireBuilderProps {
  questionnaire: FullQuestionnaire;
  onUpdate: (updated: FullQuestionnaire) => void;
}

const QuestionnaireBuilder: React.FC<QuestionnaireBuilderProps> = ({ questionnaire, onUpdate }) => {
  const [expandedSection, setExpandedSection] = useState<string>(questionnaire.sections[0]?.id ?? '');

  const updateQuestion = (sectionId: string, questionId: string, updates: Partial<QuestionnaireQuestion>) => {
    onUpdate({
      ...questionnaire,
      sections: questionnaire.sections.map((sec) =>
        sec.id !== sectionId
          ? sec
          : {
              ...sec,
              questions: sec.questions.map((q) => (q.id !== questionId ? q : { ...q, ...updates })),
            }
      ),
    });
  };

  const deleteQuestion = (sectionId: string, questionId: string) => {
    onUpdate({
      ...questionnaire,
      sections: questionnaire.sections.map((sec) =>
        sec.id !== sectionId
          ? sec
          : {
              ...sec,
              questions: sec.questions.filter((q) => q.id !== questionId),
            }
      ),
    });
  };

  const addQuestion = (sectionId: string) => {
    const newQ: QuestionnaireQuestion = {
      id: `q_${Date.now()}`,
      category: 'additional_info',
      type: 'text',
      question: 'New Question',
      required: false,
      order: 999,
    };
    onUpdate({
      ...questionnaire,
      sections: questionnaire.sections.map((sec) =>
        sec.id !== sectionId ? sec : { ...sec, questions: [...sec.questions, newQ] }
      ),
    });
  };

  const updateSectionDescription = (sectionId: string, description: string) => {
    onUpdate({
      ...questionnaire,
      sections: questionnaire.sections.map((sec) => (sec.id !== sectionId ? sec : { ...sec, description })),
    });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      {questionnaire.sections.map((section) => {
        const isOpen = expandedSection === section.id;

        return (
          <div key={section.id} style={sectionCard}>
            {/* Section header */}
            <button type="button" onClick={() => setExpandedSection(isOpen ? '' : section.id)} style={sectionHeaderBtn}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <span style={sectionBadge}>{section.questions.length}</span>
                <span style={{ fontWeight: '700', fontSize: '15px', color: '#111827' }}>{section.title}</span>
                {section.description && (
                  <span style={{ fontSize: '13px', color: '#9CA3AF' }}>
                    — {section.description.slice(0, 60)}
                    {section.description.length > 60 ? '…' : ''}
                  </span>
                )}
              </div>
              {isOpen ? <ChevronDown size={18} color="#6B7280" /> : <ChevronRight size={18} color="#6B7280" />}
            </button>

            {/* Section body */}
            {isOpen && (
              <div style={{ padding: '0 24px 24px' }}>
                {/* Section description */}
                <div style={{ marginBottom: '20px' }}>
                  <label style={labelStyle}>Section Description</label>
                  <textarea
                    value={section.description ?? ''}
                    onChange={(e) => updateSectionDescription(section.id, e.target.value)}
                    rows={2}
                    placeholder="Describe this section…"
                    style={inputStyle}
                  />
                </div>

                {/* Questions */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                  {section.questions.map((q, idx) => (
                    <div key={q.id} style={questionCard}>
                      {/* Question header row */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
                        <span style={qNumber}>Q{idx + 1}</span>

                        <select
                          value={q.type}
                          onChange={(e) =>
                            updateQuestion(section.id, q.id, { type: e.target.value as QuestionnaireQuestion['type'] })
                          }
                          style={{ ...inputStyle, width: 'auto', padding: '6px 10px', fontSize: '12px' }}
                        >
                          <option value="text">Text</option>
                          <option value="textarea">Long Text</option>
                          <option value="number">Number</option>
                          <option value="percentage">Percentage</option>
                          <option value="single_choice">Single Choice</option>
                          <option value="multiple_choice">Multiple Choice</option>
                          <option value="boolean">Yes / No</option>
                          <option value="email">Email</option>
                          <option value="phone">Phone</option>
                          <option value="equipment_checklist">Equipment Checklist</option>
                        </select>

                        <label
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '6px',
                            fontSize: '12px',
                            fontWeight: '700',
                            color: '#4B5563',
                            cursor: 'pointer',
                          }}
                        >
                          <input
                            type="checkbox"
                            checked={q.required}
                            onChange={(e) => updateQuestion(section.id, q.id, { required: e.target.checked })}
                          />
                          Required
                        </label>

                        <button
                          type="button"
                          onClick={() => deleteQuestion(section.id, q.id)}
                          style={deleteBtn}
                          title="Delete question"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>

                      {/* Question text */}
                      <input
                        type="text"
                        value={q.question}
                        onChange={(e) => updateQuestion(section.id, q.id, { question: e.target.value })}
                        placeholder="Enter question text…"
                        style={{ ...inputStyle, marginBottom: '10px', fontWeight: '600' }}
                      />

                      {/* Options editor for choice questions */}
                      {(q.type === 'single_choice' ||
                        q.type === 'multiple_choice' ||
                        q.type === 'equipment_checklist') && (
                        <OptionsEditor
                          options={q.options ?? []}
                          onCommit={(options) => updateQuestion(section.id, q.id, { options })}
                        />
                      )}

                      {/* Min/max for number questions */}
                      {q.type === 'number' && (
                        <div style={{ display: 'flex', gap: '12px' }}>
                          <div style={{ flex: 1 }}>
                            <label style={labelStyle}>Min</label>
                            <input
                              type="number"
                              placeholder="0"
                              value={q.validation?.min ?? ''}
                              onChange={(e) =>
                                updateQuestion(section.id, q.id, {
                                  validation: { ...q.validation, min: Number(e.target.value) },
                                })
                              }
                              style={inputStyle}
                            />
                          </div>
                          <div style={{ flex: 1 }}>
                            <label style={labelStyle}>Max</label>
                            <input
                              type="number"
                              placeholder="No limit"
                              value={q.validation?.max ?? ''}
                              onChange={(e) =>
                                updateQuestion(section.id, q.id, {
                                  validation: { ...q.validation, max: Number(e.target.value) },
                                })
                              }
                              style={inputStyle}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* Add question button */}
                <button type="button" onClick={() => addQuestion(section.id)} style={addQuestionBtn}>
                  <Plus size={16} /> Add Question to &quot;{section.title}&quot;
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

// ─── OptionsEditor ────────────────────────────────────────────────────────────
// Keeps its own local string so React never interrupts typing mid-line.
// Parses + commits to the parent only when the textarea loses focus.
function OptionsEditor({ options, onCommit }: { options: string[]; onCommit: (options: string[]) => void }) {
  // Initialise local text from the current options array.
  const [text, setText] = useState(options.join('\n'));

  // If the parent options array changes from outside (e.g. question type swap
  // resets options to []), sync local text so we don't show stale content.
  useEffect(() => {
    setText(options.join('\n'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [options.length === 0 ? 0 : null]); // only re-sync on full reset, not every render

  const commit = () => {
    const parsed = text
      .split('\n')
      .map((o) => o.trim())
      .filter(Boolean);
    onCommit(parsed);
  };

  return (
    <div>
      <label style={labelStyle}>Options (one per line)</label>
      <textarea
        value={text}
        rows={5}
        placeholder={'Option A\nOption B\nOption C'}
        style={{ ...inputStyle, lineHeight: '1.6' }}
        onChange={(e) => setText(e.target.value)} // local only — no parsing here
        onBlur={commit} // parse + push to parent on blur
      />
      <p style={{ fontSize: '11px', color: '#9CA3AF', margin: '4px 0 0', fontStyle: 'italic' }}>
        Changes are applied when you click away.
      </p>
    </div>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────
const sectionCard: React.CSSProperties = {
  backgroundColor: 'white',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  overflow: 'hidden',
  boxShadow: '0 1px 3px rgb(0 0 0 / 0.05)',
};
const sectionHeaderBtn: React.CSSProperties = {
  width: '100%',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  padding: '18px 24px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  textAlign: 'left',
};
const sectionBadge: React.CSSProperties = {
  backgroundColor: '#FFF7ED',
  color: '#92400E',
  border: '1px solid #FFEDD5',
  borderRadius: '20px',
  fontSize: '11px',
  fontWeight: '750',
  padding: '2px 10px',
  minWidth: '28px',
  textAlign: 'center',
};
const questionCard: React.CSSProperties = {
  backgroundColor: '#F9FAFB',
  borderRadius: '12px',
  border: '1px solid #E5E7EB',
  padding: '16px',
};
const qNumber: React.CSSProperties = {
  backgroundColor: '#FB923C',
  color: 'black',
  borderRadius: '6px',
  fontSize: '11px',
  fontWeight: '750',
  padding: '3px 8px',
  flexShrink: 0,
};
const deleteBtn: React.CSSProperties = {
  marginLeft: 'auto',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#EF4444',
  padding: '4px',
  borderRadius: '6px',
  display: 'flex',
  alignItems: 'center',
};
const addQuestionBtn: React.CSSProperties = {
  marginTop: '16px',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  backgroundColor: '#F9FAFB',
  border: '1px dashed #D1D5DB',
  color: '#374151',
  padding: '12px 20px',
  borderRadius: '10px',
  fontWeight: '700',
  fontSize: '13px',
  cursor: 'pointer',
  width: '100%',
  justifyContent: 'center',
};
const labelStyle: React.CSSProperties = {
  display: 'block',
  fontSize: '11px',
  fontWeight: '750',
  color: '#6B7280',
  textTransform: 'uppercase',
  marginBottom: '6px',
  letterSpacing: '0.4px',
};
const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '10px 12px',
  borderRadius: '8px',
  border: '1px solid #E5E7EB',
  fontSize: '13px',
  outline: 'none',
  backgroundColor: 'white',
  boxSizing: 'border-box' as const,
  fontFamily: 'inherit',
  resize: 'vertical' as const,
};

export default QuestionnaireBuilder;
