'use client';

import { useUser, useOrganization, useClerk } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../../components/dashboardlayout';

export default function AccountPage() {
  const { user } = useUser();
  const { organization, membership } = useOrganization();
  const { signOut } = useClerk();
  const router = useRouter();

  if (!user) return null;

  const displayName = [user.firstName, user.lastName].filter(Boolean).join(' ') || '—';
  const email = user.primaryEmailAddress?.emailAddress ?? '—';
  const role = membership?.role === 'org:admin' ? 'Admin' : 'Member';

  return (
    <DashboardLayout role="account">
      <div style={{ maxWidth: '600px' }}>
        <h2 style={{ fontSize: '28px', fontWeight: '800', marginBottom: '8px' }}>Account</h2>
        <p style={{ color: '#6B7280', marginBottom: '40px' }}>Your profile and organization details.</p>

        {/* Profile */}
        <section
          style={{
            background: 'white',
            borderRadius: '16px',
            border: '1px solid #E5E7EB',
            padding: '32px',
            marginBottom: '24px',
          }}
        >
          <h3
            style={{
              fontSize: '16px',
              fontWeight: '800',
              marginBottom: '24px',
              textTransform: 'uppercase',
              letterSpacing: '0.5px',
              color: '#9CA3AF',
            }}
          >
            Profile
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <Row label="Name" value={displayName} />
            <Row label="Email" value={email} />
          </div>
        </section>

        {/* Organization */}
        {organization && (
          <section
            style={{
              background: 'white',
              borderRadius: '16px',
              border: '1px solid #E5E7EB',
              padding: '32px',
              marginBottom: '24px',
            }}
          >
            <h3
              style={{
                fontSize: '16px',
                fontWeight: '800',
                marginBottom: '24px',
                textTransform: 'uppercase',
                letterSpacing: '0.5px',
                color: '#9CA3AF',
              }}
            >
              Organization
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <Row label="Name" value={organization.name} />
              <Row label="Role" value={role} />
              <Row label="Type" value={(organization.publicMetadata?.type as string) ?? '—'} />
            </div>
          </section>
        )}

        {/* Sign out */}
        <button
          onClick={() => signOut(() => router.push('/'))}
          style={{
            padding: '12px 24px',
            borderRadius: '12px',
            border: '1px solid #E5E7EB',
            background: 'white',
            cursor: 'pointer',
            fontWeight: '700',
            color: '#DC2626',
            fontSize: '14px',
          }}
        >
          Sign Out
        </button>
      </div>
    </DashboardLayout>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        paddingBottom: '16px',
        borderBottom: '1px solid #F3F4F6',
      }}
    >
      <span style={{ fontSize: '14px', color: '#6B7280', fontWeight: '600' }}>{label}</span>
      <span style={{ fontSize: '14px', fontWeight: '700', color: '#111827' }}>{value}</span>
    </div>
  );
}
