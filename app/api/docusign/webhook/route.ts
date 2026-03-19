import { NextRequest, NextResponse } from 'next/server';
import { writeFileSync } from 'fs';
import path from 'path';
import db from '@/lib/db';
import { downloadSigned } from '@/lib/docusign';

export async function POST(req: NextRequest) {
  try {
    const { event, data } = await req.json();
    console.log('Webhook received:', event);

    if (event === 'envelope-completed') {
      const envelopeId = data?.envelopeId;
      const doc = db.prepare('SELECT * FROM documents WHERE envelope_id = ?').get(envelopeId) as any;
      if (!doc) return NextResponse.json({ ok: true });

      const site = db.prepare('SELECT * FROM sites WHERE id = ?').get(doc.site_id) as any;
      const pdfBytes = await downloadSigned(envelopeId);

      const today = new Date().toISOString().slice(0, 10);
      const tmfName = `STUDY00${site.study_id}_SITE00${site.id}_${doc.doc_type.toUpperCase()}_${today}.pdf`;
      const tmfPath = path.join(process.cwd(), 'tmf', tmfName);

      writeFileSync(tmfPath, Buffer.from(pdfBytes, 'binary'));
      console.log('Saved to TMF:', tmfPath);

      db.prepare(`UPDATE documents SET status = 'completed', tmf_path = ? WHERE id = ?`)
        .run(tmfPath, doc.id);

      const allDocs = db.prepare('SELECT * FROM documents WHERE site_id = ?').all(doc.site_id) as any[];
      const allComplete = allDocs.every(d => d.status === 'completed');

      if (allComplete) {
        db.prepare(`UPDATE sites SET module2_status = 'complete' WHERE id = ?`).run(doc.site_id);
        console.log('Green light set for site', doc.site_id);
      }
    }

    return NextResponse.json({ ok: true });
  } catch (err: any) {
    console.error('Webhook error:', err);
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}