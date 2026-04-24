import { render, screen, fireEvent } from '@testing-library/react';
import TrialDetailPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useParams: () => ({ id: 'PX-2026' }),
  useRouter: () => ({
    push: mockPush,
  }),
}));

jest.mock('../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('TrialDetailPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the trial ID from the URL parameters', () => {
    render(<TrialDetailPage />);

    expect(screen.getByRole('heading', { name: /PX-2026/i, level: 1 })).toBeInTheDocument();
    expect(screen.getByText('Enrolling')).toBeInTheDocument();
  });

  it('displays the list of active sites with correct metrics', () => {
    render(<TrialDetailPage />);

    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText('Dr. Sarah Jenkins')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('94%')).toBeInTheDocument();
  });

  it('navigates to a specific site profile when clicking a site row', () => {
    render(<TrialDetailPage />);

    const siteRow = screen.getByText('Mayo Clinic').closest('div');
    if (siteRow) {
      fireEvent.click(siteRow);
    }

    expect(mockPush).toHaveBeenCalledWith('/dashboard/site/1');
  });

  it('renders the Trial Vault and lists all protocol files', () => {
    render(<TrialDetailPage />);

    expect(screen.getByText('Trial Vault')).toBeInTheDocument();
    expect(screen.getByText('Protocol_Final_V2.pdf')).toBeInTheDocument();
    expect(screen.getByText('Investigator_Brochure.pdf')).toBeInTheDocument();
    expect(screen.getByText(/5.1 MB/i)).toBeInTheDocument();
  });

  it('allows the user to enter a Phoenix ID for a direct invite', () => {
    render(<TrialDetailPage />);

    const input = screen.getByPlaceholderText('PHX-772...');
    fireEvent.change(input, { target: { value: 'PHX-999' } });

    expect(input).toHaveValue('PHX-999');
    expect(screen.getByRole('button', { name: /Send/i })).toBeInTheDocument();
  });

  it('triggers navigation back to the portfolio', () => {
    render(<TrialDetailPage />);

    const backBtn = screen.getByText(/Back to Portfolio/i);
    fireEvent.click(backBtn);

    expect(mockPush).toHaveBeenCalledWith('/dashboard/trials');
  });

  it('applies conditional styling for onboarding vs active sites', () => {
    render(<TrialDetailPage />);

    const activeBadge = screen.getByText('Active');
    const onboardingBadge = screen.getByText('Onboarding');

    expect(activeBadge).toHaveStyle('color: #10B981');
    expect(onboardingBadge).toHaveStyle('color: #FB923C');
  });
});
