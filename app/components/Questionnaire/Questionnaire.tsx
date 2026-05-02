'use client';

import React, { useState } from 'react';
import { QuestionnaireProps } from './Questionnaire.types';
import styles from './Questionnaire.module.css';

const Questionnaire: React.FC<QuestionnaireProps> = ({ fullQuestionnaire, onSubmit, isPreview = false }) => {
  const [answers, setAnswers] = useState<Record<string, string | number | boolean | string[] | undefined>>({});

  const handleChange = (id: string, value: string | number | boolean | string[] | undefined) => {
    if (isPreview) return;
    setAnswers((prev) => ({ ...prev, [id]: value }));
  };

  const handleArrayToggle = (id: string, item: string) => {
    if (isPreview) return;
    setAnswers((prev) => {
      const currentValue = prev[id];
      // Ensure we're working with an array
      const currentArray = Array.isArray(currentValue) ? currentValue : [];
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

  // Helper function to safely get string value for form inputs
  const getInputValue = (id: string): string => {
    const value = answers[id];
    if (typeof value === 'string') return value;
    if (typeof value === 'number') return value.toString();
    return '';
  };

  // Helper function to safely get boolean value
  const getBooleanValue = (id: string): boolean => {
    const value = answers[id];
    return value === true;
  };

  // Helper function to safely get array for checkbox checks
  const getArrayValue = (id: string): string[] => {
    const value = answers[id];
    return Array.isArray(value) ? value : [];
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
              value={getInputValue(question.id)}
              onChange={(e) => handleChange(question.id, e.target.value)}
              required={question.required}
              disabled={isPreview}
              className={styles.input}
              placeholder={isPreview ? 'Preview mode' : 'Your answer...'}
            />
          )}

          {question.type === 'textarea' && (
            <textarea
              value={getInputValue(question.id)}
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
              value={getInputValue(question.id)}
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
              value={getInputValue(question.id)}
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
              value={getInputValue(question.id)}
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
              value={getInputValue(question.id)}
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
                    checked={getInputValue(question.id) === option}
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
                    checked={getArrayValue(question.id).includes(option)}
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
                  checked={getBooleanValue(question.id)}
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
                  checked={getBooleanValue(question.id) === false}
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
