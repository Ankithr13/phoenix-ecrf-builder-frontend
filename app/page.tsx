'use client';

import React, { useState } from 'react';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { Building2, Hospital, ArrowRight, ArrowLeft } from 'lucide-react';

export default function LoginPage() {
  const [view, setView] = useState<'selection' | 'credentials'>('selection');
  const [role, setRole] = useState('');
  const router = useRouter();

  const handleRoleClick = (selectedRole: string) => {
    setRole(selectedRole);
    setView('credentials');
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: '#FFFFFF' }}>
      
      {/* LEFT PANEL: Branding & Context (50% Balanced Split) */}
      <section style={{ 
        flex: 1, 
        backgroundColor: '#FFECDA', 
        padding: '60px 80px', 
        display: 'flex', 
        flexDirection: 'column', 
        justifyContent: 'center'
      }}>
        {/* RESTORED: Original Logo + Text Stack */}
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

      {/* RIGHT PANEL: Interactive Login Area */}
      <section style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '60px' }}>
        <div style={{ maxWidth: '460px', width: '100%' }}>
          
          {view === 'selection' ? (
            <>
              <h2 style={{ fontSize: '28px', fontWeight: '800', marginBottom: '8px', color: '#111827' }}>Sign In</h2>
              <p style={{ color: '#6B7280', marginBottom: '32px', fontWeight: '500' }}>Choose your portal to continue</p>
              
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
            </>
          ) : (
            <>
              <button 
                onClick={() => setView('selection')}
                style={{ background: 'none', border: 'none', color: '#6B7280', display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', marginBottom: '24px', padding: 0, fontWeight: '700' }}
              >
                <ArrowLeft size={16} /> Back to selection
              </button>
              
              <h2 style={{ fontSize: '28px', fontWeight: '800', marginBottom: '32px' }}>{role} Login</h2>
              
              <form onSubmit={(e) => { e.preventDefault(); router.push('/dashboard'); }}>
                <div style={{ marginBottom: '20px' }}>
                  <label style={labelStyle}>Email Address</label>
                  <input type="email" placeholder="name@company.com" style={inputStyle} required />
                </div>
                <div style={{ marginBottom: '32px' }}>
                  <label style={labelStyle}>Password</label>
                  <input type="password" placeholder="••••••••" style={inputStyle} required />
                </div>
                <button type="submit" style={submitButtonStyle}>
                  Sign In to Workspace
                </button>
              </form>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

/* --- High-Impact Button Component --- */

const PortalButton = ({ title, desc, icon, onClick }: any) => (
  <button 
    onClick={onClick}
    style={{
      display: 'flex',
      alignItems: 'center',
      textAlign: 'left',
      width: '100%',
      padding: '32px', // Large footprint to balance the screen
      borderRadius: '20px',
      border: '2px solid #F3F4F6',
      cursor: 'pointer',
      backgroundColor: '#FFFFFF',
      transition: 'all 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
      gap: '24px',
      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05)'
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
    <div style={{ color: '#FFBF65', backgroundColor: '#FFF7ED', padding: '16px', borderRadius: '14px' }}>
      {icon}
    </div>
    <div style={{ flex: 1 }}>
      <h4 style={{ margin: 0, fontSize: '19px', fontWeight: '800', color: '#111827' }}>{title}</h4>
      <p style={{ margin: '4px 0 0 0', fontSize: '14px', color: '#6B7280', fontWeight: '500' }}>{desc}</p>
    </div>
    <ArrowRight size={22} color="#D1D5DB" />
  </button>
);

const labelStyle = {
  display: 'block',
  fontSize: '12px',
  fontWeight: '800',
  marginBottom: '8px',
  color: '#374151',
  textTransform: 'uppercase' as const,
  letterSpacing: '1px'
};

const inputStyle = {
  width: '100%',
  padding: '16px',
  borderRadius: '12px',
  border: '2px solid #E5E7EB',
  fontSize: '16px',
  outline: 'none',
  boxSizing: 'border-box' as const
};

const submitButtonStyle = {
  width: '100%',
  padding: '20px',
  backgroundColor: '#FFBF65',
  border: 'none',
  borderRadius: '12px',
  fontSize: '16px',
  fontWeight: '800',
  cursor: 'pointer',
  transition: 'background-color 0.2s'
};