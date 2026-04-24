import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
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
    expect(screen.getAllByText(/Blocked/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Pending Site/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Completed/i).length).toBeGreaterThan(0);
  });

  it('correctly categorizes tasks into columns based on status', () => {
    render(<AgendaPage />);
    const taskTitle = screen.getByText('CDA Countersignature');
    const card = taskTitle.closest('div[style*="position: relative"]');
    expect(card).toBeInTheDocument();
    expect(within(card!).getByText(/REASON/i)).toBeInTheDocument();
    expect(within(card!).getByText(/REASON/i)).toHaveStyle('color: rgb(239, 68, 68)');
  });

  it('expands the "Site Note" when hovering over a blocked card', async () => {
    render(<AgendaPage />);
    const taskTitle = screen.getByText('CDA Countersignature');
    const card = taskTitle.closest('div[style*="position: relative"]');
    fireEvent.mouseEnter(card!);
    await waitFor(() => {
      const noteContent = screen.getByText(/Awaiting legal dept signature/i);
      const transitionContainer = noteContent.closest('div[style*="transition"]');
      expect(transitionContainer).toHaveStyle({
        opacity: '1',
        maxHeight: '200px',
      });
    });
  });

  it('shows the correct task count in the column headers', async () => {
    render(<AgendaPage />);
    const blockedHeader = screen
      .getAllByText(/Blocked/i)
      .find((el) => el.tagName === 'DIV' && el.style.fontSize === '15px');
    expect(blockedHeader).toBeInTheDocument();
    expect(blockedHeader).toHaveTextContent(/2/);
    fireEvent.click(screen.getByText(/Study PX-8821/i));
    await waitFor(() => {
      expect(blockedHeader).toHaveTextContent(/1/);
    });
  });

  it('navigates back to dashboard when the back button is clicked', () => {
    render(<AgendaPage />);
    const backBtn = screen.getByText(/Dashboard/i);
    fireEvent.click(backBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard');
  });
});
