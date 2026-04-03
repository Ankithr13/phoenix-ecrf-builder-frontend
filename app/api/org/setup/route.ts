import { auth, clerkClient } from '@clerk/nextjs/server';
import { NextRequest, NextResponse } from 'next/server';

export async function POST(req: NextRequest) {
  const { userId, orgId } = await auth();
  if (!userId || !orgId) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const body = await req.json();
  const type: string = body.type;
  if (type !== 'sponsor' && type !== 'site') {
    return NextResponse.json({ error: 'Invalid type' }, { status: 400 });
  }

  const client = await clerkClient();

  // Verify the requesting user is an admin of this org
  const memberships = await client.organizations.getOrganizationMembershipList({
    organizationId: orgId,
  });
  const userMembership = memberships.data.find(
    (m) => m.publicUserData?.userId === userId,
  );
  if (!userMembership || userMembership.role !== 'org:admin') {
    return NextResponse.json({ error: 'Must be org admin' }, { status: 403 });
  }

  await client.organizations.updateOrganization(orgId, {
    publicMetadata: { type },
  });

  return NextResponse.json({ success: true });
}
