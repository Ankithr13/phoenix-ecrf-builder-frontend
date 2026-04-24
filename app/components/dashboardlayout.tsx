'use client';
import React, { useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useOrganization, useClerk } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';

export default function DashboardLayout({ children }: { children: React.ReactNode; role?: string }) {
  const pathname = usePathname();
  const { membership } = useOrganization();
  const { signOut } = useClerk();
  const router = useRouter();
  const isAdmin = membership?.role === 'org:admin';

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: '#F9FAFB' }}>
      {/* Sidebar */}
      <aside
        style={{
          width: '280px',
          backgroundColor: '#FFECDA',
          padding: '40px 30px',
          flexShrink: 0,
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {/* Logo Section */}
        <Link href="/dashboard" style={logoContainerStyle}>
          <Image src="/logo.png" alt="Logo" width={40} height={40} />
          <div>
            <h1 style={{ fontSize: '18px', fontWeight: '700', margin: 0 }}>Phoenix Engage</h1>
            <p style={{ fontSize: '11px', color: '#666' }}>Clinical Matching Service</p>
          </div>
        </Link>

        {/* Navigation Section */}
        <nav style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <NavLink href="/dashboard" label="Home" active={pathname === '/dashboard'} />
          <NavLink href="/dashboard/account" label="Account" active={pathname === '/dashboard/account'} />
          <NavLink href="/dashboard/trials" label="My Trials" active={pathname === '/dashboard/trials'} />
          {isAdmin && <NavLink href="/admin" label="Admin Panel" active={pathname.startsWith('/admin')} />}
        </nav>

        <div style={{ marginTop: 'auto', paddingTop: '40px' }}>
          <button
            onClick={() => signOut(() => router.push('/'))}
            style={{
              width: '100%',
              padding: '12px 16px',
              borderRadius: '12px',
              border: '1px solid #E5E7EB',
              background: 'white',
              cursor: 'pointer',
              fontWeight: '700',
              color: '#6B7280',
              fontSize: '14px',
            }}
          >
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main style={{ flex: 1, padding: '40px 60px', overflowY: 'auto' }}>{children}</main>
    </div>
  );
}

// Sub-component for individual Nav Links to handle Hover State
function NavLink({ href, label, active }: { href: string; label: string; active: boolean }) {
  const [isHovered, setIsHovered] = useState(false);

  const style = {
    padding: '12px 16px',
    fontWeight: '700',
    color: '#333',
    textDecoration: 'none',
    borderRadius: '12px',
    display: 'block',
    transition: 'all 0.2s ease',
    // Logic: If active, dark orange. If hovered, light orange. Otherwise, transparent.
    backgroundColor: active ? '#FFD8B4' : isHovered ? '#FFF3E6' : 'transparent',
    // Move the text slightly right on hover for a "pro" feel
    transform: isHovered ? 'translateX(4px)' : 'translateX(0)',
  };

  return (
    <Link href={href} style={style} onMouseEnter={() => setIsHovered(true)} onMouseLeave={() => setIsHovered(false)}>
      {label}
    </Link>
  );
}

const logoContainerStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: '12px',
  marginBottom: '60px',
  textDecoration: 'none',
  color: 'inherit',
  cursor: 'pointer',
};
