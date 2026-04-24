import { FullQuestionnaire } from '../DynamicForm/DynamicForm.types';

export interface QuestionnaireProps {
  fullQuestionnaire: FullQuestionnaire;
  onSubmit: (answers: Record<string, string | boolean | number | string[]>) => void;
  isPreview?: boolean;
}
