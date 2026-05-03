import { render, screen, fireEvent } from '@testing-library/react';
import CDAPage from './page';
import '@testing-library/jest-dom';

const mockBack = jest.fn();
jest.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({ back: mockBack }),
}));

jest.mock('../../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('CDAPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    window.alert = jest.fn();
  });

  it('renders the CDA with the correct site name based on params', () => {
    render(<CDAPage />);
    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText(/disclosed by Phoenix Clinical to Mayo Clinic/i)).toBeInTheDocument();
  });

  it('shows the sign button and required action initially', () => {
    render(<CDAPage />);
    expect(screen.getByText('Required Action')).toBeInTheDocument();
    expect(screen.getByText('Apply Digital Signature')).toBeInTheDocument();
  });

  it('updates the UI to the success state after signing', () => {
    render(<CDAPage />);
    const signBtn = screen.getByText('Apply Digital Signature');
    fireEvent.click(signBtn);
    expect(screen.queryByText('Required Action')).not.toBeInTheDocument();
    expect(screen.getByText(/Document Executed Successfully/i)).toBeInTheDocument();
  });

  it('triggers the back navigation', () => {
    render(<CDAPage />);
    const backBtn = screen.getByText('Back to Profile');
    fireEvent.click(backBtn);
    expect(mockBack).toHaveBeenCalledTimes(1);
  });

  it('displays the confidential disclosure agreement heading', () => {
    render(<CDAPage />);
    expect(screen.getByText('CONFIDENTIAL DISCLOSURE AGREEMENT')).toBeInTheDocument();
    expect(screen.getByText('Mutual Confidentiality Agreement')).toBeInTheDocument();
  });
});
