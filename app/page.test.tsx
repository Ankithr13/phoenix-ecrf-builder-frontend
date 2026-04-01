import { render, screen } from '@testing-library/react';
import Home from './page';

jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
    prefetch: jest.fn(),
    back: jest.fn(),
  }),
}));

// Mock window.open
const mockOpen = jest.fn();
window.open = mockOpen;

describe('Home Page', () => {
  beforeEach(() => {
    mockOpen.mockClear();
    jest.clearAllMocks();
  });

  it('Checks for correct hero text', () => {
    render(<Home />);
    expect(screen.getByText(/Phoenix Engage/i)).toBeInTheDocument();
    expect(screen.getByText(/Clinical Matching Service/i)).toBeInTheDocument();
    expect(screen.getByText(/Securely store files and find clinical sites./i)).toBeInTheDocument();
    expect(screen.getByText(/Log in to get started/)).toBeInTheDocument();
    expect(screen.getByText('Sign In')).toBeInTheDocument();
  });

  it('Renders the login buttons', () => {
    render(<Home />);
    // expect(screen.getByRole('button', { name: 'Sponsors' })).toBeInTheDocument();
    // expect(screen.getByRole('button', { name: 'Sponsor Reviewer' })).toBeInTheDocument();
    // expect(screen.getByRole('button', { name: 'Site Lead' })).toBeInTheDocument();
    // expect(screen.getByRole('button', { name: 'Site Staff' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sponsor Portal/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Clinical Site Portal/i })).toBeInTheDocument();
  });
});
