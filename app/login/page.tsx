'use client';

import { useEffect } from 'react';
import { useAuth, useOrganization, useOrganizationList } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import { Activity } from 'lucide-react';
import './Login.css';

type OrgType = 'sponsor' | 'site';

const ORG_ROUTES: Record<OrgType, string> = {
  sponsor: '/sponsor/discovery',
  site: '/site/tasks',
};

function orgRoute(type: unknown): string {
  return ORG_ROUTES[(type as OrgType) in ORG_ROUTES ? (type as OrgType) : 'sponsor'];
}

export default function Login() {
  const { isLoaded: authLoaded, isSignedIn } = useAuth();
  const { isLoaded: orgLoaded, organization } = useOrganization();
  const {
    isLoaded: listLoaded,
    userMemberships,
    setActive,
  } = useOrganizationList({ userMemberships: true });
  const router = useRouter();

  // Redirect unauthenticated users
  useEffect(() => {
    if (authLoaded && !isSignedIn) router.replace('/sign-in');
  }, [authLoaded, isSignedIn, router]);

  // If the session already has an active org, route immediately
  useEffect(() => {
    if (!orgLoaded || !organization) return;
    const type = organization.publicMetadata?.type as OrgType | undefined;
    if (type) router.replace(orgRoute(type));
  }, [orgLoaded, organization, router]);

  // Once org list is loaded and no active org: auto-select or show picker
  useEffect(() => {
    if (!listLoaded || !authLoaded || !isSignedIn) return;
    if (organization) return; // already handled above

    const memberships = userMemberships?.data ?? [];

    if (memberships.length === 0) {
      // No org → create one
      router.replace('/onboarding');
      return;
    }

    if (memberships.length === 1) {
      // Exactly one org → auto-select and route
      const mem = memberships[0];
      setActive({ organization: mem.organization.id }).then(() => {
        const type = mem.organization.publicMetadata?.type as OrgType | undefined;
        router.replace(orgRoute(type));
      });
    }
    // If multiple orgs, fall through to show the picker below
  }, [listLoaded, authLoaded, isSignedIn, organization, userMemberships, setActive, router]);

  const memberships = userMemberships?.data ?? [];
  const showPicker =
    listLoaded && orgLoaded && isSignedIn && !organization && memberships.length > 1;

  if (!showPicker) return null;

  return (
    <div className="login-container">
      <div className="login-card animate-fade-in">
        <div className="login-header">
          <div className="logo-icon-wrapper">
            <Activity size={28} color="var(--status-active)" strokeWidth={1.5} />
          </div>
          <h1>Phoenix Platform</h1>
          <p className="subtitle">Choose an organization to continue.</p>
        </div>

        <div className="org-list">
          {memberships.map((mem) => {
            const type = mem.organization.publicMetadata?.type as OrgType | undefined;
            return (
              <button
                key={mem.organization.id}
                className="org-option"
                onClick={() =>
                  setActive({ organization: mem.organization.id }).then(() =>
                    router.push(orgRoute(type)),
                  )
                }
              >
                <div className="org-option-name">{mem.organization.name}</div>
                <div className="org-option-meta">
                  <span className={`org-type-badge ${type ?? ''}`}>
                    {type === 'sponsor' ? 'Sponsor' : 'Clinical Site'}
                  </span>
                  <span className="org-role-badge">
                    {mem.role === 'org:admin'
                      ? type === 'sponsor'
                        ? 'Sponsor'
                        : 'Site Lead'
                      : type === 'sponsor'
                        ? 'Sponsor Reviewer'
                        : 'Site Staff'}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
