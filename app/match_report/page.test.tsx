import { render, screen, fireEvent, act } from '@testing-library/react';
import MatchReportPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    back: mockBack,
  }),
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

  it('handles the reload animation state', () => {
    render(<MatchReportPage />);
    const reloadBtn = screen.getByText('Reload Report');

    fireEvent.click(reloadBtn);
    expect(screen.getByText('Reloading...')).toBeInTheDocument();

    act(() => {
      jest.advanceTimersByTime(1000);
    });

    expect(screen.getByText('Reload Report')).toBeInTheDocument();
  });

  it('removes a site when the delete button is clicked and confirmed', () => {
    render(<MatchReportPage />);

    // Find all delete buttons (using the Trash icon context)
    const deleteButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('trash'));

    // Delete Mayo Clinic (the first one)
    fireEvent.click(deleteButtons[0]);
    expect(window.confirm).toHaveBeenCalledWith('Delete this site from consideration?');
    expect(screen.queryByText('Mayo Clinic')).not.toBeInTheDocument();
    const saved = JSON.parse(localStorage.getItem('deletedSites') || '[]');
    expect(saved).toContain(1);
  });

  it('toggles bookmark state and updates localStorage', () => {
    render(<MatchReportPage />);

    // Find bookmark buttons
    const bookmarkButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('bookmark'));

    // Bookmark Mayo Clinic
    fireEvent.click(bookmarkButtons[0]);

    const saved = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    expect(saved).toContain(1);
  });

  it('loads existing state from localStorage on mount', () => {
    // Pre-fill localStorage
    localStorage.setItem('deletedSites', JSON.stringify([1]));
    localStorage.setItem('bookmarkedSites', JSON.stringify([2]));
    render(<MatchReportPage />);

    // Mayo should be gone
    expect(screen.queryByText('Mayo Clinic')).not.toBeInTheDocument();
    // MD Anderson should be present
    expect(screen.getByText('MD Anderson')).toBeInTheDocument();
  });

  it('navigates to the full profile when "View Full Profile" is clicked', () => {
    render(<MatchReportPage />);
    const viewBtn = screen.getAllByText(/View Full Profile/i)[0];

    fireEvent.click(viewBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard/site/1');
  });

  it('displays the correct summary stats based on visible matches', () => {
    render(<MatchReportPage />);
    // Initially 3 matches visible
    expect(screen.getByText('3')).toBeInTheDocument();

    // Delete one
    const deleteButtons = screen
      .getAllByRole('button')
      .filter((btn) => btn.querySelector('svg')?.parentElement?.innerHTML.includes('trash'));
    fireEvent.click(deleteButtons[0]);

    // Summary should now show 2
    expect(screen.getByText('2')).toBeInTheDocument();
  });
});
