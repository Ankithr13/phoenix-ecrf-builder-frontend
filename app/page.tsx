'use client';

import React, { useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';

export default function LoginPage() {
  const [view, setView] = useState<'selection' | 'credentials'>('selection');
  const [role, setRole] = useState('');
  const router = useRouter();

  const handleRoleClick = (selectedRole: string) => {
    setRole(selectedRole);
    setView('credentials');
  };

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();
    // This will take you to the dashboard route we just set up
    router.push('/dashboard');
  };

  return (
    <div className="login">
      {/* Left Panel: Branding */}
      <section className="left">
        <div className="brand">
          <Image src="/logo.png" alt="Logo" width={48} height={48} />
          <div>
            <h1>Phoenix Engage</h1>
            <span>Clinical Matching Service</span>
          </div>
        </div>
        <h2 className="headline">Securely store files and find clinical sites.</h2>
        <p className="subtext">Log in to get started</p>
      </section>

      {/* Right Panel: Interactive Area */}
      <section className="right">
        {/* The form-container ensures the width stays consistent with the Figma buttons */}
        <div className="form-container" style={{ maxWidth: '400px', width: '100%', margin: '0 auto' }}>
          {view === 'selection' ? (
            <>
              <h2 className="signin">Sign In</h2>
              <div className="actions">
                <button onClick={() => handleRoleClick('Sponsor')}>Sponsors</button>
                <button onClick={() => handleRoleClick('Sponsor Reviewer')}>Sponsor Reviewer</button>
                <button onClick={() => handleRoleClick('Site Lead')}>Site Lead</button>
                <button onClick={() => handleRoleClick('Site Staff')}>Site Staff</button>
              </div>
            </>
          ) : (
            <>
              <h2 className="signin">{role} Login</h2>
              <form className="credential-form" onSubmit={handleLogin}>
                <div
                  className="input-group"
                  style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '20px' }}
                >
                  <label htmlFor="username" style={{ fontWeight: '600', textAlign: 'left' }}>
                    Username
                  </label>
                  <input type="text" id="username" placeholder="Enter your username" className="login-input" required />
                </div>

                <div
                  className="input-group"
                  style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '24px' }}
                >
                  <label htmlFor="password" style={{ fontWeight: '600', textAlign: 'left' }}>
                    Password
                  </label>
                  <input
                    type="password"
                    id="password"
                    placeholder="Enter your password"
                    className="login-input"
                    required
                  />
                </div>

                <button type="submit" className="login-submit-btn">
                  Login
                </button>

                <p
                  className="back-link"
                  onClick={() => setView('selection')}
                  style={{ cursor: 'pointer', marginTop: '20px', textAlign: 'center' }}
                >
                  ← Back to role selection
                </p>
              </form>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
