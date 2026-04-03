/**
 * GET /api/docusign/site/[siteId]
 * ────────────────────────────────
 * Returns the site row + all associated documents from the database.
 * Used by the frontend to show real CDA/module status instead of mocks.
 */

import { NextRequest, NextResponse } from 'next/server';
import { getSite, getSiteDocuments } from '../../../../lib/db';

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ siteId: string }> },
) {
  try {
    const { siteId } = await params;
    const site = getSite(Number(siteId));

    if (!site) {
      return NextResponse.json({ error: 'Site not found' }, { status: 404 });
    }

    const documents = getSiteDocuments(Number(siteId));

    return NextResponse.json({ site, documents });
  } catch (err: unknown) {
    console.error('Site fetch error:', err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : 'Failed to fetch site' },
      { status: 500 },
    );
  }
}
