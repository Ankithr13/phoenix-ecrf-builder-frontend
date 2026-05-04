/**
 * DocuSign API Route Tests
 * ─────────────────────────
 * Tests all /api/docusign/* endpoints.
 * No real DB or DocuSign credentials needed — everything is mocked.
 */

import { NextRequest } from 'next/server';

// ── Mock next/server (jsdom doesn't have global Request) ─────────────────────
jest.mock('next/server', () => {
  return {
    NextRequest: class {
      url: string;
      method: string;
      _body: string | undefined;

      constructor(url: string, options?: { method?: string; body?: string; headers?: Record<string, string> }) {
        this.url = url;
        this.method = options?.method || 'GET';
        this._body = options?.body;
      }

      async json() {
        return this._body ? JSON.parse(this._body) : {};
      }

      async formData() {
        return new Map();
      }
    },
    NextResponse: {
      json: (body: unknown, init?: { status?: number }) => ({
        status: init?.status || 200,
        json: async () => body,
      }),
    },
  };
});

// ── Mock better-sqlite3 ───────────────────────────────────────────────────────
const mockGet = jest.fn();
const mockRun = jest.fn();
const mockPrepare = jest.fn(() => ({ get: mockGet, run: mockRun }));
const mockDb = { prepare: mockPrepare, exec: jest.fn(), pragma: jest.fn() };
jest.mock('better-sqlite3', () => jest.fn(() => mockDb));

// ── Mock app/lib/db ───────────────────────────────────────────────────────────
const dbMock = {
  getDb: jest.fn(() => mockDb),
  getSite: jest.fn(),
  getSiteDocuments: jest.fn(),
  insertDocument: jest.fn(() => 42),
  updateDocumentEnvelope: jest.fn(),
  updateSiteCdaStatus: jest.fn(),
  markDocumentCompleted: jest.fn(),
  updateSiteModule2Status: jest.fn(),
  getDocumentByEnvelopeId: jest.fn(),
};
jest.mock('../../lib/db', () => dbMock);

// ── Mock app/lib/docusign ─────────────────────────────────────────────────────
const docusignMock = {
  sendEnvelope: jest.fn(),
  getEnvelopeStatus: jest.fn(),
  downloadSigned: jest.fn(),
};
jest.mock('../../lib/docusign', () => docusignMock);

// ── Mock fs ───────────────────────────────────────────────────────────────────
jest.mock('fs', () => ({
  existsSync: jest.fn(() => true),
  mkdirSync: jest.fn(),
  writeFileSync: jest.fn(),
  readFileSync: jest.fn(() => Buffer.from('fake-pdf')),
}));

// ── Helper ────────────────────────────────────────────────────────────────────
function makeRequest(body: unknown): NextRequest {
  return new NextRequest('http://localhost/api/test', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

// =============================================================================
// POST /api/docusign/send
// =============================================================================
describe('POST /api/docusign/send', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockGet.mockReturnValue({ id: 1, file_path: '/uploads/cda.pdf', file_name: 'cda.pdf', doc_type: 'CDA' });
    dbMock.getSite.mockReturnValue({ id: 1, name: 'Mayo Clinic' });
    docusignMock.sendEnvelope.mockResolvedValue({ envelopeId: 'env-abc-123' });
  });

  it('returns 400 when siteId is missing', async () => {
    const { POST } = await import('./send/route');
    const res = await POST(makeRequest({ documentId: 1, signers: [{ name: 'A', email: 'a@b.com' }] }));
    expect(res.status).toBe(400);
    expect((await res.json()).error).toMatch(/required/i);
  });

  it('returns 400 when signers array is empty', async () => {
    const { POST } = await import('./send/route');
    const res = await POST(makeRequest({ siteId: 1, documentId: 1, signers: [] }));
    expect(res.status).toBe(400);
    expect((await res.json()).error).toMatch(/required/i);
  });

  it('returns 404 when document is not found in DB', async () => {
    mockGet.mockReturnValue(undefined);
    const { POST } = await import('./send/route');
    const res = await POST(makeRequest({ siteId: 1, documentId: 999, signers: [{ name: 'A', email: 'a@b.com' }] }));
    expect(res.status).toBe(404);
    expect((await res.json()).error).toMatch(/not found/i);
  });

  it('returns 404 when site is not found in DB', async () => {
    dbMock.getSite.mockReturnValue(undefined);
    const { POST } = await import('./send/route');
    const res = await POST(makeRequest({ siteId: 99, documentId: 1, signers: [{ name: 'A', email: 'a@b.com' }] }));
    expect(res.status).toBe(404);
    expect((await res.json()).error).toMatch(/not found/i);
  });

  it('returns 200 with envelopeId on success', async () => {
    const { POST } = await import('./send/route');
    const res = await POST(
      makeRequest({
        siteId: 1,
        documentId: 1,
        signers: [{ name: 'Dr. Jenkins', email: 'jenkins@mayo.edu', routingOrder: 1 }],
      })
    );
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body.success).toBe(true);
    expect(body.envelopeId).toBe('env-abc-123');
  });

  it('returns 500 when DocuSign SDK throws', async () => {
    docusignMock.sendEnvelope.mockRejectedValue(new Error('DocuSign API error'));
    const { POST } = await import('./send/route');
    const res = await POST(makeRequest({ siteId: 1, documentId: 1, signers: [{ name: 'A', email: 'a@b.com' }] }));
    expect(res.status).toBe(500);
    expect((await res.json()).error).toMatch(/DocuSign API error/i);
  });
});

// =============================================================================
// GET /api/docusign/status/[envelopeId]
// =============================================================================
describe('GET /api/docusign/status/[envelopeId]', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    docusignMock.getEnvelopeStatus.mockResolvedValue({
      envelopeId: 'env-abc-123',
      status: 'sent',
      statusChangedDateTime: '2026-05-01T00:00:00Z',
    });
  });

  it('returns envelope status on success', async () => {
    const { GET } = await import('./status/[envelopeId]/route');
    const req = new NextRequest('http://localhost/api/docusign/status/env-abc-123');
    const res = await GET(req, { params: Promise.resolve({ envelopeId: 'env-abc-123' }) });
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body.status).toBe('sent');
    expect(body.envelopeId).toBe('env-abc-123');
  });

  it('returns 500 when status check throws', async () => {
    docusignMock.getEnvelopeStatus.mockRejectedValue(new Error('Network error'));
    const { GET } = await import('./status/[envelopeId]/route');
    const req = new NextRequest('http://localhost/api/docusign/status/bad-id');
    const res = await GET(req, { params: Promise.resolve({ envelopeId: 'bad-id' }) });
    expect(res.status).toBe(500);
  });
});

// =============================================================================
// GET /api/docusign/site/[siteId]
// =============================================================================
describe('GET /api/docusign/site/[siteId]', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    dbMock.getSite.mockReturnValue({
      id: 1,
      name: 'Mayo Clinic',
      pi_name: 'Dr. Jenkins',
      pi_email: 'j@mayo.edu',
      cda_status: 'pending',
      module2_status: 'pending',
    });
    dbMock.getSiteDocuments.mockReturnValue([]);
  });

  it('returns site and empty documents array', async () => {
    const { GET } = await import('./site/[siteId]/route');
    const req = new NextRequest('http://localhost/api/docusign/site/1');
    const res = await GET(req, { params: Promise.resolve({ siteId: '1' }) });
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body.site.name).toBe('Mayo Clinic');
    expect(Array.isArray(body.documents)).toBe(true);
    expect(body.documents).toHaveLength(0);
  });

  it('returns site with existing CDA document', async () => {
    dbMock.getSiteDocuments.mockReturnValue([
      { id: 1, file_name: 'cda.pdf', doc_type: 'CDA', envelope_id: 'env-123', status: 'sent', tmf_path: null },
    ]);
    const { GET } = await import('./site/[siteId]/route');
    const req = new NextRequest('http://localhost/api/docusign/site/1');
    const res = await GET(req, { params: Promise.resolve({ siteId: '1' }) });
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body.documents).toHaveLength(1);
    expect(body.documents[0].doc_type).toBe('CDA');
  });

  it('returns 404 when site does not exist', async () => {
    dbMock.getSite.mockReturnValue(undefined);
    const { GET } = await import('./site/[siteId]/route');
    const req = new NextRequest('http://localhost/api/docusign/site/999');
    const res = await GET(req, { params: Promise.resolve({ siteId: '999' }) });
    expect(res.status).toBe(404);
    expect((await res.json()).error).toMatch(/not found/i);
  });
});

// =============================================================================
// POST /api/docusign/webhook
// =============================================================================
describe('POST /api/docusign/webhook', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    dbMock.getDocumentByEnvelopeId.mockReturnValue({
      id: 1,
      study_id: 1,
      site_id: 1,
      file_name: 'cda.pdf',
      doc_type: 'CDA',
      envelope_id: 'env-abc-123',
    });
    dbMock.getSiteDocuments.mockReturnValue([{ status: 'completed' }]);
    docusignMock.downloadSigned.mockResolvedValue(Buffer.from('fake-signed-pdf'));
  });

  it('returns 200 for non-completion events without processing', async () => {
    const { POST } = await import('./webhook/route');
    const res = await POST(makeRequest({ event: 'envelope-sent', data: { envelopeId: 'env-abc-123' } }));
    expect(res.status).toBe(200);
    expect((await res.json()).received).toBe(true);
    expect(dbMock.markDocumentCompleted).not.toHaveBeenCalled();
  });

  it('returns 200 and skips when envelopeId is missing', async () => {
    const { POST } = await import('./webhook/route');
    const res = await POST(makeRequest({ event: 'envelope-completed', data: {} }));
    expect(res.status).toBe(200);
    expect(dbMock.markDocumentCompleted).not.toHaveBeenCalled();
  });

  it('returns 200 and skips when document not found in DB', async () => {
    dbMock.getDocumentByEnvelopeId.mockReturnValue(undefined);
    const { POST } = await import('./webhook/route');
    const res = await POST(makeRequest({ event: 'envelope-completed', data: { envelopeId: 'env-abc-123' } }));
    expect(res.status).toBe(200);
    expect(dbMock.markDocumentCompleted).not.toHaveBeenCalled();
  });

  it('marks document completed when envelope-completed fires', async () => {
    const { POST } = await import('./webhook/route');
    await POST(makeRequest({ event: 'envelope-completed', data: { envelopeId: 'env-abc-123' } }));
    expect(dbMock.markDocumentCompleted).toHaveBeenCalledWith(1, expect.any(String));
  });

  it('updates CDA status on site when doc type is CDA', async () => {
    const { POST } = await import('./webhook/route');
    await POST(makeRequest({ event: 'envelope-completed', data: { envelopeId: 'env-abc-123' } }));
    expect(dbMock.updateSiteCdaStatus).toHaveBeenCalledWith(1, 'completed');
  });

  it('marks module2 complete when all site docs are completed', async () => {
    dbMock.getSiteDocuments.mockReturnValue([{ status: 'completed' }, { status: 'completed' }]);
    const { POST } = await import('./webhook/route');
    await POST(makeRequest({ event: 'envelope-completed', data: { envelopeId: 'env-abc-123' } }));
    expect(dbMock.updateSiteModule2Status).toHaveBeenCalledWith(1, 'complete');
  });

  it('does NOT mark module2 complete when some docs are still pending', async () => {
    dbMock.getSiteDocuments.mockReturnValue([{ status: 'completed' }, { status: 'pending' }]);
    const { POST } = await import('./webhook/route');
    await POST(makeRequest({ event: 'envelope-completed', data: { envelopeId: 'env-abc-123' } }));
    expect(dbMock.updateSiteModule2Status).not.toHaveBeenCalled();
  });
});
