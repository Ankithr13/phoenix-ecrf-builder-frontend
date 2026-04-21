'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useUser, useClerk } from '@clerk/nextjs';
import { useAppRole } from '@/lib/useAppRole';
import { ROLE_LABELS } from '@/lib/permissions';
import {
  LogOut,
  Activity,
  BriefcaseMedical,
  LayoutDashboard,
  Search,
  Users,
} from 'lucide-react';
import './AppLayout.css';

export function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user } = useUser();
  const { signOut } = useClerk();
  const { role, orgName, permissions } = useAppRole();

  const noLayoutRoutes = ['/login', '/', '/sign-in', '/sign-up', '/sso-callback', '/onboarding'];
  const noLayoutPrefixes = ['/dashboard', '/create_new_study', '/match_report', '/admin'];
  if (noLayoutRoutes.includes(pathname) || noLayoutPrefixes.some(p => pathname.startsWith(p))) {
    return <main className="main-content">{children}</main>;
  }

  const isSponsor = pathname.startsWith('/sponsor');

  const displayName = user?.firstName
    ? `${user.firstName}${user.lastName ? ` ${user.lastName}` : ''}`
    : (user?.primaryEmailAddress?.emailAddress ?? '—');
  const avatarInitials = user?.firstName
    ? `${user.firstName[0]}${user.lastName?.[0] ?? ''}`.toUpperCase()
    : '??';
  const roleLabel = role ? ROLE_LABELS[role] : (isSponsor ? 'Sponsor' : 'Site');
  const canManage = role ? permissions.canManageMembers(role) : false;

  const handleSignOut = () => signOut(() => router.push('/sign-in'));

  return (
    <div className="app-container">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="logo-mark">
            <Activity size={24} color="var(--status-active)" strokeWidth={1.5} />
            <h2>Phoenix</h2>
          </div>
          {orgName && <span className="platform-label">{orgName}</span>}
        </div>

        <nav className="sidebar-nav">
          {isSponsor ? (
            <>
              <div className="nav-section">Sponsor Workflows</div>
              <button
                className={`nav-item ${pathname.startsWith('/sponsor/tasks') ? 'active' : ''}`}
                onClick={() => router.push('/sponsor/tasks')}
              >
                <BriefcaseMedical size={18} />
                <span>My Tasks</span>
              </button>
              <button
                className={`nav-item ${pathname.startsWith('/sponsor/discovery') ? 'active' : ''}`}
                onClick={() => router.push('/sponsor/discovery')}
              >
                <Search size={18} />
                <span>Site Discovery</span>
              </button>
              <button
                className={`nav-item ${pathname.startsWith('/sponsor/feasibility') ? 'active' : ''}`}
                onClick={() => router.push('/sponsor/feasibility')}
              >
                <LayoutDashboard size={18} />
                <span>Feasibility Tracker</span>
              </button>
              <button
                className={`nav-item ${pathname.startsWith('/sponsor/studies') ? 'active' : ''}`}
                onClick={() => router.push('/sponsor/studies')}
              >
                <BriefcaseMedical size={18} />
                <span>Active Studies</span>
              </button>
            </>
          ) : (
            <>
              <div className="nav-section">Site Operations</div>
              <button
                className={`nav-item ${pathname.startsWith('/site/tasks') ? 'active' : ''}`}
                onClick={() => router.push('/site/tasks')}
              >
                <BriefcaseMedical size={18} />
                <span>My Tasks</span>
              </button>
            </>
          )}

          {canManage && (
            <>
              <div className="nav-section">Admin</div>
              <button
                className={`nav-item ${pathname.startsWith('/admin') ? 'active' : ''}`}
                onClick={() => router.push('/admin')}
              >
                <Users size={18} />
                <span>Admin Panel</span>
              </button>
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <button
            className={`nav-item user-profile ${pathname.startsWith('/profile') ? 'active' : ''}`}
            onClick={() => router.push('/profile')}
          >
            <div className="avatar">{avatarInitials}</div>
            <div className="user-details">
              <span className="user-name">{displayName}</span>
              <span className="user-role">{roleLabel}</span>
            </div>
          </button>
          <button className="nav-item sign-out-btn" onClick={handleSignOut}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <main className="main-content">{children}</main>
    </div>
  );
}
