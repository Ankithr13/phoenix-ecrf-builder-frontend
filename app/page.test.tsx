import { render, screen } from '@testing-library/react';
import Home from './page';

// Mock window.open
const mockOpen = jest.fn();
window.open = mockOpen;

describe('Home Page', () => {
  beforeEach(() => {
    mockOpen.mockClear();
  });

  it('Checks for correct hero text', () => {
    render(<Home />);
    expect(screen.getByText('Phoenix Engage Clinical Matching Service')).toBeInTheDocument();
    expect(screen.getByText('Securely store files and find clinical sites')).toBeInTheDocument();
    expect(screen.getByText('Log in to get started')).toBeInTheDocument();
    expect(screen.getByText('Sign in')).toBeInTheDocument();
  });

  it('Renders the login buttons', () => {
    render(<Home />);
    expect(screen.getByRole('button', { name: 'Sponsors' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sponsor Reviewer' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Site Lead' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Site Staff' })).toBeInTheDocument();
  });
});
