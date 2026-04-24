'use client';

import React, { useState } from 'react';
import { QuestionnaireProps } from './Questionnaire.types';
import styles from './Questionnaire.module.css';

const Questionnaire: React.FC<QuestionnaireProps> = ({ fullQuestionnaire, onSubmit, isPreview = false }) => {
  const [answers, setAnswers] = useState<Record<string, string | boolean | number | string[]>>({});

  const handleChange = (id: string, value: string | boolean | number) => {
    if (isPreview) return;
    setAnswers((prev) => ({ ...prev, [id]: value }));
  };

  const handleArrayToggle = (id: string, item: string) => {
    if (isPreview) return;
    setAnswers((prev) => {
      const currentArray = (prev[id] as string[]) || [];
      const newArray = currentArray.includes(item)
        ? currentArray.filter((i: string) => i !== item)
        : [...currentArray, item];
      return { ...prev, [id]: newArray };
    });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!isPreview) {
      onSubmit(answers);
    }
  };

  // Flatten all questions from all sections
  const allQuestions = fullQuestionnaire.sections.flatMap((section) =>
    section.questions.map((q) => ({ ...q, sectionTitle: section.title }))
  );

  return (
    <form onSubmit={handleSubmit} className={styles.form}>
      {!isPreview && (
        <div className={styles.header}>
          <h2 className={styles.title}>Site Feasibility Questionnaire</h2>
          <p className={styles.subtitle}>Based on: {fullQuestionnaire.protocolSummary.study_title}</p>
        </div>
      )}

      {allQuestions.map((question) => (
        <div key={question.id} className={styles.questionGroup}>
          {!isPreview && question.sectionTitle && <div className={styles.sectionBadge}>{question.sectionTitle}</div>}

          <label className={styles.label}>
            {question.question}
            {question.required && <span className={styles.required}>*</span>}
          </label>

          {question.description && <p className={styles.description}>{question.description}</p>}

          {question.type === 'text' && (
            <input
              type="text"
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              className={styles.input}
              placeholder={isPreview ? 'Preview mode' : 'Your answer...'}
            />
          )}

          {question.type === 'textarea' && (
            <textarea
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              rows={4}
              className={styles.textarea}
              placeholder={isPreview ? 'Preview mode' : 'Your answer...'}
            />
          )}

          {question.type === 'number' && (
            <input
              type="number"
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              min={question.validation?.min}
              max={question.validation?.max}
              className={styles.input}
            />
          )}

          {question.type === 'percentage' && (
            <input
              type="number"
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              min="0"
              max="100"
              step="1"
              className={styles.input}
            />
          )}

          {question.type === 'email' && (
            <input
              type="email"
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              className={styles.input}
              placeholder="email@example.com"
            />
          )}

          {question.type === 'phone' && (
            <input
              type="tel"
              value={answers[question.id] || ''}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              className={styles.input}
              placeholder="(123) 456-7890"
            />
          )}

          {question.type === 'single_choice' && question.options && (
            <div className={styles.optionsGroup}>
              {question.options.map((option) => (
                <label key={option} className={styles.optionLabel}>
                  <input
                    type="radio"
                    name={question.id}
                    value={option}
                    checked={answers[question.id] === option}
                    onChange={(e) => handleChange(question.id, e.target.value)}
                    required={question.required}
                    disabled={isPreview}
                    className={styles.radio}
                  />
                  {option}
                </label>
              ))}
            </div>
          )}

          {question.type === 'multiple_choice' && question.options && (
            <div className={styles.optionsGroup}>
              {question.options.map((option) => (
                <label key={option} className={styles.optionLabel}>
                  <input
                    type="checkbox"
                    value={option}
                    checked={(answers[question.id] || []).includes(option)}
                    onChange={() => handleArrayToggle(question.id, option)}
                    disabled={isPreview}
                    className={styles.checkbox}
                  />
                  {option}
                </label>
              ))}
            </div>
          )}

          {question.type === 'boolean' && (
            <div className={styles.booleanGroup}>
              <label className={styles.optionLabel}>
                <input
                  type="radio"
                  name={question.id}
                  value="true"
                  checked={answers[question.id] === true}
                  onChange={() => handleChange(question.id, true)}
                  disabled={isPreview}
                  className={styles.radio}
                />
                Yes
              </label>
              <label className={styles.optionLabel}>
                <input
                  type="radio"
                  name={question.id}
                  value="false"
                  checked={answers[question.id] === false}
                  onChange={() => handleChange(question.id, false)}
                  disabled={isPreview}
                  className={styles.radio}
                />
                No
              </label>
            </div>
          )}
        </div>
      ))}

      {!isPreview && (
        <button type="submit" className={styles.submitButton}>
          Submit Questionnaire
        </button>
      )}

      {isPreview && <div className={styles.previewNote}>⚠️ This is a preview. No answers can be submitted.</div>}
    </form>
  );
};

export default Questionnaire;
