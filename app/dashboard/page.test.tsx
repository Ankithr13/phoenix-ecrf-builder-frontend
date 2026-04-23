import { render, screen, fireEvent } from '@testing-library/react';
import DashboardPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}));

jest.mock('../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('DashboardPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the welcome header and branding', () => {
    render(<DashboardPage />);
    expect(screen.getByText(/Welcome back, Sponsor/i)).toBeInTheDocument();
    expect(screen.getByText(/View your active trials/i)).toBeInTheDocument();
  });

  it('displays the correct metric cards', () => {
    render(<DashboardPage />);
    expect(screen.getByText(/Active Tasks/i)).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText(/Active Sites/i)).toBeInTheDocument();
    expect(screen.getByText('8')).toBeInTheDocument();
  });

  it('renders the list of clinical sites from data', () => {
    render(<DashboardPage />);

    // Mayo Clinic Check
    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText('Dr. Sarah Jenkins')).toBeInTheDocument();
    expect(screen.getByText('$12,500')).toBeInTheDocument();

    // MD Anderson Check
    expect(screen.getByText('MD Anderson')).toBeInTheDocument();
    expect(screen.getByText('Immunotherapy')).toBeInTheDocument();
    expect(screen.getByText('$14,200')).toBeInTheDocument();
  });

  it('navigates to "Create New Study" when button is clicked', () => {
    render(<DashboardPage />);
    const newStudyBtn = screen.getByRole('button', { name: /New Study Criteria/i });
    fireEvent.click(newStudyBtn);
    expect(mockPush).toHaveBeenCalledWith('/create_new_study');
  });

  it('navigates to a specific site details page when clicking a site card', () => {
    render(<DashboardPage />);
    const siteCard = screen.getByText('Mayo Clinic').closest('div');
    if (siteCard) {
      fireEvent.click(siteCard);
      expect(mockPush).toHaveBeenCalledWith('/dashboard/site/1');
    } else {
      throw new Error('Site card for Mayo Clinic not found');
    }
  });

  it('displays urgent action tasks with correct status', () => {
    render(<DashboardPage />);
    expect(screen.getByText(/Review Feasibility: Dr. Sarah Jenkins/i)).toBeInTheDocument();
    expect(screen.getByText(/Countersign CDA: Mayo Clinic/i)).toBeInTheDocument();
  });
});
