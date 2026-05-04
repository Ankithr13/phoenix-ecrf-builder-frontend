'use client';

import { Suspense, useEffect, useState } from 'react';
import { useAuth, useSignUp, useOrganizationList } from '@clerk/nextjs';
import { useRouter, useSearchParams } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { FlaskConical, Building2 } from 'lucide-react';
import './SignUp.css';

type OrgType = 'sponsor' | 'site';

const ORG_ROUTES: Record<OrgType, string> = {
  sponsor: '/dashboard',
  site: '/site/tasks',
};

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

function SignUpContent() {
  const { isLoaded, signUp, setActive: setActiveSession } = useSignUp();
  const { createOrganization, setActive: setActiveOrg, isLoaded: orgListLoaded } = useOrganizationList();
  const { isSignedIn } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const ticket = searchParams.get('__clerk_ticket');

  const [step, setStep] = useState<'form' | 'invite' | 'verify' | 'setup'>(ticket ? 'invite' : 'form');

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [orgName, setOrgName] = useState('');
  const [orgType, setOrgType] = useState<OrgType | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isSignedIn && step === 'form') router.replace('/login');
  }, [isSignedIn, step, router]);

  const handleOAuth = async () => {
    if (!isLoaded || loading) return;
    setLoading(true);
    setError('');
    try {
      await signUp.authenticateWithRedirect({
        strategy: 'oauth_google',
        redirectUrl: `${window.location.origin}/sso-callback`,
        redirectUrlComplete: `${window.location.origin}/login`,
      });
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(clerkErr.errors?.[0]?.message ?? 'OAuth sign-up failed.');
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isLoaded) return;
    setError('');
    setLoading(true);
    try {
      await signUp.create({ firstName, lastName, emailAddress: email, password });
      await signUp.prepareEmailAddressVerification({ strategy: 'email_code' });
      setStep('verify');
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(clerkErr.errors?.[0]?.message ?? 'Something went wrong.');
    } finally {
      setLoading(false);
    }
  };

  const handleInviteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isLoaded || !ticket || loading) return;
    setError('');
    setLoading(true);
    try {
      const result = await signUp.create({ strategy: 'ticket', ticket, firstName, lastName, password });

      if (result.status === 'complete') {
        await setActiveSession({ session: result.createdSessionId, beforeEmit: () => router.push('/login') });
        return;
      }

      if (result.status === 'missing_requirements') {
        const updated = await signUp.update({ firstName, lastName, password });
        if (updated.status === 'complete') {
          await setActiveSession({ session: updated.createdSessionId, beforeEmit: () => router.push('/login') });
        }
      }
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(clerkErr.errors?.[0]?.message ?? 'Could not accept invitation. The link may have expired.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isLoaded) return;
    setError('');
    setLoading(true);
    try {
      const result = await signUp.attemptEmailAddressVerification({ code });
      if (result.status === 'complete') {
        await setActiveSession({ session: result.createdSessionId });
        setStep('setup');
      }
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(clerkErr.errors?.[0]?.message ?? 'Invalid verification code.');
    } finally {
      setLoading(false);
    }
  };

  const handleSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!orgListLoaded || !orgType || !orgName.trim() || loading) return;
    setLoading(true);
    setError('');
    try {
      const org = await createOrganization({ name: orgName.trim() });
      await setActiveOrg({ organization: org.id });
      const res = await fetch('/api/org/setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type: orgType }),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.error ?? 'Failed to configure organization.');
      }
      window.location.href = ORG_ROUTES[orgType];
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(
        clerkErr.errors?.[0]?.message ?? (err instanceof Error ? err.message : 'Failed to create organization.')
      );
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card animate-fade-in">
        <div className="auth-header">
          <div className="logo-wrapper">
            <Image src="/logo.png" alt="Phoenix" width={52} height={52} />
          </div>
          <h1>Phoenix Platform</h1>
          <p className="auth-subtitle">
            {step === 'form' && 'Create your account to get started.'}
            {step === 'invite' && "You've been invited — set up your account."}
            {step === 'verify' && 'Check your email for a verification code.'}
            {step === 'setup' && 'One last step — set up your organization.'}
          </p>
        </div>

        {/* invitation sign-up */}
        {step === 'invite' && (
          <form className="auth-form" onSubmit={handleInviteSubmit}>
            <div className="invite-notice">
              Your email address is already verified from the invitation link. Choose a name and password to finish
              setting up your account.
            </div>

            <div className="form-row">
              <div className="form-field">
                <label htmlFor="invFirst">First name</label>
                <input
                  id="invFirst"
                  className="form-input"
                  type="text"
                  placeholder="Jane"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  autoFocus
                  required
                  disabled={loading}
                />
              </div>
              <div className="form-field">
                <label htmlFor="invLast">Last name</label>
                <input
                  id="invLast"
                  className="form-input"
                  type="text"
                  placeholder="Smith"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  required
                  disabled={loading}
                />
              </div>
            </div>

            <div className="form-field">
              <label htmlFor="invPassword">Password</label>
              <input
                id="invPassword"
                className="form-input"
                type="password"
                placeholder="8+ characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
                disabled={loading}
              />
            </div>

            {error && <p className="auth-error">{error}</p>}

            <button
              className="submit-btn"
              type="submit"
              disabled={loading || !firstName.trim() || !lastName.trim() || !password}
            >
              {loading ? 'Setting up account…' : 'Accept Invitation'}
            </button>
          </form>
        )}

        {/* regular sign-up */}
        {step === 'form' && (
          <>
            <button className="oauth-btn" onClick={handleOAuth} type="button" disabled={loading}>
              <GoogleIcon />
              {loading ? 'Redirecting…' : 'Continue with Google'}
            </button>

            <div className="auth-divider">
              <span>or continue with email</span>
            </div>

            <form className="auth-form" onSubmit={handleSubmit}>
              <div className="form-row">
                <div className="form-field">
                  <label htmlFor="firstName">First name</label>
                  <input
                    id="firstName"
                    className="form-input"
                    type="text"
                    placeholder="Jane"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    required
                  />
                </div>
                <div className="form-field">
                  <label htmlFor="lastName">Last name</label>
                  <input
                    id="lastName"
                    className="form-input"
                    type="text"
                    placeholder="Smith"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="form-field">
                <label htmlFor="email">Email address</label>
                <input
                  id="email"
                  className="form-input"
                  type="email"
                  placeholder="jane@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div className="form-field">
                <label htmlFor="password">Password</label>
                <input
                  id="password"
                  className="form-input"
                  type="password"
                  placeholder="8+ characters"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={8}
                />
              </div>

              {error && <p className="auth-error">{error}</p>}

              <button className="submit-btn" type="submit" disabled={loading}>
                {loading ? 'Creating account…' : 'Create Account'}
              </button>
            </form>
          </>
        )}

        {/* email verification */}
        {step === 'verify' && (
          <form className="verify-step" onSubmit={handleVerify}>
            <p className="verify-hint">
              We sent a 6-digit code to <strong>{email}</strong>. Enter it below to verify your account.
            </p>
            <div className="form-field">
              <label htmlFor="code">Verification code</label>
              <input
                id="code"
                className="form-input"
                type="text"
                inputMode="numeric"
                placeholder="123456"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                maxLength={6}
              />
            </div>
            {error && <p className="auth-error">{error}</p>}
            <button className="submit-btn" type="submit" disabled={loading}>
              {loading ? 'Verifying…' : 'Verify Email'}
            </button>
          </form>
        )}

        {/* org setup */}
        {step === 'setup' && (
          <form className="auth-form" onSubmit={handleSetup}>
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
                autoFocus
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
                  <FlaskConical size={22} strokeWidth={1.5} />
                  <strong>Sponsor</strong>
                  <small>Research sponsor managing clinical sites</small>
                </button>
                <button
                  type="button"
                  className={`type-option${orgType === 'site' ? ' selected' : ''}`}
                  onClick={() => setOrgType('site')}
                  disabled={loading}
                >
                  <Building2 size={22} strokeWidth={1.5} />
                  <strong>Clinical Site</strong>
                  <small>Hospital or clinic participating in studies</small>
                </button>
              </div>
            </div>

            {error && <p className="auth-error">{error}</p>}

            <button
              className="submit-btn"
              type="submit"
              disabled={loading || !orgListLoaded || !orgName.trim() || !orgType}
            >
              {loading ? 'Setting up…' : !orgListLoaded ? 'Loading…' : 'Continue to Dashboard'}
            </button>
          </form>
        )}

        {step !== 'invite' && (
          <p className="auth-footer">
            Already have an account? <Link href="/">Sign in →</Link>
          </p>
        )}
      </div>
    </div>
  );
}

export default function SignUp() {
  return (
    <Suspense>
      <SignUpContent />
    </Suspense>
  );
}
