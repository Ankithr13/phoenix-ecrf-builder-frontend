/**
 * POST /api/docusign/webhook
 * ──────────────────────────
 * DocuSign Connect webhook endpoint.
 *
 * When an envelope is completed:
 *  1. Downloads the signed PDF
 *  2. Saves it to the TMF folder
 *  3. Updates the document status to 'completed'
 *  4. If ALL site documents are completed → marks module2 as 'complete'
 *
 * Configure DocuSign Connect to POST to:
 *   https://<your-domain>/api/docusign/webhook
 * (use ngrok for local dev)
 */

import { NextRequest, NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { downloadSigned } from '../../../lib/docusign';
import {
  getDocumentByEnvelopeId,
  getSiteDocuments,
  markDocumentCompleted,
  updateSiteCdaStatus,
  updateSiteModule2Status,
} from '../../../lib/db';

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { event, data } = body;
    console.log('[DocuSign Webhook] Event received:', event);

    if (event === 'envelope-completed') {
      const envelopeId = data?.envelopeId;
      if (!envelopeId) {
        console.warn('[Webhook] No envelopeId in payload');
        return NextResponse.json({ received: true }, { status: 200 });
      }

      const doc = getDocumentByEnvelopeId(envelopeId);
      if (!doc) {
        console.warn('[Webhook] No matching document for envelope:', envelopeId);
        return NextResponse.json({ received: true }, { status: 200 });
      }

      // Download the signed PDF from DocuSign
      const pdfBytes = await downloadSigned(envelopeId);

      // Save to TMF directory
      const tmfDir = path.resolve(process.cwd(), 'tmf');
      if (!fs.existsSync(tmfDir)) fs.mkdirSync(tmfDir, { recursive: true });

      const today = new Date().toISOString().slice(0, 10);
      const tmfName = `STUDY00${doc.study_id}_SITE00${doc.site_id}_${doc.doc_type.toUpperCase()}_${today}.pdf`;
      const tmfPath = path.join(tmfDir, tmfName);

      fs.writeFileSync(tmfPath, Buffer.from(pdfBytes as string, 'binary'));
      console.log('[Webhook] Saved signed doc to TMF:', tmfPath);

      // Update document status
      markDocumentCompleted(doc.id, tmfPath);

      // Update CDA status on site
      if (doc.doc_type.toUpperCase() === 'CDA') {
        updateSiteCdaStatus(doc.site_id, 'completed');
      }

      // Check if ALL documents for this site are completed → Module 2 green light
      const allDocs = getSiteDocuments(doc.site_id);
      const allComplete = allDocs.length > 0 && allDocs.every((d) => d.status === 'completed');

      if (allComplete) {
        updateSiteModule2Status(doc.site_id, 'complete');
        console.log('[Webhook] Module 2 COMPLETE for site', doc.site_id);
      }
    }

    return NextResponse.json({ received: true }, { status: 200 });
  } catch (err: unknown) {
    console.error('[Webhook] Error:', err);
    return NextResponse.json({ error: 'Webhook processing failed' }, { status: 500 });
  }
}
