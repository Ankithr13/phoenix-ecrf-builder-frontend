import { render, screen, fireEvent, act, waitFor } from '@testing-library/react';
import CriteriaPage from './page';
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

describe('CriteriaPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it('renders all form sections correctly', () => {
    render(<CriteriaPage />);
    expect(screen.getByText('Study Matching Criteria')).toBeInTheDocument();
    expect(screen.getByText('1. Study Fundamentals')).toBeInTheDocument();
    expect(screen.getByText('2. Patient Eligibility')).toBeInTheDocument();
    expect(screen.getByText('3. Additional Specifications')).toBeInTheDocument();
  });

  it('navigates back when clicking the back button', () => {
    render(<CriteriaPage />);
    const backBtn = screen.getByText(/Back to Dashboard/i);
    fireEvent.click(backBtn);
    expect(mockBack).toHaveBeenCalled();
  });

  it('updates UI state when a file is selected', async () => {
    render(<CriteriaPage />);
    const fileInput = screen.getByTestId('protocol-file-input');
    const file = new File(['content'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    await waitFor(() => {
      expect(screen.getByText(/Uploading to Convex.../i)).toBeInTheDocument();
    });
  });

  it('handles the report generation flow with a loading state and redirect', () => {
    render(<CriteriaPage />);
    const generateBtn = screen.getByText('Generate Site Match Report');
    fireEvent.click(generateBtn);
    expect(screen.getByText('Analyzing Study Criteria...')).toBeInTheDocument();
    expect(generateBtn).toBeDisabled();
    act(() => {
      jest.advanceTimersByTime(1200);
    });
    expect(mockPush).toHaveBeenCalledWith('/match_report');
  });

  it('allows user to input a protocol ID', () => {
    render(<CriteriaPage />);
    const idInput = screen.getByPlaceholderText('PX-2026-ALPHA');
    fireEvent.change(idInput, { target: { value: 'NEW-STUDY-001' } });
    expect(idInput).toHaveValue('NEW-STUDY-001');
  });
});
