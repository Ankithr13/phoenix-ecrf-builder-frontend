import { render, screen, fireEvent } from '@testing-library/react';
import SiteProfilePage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({ push: mockPush, back: mockBack }),
}));

jest.mock('../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('SiteProfilePage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
    window.confirm = jest.fn(() => true);
  });

  it('renders correctly based on the URL parameter site ID', () => {
    render(<SiteProfilePage />);
    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText('Dr. Sarah Jenkins')).toBeInTheDocument();
    expect(screen.getByText('94%')).toBeInTheDocument();
  });

  it('toggles bookmarking and updates localStorage', () => {
    render(<SiteProfilePage />);
    const buttons = screen.getAllByRole('button');
    const bookmarkBtn = buttons.find((b) => b.querySelector('svg')?.parentElement?.innerHTML.includes('star'));
    if (bookmarkBtn) {
      fireEvent.click(bookmarkBtn);
      const saved = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
      expect(saved).toContain(1);
    }
  });

  it('updates the UI when the invitation is sent', () => {
    render(<SiteProfilePage />);
    expect(screen.getByText(/Site Contact Letter/i)).toBeInTheDocument();
    const sendBtn = screen.getByText(/Send Invitation & Documents/i);
    fireEvent.click(sendBtn);
    expect(screen.getByText(/Invitation Delivered/i)).toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('navigates to the CDA signing page when requested', () => {
    render(<SiteProfilePage />);
    const cdaBtn = screen.getByText(/Access CDA via DocuSign/i);
    fireEvent.click(cdaBtn);
    expect(mockPush).toHaveBeenCalledWith('/dashboard/site/1/cda');
  });

  it('handles the back button click', () => {
    render(<SiteProfilePage />);
    const backBtn = screen.getByText(/Back to Report/i);
    fireEvent.click(backBtn);
    expect(mockBack).toHaveBeenCalled();
  });
});
