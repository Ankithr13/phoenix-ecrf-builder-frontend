/**
 * GET /api/docusign/download/[envelopeId]
 * ────────────────────────────────────────
 * Downloads the combined signed PDF for a completed envelope.
 * Returns the PDF as a binary response with appropriate headers.
 */

import { NextRequest, NextResponse } from 'next/server';
import { downloadSigned } from '../../../../lib/docusign';

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ envelopeId: string }> },
) {
  try {
    const { envelopeId } = await params;

    if (!envelopeId) {
      return NextResponse.json({ error: 'envelopeId is required' }, { status: 400 });
    }

    const pdfBytes = await downloadSigned(envelopeId);
    const buffer = Buffer.from(pdfBytes as string, 'binary');

    return new NextResponse(buffer, {
      status: 200,
      headers: {
        'Content-Type': 'application/pdf',
        'Content-Disposition': `attachment; filename="signed_${envelopeId}.pdf"`,
        'Content-Length': String(buffer.length),
      },
    });
  } catch (err: unknown) {
    console.error('Download error:', err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : 'Failed to download' },
      { status: 500 },
    );
  }
}
