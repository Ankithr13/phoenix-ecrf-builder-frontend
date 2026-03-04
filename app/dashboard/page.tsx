'use client';

import React from 'react';
import DashboardLayout from '../components/dashboardlayout';

export default function DashboardPage() {
  return (
    <DashboardLayout role="Sponsor">
      <div style={{ display: 'grid', gridTemplateColumns: '1.6fr 1fr', gap: '40px' }}>
        {/* COLUMN 1: Trials & Activity */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
          {/* Trials Section */}
          <div
            style={{
              backgroundColor: '#F9FAFB',
              height: '320px',
              borderRadius: '12px',
              border: '1px solid #E5E7EB',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '28px',
              fontWeight: 'bold',
              color: '#9CA3AF',
            }}
          >
            Trials
          </div>

          {/* Action Buttons Row */}
          <div style={{ display: 'flex', gap: '20px' }}>
            <button
              style={{
                flex: 1,
                height: '72px',
                backgroundColor: '#FFBF65',
                border: 'none',
                borderRadius: '8px',
                fontWeight: '800',
                fontSize: '18px',
                cursor: 'pointer',
                boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
              }}
            >
              Submit trial
            </button>
            <button
              style={{
                flex: 1,
                height: '72px',
                backgroundColor: '#FFBF65',
                border: 'none',
                borderRadius: '8px',
                fontWeight: '800',
                fontSize: '18px',
                cursor: 'pointer',
                boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
              }}
            >
              Manage trials
            </button>
          </div>

          {/* Activity Section */}
          <div
            style={{
              backgroundColor: '#F9FAFB',
              height: '200px',
              borderRadius: '12px',
              border: '1px solid #E5E7EB',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '22px',
              fontWeight: 'bold',
              color: '#9CA3AF',
            }}
          >
            Activity stream
          </div>
        </div>

        {/* COLUMN 2: Messages */}
        <div
          style={{
            backgroundColor: '#F9FAFB',
            borderRadius: '12px',
            border: '1px solid #E5E7EB',
            minHeight: '600px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            textAlign: 'center',
            padding: '40px',
          }}
        >
          <p style={{ fontWeight: '800', fontSize: '24px', color: '#4B5563', lineHeight: '1.5' }}>
            messages
            <br />
            with sites
          </p>
        </div>
      </div>
    </DashboardLayout>
  );
}
