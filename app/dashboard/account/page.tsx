'use client';

import React from 'react';
import DashboardLayout from '../../components/dashboardlayout';
import { Building2, Globe, ShieldCheck, Activity, ExternalLink, Bookmark, ChevronRight } from 'lucide-react';

/* --- MINI COMPONENTS --- */

interface TrialRowProps {
  id: string;
  name: string;
  phase: string;
  status: string; // Added to fix the 'Property status does not exist' error
  sites: number | string;
}

interface SavedSiteRowProps {
  name: string;
  score: string;
}

const TrialRow = ({ id, name, phase, sites }: TrialRowProps) => (
  <div style={rowStyle}>
    <div style={{ width: '100px', fontSize: '11px', fontWeight: '750', color: '#9CA3AF' }}>{id}</div>
    <div style={{ flex: 1, fontWeight: '750', fontSize: '14px', color: '#111827' }}>{name}</div>
    <div style={{ width: '80px', fontSize: '12px', color: '#6B7280' }}>{phase}</div>
    <div
      style={{
        width: '80px',
        textAlign: 'right',
        fontSize: '12px',
        fontWeight: '700',
        color: '#FB923C',
      }}
    >
      {sites} Sites
    </div>
  </div>
);

const SavedSiteRow = ({ name, score }: SavedSiteRowProps) => (
  <div style={hubRow}>
    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
      <Bookmark size={12} fill="#111827" color="#111827" />
      <span style={{ fontSize: '13px', fontWeight: '600', color: '#374151' }}>{name}</span>
    </div>
    <span style={miniScore}>{score}</span>
  </div>
);

export default function SponsorProfilePage() {
  const phoenixOrange = '#FB923C';

  return (
    <DashboardLayout role="Sponsor">
      {/* BRAND IDENTITY HEADER */}
      <header style={headerSection}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '32px', flex: 1 }}>
          <div style={logoSquare}>
            <Building2 size={40} color={phoenixOrange} />
          </div>
          <div>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '12px',
                marginBottom: '6px',
              }}
            >
              <h1 style={sponsorTitle}>Phoenix Labs</h1>
              <div style={verifiedBadge}>
                <ShieldCheck size={14} /> Global Enterprise
              </div>
            </div>
            <div style={metaGrid}>
              <div style={metaItem}>
                <Globe size={14} color={phoenixOrange} /> phoenix-labs.com
              </div>
              <div style={metaItem}>
                <Activity size={14} color={phoenixOrange} /> Oncology & Rare Disease
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* TWO-COLUMN OPERATIONAL GRID */}
      <div style={layoutGrid}>
        {/* LEFT COLUMN: PRIMARY CONTENT */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '48px' }}>
          {/* TRIAL PIPELINE SECTION */}
          <section>
            <div style={sectionHeader}>
              <h3 style={sectionTitleFixed}>Active Protocol Master List</h3>
              <button style={textLinkBtn}>
                Full Pipeline <ExternalLink size={12} />
              </button>
            </div>
            <div style={terminalBox}>
              <TrialRow id="PH-2026-01" name="AX-902 Immunotherapy" phase="Phase III" status="Active" sites="42" />
              <TrialRow id="PH-2026-04" name="AX-412 Pediatric Crohn's" phase="Phase II" status="Startup" sites="12" />
              <TrialRow id="PH-2025-09" name="AX-110 Neural Fibrosis" phase="Phase I" status="Closing" sites="6" />
              <TrialRow id="PH-2024-12" name="PX-88 Gene Therapy" phase="Phase II" status="Data Cleaning" sites="15" />
            </div>
          </section>

          {/* THERAPEUTIC CAPABILITIES */}
          <section>
            <h3 style={{ ...sectionTitleFixed, marginBottom: '20px' }}>Clinical Specializations</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
              <div style={capabilityCard}>
                <div style={capHeader}>Solid Tumors</div>
                <div style={capBody}>Advanced expertise in HER2+ and Triple Negative Breast Cancer protocols.</div>
              </div>
              <div style={capabilityCard}>
                <div style={capHeader}>Orphan Drugs</div>
                <div style={capBody}>Dedicated rare disease unit specializing in small-cohort recruitment.</div>
              </div>
            </div>
          </section>
        </div>

        {/* RIGHT COLUMN: BOOKMARKS */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <section>
            <h3 style={sectionTitleFixed}>Compliance & Saved Sites</h3>
            <div style={sidebarHubBox}>
              <div style={hubHeader}>Bookmarked Site Pool</div>
              <div style={hubContent}>
                <SavedSiteRow name="Mayo Clinic" score="94%" />
                <SavedSiteRow name="MD Anderson" score="88%" />
                <SavedSiteRow name="Cleveland Clinic" score="91%" />
                <SavedSiteRow name="Johns Hopkins" score="85%" />
                <SavedSiteRow name="Stanford Medicine" score="90%" />
                <SavedSiteRow name="UCSF Health" score="87%" />
              </div>
              <button style={hubFooterBtn}>
                Manage Talent Pool <ChevronRight size={14} />
              </button>
            </div>
          </section>

          <div style={sidebarFooterNote}>
            Direct communication with sites is managed via the Site Correspondence tool on individual profiles.
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

/* --- STYLES --- */

const layoutGrid: React.CSSProperties = {
  display: 'grid',
  gridTemplateColumns: '1fr 310px',
  gap: '64px',
  alignItems: 'start',
};
const sectionTitleFixed: React.CSSProperties = {
  fontSize: '11px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase',
  letterSpacing: '1px',
  margin: '0 0 16px 0',
};
const sectionHeader: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  marginBottom: '20px',
};
const headerSection: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  paddingBottom: '48px',
  borderBottom: '1px solid #F3F4F6',
  marginBottom: '48px',
};
const logoSquare: React.CSSProperties = {
  width: '80px',
  height: '80px',
  backgroundColor: '#FFECDA',
  borderRadius: '20px',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const sponsorTitle: React.CSSProperties = {
  fontSize: '32px',
  fontWeight: '750',
  color: '#111827',
  margin: 0,
  letterSpacing: '-0.8px',
};
const verifiedBadge: React.CSSProperties = {
  backgroundColor: '#ECFDF5',
  color: '#059669',
  fontSize: '10px',
  fontWeight: '750',
  padding: '4px 10px',
  borderRadius: '20px',
  textTransform: 'uppercase',
  display: 'flex',
  alignItems: 'center',
  gap: '4px',
};
const metaGrid: React.CSSProperties = { display: 'flex', gap: '24px' };
const metaItem: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  fontSize: '13px',
  fontWeight: '600',
  color: '#6B7280',
};
const terminalBox: React.CSSProperties = {
  border: '1px solid #E5E7EB',
  borderRadius: '16px',
  overflow: 'hidden',
  backgroundColor: 'white',
};
const rowStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  padding: '18px 24px',
  borderBottom: '1px solid #F3F4F6',
};
const capabilityCard: React.CSSProperties = {
  padding: '24px',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  backgroundColor: '#F9FAFB',
};
const capHeader: React.CSSProperties = {
  fontSize: '14px',
  fontWeight: '750',
  color: '#111827',
  marginBottom: '8px',
};
const capBody: React.CSSProperties = {
  fontSize: '13px',
  color: '#6B7280',
  lineHeight: '1.5',
};
const sidebarHubBox: React.CSSProperties = {
  border: '1px solid #E5E7EB',
  borderRadius: '16px',
  backgroundColor: 'white',
  overflow: 'hidden',
};
const hubHeader: React.CSSProperties = {
  padding: '14px 18px',
  backgroundColor: '#F9FAFB',
  borderBottom: '1px solid #E5E7EB',
  fontSize: '12px',
  fontWeight: '750',
  color: '#6B7280',
};
const hubContent: React.CSSProperties = { padding: '8px 0' };
const hubRow: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  padding: '14px 18px',
  borderBottom: '1px solid #F9FAFB',
};
const hubFooterBtn: React.CSSProperties = {
  width: '100%',
  padding: '14px',
  border: 'none',
  borderTop: '1px solid #E5E7EB',
  backgroundColor: 'white',
  fontSize: '11px',
  fontWeight: '750',
  color: '#FB923C',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '4px',
  textTransform: 'uppercase',
};
const miniScore: React.CSSProperties = {
  fontSize: '10px',
  fontWeight: '750',
  color: '#10B981',
  backgroundColor: '#ECFDF5',
  padding: '2px 8px',
  borderRadius: '6px',
};
const textLinkBtn: React.CSSProperties = {
  background: 'none',
  border: 'none',
  color: '#FB923C',
  fontWeight: '750',
  fontSize: '12px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  gap: '4px',
};
const sidebarFooterNote: React.CSSProperties = {
  fontSize: '12px',
  color: '#9CA3AF',
  lineHeight: '1.5',
  padding: '0 8px',
};
