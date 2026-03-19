import { NextRequest, NextResponse } from 'next/server';
import { writeFile } from 'fs/promises';
import path from 'path';
import db from '@/lib/db';

export async function POST(req: NextRequest) {
  const formData = await req.formData();
  const file = formData.get('file') as File;
  const docType = formData.get('docType') as string;
  const studyId = formData.get('studyId') || '1';

  if (!file) return NextResponse.json({ error: 'No file' }, { status: 400 });

  const bytes = await file.arrayBuffer();
  const buffer = Buffer.from(bytes);
  const filePath = path.join(process.cwd(), 'uploads', file.name);
  await writeFile(filePath, buffer);

  const result = db.prepare(`
    INSERT INTO documents (study_id, file_name, file_path, doc_type)
    VALUES (?, ?, ?, ?)
  `).run(studyId, file.name, filePath, docType || 'general');

  return NextResponse.json({ success: true, documentId: result.lastInsertRowid });
}