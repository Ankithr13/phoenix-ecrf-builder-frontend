import { NextRequest, NextResponse } from 'next/server';
import db from '@/lib/db';

export async function GET(_req: NextRequest, { params }: { params: Promise<{ siteId: string }> }) {
  const { siteId } = await params;
  const site = db.prepare('SELECT * FROM sites WHERE id = ?').get(siteId);
  const documents = db.prepare('SELECT * FROM documents WHERE site_id = ?').all(siteId);
  return NextResponse.json({ site, documents });
}