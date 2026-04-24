'use client';

import React, { useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { useSignIn, useAuth } from '@clerk/nextjs';
import { Building2, Hospital, ArrowRight, ArrowLeft } from 'lucide-react';

export default function LoginPage() {
  const [view, setView] = useState<'selection' | 'credentials'>('selection');
  const [role, setRole] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { signIn, isLoaded, setActive } = useSignIn();
  const { isSignedIn } = useAuth();
  const router = useRouter();

  // Already signed in — go straight to role router
  React.useEffect(() => {
    if (isSignedIn) router.replace('/login');
  }, [isSignedIn, router]);

  const handleRoleClick = (selectedRole: string) => {
    setRole(selectedRole);
    setView('credentials');
  };

  const handleGoogleSignIn = async () => {
    if (!isLoaded || loading) return;
    if (isSignedIn) {
      router.replace('/login');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await signIn.authenticateWithRedirect({
        strategy: 'oauth_google',
        redirectUrl: `${window.location.origin}/sso-callback`,
        redirectUrlComplete: `${window.location.origin}/login`,
      });
    } catch (err) {
      const e = err as { errors?: Array<{ code?: string; message?: string }> };
      if (e?.errors?.[0]?.code === 'session_exists') {
        router.replace('/login');
        return;
      }
      setError(e?.errors?.[0]?.message ?? 'Google sign-in failed.');
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!isLoaded) return;
    setError('');
    setLoading(true);
    try {
      const result = await signIn.create({ identifier: email, password });
      if (result.status === 'complete') {
        await setActive({ session: result.createdSessionId });
        router.push('/login');
      }
    } catch (err) {
      const e = err as { errors?: Array<{ message?: string }> };
      setError(e?.errors?.[0]?.message ?? 'Invalid email or password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: '#FFFFFF' }}>
      {/* LEFT PANEL */}
      <section
        style={{
          flex: 1,
          backgroundColor: '#FFECDA',
          padding: '60px 80px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '48px' }}>
          <Image src="/logo.png" alt="Logo" width={48} height={48} />
          <div>
            <h1 style={{ fontSize: '24px', fontWeight: '800', margin: 0, color: '#1A202C' }}>Phoenix Engage</h1>
            <span style={{ fontSize: '14px', color: '#666', fontWeight: '500' }}>Clinical Matching Service</span>
          </div>
        </div>
        <h2 style={{ fontSize: '32px', fontWeight: '800', lineHeight: '1.2', color: '#111827', maxWidth: '440px' }}>
          Securely store files and find clinical sites.
        </h2>
        <p style={{ fontSize: '17px', color: '#4B5563', marginTop: '20px', maxWidth: '400px', lineHeight: '1.6' }}>
          Log in to get started with the intelligent workspace for modern clinical research.
        </p>
      </section>

      {/* RIGHT PANEL */}
      <section style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '60px' }}>
        <div style={{ maxWidth: '460px', width: '100%' }}>
          {view === 'selection' ? (
            <>
              <h2 style={{ fontSize: '28px', fontWeight: '800', marginBottom: '8px', color: '#111827' }}>Sign In</h2>
              <p style={{ color: '#6B7280', marginBottom: '32px', fontWeight: '500' }}>
                Choose your portal to continue
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                <PortalButton
                  title="Sponsor Portal"
                  desc="Biotech, Pharma, and CRO Management"
                  icon={<Building2 size={28} />}
                  onClick={() => handleRoleClick('Sponsor')}
                />
                <PortalButton
                  title="Clinical Site Portal"
                  desc="Research Sites and Investigators"
                  icon={<Hospital size={28} />}
                  onClick={() => handleRoleClick('Clinical Site')}
                />
              </div>

              <div style={{ marginTop: '24px', textAlign: 'center' }}>
                <span style={{ color: '#6B7280', fontSize: '14px' }}>Don&apos;t have an account? </span>
                <a
                  href="/sign-up"
                  style={{ color: '#FFBF65', fontWeight: '700', fontSize: '14px', textDecoration: 'none' }}
                >
                  Create one →
                </a>
              </div>
            </>
          ) : (
            <>
              <button
                onClick={() => {
                  setView('selection');
                  setError('');
                }}
                style={{
                  background: 'none',
                  border: 'none',
                  color: '#6B7280',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  cursor: 'pointer',
                  marginBottom: '24px',
                  padding: 0,
                  fontWeight: '700',
                }}
              >
                <ArrowLeft size={16} /> Back to selection
              </button>
              <h2 style={{ fontSize: '28px', fontWeight: '800', marginBottom: '8px' }}>{role} Login</h2>
              <p style={{ color: '#6B7280', marginBottom: '24px', fontSize: '14px' }}>Sign in with your account</p>

              {/* Google sign-in */}
              <button
                onClick={handleGoogleSignIn}
                disabled={loading}
                style={{
                  width: '100%',
                  padding: '14px',
                  marginBottom: '16px',
                  border: '2px solid #E5E7EB',
                  borderRadius: '12px',
                  background: '#fff',
                  cursor: 'pointer',
                  fontWeight: '700',
                  fontSize: '15px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '10px',
                  opacity: loading ? 0.7 : 1,
                }}
              >
                <GoogleIcon /> Continue with Google
              </button>

              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
                <div style={{ flex: 1, height: '1px', background: '#E5E7EB' }} />
                <span style={{ color: '#9CA3AF', fontSize: '13px' }}>or</span>
                <div style={{ flex: 1, height: '1px', background: '#E5E7EB' }} />
              </div>

              <form onSubmit={handleSubmit}>
                <div style={{ marginBottom: '16px' }}>
                  <label style={labelStyle}>Email Address</label>
                  <input
                    type="email"
                    placeholder="name@company.com"
                    style={inputStyle}
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
                <div style={{ marginBottom: error ? '12px' : '24px' }}>
                  <label style={labelStyle}>Password</label>
                  <input
                    type="password"
                    placeholder="••••••••"
                    style={inputStyle}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
                {error && <p style={{ color: '#DC2626', fontSize: '14px', marginBottom: '16px' }}>{error}</p>}
                <button type="submit" disabled={loading} style={{ ...submitButtonStyle, opacity: loading ? 0.7 : 1 }}>
                  {loading ? 'Signing in...' : 'Sign In to Workspace'}
                </button>
              </form>

              <div style={{ marginTop: '16px', textAlign: 'center' }}>
                <span style={{ color: '#6B7280', fontSize: '14px' }}>Don&apos;t have an account? </span>
                <a
                  href="/sign-up"
                  style={{ color: '#FFBF65', fontWeight: '700', fontSize: '14px', textDecoration: 'none' }}
                >
                  Create one →
                </a>
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path
        d="M17.64 9.205c0-.639-.057-1.252-.164-1.841H9v3.481h4.844a4.14 4.14 0 0 1-1.796 2.716v2.259h2.908c1.702-1.567 2.684-3.875 2.684-6.615Z"
        fill="#4285F4"
      />
      <path
        d="M9 18c2.43 0 4.467-.806 5.956-2.18l-2.908-2.259c-.806.54-1.837.86-3.048.86-2.344 0-4.328-1.584-5.036-3.711H.957v2.332A8.997 8.997 0 0 0 9 18Z"
        fill="#34A853"
      />
      <path
        d="M3.964 10.71A5.41 5.41 0 0 1 3.682 9c0-.593.102-1.17.282-1.71V4.958H.957A8.996 8.996 0 0 0 0 9c0 1.452.348 2.827.957 4.042l3.007-2.332Z"
        fill="#FBBC05"
      />
      <path
        d="M9 3.58c1.321 0 2.508.454 3.44 1.345l2.582-2.58C13.463.891 11.426 0 9 0A8.997 8.997 0 0 0 .957 4.958L3.964 7.29C4.672 5.163 6.656 3.58 9 3.58Z"
        fill="#EA4335"
      />
    </svg>
  );
}

const PortalButton = ({
  title,
  desc,
  icon,
  onClick,
}: {
  title: string;
  desc: string;
  icon: React.ReactNode;
  onClick: () => void;
}) => (
  <button
    onClick={onClick}
    style={{
      display: 'flex',
      alignItems: 'center',
      textAlign: 'left',
      width: '100%',
      padding: '32px',
      borderRadius: '20px',
      border: '2px solid #F3F4F6',
      cursor: 'pointer',
      backgroundColor: '#FFFFFF',
      transition: 'all 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
      gap: '24px',
      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05)',
    }}
    onMouseEnter={(e) => {
      e.currentTarget.style.borderColor = '#FFBF65';
      e.currentTarget.style.transform = 'translateY(-2px)';
      e.currentTarget.style.boxShadow = '0 12px 20px -5px rgba(0, 0, 0, 0.1)';
    }}
    onMouseLeave={(e) => {
      e.currentTarget.style.borderColor = '#F3F4F6';
      e.currentTarget.style.transform = 'translateY(0)';
      e.currentTarget.style.boxShadow = '0 4px 6px -1px rgba(0, 0, 0, 0.05)';
    }}
  >
    <div style={{ color: '#FFBF65', backgroundColor: '#FFF7ED', padding: '16px', borderRadius: '14px' }}>{icon}</div>
    <div style={{ flex: 1 }}>
      <h4 style={{ margin: 0, fontSize: '19px', fontWeight: '800', color: '#111827' }}>{title}</h4>
      <p style={{ margin: '4px 0 0 0', fontSize: '14px', color: '#6B7280', fontWeight: '500' }}>{desc}</p>
    </div>
    <ArrowRight size={22} color="#D1D5DB" />
  </button>
);

const labelStyle: React.CSSProperties = {
  display: 'block',
  fontSize: '12px',
  fontWeight: '800',
  marginBottom: '8px',
  color: '#374151',
  textTransform: 'uppercase',
  letterSpacing: '1px',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '16px',
  borderRadius: '12px',
  border: '2px solid #E5E7EB',
  fontSize: '16px',
  outline: 'none',
  boxSizing: 'border-box',
};

const submitButtonStyle: React.CSSProperties = {
  width: '100%',
  padding: '20px',
  backgroundColor: '#FFBF65',
  border: 'none',
  borderRadius: '12px',
  fontSize: '16px',
  fontWeight: '800',
  cursor: 'pointer',
  transition: 'background-color 0.2s',
};
