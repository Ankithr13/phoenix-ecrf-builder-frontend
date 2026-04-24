'use client';

import { useState, useEffect, useCallback } from 'react';
import { useOrganization } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import { UserPlus, Trash2, Settings, Shield, Clock } from 'lucide-react';
import { useAppRole } from '@/lib/useAppRole';
import { getRoleLabel, type OrgType, type OrgRole } from '@/lib/permissions';
import DashboardLayout from '../components/dashboardlayout';
import './Admin.css';

interface Member {
  id: string;
  userId: string;
  role: string;
  createdAt: number;
  firstName: string | null;
  lastName: string | null;
  identifier: string | null;
}

interface Invitation {
  id: string;
  emailAddress: string;
  role: string;
  createdAt: number;
}

function relativeTime(date: Date | string | number): string {
  const diff = Date.now() - new Date(date).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} hr ago`;
  const days = Math.floor(hours / 24);
  if (days === 1) return 'Yesterday';
  return `${days} days ago`;
}

export default function AdminPage() {
  const { organization, membership } = useOrganization();
  const { role, orgType, permissions } = useAppRole();
  const router = useRouter();

  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<OrgRole>('org:member');
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState('');
  const [inviteSuccess, setInviteSuccess] = useState('');

  const fetchMembers = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch('/api/org/members');
      if (!res.ok) throw new Error('Failed to fetch');
      const data = await res.json();
      setMembers(data.members);
      setInvitations(data.invitations);
    } catch {
      // ignore
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (organization) fetchMembers();
  }, [organization, fetchMembers]);

  if (role && !permissions.canManageMembers(role)) {
    router.replace('/dashboard');
    return null;
  }

  if (!organization || !membership) return null;

  const currentUserId = membership.publicUserData?.userId;
  const activeCount = members.length;
  const pendingCount = invitations.length;

  const activityItems = [...members]
    .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())
    .map((mem) => {
      const name = mem.firstName ? `${mem.firstName} ${mem.lastName ?? ''}`.trim() : (mem.identifier ?? 'Someone');
      const initials = (mem.firstName?.[0] ?? mem.identifier?.[0] ?? '?').toUpperCase();
      const roleLabel = getRoleLabel(orgType as OrgType, mem.role as OrgRole);
      return { id: mem.id, initials, name, roleLabel, createdAt: mem.createdAt };
    });

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteEmail.trim() || inviting) return;
    setInviting(true);
    setInviteError('');
    setInviteSuccess('');
    try {
      const res = await fetch('/api/org/members', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          emailAddress: inviteEmail.trim(),
          role: inviteRole,
          redirectUrl: `${window.location.origin}/sign-up`,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error ?? 'Failed to send invitation');
      setInviteSuccess(`Invitation sent to ${inviteEmail.trim()}.`);
      setInviteEmail('');
      await fetchMembers();
    } catch (err: unknown) {
      setInviteError(err instanceof Error ? err.message : 'Failed to send invitation.');
    } finally {
      setInviting(false);
    }
  };

  const handleRemove = async (memberUserId: string) => {
    try {
      await fetch('/api/org/members', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ memberUserId }),
      });
      await fetchMembers();
    } catch {
      /* ignore */
    }
  };

  const handleRoleChange = async (memberUserId: string, newRole: OrgRole) => {
    try {
      await fetch('/api/org/members', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ membershipId: memberUserId, role: newRole }),
      });
      await fetchMembers();
    } catch {
      /* ignore */
    }
  };

  const handleRevokeInvite = async (invitationId: string) => {
    try {
      await fetch('/api/org/invitations', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ invitationId }),
      });
      await fetchMembers();
    } catch {
      /* ignore */
    }
  };

  return (
    <DashboardLayout role={orgType ?? 'sponsor'}>
      <div className="admin-page">
        <div className="admin-header">
          <div>
            <div className="admin-breadcrumb">Admin</div>
            <h1>{organization.name}</h1>
          </div>
          <span className={`org-type-chip ${orgType}`}>
            {orgType === 'sponsor' ? 'Sponsor Account' : 'Clinical Site Account'}
          </span>
        </div>

        <div className="admin-stats">
          <div className="stat-card">
            <span className="stat-value">{activeCount}</span>
            <span className="stat-label">Active members</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{pendingCount}</span>
            <span className="stat-label">Pending invites</span>
          </div>
        </div>

        <div className="admin-grid">
          {/* members */}
          <div className="admin-panel">
            <div className="panel-header">
              <Shield size={16} />
              <h2>Members &amp; Permissions</h2>
            </div>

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
                className="invite-role-select"
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as OrgRole)}
                disabled={inviting}
              >
                <option value="org:member">{getRoleLabel(orgType as OrgType, 'org:member')}</option>
                <option value="org:admin">{getRoleLabel(orgType as OrgType, 'org:admin')}</option>
              </select>
              <button className="invite-btn" type="submit" disabled={inviting || !inviteEmail.trim()}>
                <UserPlus size={15} />
                {inviting ? 'Sending…' : 'Invite'}
              </button>
            </form>

            {inviteError && <p className="feedback error">{inviteError}</p>}
            {inviteSuccess && <p className="feedback success">{inviteSuccess}</p>}

            <div className="member-table">
              <div className="member-table-head">
                <span>Member</span>
                <span>Role</span>
                <span></span>
              </div>

              {isLoading && <div className="table-loading">Loading members…</div>}

              {/* members list */}
              {!isLoading &&
                members.map((mem) => {
                  const isMe = mem.userId === currentUserId;
                  const name = mem.firstName
                    ? `${mem.firstName} ${mem.lastName ?? ''}`.trim()
                    : (mem.identifier ?? '—');
                  const initials = (mem.firstName?.[0] ?? mem.identifier?.[0] ?? '?').toUpperCase();

                  return (
                    <div key={mem.id} className="member-row">
                      <div className="member-identity">
                        <div className="member-avatar">{initials}</div>
                        <div className="member-text">
                          <span className="member-name">
                            {name}
                            {isMe && <span className="you-tag">you</span>}
                          </span>
                          <span className="member-email">{mem.identifier}</span>
                        </div>
                      </div>

                      {isMe ? (
                        <span className="role-pill">{getRoleLabel(orgType as OrgType, mem.role as OrgRole)}</span>
                      ) : (
                        <select
                          className="role-select"
                          value={mem.role}
                          onChange={(e) => handleRoleChange(mem.userId, e.target.value as OrgRole)}
                        >
                          <option value="org:member">{getRoleLabel(orgType as OrgType, 'org:member')}</option>
                          <option value="org:admin">{getRoleLabel(orgType as OrgType, 'org:admin')}</option>
                        </select>
                      )}

                      <button
                        className="remove-btn"
                        onClick={() => handleRemove(mem.userId)}
                        disabled={isMe}
                        title={isMe ? 'Cannot remove yourself' : 'Remove member'}
                      >
                        <Settings size={14} />
                      </button>
                    </div>
                  );
                })}

              {/* pending invites */}
              {!isLoading &&
                invitations.map((inv) => (
                  <div key={inv.id} className="member-row pending">
                    <div className="member-identity">
                      <div className="member-avatar pending">?</div>
                      <div className="member-text">
                        <span className="member-name">{inv.emailAddress}</span>
                        <span className="member-email pending-label">Invite pending</span>
                      </div>
                    </div>
                    <span className="role-pill muted">{getRoleLabel(orgType as OrgType, inv.role as OrgRole)}</span>
                    <button className="remove-btn" onClick={() => handleRevokeInvite(inv.id)} title="Revoke invitation">
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
            </div>
          </div>

          {/* activity placeholder */}
          <div className="admin-side">
            <div className="admin-panel activity-panel">
              <div className="panel-header">
                <Clock size={16} />
                <h2>Recent Activity</h2>
              </div>

              {activityItems.length === 0 ? (
                <p className="activity-empty">There are no updates to display at this time.</p>
              ) : (
                <div className="activity-feed">
                  {activityItems.map((item) => (
                    <div key={item.id} className="activity-item">
                      <div className="activity-avatar">{item.initials}</div>
                      <div className="activity-body">
                        <p className="activity-text">
                          <strong>{item.name}</strong> joined as {item.roleLabel}.
                        </p>
                        <span className="activity-time">{relativeTime(item.createdAt)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
