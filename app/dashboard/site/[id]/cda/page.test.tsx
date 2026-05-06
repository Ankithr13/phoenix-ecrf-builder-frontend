import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import CDAPage from './page';
import '@testing-library/jest-dom';

const mockBack = jest.fn();
const mockPush = jest.fn();

jest.mock('next/navigation', () => ({
  useParams: () => ({ id: '1' }),
  useRouter: () => ({ back: mockBack, push: mockPush }),
}));

jest.mock('../../../../components/dashboardlayout', () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div data-testid="layout">{children}</div>,
}));

// Default fetch mock — site with no existing CDA doc
global.fetch = jest.fn().mockResolvedValue({
  ok: true,
  json: async () => ({
    site: {
      id: 1,
      name: 'Mayo Clinic',
      pi_name: 'Dr. Sarah Jenkins',
      pi_email: 'sjenkins@mayo.edu',
      cda_status: 'pending',
      module2_status: 'pending',
    },
    documents: [],
  }),
});

describe('CDAPage — DocuSign multi-step flow', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        site: {
          id: 1,
          name: 'Mayo Clinic',
          pi_name: 'Dr. Sarah Jenkins',
          pi_email: 'sjenkins@mayo.edu',
          cda_status: 'pending',
          module2_status: 'pending',
        },
        documents: [],
      }),
    });
  });

  it('renders the upload step on initial load', async () => {
    render(<CDAPage />);
    expect(await screen.findByText(/Upload CDA Document/i)).toBeInTheDocument();
  });

  it('shows the 4-step progress indicator', async () => {
    render(<CDAPage />);
    await screen.findByText(/Upload CDA Document/i);
    expect(screen.getByText('Upload CDA')).toBeInTheDocument();
    expect(screen.getByText('Configure Signers')).toBeInTheDocument();
    expect(screen.getByText('Awaiting Signature')).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();
  });

  it('shows the site name after fetching site data', async () => {
    render(<CDAPage />);
    expect(await screen.findByText(/Mayo Clinic/i)).toBeInTheDocument();
  });

  it('upload button is disabled when no file is selected', async () => {
    render(<CDAPage />);
    await screen.findByText(/Upload CDA Document/i);
    expect(screen.getByText(/Upload & Continue/i)).toBeDisabled();
  });

  it('pre-fills signer fields from PI data', async () => {
    (global.fetch as jest.Mock)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          site: {
            id: 1,
            name: 'Mayo Clinic',
            pi_name: 'Dr. Sarah Jenkins',
            pi_email: 'sjenkins@mayo.edu',
            cda_status: 'pending',
            module2_status: 'pending',
          },
          documents: [],
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true, documentId: 42, fileName: 'test-cda.pdf' }),
      });

    render(<CDAPage />);
    await screen.findByText(/Upload CDA Document/i);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['pdf content'], 'test-cda.pdf', { type: 'application/pdf' });
    Object.defineProperty(fileInput, 'files', { value: [file] });
    fireEvent.change(fileInput);
    fireEvent.click(screen.getByText(/Upload & Continue/i));

    await waitFor(() => {
      expect(screen.queryByDisplayValue('Dr. Sarah Jenkins')).toBeInTheDocument();
    });
    expect(screen.getByDisplayValue('sjenkins@mayo.edu')).toBeInTheDocument();
  });

  it('back button calls router.back()', async () => {
    render(<CDAPage />);
    await screen.findByText(/Upload CDA Document/i);
    fireEvent.click(screen.getByText(/Back to Profile/i));
    expect(mockBack).toHaveBeenCalledTimes(1);
  });

  it('moves to configure step after successful upload', async () => {
    (global.fetch as jest.Mock)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          site: {
            id: 1,
            name: 'Mayo Clinic',
            pi_name: 'Dr. Sarah Jenkins',
            pi_email: 'sjenkins@mayo.edu',
            cda_status: 'pending',
            module2_status: 'pending',
          },
          documents: [],
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true, documentId: 42, fileName: 'test-cda.pdf' }),
      });

    render(<CDAPage />);
    await screen.findByText(/Upload CDA Document/i);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['pdf content'], 'test-cda.pdf', { type: 'application/pdf' });
    Object.defineProperty(fileInput, 'files', { value: [file] });
    fireEvent.change(fileInput);

    fireEvent.click(await screen.findByText(/Upload & Continue/i));

    await waitFor(() => {
      expect(screen.getByText(/Configure Signers/i)).toBeInTheDocument();
    });
  });

  it('shows completed step when existing doc has completed status', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        site: {
          id: 1,
          name: 'Mayo Clinic',
          pi_name: '',
          pi_email: '',
          cda_status: 'completed',
          module2_status: 'complete',
        },
        documents: [
          { id: 1, file_name: 'cda.pdf', doc_type: 'CDA', envelope_id: 'env-123', status: 'completed', tmf_path: null },
        ],
      }),
    });

    render(<CDAPage />);
    await waitFor(() => {
      expect(screen.getByText(/CDA Fully Executed/i)).toBeInTheDocument();
    });
  });
});
