'use client';

import React, { useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Building2, Hospital, ArrowRight, ArrowLeft } from 'lucide-react';

interface PortalButtonProps {
  title: string;
  desc: string;
  icon: React.ReactNode;
  onClick: () => void;
}

export default function LoginPage() {
  const [view, setView] = useState<'selection' | 'credentials'>('selection');
  const [role, setRole] = useState('');
  const router = useRouter();

  const classicPeach = '#FFECDA';
  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';

  const handleRoleClick = (selectedRole: string) => {
    setRole(selectedRole);
    setView('credentials');
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: '#FFFFFF' }}>
      {/* LEFT PANEL */}
      <section
        style={{
          flex: 1,
          backgroundColor: classicPeach,
          padding: '80px 100px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px', marginBottom: '48px' }}>
          <Image src="/logo.png" alt="Logo" width={40} height={40} />
          <div>
            <h1
              style={{ fontSize: '20px', fontWeight: '750', margin: 0, color: phoenixBlack, letterSpacing: '-0.3px' }}
            >
              Phoenix Engage
            </h1>
            <span
              style={{
                fontSize: '11px',
                color: phoenixOrange,
                fontWeight: '700',
                textTransform: 'uppercase',
                letterSpacing: '0.8px',
              }}
            >
              Clinical Matching Service
            </span>
          </div>
        </div>

        <h2
          style={{
            fontSize: '38px',
            fontWeight: '750',
            lineHeight: '1.2',
            color: phoenixBlack,
            maxWidth: '460px',
            letterSpacing: '-0.8px',
          }}
        >
          Securely store files and find clinical sites.
        </h2>
      </section>

      {/* RIGHT PANEL */}
      <section style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '60px' }}>
        <div style={{ maxWidth: '420px', width: '100%' }}>
          {view === 'selection' ? (
            <>
              <div style={sectionLabel}>Portal Selection</div>
              <h2 style={formTitle}>Welcome Back</h2>
              <p style={formSubtext}>Please select your workspace to continue.</p>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <PortalButton
                  title="Sponsor Portal"
                  desc="Biotech, Pharma, and CRO Management"
                  icon={<Building2 size={20} />}
                  onClick={() => handleRoleClick('Sponsor')}
                />
                <PortalButton
                  title="Clinical Site Portal"
                  desc="Research Sites and Investigators"
                  icon={<Hospital size={20} />}
                  onClick={() => handleRoleClick('Clinical Site')}
                />
              </div>
            </>
          ) : (
            <>
              <button onClick={() => setView('selection')} style={backBtnLink}>
                <ArrowLeft size={14} /> Back to selection
              </button>

              <div style={sectionLabel}>{role} Access</div>
              <h2 style={formTitle}>Account Login</h2>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  router.push('/dashboard');
                }}
              >
                <div style={{ marginBottom: '28px' }}>
                  <label htmlFor="email-input" style={labelStyle}>
                    Corporate Email
                  </label>
                  <input
                    id="email-input"
                    type="email"
                    placeholder="name@organization.com"
                    style={inputStyle}
                    required
                  />
                </div>

                <div style={{ marginBottom: '40px' }}>
                  <label htmlFor="password-input" style={labelStyle}>
                    Password
                  </label>
                  <input id="password-input" type="password" placeholder="••••••••" style={inputStyle} required />
                </div>

                <button type="submit" style={orangeSubmitBtn}>
                  Sign In
                </button>
              </form>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

const PortalButton = ({ title, desc, icon, onClick }: PortalButtonProps) => (
  <button
    onClick={onClick}
    style={{
      display: 'flex',
      alignItems: 'center',
      textAlign: 'left',
      width: '100%',
      padding: '28px 30px',
      borderRadius: '20px',
      border: '1.5px solid #F3F4F6',
      cursor: 'pointer',
      backgroundColor: '#FFFFFF',
      transition: 'all 0.2s ease',
      gap: '20px',
      boxShadow: 'none',
    }}
    onMouseEnter={(e) => {
      e.currentTarget.style.borderColor = '#FB923C';
      e.currentTarget.style.backgroundColor = '#FFFBF9';
    }}
    onMouseLeave={(e) => {
      e.currentTarget.style.borderColor = '#F3F4F6';
      e.currentTarget.style.backgroundColor = '#FFFFFF';
    }}
  >
    <div style={{ color: '#FB923C', backgroundColor: '#FFF7ED', padding: '12px', borderRadius: '12px' }}>{icon}</div>
    <div style={{ flex: 1 }}>
      <h4 style={{ margin: 0, fontSize: '16px', fontWeight: '700', color: '#111827' }}>{title}</h4>
      <p style={{ margin: '4px 0 0 0', fontSize: '13px', color: '#6B7280', fontWeight: '500' }}>{desc}</p>
    </div>
    <ArrowRight size={18} color="#D1D5DB" />
  </button>
);

// Styles
const sectionLabel = {
  fontSize: '11px',
  fontWeight: '750' as const,
  color: '#FB923C',
  textTransform: 'uppercase' as const,
  letterSpacing: '1.2px',
  marginBottom: '10px',
};

const formTitle = {
  fontSize: '28px',
  fontWeight: '750' as const,
  marginBottom: '12px',
  color: '#111827',
  letterSpacing: '-0.5px',
};

const formSubtext = {
  color: '#6B7280',
  marginBottom: '40px',
  fontWeight: '500',
  fontSize: '15px',
};

const backBtnLink: React.CSSProperties = {
  background: 'none',
  border: 'none',
  color: '#9CA3AF',
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  cursor: 'pointer',
  marginBottom: '32px',
  padding: 0,
  fontWeight: '700',
  fontSize: '11px',
  textTransform: 'uppercase',
  letterSpacing: '0.8px',
};

const labelStyle = {
  display: 'block',
  fontSize: '11px',
  fontWeight: '750' as const,
  marginBottom: '10px',
  color: '#4B5563',
  textTransform: 'uppercase' as const,
  letterSpacing: '0.8px',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '16px',
  borderRadius: '12px',
  border: '1.5px solid #E5E7EB',
  fontSize: '15px',
  fontWeight: '500',
  outline: 'none',
  boxSizing: 'border-box',
};

const orangeSubmitBtn: React.CSSProperties = {
  width: '100%',
  padding: '18px',
  backgroundColor: '#FB923C',
  border: 'none',
  borderRadius: '12px',
  fontSize: '15px',
  fontWeight: '750',
  color: '#FFFFFF',
  cursor: 'pointer',
  transition: 'opacity 0.2s ease',
  boxShadow: 'none',
};
