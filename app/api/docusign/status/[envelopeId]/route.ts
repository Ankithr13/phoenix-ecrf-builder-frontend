/**
 * GET /api/docusign/status/[envelopeId]
 * ──────────────────────────────────────
 * Polls DocuSign for the current status of an envelope.
 * Returns: { envelopeId, status, statusChangedDateTime }
 */

import { NextRequest, NextResponse } from 'next/server';
import { getEnvelopeStatus } from '../../../../lib/docusign';

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ envelopeId: string }> },
) {
  try {
    const { envelopeId } = await params;

    if (!envelopeId) {
      return NextResponse.json({ error: 'envelopeId is required' }, { status: 400 });
    }

    const status = await getEnvelopeStatus(envelopeId);
    return NextResponse.json(status);
  } catch (err: unknown) {
    console.error('Status check error:', err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : 'Failed to check status' },
      { status: 500 },
    );
  }
}
