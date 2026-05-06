import { FullQuestionnaire } from '../DynamicForm/DynamicForm.types';

export interface QuestionnaireProps {
  fullQuestionnaire: FullQuestionnaire;
  onSubmit: (answers: Record<string, string | number | boolean | string[] | undefined>) => void;
  isPreview?: boolean;
}
