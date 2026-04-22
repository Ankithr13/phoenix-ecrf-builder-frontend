import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AgendaPage from './page';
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

describe('AgendaPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the board with all three status columns', () => {
    render(<AgendaPage />);
    expect(screen.getByText(/Full Agenda/i)).toBeInTheDocument();
    expect(screen.getByText(/Blocked/i, { selector: 'div' })).toBeInTheDocument();
    expect(screen.getByText(/Pending Site/i)).toBeInTheDocument();
    expect(screen.getByText(/Completed/i)).toBeInTheDocument();
  });

  it('correctly categorizes tasks into columns based on status', () => {
    render(<AgendaPage />);

    const blockedColumn = screen
      .getAllByText(/Blocked/i)
      .find((el) => el.parentElement?.style.fontSize === '12px')
      ?.closest('div');
    expect(blockedColumn).toBeInTheDocument();
    expect(blockedColumn).toHaveTextContent('CDA Countersignature');

    const completedColumn = screen.getByText(/Completed/i).closest('div');
    expect(completedColumn).toHaveTextContent('Initial Outreach');
  });

  it('filters tasks when "Study PX-8821" toggle is clicked', () => {
    render(<AgendaPage />);

    expect(screen.getByText('Johns Hopkins')).toBeInTheDocument();
    const studyFilterBtn = screen.getByText(/Study PX-8821/i);
    fireEvent.click(studyFilterBtn);
    expect(screen.queryByText('Johns Hopkins')).not.toBeInTheDocument();
    expect(screen.getByText('MD Anderson')).toBeInTheDocument();
  });

  it('expands the "Site Note" when hovering over a blocked card', async () => {
    render(<AgendaPage />);

    const blockedTask = screen.getByText('CDA Countersignature');
    const card = blockedTask.closest('div');
    if (card) {
      fireEvent.mouseEnter(card);
      await waitFor(() => {
        expect(screen.getByText(/SITE NOTE:/i)).toBeInTheDocument();
      });

      expect(screen.getByText(/Awaiting legal dept signature/i)).toBeInTheDocument();
    } else {
      throw new Error('Could not find the card container for the blocked task.');
    }
  });

  it('navigates back to dashboard when the back button is clicked', () => {
    render(<AgendaPage />);
    const backBtn = screen.getByText('Dashboard');
    fireEvent.click(backBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard');
  });

  it('shows the correct task count in the column headers', () => {
    render(<AgendaPage />);
    const blockedHeader = screen.getByText(/Blocked/i);
    expect(blockedHeader).toHaveTextContent('2');

    fireEvent.click(screen.getByText(/Study PX-8821/i));
    expect(blockedHeader).toHaveTextContent('1');
  });
});
