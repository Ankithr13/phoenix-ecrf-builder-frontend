import { render, screen, fireEvent } from '@testing-library/react';
import LoginPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();

jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: jest.fn(),
    prefetch: jest.fn(),
    back: jest.fn(),
  }),
}));

describe('LoginPage Component', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the initial selection view correctly', () => {
    render(<LoginPage />);

    expect(screen.getByText(/Phoenix Engage/i)).toBeInTheDocument();
    expect(screen.getByText(/Clinical Matching Service/i)).toBeInTheDocument();
    expect(screen.getByText(/Securely store files and find clinical sites./i)).toBeInTheDocument();
    expect(screen.getByText(/Portal Selection/i)).toBeInTheDocument();
    expect(screen.getByText(/Welcome Back/i)).toBeInTheDocument();
    expect(screen.getByText(/Please select your workspace to continue./i)).toBeInTheDocument();
    expect(screen.getByText('Sponsor Portal')).toBeInTheDocument();
    expect(screen.getByText('Clinical Site Portal')).toBeInTheDocument();
  });

  it('switches to the login form when a portal is selected', () => {
    render(<LoginPage />);

    const sponsorBtn = screen.getByText('Sponsor Portal').closest('button');
    if (sponsorBtn) fireEvent.click(sponsorBtn);

    expect(screen.getByText('Sponsor Access')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('name@organization.com')).toBeInTheDocument();
  });

  it('returns to selection view when clicking the back button', () => {
    render(<LoginPage />);

    const siteBtn = screen.getByText('Clinical Site Portal').closest('button');
    if (siteBtn) fireEvent.click(siteBtn);

    const backBtn = screen.getByText(/Back to selection/i);
    fireEvent.click(backBtn);

    expect(screen.getByText('Portal Selection')).toBeInTheDocument();
  });

  // Tests the login function with mock credentials.

  it('redirects to dashboard on successful form submission', () => {
    render(<LoginPage />);

    const sponsorBtn = screen.getByText('Sponsor Portal').closest('button');
    if (sponsorBtn) fireEvent.click(sponsorBtn);

    const emailInput = screen.getByPlaceholderText('name@organization.com');
    const passwordInput = screen.getByPlaceholderText('••••••••');

    fireEvent.change(emailInput, { target: { value: 'pec@gmail.com' } });
    fireEvent.change(passwordInput, { target: { value: 'aaaaaa' } });

    const signInBtn = screen.getByRole('button', { name: /Sign In/i });
    fireEvent.click(signInBtn);

    expect(mockPush).toHaveBeenCalledWith('/dashboard');
  });
});
