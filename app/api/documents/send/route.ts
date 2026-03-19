import { NextRequest, NextResponse } from 'next/server';
import db from '@/lib/db';
import { sendEnvelope } from '@/lib/docusign';

export async function POST(req: NextRequest) {
  try {
    const { documentId, siteId, signers } = await req.json();

    const doc = db.prepare('SELECT * FROM documents WHERE id = ?').get(documentId) as any;
    const site = db.prepare('SELECT * FROM sites WHERE id = ?').get(siteId) as any;

    if (!doc) return NextResponse.json({ error: 'Document not found' }, { status: 404 });

    const result = await sendEnvelope({
      filePath: doc.file_path,
      fileName: doc.file_name,
      subject: `Please sign: ${doc.file_name} — ${site?.name || 'Site'}`,
      signers,
    });

    db.prepare(`
      UPDATE documents SET envelope_id = ?, status = 'sent', site_id = ? WHERE id = ?
    `).run(result.envelopeId, siteId, documentId);

    return NextResponse.json({ success: true, envelopeId: result.envelopeId });
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}