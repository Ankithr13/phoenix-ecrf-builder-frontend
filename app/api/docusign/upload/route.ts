/**
 * POST /api/docusign/upload
 * ─────────────────────────
 * Upload a PDF document (CDA / 1572 / Delegation Log) for a given site.
 * Stores the file on disk and creates a `documents` DB row.
 *
 * Body: multipart/form-data
 *   - file      (PDF)
 *   - siteId    (string)
 *   - docType   (string, e.g. "CDA")
 */

import { NextRequest, NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { insertDocument } from '../../../lib/db';

export async function POST(req: NextRequest) {
  try {
    const formData = await req.formData();
    const file = formData.get('file') as File | null;
    const siteId = formData.get('siteId') as string;
    const docType = (formData.get('docType') as string) || 'CDA';

    if (!file) {
      return NextResponse.json({ error: 'No file provided' }, { status: 400 });
    }
    if (!siteId) {
      return NextResponse.json({ error: 'siteId is required' }, { status: 400 });
    }

    // Save to disk
    const uploadsDir = path.resolve(process.cwd(), 'uploads');
    if (!fs.existsSync(uploadsDir)) fs.mkdirSync(uploadsDir, { recursive: true });

    const safeName = `${Date.now()}_${file.name.replace(/[^a-zA-Z0-9._-]/g, '_')}`;
    const filePath = path.join(uploadsDir, safeName);

    const buffer = Buffer.from(await file.arrayBuffer());
    fs.writeFileSync(filePath, buffer);

    // Insert into DB
    const docId = insertDocument({
      studyId: 1, // single study for now
      siteId: Number(siteId),
      fileName: file.name,
      filePath,
      docType,
    });

    return NextResponse.json({ success: true, documentId: docId, fileName: file.name });
  } catch (err: unknown) {
    console.error('Upload error:', err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : 'Upload failed' },
      { status: 500 },
    );
  }
}
