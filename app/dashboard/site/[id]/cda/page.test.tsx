import { render, screen, fireEvent } from '@testing-library/react';
import CDAPage from './page';
import '@testing-library/jest-dom';

const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({
    back: mockBack,
  }),
}));

jest.mock('../../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('CDAPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the CDA with the correct site name based on params', () => {
    render(<CDAPage />);

    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText(/disclosed by Phoenix Clinical to Mayo Clinic/i)).toBeInTheDocument();
  });

  it('shows the "Pending Signature" badge initially', () => {
    render(<CDAPage />);
    expect(screen.getByText('Pending Signature')).toBeInTheDocument();
    expect(screen.getByText('Apply Digital Signature')).toBeInTheDocument();
  });

  it('updates the UI to the success state after signing', () => {
    render(<CDAPage />);

    const signBtn = screen.getByText('Apply Digital Signature');
    fireEvent.click(signBtn);
    expect(screen.queryByText('Pending Signature')).not.toBeInTheDocument();
    expect(screen.getByText('Document Executed Successfully')).toBeInTheDocument();
    expect(screen.getByText(/Access to Protocol PX-2026 has been provisioned/i)).toBeInTheDocument();
    expect(screen.queryByText('Save Draft')).not.toBeInTheDocument();
  });

  it('triggers the back navigation', () => {
    render(<CDAPage />);
    const backBtn = screen.getByText('Back to Profile');

    fireEvent.click(backBtn);
    expect(mockBack).toHaveBeenCalledTimes(1);
  });

  it('displays the legal boilerplate and versioning information', () => {
    render(<CDAPage />);
    expect(screen.getByText('Version 2.4 | Released Jan 2026')).toBeInTheDocument();
    expect(screen.getByText(/Governing Law/i)).toBeInTheDocument();
    expect(screen.getByText(/State of Delaware/i)).toBeInTheDocument();
  });
});
