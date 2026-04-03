import { FullQuestionnaire } from '../DynamicForm/DynamicForm.types';

export interface QuestionnaireProps {
  fullQuestionnaire: FullQuestionnaire;
  onSubmit: (answers: Record<string, any>) => void;
  isPreview?: boolean;
}
