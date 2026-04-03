/**
 * POST /api/docusign/send
 * ────────────────────────
 * Sends a previously-uploaded document to DocuSign for signature.
 *
 * JSON body:
 *   {
 *     siteId:     number,
 *     documentId: number,
 *     signers:    [{ name: string, email: string, routingOrder?: number }]
 *   }
 *
 * On success, updates the document row with the envelope ID and status = 'sent'.
 */

import { NextRequest, NextResponse } from 'next/server';
import { sendEnvelope } from '../../../lib/docusign';
import {
  getDb,
  getSite,
  updateDocumentEnvelope,
  updateSiteCdaStatus,
} from '../../../lib/db';
import type { DocumentRow } from '../../../lib/db';

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { siteId, documentId, signers } = body;

    if (!siteId || !documentId || !signers?.length) {
      return NextResponse.json(
        { error: 'siteId, documentId, and signers[] are required' },
        { status: 400 },
      );
    }

    const db = getDb();
    const doc = db.prepare('SELECT * FROM documents WHERE id = ?').get(documentId) as
      | DocumentRow
      | undefined;

    if (!doc) {
      return NextResponse.json({ error: 'Document not found' }, { status: 404 });
    }

    const site = getSite(siteId);
    if (!site) {
      return NextResponse.json({ error: 'Site not found' }, { status: 404 });
    }

    // Send via DocuSign
    const result = await sendEnvelope({
      filePath: doc.file_path,
      fileName: doc.file_name,
      subject: `Please sign: ${doc.file_name} — ${site.name}`,
      signers,
    });

    // Update DB
    updateDocumentEnvelope(doc.id, result.envelopeId);
    updateSiteCdaStatus(siteId, 'sent');

    return NextResponse.json({
      success: true,
      envelopeId: result.envelopeId,
      message: `Envelope sent to ${signers.length} signer(s)`,
    });
  } catch (err: unknown) {
    console.error('DocuSign send error:', err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : 'Failed to send envelope' },
      { status: 500 },
    );
  }
}
