'use client';
import { useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import DashboardLayout from '../components/dashboardlayout';
import {
  ArrowLeft,
  ExternalLink,
  Bookmark,
  CheckCircle2,
  Info,
  Trash2,
  MapPin,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react';

export default function MatchReportPage() {
  const router = useRouter();
  const [deletedIds, setDeletedIds] = useState<number[]>([]);
  const [bookmarks, setBookmarks] = useState<number[]>([]);
  const [isReloading, setIsReloading] = useState(false);

  // Branding Constants
  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  useEffect(() => {
    const savedDeleted = JSON.parse(localStorage.getItem('deletedSites') || '[]');
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    setDeletedIds(savedDeleted);
    setBookmarks(savedBookmarks);
  }, []);

  const topMatches = [
    {
      id: 1,
      name: 'Mayo Clinic',
      location: 'Rochester, MN',
      score: 94,
      reasoning:
        'High historical enrollment in Phase III Oncology. Facility has required -80C cold chain and specialized infusion bays.',
      status: 'Verified Capacity',
    },
    {
      id: 2,
      name: 'MD Anderson',
      location: 'Houston, TX',
      score: 88,
      reasoning:
        'PI has 12 years of immunotherapy experience. Matches 90% exclusion criteria. High patient density in target zip codes.',
      status: 'Highly Compatible',
    },
    {
      id: 3,
      name: 'Johns Hopkins',
      location: 'Baltimore, MD',
      score: 82,
      reasoning:
        'Strong match for patient demographics. Equipment list pending update, but historical data suggests compliance.',
      status: 'Matches Specs',
    },
  ];

  const handleReload = () => {
    setIsReloading(true);
    setTimeout(() => {
      setIsReloading(false);
    }, 1000);
  };

  const handleDelete = (id: number) => {
    if (confirm('Delete this site from consideration?')) {
      const newDeleted = [...deletedIds, id];
      setDeletedIds(newDeleted);
      localStorage.setItem('deletedSites', JSON.stringify(newDeleted));
    }
  };

  const toggleBookmark = (id: number) => {
    const newBookmarks = bookmarks.includes(id) ? bookmarks.filter((b) => b !== id) : [...bookmarks, id];
    setBookmarks(newBookmarks);
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
  };

  const visibleMatches = topMatches.filter((site) => !deletedIds.includes(site.id));

  return (
    <DashboardLayout role="Sponsor">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
        <button onClick={() => router.back()} style={backBtnStyle}>
          <ArrowLeft size={16} /> Edit Criteria
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <button onClick={handleReload} style={reloadBtn}>
            <RefreshCw size={16} style={{ animation: isReloading ? 'spin 1s linear infinite' : 'none' }} />
            {isReloading ? 'Reloading...' : 'Reload Report'}
          </button>
          <div style={reportIdBadge}>
            <span style={{ fontWeight: '750' }}>#</span> REPORT ID: PHX-8821
          </div>
        </div>
      </div>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '750', letterSpacing: '-0.5px', margin: 0 }}>Top Site Matches</h2>
        <p style={{ color: phoenixGray, fontSize: '16px', marginTop: '4px' }}>
          Site ranking based on Protocol <strong>PX-2026</strong> and historical performance data.
        </p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '1.8fr 1fr', gap: '40px' }}>
        <section style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {visibleMatches.map((site) => (
            <div key={site.id} style={cardStyle}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <h3 style={{ fontSize: '22px', fontWeight: '750', margin: 0, color: phoenixBlack }}>{site.name}</h3>
                    <CheckCircle2 size={18} color="#10B981" />
                  </div>
                  <div
                    style={{ display: 'flex', alignItems: 'center', gap: '6px', color: phoenixGray, fontSize: '14px' }}
                  >
                    <MapPin size={14} /> {site.location}
                  </div>
                </div>

                <div style={scoreContainer}>
                  <div style={{ ...scoreLabel, color: site.score > 90 ? '#10B981' : phoenixOrange }}>{site.score}%</div>
                  <div style={matchText}>MATCH</div>
                </div>
              </div>

              <div style={reasoningBox}>
                <div
                  style={{
                    fontWeight: '750',
                    fontSize: '11px',
                    color: phoenixOrange,
                    textTransform: 'uppercase',
                    marginBottom: '8px',
                    letterSpacing: '0.5px',
                  }}
                >
                  Match Analysis
                </div>
                <p style={{ margin: 0, fontSize: '14px', color: '#374151', lineHeight: '1.6', fontWeight: '500' }}>
                  {site.reasoning}
                </p>
              </div>

              <div style={{ display: 'flex', gap: '12px' }}>
                <button onClick={() => router.push(`/dashboard/site/${site.id}`)} style={primaryBtn}>
                  View Full Profile <ExternalLink size={16} />
                </button>

                {/* Bookmarked State - Filled Black */}
                <button
                  onClick={() => toggleBookmark(site.id)}
                  style={{
                    ...iconBtn,
                    borderColor: bookmarks.includes(site.id) ? phoenixBlack : '#E5E7EB',
                    backgroundColor: bookmarks.includes(site.id) ? '#F3F4F6' : 'white',
                  }}
                >
                  <Bookmark
                    size={20}
                    color={bookmarks.includes(site.id) ? phoenixBlack : phoenixGray}
                    fill={bookmarks.includes(site.id) ? phoenixBlack : 'none'}
                  />
                </button>

                <button onClick={() => handleDelete(site.id)} style={{ ...iconBtn, color: '#EF4444' }}>
                  <Trash2 size={20} />
                </button>
              </div>
            </div>
          ))}
        </section>

        <aside>
          <div style={summaryCard}>
            <div style={iconCircle}>
              <Info size={20} color={phoenixBlack} />
            </div>
            <h4 style={{ fontWeight: '750', fontSize: '18px', margin: '0 0 12px 0', color: phoenixBlack }}>
              Report Summary
            </h4>
            <div style={summaryStat}>
              <span style={statLabel}>Total Sites Scanned</span>
              <span style={statValue}>1,240</span>
            </div>
            <div style={summaryStat}>
              <span style={statLabel}>Matching Requirements</span>
              <span style={statValue}>12/12</span>
            </div>
            <div style={{ ...summaryStat, borderBottom: 'none' }}>
              <span style={statLabel}>Shortlisted</span>
              <span style={statValue}>{visibleMatches.length}</span>
            </div>
          </div>

          <div style={compliancePill}>
            <ShieldCheck size={16} color="#10B981" />
            <span style={{ fontSize: '12px', fontWeight: '700', color: '#065F46' }}>GDPR & HIPAA COMPLIANT DATA</span>
          </div>
        </aside>
      </div>
      <style jsx global>{`
        @keyframes spin {
          from {
            transform: rotate(0deg);
          }
          to {
            transform: rotate(360deg);
          }
        }
      `}</style>
    </DashboardLayout>
  );
}

const backBtnStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#9CA3AF',
  fontWeight: '700',
  fontSize: '13px',
};
const reportIdBadge = {
  backgroundColor: '#F3F4F6',
  padding: '6px 12px',
  borderRadius: '8px',
  fontSize: '11px',
  fontWeight: '750',
  color: '#6B7280',
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
};
const cardStyle = {
  backgroundColor: 'white',
  padding: '32px',
  borderRadius: '28px',
  border: '1px solid #E5E7EB',
  position: 'relative' as const,
};
const scoreContainer = { textAlign: 'right' as const, minWidth: '80px' };
const scoreLabel = { fontSize: '32px', fontWeight: '750', lineHeight: '1' };
const matchText = { fontSize: '10px', fontWeight: '750', color: '#9CA3AF', marginTop: '4px', letterSpacing: '1px' };
const reasoningBox = {
  backgroundColor: '#F9FAFB',
  padding: '20px',
  borderRadius: '16px',
  marginTop: '24px',
  marginBottom: '24px',
  borderLeft: '4px solid #FB923C',
};

// MATCHING THE ORANGE - NO BLACK BUTTON
const primaryBtn = {
  flex: 1,
  padding: '14px',
  color: '#111827',
  border: 'none',
  borderRadius: '12px',
  fontWeight: '750',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '8px',
  fontSize: '14px',
  transition: '0.2s',
  backgroundColor: '#FB923C',
};

const iconBtn = {
  width: '48px',
  height: '48px',
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  borderRadius: '12px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  transition: '0.2s',
};
const summaryCard = { backgroundColor: 'white', padding: '32px', borderRadius: '28px', border: '1px solid #E5E7EB' };
const iconCircle = {
  width: '40px',
  height: '40px',
  borderRadius: '12px',
  backgroundColor: '#F3F4F6',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  marginBottom: '20px',
};
const summaryStat = {
  display: 'flex',
  justifyContent: 'space-between',
  padding: '16px 0',
  borderBottom: '1px solid #F3F4F6',
};
const statLabel = { fontSize: '13px', fontWeight: '600', color: '#6B7280' };
const statValue = { fontSize: '13px', fontWeight: '750', color: '#111827' };
const compliancePill = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  backgroundColor: '#ECFDF5',
  padding: '12px 16px',
  borderRadius: '12px',
  marginTop: '20px',
  border: '1px solid #D1FAE5',
};
const reloadBtn = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  padding: '6px 12px',
  borderRadius: '8px',
  fontSize: '13px',
  fontWeight: '700',
  color: '#111827',
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  cursor: 'pointer',
};
