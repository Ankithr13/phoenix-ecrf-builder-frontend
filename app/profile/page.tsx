'use client';

import { useEffect, useState } from 'react';
import { useUser } from '@clerk/nextjs';
import { Check } from 'lucide-react';
import './Profile.css';

export default function ProfilePage() {
  const { isLoaded, user } = useUser();

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  // Pre-fill from Clerk once loaded
  useEffect(() => {
    if (isLoaded && user) {
      setFirstName(user.firstName ?? '');
      setLastName(user.lastName ?? '');
    }
  }, [isLoaded, user]);

  if (!isLoaded || !user) return null;

  const isDirty =
    firstName.trim() !== (user.firstName ?? '') ||
    lastName.trim() !== (user.lastName ?? '');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isDirty || saving) return;
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      await user.update({ firstName: firstName.trim(), lastName: lastName.trim() });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err: unknown) {
      const clerkErr = err as { errors?: { message: string }[] };
      setError(clerkErr.errors?.[0]?.message ?? 'Failed to save changes.');
    } finally {
      setSaving(false);
    }
  };

  const initials = user.firstName
    ? `${user.firstName[0]}${user.lastName?.[0] ?? ''}`.toUpperCase()
    : user.primaryEmailAddress?.emailAddress?.[0]?.toUpperCase() ?? '?';

  return (
    <div className="profile-page">
      <div className="profile-header">
        <div className="profile-breadcrumb">Settings</div>
        <h1>Profile</h1>
      </div>

      <div className="profile-card">
        <div className="profile-avatar-row">
          <div className="profile-avatar">{initials}</div>
          <div className="profile-avatar-info">
            <span className="profile-display-name">
              {user.firstName
                ? `${user.firstName} ${user.lastName ?? ''}`.trim()
                : '—'}
            </span>
            <span className="profile-email">
              {user.primaryEmailAddress?.emailAddress}
            </span>
          </div>
        </div>

        <div className="profile-divider" />

        <form onSubmit={handleSubmit} className="profile-form">
          <h2>Personal information</h2>

          <div className="form-row">
            <div className="form-field">
              <label htmlFor="firstName">First name</label>
              <input
                id="firstName"
                className="form-input"
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                required
                disabled={saving}
              />
            </div>
            <div className="form-field">
              <label htmlFor="lastName">Last name</label>
              <input
                id="lastName"
                className="form-input"
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                disabled={saving}
              />
            </div>
          </div>

          <div className="form-field">
            <label>Email address</label>
            <input
              className="form-input"
              type="email"
              value={user.primaryEmailAddress?.emailAddress ?? ''}
              disabled
              readOnly
            />
            <span className="field-hint">Email cannot be changed here.</span>
          </div>

          {error && <p className="profile-error">{error}</p>}

          <div className="form-actions">
            <button
              type="submit"
              className="save-btn"
              disabled={!isDirty || saving}
            >
              {saved ? (
                <>
                  <Check size={15} />
                  Saved
                </>
              ) : saving ? (
                'Saving…'
              ) : (
                'Save changes'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
