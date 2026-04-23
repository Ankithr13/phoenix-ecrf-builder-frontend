import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import MyTrialsPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}));

jest.mock('../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('MyTrialsPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the trial portfolio header with aggregate metrics', () => {
    render(<MyTrialsPage />);

    expect(screen.getByText('Trials Portfolio')).toBeInTheDocument();
    expect(screen.getByText('3 Active Protocols')).toBeInTheDocument();
    expect(screen.getByText('452 Enrolled Patients')).toBeInTheDocument();
  });

  it('renders each trial row with correct metadata', () => {
    render(<MyTrialsPage />);

    expect(screen.getByText('PX-8821')).toBeInTheDocument();
    expect(screen.getByText('Phase III Oncology: EGFR+ NSCLC')).toBeInTheDocument();
    expect(screen.getByText('Enrolling')).toBeInTheDocument();
    expect(screen.getByText('142')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
  });

  it('navigates to trial details when a row is clicked', () => {
    render(<MyTrialsPage />);

    const trialRow = screen.getByText('PX-8821').closest('div');
    if (trialRow) {
      fireEvent.click(trialRow);
    }

    expect(mockPush).toHaveBeenCalledWith('/dashboard/trials/PX-8821');
  });

  it('navigates to "Create New Study" when clicking the action button', () => {
    render(<MyTrialsPage />);

    const newBtn = screen.getByText(/New Protocol/i);
    fireEvent.click(newBtn);

    expect(mockPush).toHaveBeenCalledWith('/dashboard/create_new_study');
  });

  it('handles nested button clicks without triggering row navigation (stopPropagation)', () => {
    render(<MyTrialsPage />);

    const analyticsBtns = screen.getAllByTitle('Analytics');
    fireEvent.click(analyticsBtns[0]);

    expect(mockPush).toHaveBeenCalledWith('/dashboard');
    expect(mockPush).not.toHaveBeenCalledWith('/dashboard/trials/PX-8821');
  });

  it('changes style on hover (visual state test)', async () => {
    render(<MyTrialsPage />);
    const trialRow = screen.getByText(/PX-8821/i).closest('div[style*="cursor: pointer"]');
    if (trialRow) {
      fireEvent.mouseEnter(trialRow);
      await waitFor(() => {
        expect(trialRow).toHaveStyle({ backgroundColor: 'rgb(255, 251, 249)' });
      });
      fireEvent.mouseLeave(trialRow);
      await waitFor(() => {
        expect(trialRow).toHaveStyle({ backgroundColor: 'white' });
      });
    }
  });
});
