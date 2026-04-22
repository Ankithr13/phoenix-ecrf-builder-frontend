import { render, screen, fireEvent, act } from '@testing-library/react';
import CriteriaPage from './page';
import '@testing-library/jest-dom';

// Mock Next.js navigation
const mockPush = jest.fn();
const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    back: mockBack,
  }),
}));

// Mock DashboardLayout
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
    expect(
      screen.getByText('Configure protocol parameters to initiate site identification and feasibility analysis.')
    ).toBeInTheDocument();
    expect(screen.getByText('1. Study Fundamentals')).toBeInTheDocument();
    expect(screen.getByText('2. Patient Eligibility')).toBeInTheDocument();
    expect(screen.getByText('3. Site Specifications')).toBeInTheDocument();
  });

  it('navigates back when clicking the back button', () => {
    render(<CriteriaPage />);
    const backBtn = screen.getByText(/Back to Dashboard/i);
    fireEvent.click(backBtn);
    expect(mockBack).toHaveBeenCalled();
  });

  it('updates UI state when a file is uploaded', () => {
    render(<CriteriaPage />);
    const uploadLabel = screen.getByText('Upload Protocol');
    expect(uploadLabel).toBeInTheDocument();
    const fileInput = screen.getByLabelText('', { selector: 'input[type="file"]' });
    const file = new File(['protocol content'], 'protocol.pdf', { type: 'application/pdf' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    expect(screen.getByText('Processing Document...')).toBeInTheDocument();
  });

  it('handles the report generation flow with a loading state and redirect', () => {
    render(<CriteriaPage />);
    const generateBtn = screen.getByText('Generate Site Match Report');
    fireEvent.click(generateBtn);
    expect(screen.getByText('Analyzing Requirements...')).toBeInTheDocument();
    expect(generateBtn).toBeDisabled();
    act(() => {
      jest.advanceTimersByTime(1200);
    });
    expect(mockPush).toHaveBeenCalledWith('/match_report');
  });

  it('allows user to input protocol fundamentals', () => {
    render(<CriteriaPage />);
    const idInput = screen.getByPlaceholderText('PX-2026-ALPHA');
    const geoInput = screen.getByPlaceholderText(/e.g. North America/i);
    fireEvent.change(idInput, { target: { value: 'NEW-STUDY-001' } });
    fireEvent.change(geoInput, { target: { value: 'California, US' } });
    expect(idInput).toHaveValue('NEW-STUDY-001');
    expect(geoInput).toHaveValue('California, US');
  });
});
