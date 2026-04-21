'use client';

import { useState } from 'react';
import { useOrganization } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import { UserPlus, Trash2, RefreshCw } from 'lucide-react';
import { useAppRole } from '@/lib/useAppRole';
import { getRoleLabel, type OrgType, type OrgRole } from '@/lib/permissions';
import './Members.css';

export default function MembersPage() {
  const { organization, membership, membershipList, invitationList } = useOrganization({
    membershipList: { pageSize: 50, initialPage: 1 },
    invitationList: { pageSize: 50, initialPage: 1, status: 'pending' },
  });
  const { role, orgType, permissions } = useAppRole();
  const router = useRouter();

  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<OrgRole>('org:member');
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState('');
  const [inviteSuccess, setInviteSuccess] = useState('');

  if (!organization || !membership) return null;
  if (!role || !permissions.canManageMembers(role)) {
    router.replace(orgType === 'sponsor' ? '/sponsor/discovery' : '/site/tasks');
    return null;
  }

  const isLoadingMembers = !membershipList || membershipList.isLoading;
  const members = membershipList?.data ?? [];
  const invitations = invitationList?.data ?? [];

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteEmail.trim() || inviting) return;
    setInviting(true);
    setInviteError('');
    setInviteSuccess('');
    try {
      await organization.inviteMember({
        emailAddress: inviteEmail.trim(),
        role: inviteRole,
        redirectUrl: `${window.location.origin}/sign-up`,
      });
      setInviteSuccess(`Invitation sent to ${inviteEmail.trim()}.`);
      setInviteEmail('');
      await invitationList?.revalidate();
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setInviteError(clerkErr.errors?.[0]?.message ?? 'Failed to send invitation.');
    } finally {
      setInviting(false);
    }
  };

  const handleRemove = async (membershipId: string) => {
    const mem = members.find((m) => m.id === membershipId);
    if (!mem) return;
    try {
      await mem.destroy();
      await membershipList?.revalidate();
    } catch { /* ignore */ }
  };

  const handleRoleChange = async (membershipId: string, newRole: OrgRole) => {
    const mem = members.find((m) => m.id === membershipId);
    if (!mem) return;
    try {
      await mem.update({ role: newRole });
      await membershipList?.revalidate();
    } catch { /* ignore */ }
  };

  const revokeInvite = async (invitationId: string) => {
    const inv = invitations.find((i) => i.id === invitationId);
    if (!inv) return;
    try {
      await inv.revoke();
      await invitationList?.revalidate();
    } catch { /* ignore */ }
  };

  return (
    <div className="members-page">
      <div className="members-header">
        <div>
          <h1>{organization.name}</h1>
          <p className="members-org-label">Member Management</p>
        </div>
      </div>

      {/* Invite form */}
      <div className="members-section">
        <h2>Invite a teammate</h2>
        <form className="invite-form" onSubmit={handleInvite}>
          <input
            className="invite-email"
            type="email"
            placeholder="colleague@example.com"
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            required
            disabled={inviting}
          />
          <select
            className="invite-role"
            value={inviteRole}
            onChange={(e) => setInviteRole(e.target.value as OrgRole)}
            disabled={inviting}
          >
            <option value="org:member">
              {getRoleLabel(orgType as OrgType, 'org:member')}
            </option>
            <option value="org:admin">
              {getRoleLabel(orgType as OrgType, 'org:admin')}
            </option>
          </select>
          <button type="submit" className="invite-btn" disabled={inviting || !inviteEmail.trim()}>
            <UserPlus size={16} />
            {inviting ? 'Sending…' : 'Send Invite'}
          </button>
        </form>
        {inviteError && <p className="form-error">{inviteError}</p>}
        {inviteSuccess && <p className="form-success">{inviteSuccess}</p>}
      </div>

      {/* Active members */}
      <div className="members-section">
        <h2>Active members</h2>
        <div className="member-list">
          {members.map((mem) => {
            const isCurrentUser = mem.publicUserData?.userId === membership.publicUserData?.userId;
            const appRole = getRoleLabel(orgType as OrgType, mem.role as OrgRole);
            return (
              <div key={mem.id} className="member-row">
                <div className="member-avatar">
                  {(mem.publicUserData?.firstName?.[0] ?? mem.publicUserData?.identifier?.[0] ?? '?').toUpperCase()}
                </div>
                <div className="member-info">
                  <span className="member-name">
                    {mem.publicUserData?.firstName
                      ? `${mem.publicUserData.firstName} ${mem.publicUserData.lastName ?? ''}`.trim()
                      : mem.publicUserData?.identifier ?? '—'}
                    {isCurrentUser && <span className="you-badge">you</span>}
                  </span>
                  <span className="member-email">{mem.publicUserData?.identifier}</span>
                </div>
                <div className="member-actions">
                  {!isCurrentUser ? (
                    <>
                      <select
                        className="role-select"
                        value={mem.role}
                        onChange={(e) => handleRoleChange(mem.id, e.target.value as OrgRole)}
                      >
                        <option value="org:member">
                          {getRoleLabel(orgType as OrgType, 'org:member')}
                        </option>
                        <option value="org:admin">
                          {getRoleLabel(orgType as OrgType, 'org:admin')}
                        </option>
                      </select>
                      <button
                        className="remove-btn"
                        onClick={() => handleRemove(mem.id)}
                        title="Remove member"
                      >
                        <Trash2 size={14} />
                      </button>
                    </>
                  ) : (
                    <span className="role-badge">{appRole}</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Pending invitations */}
      {invitations.length > 0 && (
        <div className="members-section">
          <h2>Pending invitations</h2>
          <div className="member-list">
            {invitations.map((inv) => (
              <div key={inv.id} className="member-row pending">
                <div className="member-avatar pending-avatar">?</div>
                <div className="member-info">
                  <span className="member-name">{inv.emailAddress}</span>
                  <span className="member-email">Invitation pending</span>
                </div>
                <div className="member-actions">
                  <span className="role-badge">
                    {getRoleLabel(orgType as OrgType, inv.role as OrgRole)}
                  </span>
                  <button
                    className="remove-btn"
                    onClick={() => revokeInvite(inv.id)}
                    title="Revoke invitation"
                  >
                    <RefreshCw size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
