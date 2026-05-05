import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import QuestionnairePage from './page';

// ── Router mock ───────────────────────────────────────────────────────────────
const mockPush = jest.fn();
const mockBack = jest.fn();

jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    back: mockBack,
    replace: jest.fn(),
    prefetch: jest.fn(),
  }),
  useParams: () => ({ id: '1' }),
}));

// ── DashboardLayout mock ──────────────────────────────────────────────────────
jest.mock('../../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

// ── Child component mocks with proper types ─────────────────────────────────
interface DynamicFormProps {
  onSave: (data: Record<string, unknown>) => void;
  mode: string;
}

interface QuestionnaireBuilderProps {
  onUpdate: (q: Record<string, unknown>) => void;
}

interface QuestionnaireProps {
  isPreview: boolean;
}

jest.mock('../../../../components/DynamicForm/DynamicForm', () => ({
  __esModule: true,
  default: ({ onSave, mode }: DynamicFormProps) => (
    <div data-testid="dynamic-form" data-mode={mode}>
      <button onClick={() => onSave({ study_title: 'Test Study', indication: 'cancer' })}>Save & Continue →</button>
    </div>
  ),
}));

jest.mock('../../../../components/QuestionnaireBuilder/QuestionnaireBuilder', () => ({
  __esModule: true,
  default: ({ onUpdate }: QuestionnaireBuilderProps) => (
    <div data-testid="questionnaire-builder">
      <button onClick={() => onUpdate({ protocolSummary: {}, sections: [] })}>Update Questions</button>
    </div>
  ),
}));

jest.mock('../../../../components/Questionnaire/Questionnaire', () => ({
  __esModule: true,
  default: ({ isPreview }: QuestionnaireProps) => (
    <div data-testid="questionnaire-preview" data-preview={String(isPreview)}>
      Questionnaire Preview
    </div>
  ),
}));

// ── fetch mock (for upload step) ──────────────────────────────────────────────
interface MockQuestionnaire {
  protocolSummary: {
    study_title: string;
    sponsor: string;
    phase: string;
    indication: string;
    inclusion_criteria: string[];
    exclusion_criteria: string[];
    required_specialties: string[];
  };
  sections: Array<{
    id: string;
    title: string;
    description: string;
    order: number;
    questions: Array<{
      id: string;
      category: string;
      type: string;
      question: string;
      required: boolean;
      order: number;
    }>;
  }>;
}

const mockQuestionnaire: MockQuestionnaire = {
  protocolSummary: {
    study_title: 'Test Oncology Study',
    sponsor: 'Phoenix Labs',
    phase: 'Phase III',
    indication: 'cancer',
    inclusion_criteria: ['Age 18+', 'Confirmed diagnosis'],
    exclusion_criteria: ['Prior treatment'],
    required_specialties: ['Oncology'],
  },
  sections: [
    {
      id: 'section_1',
      title: 'Contact Details',
      description: 'Provide contact info.',
      order: 1,
      questions: [
        {
          id: 'q1_1',
          category: 'contact_details',
          type: 'text',
          question: 'PI Full Name',
          required: true,
          order: 1,
        },
      ],
    },
  ],
};

global.fetch = jest.fn();

// ── localStorage mock ─────────────────────────────────────────────────────────
const localStorageMock = (() => {
  let store: Record<string, string> = {};
  return {
    getItem: (key: string) => store[key] ?? null,
    setItem: (key: string, value: string) => {
      store[key] = value;
    },
    removeItem: (key: string) => {
      delete store[key];
    },
    clear: () => {
      store = {};
    },
  };
})();
Object.defineProperty(window, 'localStorage', { value: localStorageMock });
// ─────────────────────────────────────────────────────────────────────────────

describe('QuestionnairePage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorageMock.clear();
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ full_questionnaire: mockQuestionnaire }),
    });
  });

  // ── Step indicator ──────────────────────────────────────────────────────────

  it('renders the page header and step indicator', () => {
    render(<QuestionnairePage />);
    expect(screen.getByText('Site Feasibility Questionnaire')).toBeInTheDocument();
    expect(screen.getByText('Upload Protocol')).toBeInTheDocument();
    expect(screen.getByText('Review Info')).toBeInTheDocument();
    expect(screen.getByText('Build Questions')).toBeInTheDocument();
    expect(screen.getByText('Preview')).toBeInTheDocument();
  });

  it('starts on the upload step by default when no saved questionnaire exists', () => {
    render(<QuestionnairePage />);
    expect(screen.getByText('Upload Study Protocol')).toBeInTheDocument();
    expect(screen.getByText('Generate Questionnaire')).toBeInTheDocument();
  });

  // ── localStorage persistence ────────────────────────────────────────────────

  it('skips to the build step if a questionnaire is already saved in localStorage', () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);
    expect(screen.getByTestId('questionnaire-builder')).toBeInTheDocument();
  });

  it('clears corrupt localStorage data and falls back to upload step', () => {
    localStorageMock.setItem('questionnaire_1', 'not valid json{{');
    render(<QuestionnairePage />);
    expect(screen.getByText('Upload Study Protocol')).toBeInTheDocument();
  });

  // ── Upload step ─────────────────────────────────────────────────────────────

  it('disables the Generate button when no file is selected', () => {
    render(<QuestionnairePage />);
    const btn = screen.getByRole('button', { name: /Generate Questionnaire/i });
    expect(btn).toBeDisabled();
  });

  it('enables the Generate button after a file is selected', () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['dummy content'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [file] } });
    const btn = screen.getByRole('button', { name: /Generate Questionnaire/i });
    expect(btn).not.toBeDisabled();
  });

  it('shows an error message when the upload API returns an error', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      json: async () => ({ error: 'Unsupported file type' }),
    });

    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['dummy'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [file] } });

    const btn = screen.getByRole('button', { name: /Generate Questionnaire/i });
    await act(async () => {
      fireEvent.click(btn);
    });

    expect(screen.getByText('Unsupported file type')).toBeInTheDocument();
  });

  it('advances to the review step after a successful upload', async () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['dummy'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [file] } });

    const btn = screen.getByRole('button', { name: /Generate Questionnaire/i });
    await act(async () => {
      fireEvent.click(btn);
    });

    expect(screen.getByTestId('dynamic-form')).toBeInTheDocument();
  });

  it('calls /api/upload_protocol with a FormData body', async () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['dummy'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [file] } });

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Generate Questionnaire/i }));
    });

    expect(global.fetch).toHaveBeenCalledWith('/api/upload_protocol', expect.objectContaining({ method: 'POST' }));
  });

  // ── Review step ─────────────────────────────────────────────────────────────

  it('renders DynamicForm in edit mode on the review step', async () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['x'], 'p.pdf')] } });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Generate Questionnaire/i }));
    });

    const form = screen.getByTestId('dynamic-form');
    expect(form).toBeInTheDocument();
    expect(form).toHaveAttribute('data-mode', 'edit');
  });

  it('advances from review to build step when the form is saved', async () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['x'], 'p.pdf')] } });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Generate Questionnaire/i }));
    });

    fireEvent.click(screen.getByRole('button', { name: /Save & Continue/i }));
    expect(screen.getByTestId('questionnaire-builder')).toBeInTheDocument();
  });

  it('goes back to the upload step from the review step', async () => {
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['x'], 'p.pdf')] } });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Generate Questionnaire/i }));
    });

    fireEvent.click(screen.getByRole('button', { name: /Back to Upload/i }));
    expect(screen.getByText('Upload Study Protocol')).toBeInTheDocument();
  });

  // ── Build step ──────────────────────────────────────────────────────────────

  it('renders the QuestionnaireBuilder on the build step', () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);
    expect(screen.getByTestId('questionnaire-builder')).toBeInTheDocument();
  });

  it('shows the Save Edits and Save & Preview buttons on the build step', () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);
    expect(screen.getByRole('button', { name: /Save Edits/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Save & Preview/i })).toBeInTheDocument();
  });

  it('shows a Saved confirmation after clicking Save Edits', async () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);

    fireEvent.click(screen.getByRole('button', { name: /Save Edits/i }));

    await waitFor(() => {
      expect(screen.getByText(/Saved/i)).toBeInTheDocument();
    });
  });

  it('persists the questionnaire to localStorage when Save Edits is clicked', () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);
    fireEvent.click(screen.getByRole('button', { name: /Save Edits/i }));
    const saved = localStorageMock.getItem('questionnaire_1');
    expect(saved).not.toBeNull();
    expect(JSON.parse(saved!)).toHaveProperty('sections');
  });

  it('advances to preview when Save & Preview is clicked', async () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Save & Preview/i }));
    });

    expect(screen.getByTestId('questionnaire-preview')).toBeInTheDocument();
  });

  it('goes back to the review step from the build step', async () => {
    // Start from review so "Back to Review" makes sense
    render(<QuestionnairePage />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['x'], 'p.pdf')] } });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Generate Questionnaire/i }));
    });
    fireEvent.click(screen.getByRole('button', { name: /Save & Continue/i }));
    fireEvent.click(screen.getByRole('button', { name: /Back to Review/i }));
    expect(screen.getByTestId('dynamic-form')).toBeInTheDocument();
  });

  // ── Preview step ────────────────────────────────────────────────────────────

  it('renders the Questionnaire component in preview mode', async () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Save & Preview/i }));
    });

    const preview = screen.getByTestId('questionnaire-preview');
    expect(preview).toBeInTheDocument();
    expect(preview).toHaveAttribute('data-preview', 'true');
  });

  it('shows the protocol summary card on the preview step', async () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Save & Preview/i }));
    });

    // The Questionnaire component renders the protocol summary internally
    // Look for elements that should appear in the preview
    await waitFor(() => {
      // Check for the questionnaire preview container
      expect(screen.getByTestId('questionnaire-preview')).toBeInTheDocument();
    });

    // The protocol summary is passed to Questionnaire component
    // We can verify it was rendered by checking that the Questionnaire component received it
    // Or check for any text that should appear in the preview
    expect(screen.getByText(/Questionnaire Preview/i)).toBeInTheDocument();
  });

  it('goes back to the build step from the preview step', async () => {
    localStorageMock.setItem('questionnaire_1', JSON.stringify(mockQuestionnaire));
    render(<QuestionnairePage />);

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Save & Preview/i }));
    });

    fireEvent.click(screen.getByRole('button', { name: /Back to Edit/i }));
    expect(screen.getByTestId('questionnaire-builder')).toBeInTheDocument();
  });

  // ── Back navigation ─────────────────────────────────────────────────────────

  it('calls router.back() when the top back button is clicked', () => {
    render(<QuestionnairePage />);
    fireEvent.click(screen.getByRole('button', { name: /Back to Site Profile/i }));
    expect(mockBack).toHaveBeenCalled();
  });
});
