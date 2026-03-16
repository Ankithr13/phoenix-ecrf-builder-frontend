import React from 'react';
import Image from 'next/image';

export default function DashboardLayout({ children, role }: { children: React.ReactNode; role: string }) {
  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: '#F9FAFB' }}>
      {/* Sidebar - Persistent Global Navigation */}
      <aside style={{ width: '280px', backgroundColor: '#FFECDA', padding: '40px 30px', flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '60px' }}>
          <Image src="/logo.png" alt="Logo" width={40} height={40} />
          <div>
            <h1 style={{ fontSize: '18px', fontWeight: '700', margin: 0 }}>Phoenix Engage</h1>
            <p style={{ fontSize: '11px', color: '#666' }}>Clinical Matching Service</p>
          </div>
        </div>
        <nav style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {['Home', 'Account', 'My Trials'].map((item) => (
            <a key={item} href="#" style={{ padding: '12px', fontWeight: '700', color: '#333', textDecoration: 'none' }}>
              {item}
            </a>
          ))}
        </nav>
      </aside>

      {/* Main Content Area */}
      <main style={{ flex: 1, padding: '40px 60px', overflowY: 'auto' }}>
        {children}
      </main>
    </div>
  );
}