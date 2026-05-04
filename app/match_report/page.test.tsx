import { render, screen, fireEvent } from '@testing-library/react';
import MatchReportPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush, back: mockBack }),
}));

jest.mock('../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

window.confirm = jest.fn(() => true);

describe('MatchReportPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it('renders the top matches from the data set', () => {
    render(<MatchReportPage />);
    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText('MD Anderson')).toBeInTheDocument();
    expect(screen.getByText('Johns Hopkins')).toBeInTheDocument();
  });

  it('removes a site when the delete button is clicked and confirmed', () => {
    render(<MatchReportPage />);
    const deleteButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('trash'));
    fireEvent.click(deleteButtons[0]);
    expect(window.confirm).toHaveBeenNthCalledWith(
      1,
      'Delete this site from consideration? It will not appear in future reports.'
    );
    expect(window.confirm).toHaveBeenNthCalledWith(2, 'Are you sure? This cannot be undone.');
    expect(screen.queryByText('Mayo Clinic')).not.toBeInTheDocument();
    const saved = JSON.parse(localStorage.getItem('deletedSites') || '[]');
    expect(saved).toContain(1);
  });

  it('toggles bookmark state and updates localStorage', () => {
    render(<MatchReportPage />);
    const bookmarkButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('bookmark'));
    fireEvent.click(bookmarkButtons[0]);
    const saved = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    expect(saved).toContain(1);
  });

  it('loads existing state from localStorage on mount', () => {
    localStorage.setItem('deletedSites', JSON.stringify([1]));
    localStorage.setItem('bookmarkedSites', JSON.stringify([2]));
    render(<MatchReportPage />);
    expect(screen.queryByText('Mayo Clinic')).not.toBeInTheDocument();
    expect(screen.getByText('MD Anderson')).toBeInTheDocument();
  });

  it('navigates to the full profile when "View Profile & Invite" is clicked', () => {
    render(<MatchReportPage />);
    const viewBtn = screen.getAllByText(/View Profile & Invite/i)[0];
    fireEvent.click(viewBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard/site/1');
  });

  it('shows the correct number of visible matches in the summary', () => {
    render(<MatchReportPage />);
    expect(screen.getByText(/Showing 3 of 3/i)).toBeInTheDocument();

    const deleteButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('trash'));
    fireEvent.click(deleteButtons[0]);

    expect(screen.getByText(/Showing 2 of 3/i)).toBeInTheDocument();
  });
});
