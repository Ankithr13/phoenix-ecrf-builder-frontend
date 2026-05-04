'use client';
import { useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import DashboardLayout from '../components/dashboardlayout';
import { ArrowLeft, ExternalLink, Bookmark, Info, Trash2 } from 'lucide-react';

export default function MatchReportPage() {
  const router = useRouter();
  const [deletedIds, setDeletedIds] = useState<number[]>([]);
  const [bookmarks, setBookmarks] = useState<number[]>([]);

  // Load persistence on mount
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
      reasoning: 'High historical enrollment in Phase III Oncology. Facility has required -80C cold chain.',
      status: 'Verified Capacity',
    },
    {
      id: 2,
      name: 'MD Anderson',
      location: 'Houston, TX',
      score: 88,
      reasoning: 'PI has 12 years of immunotherapy experience. Matches 90% exclusion criteria.',
      status: 'Highly Compatible',
    },
    {
      id: 3,
      name: 'Johns Hopkins',
      location: 'Baltimore, MD',
      score: 82,
      reasoning: 'Good match for patient demographics. Equipment list pending update.',
      status: 'Matches Specs',
    },
  ];

  const handleDelete = (id: number) => {
    if (confirm('Delete this site from consideration? It will not appear in future reports.')) {
      if (confirm('Are you sure? This cannot be undone.')) {
        const newDeleted = [...deletedIds, id];
        setDeletedIds(newDeleted);
        localStorage.setItem('deletedSites', JSON.stringify(newDeleted));
      }
    }
  };

  const toggleBookmark = (id: number) => {
    const newBookmarks = bookmarks.includes(id) ? bookmarks.filter((b) => b !== id) : [...bookmarks, id];
    setBookmarks(newBookmarks);
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
  };

  // Filter out deleted sites
  const visibleMatches = topMatches.filter((site) => !deletedIds.includes(site.id));

  return (
    <DashboardLayout role="Sponsor">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
        <button onClick={() => router.back()} style={backBtnStyle}>
          <ArrowLeft size={18} /> Edit Criteria
        </button>
        <span style={{ fontSize: '14px', color: '#6B7280' }}>Report ID: **PHX-8821**</span>
      </div>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '800' }}>Your Top Matches</h2>
        <p style={{ color: '#6B7280' }}>Based on Protocol PX-2026 requirements.</p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        <section style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {visibleMatches.map((site) => (
            <div key={site.id} style={cardStyle}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div>
                  <h3 style={{ fontSize: '20px', fontWeight: '700', margin: 0 }}>{site.name}</h3>
                  <p style={{ fontSize: '12px', color: '#6B7280', margin: '4px 0' }}>{site.location}</p>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: '28px', fontWeight: '800', color: site.score > 90 ? '#10B981' : '#FFBF65' }}>
                    {site.score}%
                  </div>
                </div>
              </div>

              <div style={reasoningBox}>
                <p style={{ margin: 0, fontSize: '14px', color: '#4B5563' }}>
                  <strong>Analysis:</strong> {site.reasoning}
                </p>
              </div>

              <div style={{ display: 'flex', gap: '12px' }}>
                <button onClick={() => router.push(`/dashboard/site/${site.id}`)} style={primaryBtn}>
                  View Profile & Invite <ExternalLink size={16} />
                </button>
                <button onClick={() => toggleBookmark(site.id)} style={secondaryBtn}>
                  <Bookmark size={20} fill={bookmarks.includes(site.id) ? '#6B7280' : 'none'} />
                </button>
                <button onClick={() => handleDelete(site.id)} style={{ ...secondaryBtn, color: '#EF4444' }}>
                  <Trash2 size={20} />
                </button>
              </div>
            </div>
          ))}
        </section>

        {/* Sidebar Summary (Optional) */}
        <aside>
          <div style={sidebarBox}>
            <h4 style={{ display: 'flex', alignItems: 'center', gap: '8px', margin: '0 0 12px 0' }}>
              <Info size={18} /> Summary
            </h4>
            <p style={{ fontSize: '13px', margin: 0 }}>
              Showing {visibleMatches.length} of {topMatches.length} potential matches.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

// Styles
const cardStyle = { backgroundColor: 'white', padding: '24px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const reasoningBox = {
  backgroundColor: '#F9FAFB',
  padding: '16px',
  borderRadius: '12px',
  borderLeft: '4px solid #FFBF65',
  margin: '16px 0',
};
const primaryBtn = {
  flex: 1,
  padding: '12px',
  backgroundColor: '#FFBF65',
  border: 'none',
  borderRadius: '10px',
  fontWeight: '700',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '8px',
};
const secondaryBtn = {
  padding: '12px',
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  cursor: 'pointer',
};
const backBtnStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#6B7280',
  fontWeight: '600',
};
const sidebarBox = { backgroundColor: '#FFF7ED', padding: '24px', borderRadius: '20px', border: '1px solid #FFEDD5' };
