import { render, screen } from '@testing-library/react';
import SponsorProfilePage from './page';
import '@testing-library/jest-dom';

jest.mock('../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

describe('SponsorProfilePage', () => {
  it('renders the sponsor brand identity (Phoenix Labs)', () => {
    render(<SponsorProfilePage />);
    expect(screen.getByText('Phoenix Labs')).toBeInTheDocument();
    expect(screen.getByText('Global Enterprise')).toBeInTheDocument();
    expect(screen.getByText('phoenix-labs.com')).toBeInTheDocument();
  });

  it('renders the active protocol master list with correct data', () => {
    render(<SponsorProfilePage />);

    expect(screen.getByText('PH-2026-01')).toBeInTheDocument();
    expect(screen.getByText('AX-902 Immunotherapy')).toBeInTheDocument();
    expect(screen.getByText('42 Sites')).toBeInTheDocument();
    expect(screen.getByText('PH-2024-12')).toBeInTheDocument();
    expect(screen.getByText('PX-88 Gene Therapy')).toBeInTheDocument();
  });

  it('displays clinical specializations cards', () => {
    render(<SponsorProfilePage />);

    expect(screen.getByText('Solid Tumors')).toBeInTheDocument();
    expect(screen.getByText(/Advanced expertise in HER2+/i)).toBeInTheDocument();
    expect(screen.getByText('Orphan Drugs')).toBeInTheDocument();
  });

  it('renders the bookmarked site pool with matching scores', () => {
    render(<SponsorProfilePage />);

    expect(screen.getByText('Mayo Clinic')).toBeInTheDocument();
    expect(screen.getByText('94%')).toBeInTheDocument();
    expect(screen.getByText('Stanford Medicine')).toBeInTheDocument();
    expect(screen.getByText('90%')).toBeInTheDocument();
  });

  it('renders the operational buttons', () => {
    render(<SponsorProfilePage />);

    expect(screen.getByText(/Full Pipeline/i)).toBeInTheDocument();
    expect(screen.getByText(/Manage Talent Pool/i)).toBeInTheDocument();
  });
});
