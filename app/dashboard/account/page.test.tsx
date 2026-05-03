import { render, screen } from '@testing-library/react';
import AccountPage from './page';
import '@testing-library/jest-dom';

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
}));

jest.mock('../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

jest.mock('@clerk/nextjs', () => ({
  useUser: () => ({
    user: {
      firstName: 'Jane',
      lastName: 'Doe',
      primaryEmailAddress: { emailAddress: 'jane.doe@example.com' },
    },
  }),
  useOrganization: () => ({
    organization: {
      name: 'Phoenix Labs',
      publicMetadata: { type: 'sponsor' },
    },
    membership: { role: 'org:admin' },
  }),
  useClerk: () => ({ signOut: jest.fn() }),
}));

describe('AccountPage', () => {
  it('renders the account page heading', () => {
    render(<AccountPage />);
    expect(screen.getByText('Account')).toBeInTheDocument();
    expect(screen.getByText(/Your profile and organization details/i)).toBeInTheDocument();
  });

  it('renders the user profile details', () => {
    render(<AccountPage />);
    expect(screen.getByText('Jane Doe')).toBeInTheDocument();
    expect(screen.getByText('jane.doe@example.com')).toBeInTheDocument();
  });

  it('renders the organization section', () => {
    render(<AccountPage />);
    expect(screen.getByText('Phoenix Labs')).toBeInTheDocument();
    expect(screen.getByText('Admin')).toBeInTheDocument();
  });

  it('renders the sign out button', () => {
    render(<AccountPage />);
    expect(screen.getByRole('button', { name: /Sign Out/i })).toBeInTheDocument();
  });
});
