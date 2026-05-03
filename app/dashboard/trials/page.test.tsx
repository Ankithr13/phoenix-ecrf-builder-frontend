import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import MyTrialsPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
}));

jest.mock('../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('MyTrialsPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the trial portfolio header', () => {
    render(<MyTrialsPage />);
    expect(screen.getByText('Clinical Trials Portfolio')).toBeInTheDocument();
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
    if (trialRow) fireEvent.click(trialRow);
    expect(mockPush).toHaveBeenCalledWith('/dashboard/trials/PX-8821');
  });

  it('navigates to create new study when clicking the action button', () => {
    render(<MyTrialsPage />);
    const newBtn = screen.getByText(/Create New Protocol/i);
    fireEvent.click(newBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard/criteria');
  });

  it('changes border color on hover', async () => {
    render(<MyTrialsPage />);
    const trialRow = screen.getByText(/PX-8821/i).closest('div[style*="cursor: pointer"]');
    if (trialRow) {
      fireEvent.mouseEnter(trialRow);
      await waitFor(() => {
        expect(trialRow).toHaveStyle({ borderColor: '#ffbf65' });
      });
      fireEvent.mouseLeave(trialRow);
      await waitFor(() => {
        expect(trialRow).toHaveStyle({ borderColor: '#e5e7eb' });
      });
    }
  });
});
