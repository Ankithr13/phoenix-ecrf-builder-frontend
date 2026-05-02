// ─── Protocol Summary ─────────────────────────────────────────────────────────
// Mirrors the `protocolSummary` object returned by /api/upload_protocol
export interface ProtocolSchema {
  study_title?: string;
  protocol_id?: string;
  sponsor?: string;
  phase?: string;
  indication?: string;
  objectives?: string[];
  methodology?: string;
  duration?: string;
  number_of_patients?: number;
  inclusion_criteria?: string[];
  exclusion_criteria?: string[];
  required_specialties?: string[];
  required_certifications?: string[];
  required_experience?: string[];
  required_procedures?: string[];
  required_equipment?: string[];
  enrollment_start?: string;
  enrollment_period?: string;

  // Legacy fields used by DynamicForm UI (kept for backwards compat)
  trial_phase?: string;
  required_physician_specialties?: string[];
  inclusion_criteria_summary?: string;
  exclusion_criteria_summary?: string;
}

// ─── Questionnaire structure ──────────────────────────────────────────────────
export interface QuestionnaireQuestion {
  id: string;
  category: string;
  type:
    | 'text'
    | 'textarea'
    | 'number'
    | 'percentage'
    | 'single_choice'
    | 'multiple_choice'
    | 'boolean'
    | 'email'
    | 'phone'
    | 'equipment_checklist';
  question: string;
  required: boolean;
  order: number;
  options?: string[];
  description?: string;
  validation?: {
    min?: number;
    max?: number;
  };
}

export interface QuestionnaireSection {
  id: string;
  title: string;
  description?: string;
  order: number;
  questions: QuestionnaireQuestion[];
}

export interface FullQuestionnaire {
  protocolSummary: ProtocolSchema;
  sections: QuestionnaireSection[];
}
