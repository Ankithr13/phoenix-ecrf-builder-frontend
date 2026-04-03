'use client';

import { useState } from 'react';
import { useOrganizationList } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import { Activity, Building2, FlaskConical } from 'lucide-react';
import './Onboarding.css';

type OrgType = 'sponsor' | 'site';

const ORG_ROUTES: Record<OrgType, string> = {
  sponsor: '/sponsor/discovery',
  site: '/site/tasks',
};

export default function Onboarding() {
  const { createOrganization, setActive, isLoaded } = useOrganizationList();
  const router = useRouter();

  const [orgName, setOrgName] = useState('');
  const [orgType, setOrgType] = useState<OrgType | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isLoaded || !orgType || !orgName.trim() || loading) return;
    setLoading(true);
    setError('');

    try {
      // 1. Create the org in Clerk
      const org = await createOrganization({ name: orgName.trim() });

      // 2. Set it as the active org so the API route's auth() resolves it
      await setActive({ organization: org.id });

      // 3. Stamp the org type via the backend API (publicMetadata requires server)
      const res = await fetch('/api/org/setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type: orgType }),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.error ?? 'Failed to configure organization.');
      }

      router.push(ORG_ROUTES[orgType]);
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(
        clerkErr.errors?.[0]?.message ??
          (err instanceof Error ? err.message : 'Failed to create organization.'),
      );
      setLoading(false);
    }
  };

  return (
    <div className="onboarding-container">
      <div className="onboarding-card animate-fade-in">
        <div className="onboarding-header">
          <div className="logo-icon-wrapper">
            <Activity size={28} color="var(--status-active)" strokeWidth={1.5} />
          </div>
          <h1>Create Your Organization</h1>
          <p className="onboarding-subtitle">
            Set up your group account. You&apos;ll be the admin and can invite
            teammates after.
          </p>
        </div>

        <form onSubmit={handleCreate} className="onboarding-form">
          <div className="form-field">
            <label htmlFor="orgName">Organization name</label>
            <input
              id="orgName"
              className="form-input"
              type="text"
              placeholder="e.g. Novartis Clinical Ops"
              value={orgName}
              onChange={(e) => setOrgName(e.target.value)}
              required
              disabled={loading}
            />
          </div>

          <div className="type-field">
            <span className="type-label">Account type</span>
            <div className="type-options">
              <button
                type="button"
                className={`type-option${orgType === 'sponsor' ? ' selected' : ''}`}
                onClick={() => setOrgType('sponsor')}
                disabled={loading}
              >
                <FlaskConical size={24} strokeWidth={1.5} />
                <strong>Sponsor</strong>
                <small>Research sponsor managing multiple clinical sites</small>
              </button>
              <button
                type="button"
                className={`type-option${orgType === 'site' ? ' selected' : ''}`}
                onClick={() => setOrgType('site')}
                disabled={loading}
              >
                <Building2 size={24} strokeWidth={1.5} />
                <strong>Clinical Site</strong>
                <small>Hospital or clinic participating in studies</small>
              </button>
            </div>
          </div>

          {error && <p className="form-error">{error}</p>}

          <button
            type="submit"
            className="submit-btn"
            disabled={!orgName.trim() || !orgType || loading}
          >
            {loading ? 'Creating…' : 'Create Organization'}
          </button>
        </form>
      </div>
    </div>
  );
}
