import { auth, clerkClient } from '@clerk/nextjs/server';
import { NextRequest, NextResponse } from 'next/server';

export async function GET() {
  const { userId, orgId } = await auth();
  if (!userId || !orgId) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const client = await clerkClient();
  const [memberships, invitations] = await Promise.all([
    client.organizations.getOrganizationMembershipList({ organizationId: orgId, limit: 100 }),
    client.organizations.getOrganizationInvitationList({ organizationId: orgId, status: ['pending'], limit: 100 }),
  ]);

  return NextResponse.json({
    members: memberships.data.map((m) => ({
      id: m.id,
      userId: m.publicUserData?.userId ?? '',
      role: m.role,
      createdAt: m.createdAt,
      firstName: m.publicUserData?.firstName ?? null,
      lastName: m.publicUserData?.lastName ?? null,
      identifier: m.publicUserData?.identifier ?? null,
    })),
    invitations: invitations.data.map((i) => ({
      id: i.id,
      emailAddress: i.emailAddress,
      role: i.role,
      createdAt: i.createdAt,
    })),
  });
}

export async function POST(req: NextRequest) {
  const { userId, orgId } = await auth();
  if (!userId || !orgId) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const { emailAddress, role, redirectUrl } = await req.json();
  if (!emailAddress || !role) {
    return NextResponse.json({ error: 'Missing fields' }, { status: 400 });
  }

  const client = await clerkClient();
  try {
    await client.organizations.createOrganizationInvitation({
      organizationId: orgId,
      inviterUserId: userId,
      emailAddress,
      role,
      redirectUrl: redirectUrl ?? undefined,
    });
    return NextResponse.json({ ok: true });
  } catch (err: unknown) {
    const clerkErr = err as { errors?: { message: string }[] };
    const message = clerkErr.errors?.[0]?.message ?? 'Failed to send invitation';
    return NextResponse.json({ error: message }, { status: 400 });
  }
}

export async function PATCH(req: NextRequest) {
  const { userId, orgId } = await auth();
  if (!userId || !orgId) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const { membershipId, role } = await req.json();
  if (!membershipId || !role) {
    return NextResponse.json({ error: 'Missing fields' }, { status: 400 });
  }

  const client = await clerkClient();
  await client.organizations.updateOrganizationMembership({
    organizationId: orgId,
    userId: membershipId,
    role,
  });
  return NextResponse.json({ ok: true });
}

export async function DELETE(req: NextRequest) {
  const { userId, orgId } = await auth();
  if (!userId || !orgId) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const { memberUserId } = await req.json();
  if (!memberUserId) {
    return NextResponse.json({ error: 'Missing memberUserId' }, { status: 400 });
  }

  const client = await clerkClient();
  await client.organizations.deleteOrganizationMembership({
    organizationId: orgId,
    userId: memberUserId,
  });
  return NextResponse.json({ ok: true });
}
