'use client';
import { useParams, useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import DashboardLayout from '../../../components/dashboardlayout';
import {
  ArrowLeft,
  MapPin,
  User,
  FileSignature,
  CheckCircle2,
  Bookmark,
  Trash2,
  Send,
  ClipboardCheck,
  ShieldCheck,
  Globe,
  Building2,
  ExternalLink,
} from 'lucide-react';

export default function SiteProfilePage() {
  const params = useParams();
  const router = useRouter();

  const [isBookmarked, setIsBookmarked] = useState(false);
  const [invitationStep, setInvitationStep] = useState<'view' | 'sent'>('view');

  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  interface Site {
    name: string;
    location: string;
    pi: string;
    score: number;
    specialty: string;
    experience: string;
  }

  const [site, setSite] = useState<Site>({
    name: 'Loading…',
    location: '',
    pi: '',
    score: 0,
    specialty: '',
    experience: '',
  });

  useEffect(() => {
    // Resolve the matched site from sessionStorage (set by match_report after LLM call)
    const stored = sessionStorage.getItem('matchedSites');
    if (stored) {
      try {
        const sites = JSON.parse(stored) as Array<{
          id: number;
          name: string;
          city: string;
          state: string;
          type: string;
          prior_trials_estimate: number;
          pi_name: string;
          pi_specialty: string;
        }>;
        const found = sites.find((s) => s.id === Number(params.id));
        if (found) {
          // Rough "score" for the visual header — derive from prior-trial count
          const score = Math.max(72, Math.min(98, 82 + Math.round((found.prior_trials_estimate - 10) / 2)));
          setSite({
            name: found.name,
            location: `${found.city}, ${found.state}`,
            pi: found.pi_name,
            score,
            specialty: found.pi_specialty,
            experience: `~${found.prior_trials_estimate} prior trials`,
          });
        }
      } catch {
        /* ignore */
      }
    }
  }, [params.id]);

  useEffect(() => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    setIsBookmarked(savedBookmarks.includes(Number(params.id)));
  }, [params.id]);

  const toggleBookmark = () => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    const newBookmarks = isBookmarked
      ? savedBookmarks.filter((id: number) => id !== Number(params.id))
      : [...savedBookmarks, Number(params.id)];
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
    setIsBookmarked(!isBookmarked);
  };

  return (
    <DashboardLayout role="Sponsor">
      {/* HEADER SECTION */}
      <header style={headerSection}>
        <div style={{ flex: 1 }}>
          <button onClick={() => router.back()} style={backBtnStyle}>
            <ArrowLeft size={14} /> Back to Search
          </button>
          <h1 style={siteTitle}>{site.name}</h1>
          <div style={metaGrid}>
            <div style={metaItem}>
              <MapPin size={14} color={phoenixOrange} /> {site.location}
            </div>
            <div style={metaItem}>
              <Globe size={14} color={phoenixOrange} /> mayo.edu/research
            </div>
            <div style={metaItem}>
              <Building2 size={14} color={phoenixOrange} /> Tier 1 Center
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
          <div style={matchCard}>
            <div style={scoreLabel}>Compatibility Score</div>
            <div style={{ ...scoreValue, color: '#10B981' }}>{site.score}%</div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <button onClick={toggleBookmark} style={iconActionBtn}>
              <Bookmark
                size={16}
                fill={isBookmarked ? phoenixBlack : 'none'}
                color={isBookmarked ? phoenixBlack : phoenixGray}
              />
            </button>
            <button style={iconActionBtn}>
              <Trash2 size={16} color="#EF4444" />
            </button>
          </div>
        </div>
      </header>

      {/* SECTION LABELS */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 310px', gap: '64px', marginBottom: '24px' }}>
        <h3 style={sectionTitleFixed}>Principal Investigator</h3>
        <h3 style={sectionTitleFixed}>Next Steps</h3>
      </div>

      {/* MAIN CONTENT GRID */}
      <div style={layoutGrid}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '48px' }}>
          {/* PI PROFILE CARD */}
          <div style={piProfileCard}>
            <div style={avatarCircle}>
              <User size={24} color={phoenixGray} />
            </div>
            <div style={{ flex: 1 }}>
              <h4 style={piName}>{site.pi}</h4>
              <p style={piSubtext}>
                Lead investigator for <strong>{site.specialty}</strong> research with {site.experience} of experience.
              </p>
            </div>
            <button style={textLinkBtn}>
              Review CV <ExternalLink size={12} />
            </button>
          </div>

          {/* CORRESPONDENCE SECTION */}
          <section>
            <h3 style={{ ...sectionTitleFixed, marginBottom: '20px' }}>Site Correspondence</h3>
            <div style={terminalBox}>
              {invitationStep === 'view' ? (
                <>
                  <div style={terminalHeader}>Draft Invitation to {site.pi}</div>
                  <textarea
                    style={emailInput}
                    defaultValue={`Dear ${site.pi},\n\nWe have selected ${site.name} as a priority site for Protocol PX-2026.`}
                  />
                  <div style={terminalFooter}>
                    <p style={footerNote}>
                      Attached: <strong>PX-2026_Brief.pdf</strong>
                    </p>
                    <button onClick={() => setInvitationStep('sent')} style={orangeSubmitBtn}>
                      Send to Site Administration <Send size={14} />
                    </button>
                  </div>
                </>
              ) : (
                <div style={sentConfirmation}>
                  <CheckCircle2 size={24} color="#10B981" />
                  <span style={{ fontWeight: '700', fontSize: '15px', color: '#065F46' }}>
                    The invitation was successfully delivered.
                  </span>
                </div>
              )}
            </div>
          </section>
        </div>

        {/* SIDEBAR ACTIONS */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div style={featuredActionCard}>
            <div>
              <div style={cardHeader}>
                <FileSignature size={16} color={phoenixOrange} /> CDA Agreement
              </div>
              <p style={cardBody}>Sign confidentiality agreements for this trial.</p>
            </div>
            <button style={orangeSubmitBtn} onClick={() => router.push(`/dashboard/site/${params.id}/cda`)}>
              Review & Sign
            </button>
          </div>

          <div style={actionCard}>
            <div style={cardHeader}>
              <ClipboardCheck size={16} /> Feasibility Review
            </div>
            <p style={cardBody}>Analyze equipment and patient demographics to confirm site compatibility.</p>
            <button style={outlineActionBtn}>Start Assessment</button>
          </div>

          <div style={intelCard}>
            <div style={cardHeader}>
              <ShieldCheck size={16} /> Facility Safeguards
            </div>
            <p style={cardBody}>
              Verified 2026: Equipped with emergency backup power and real-time freezer monitoring.
            </p>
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
  margin: 0,
  lineHeight: '1',
};
const headerSection: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-end',
  paddingBottom: '40px',
  borderBottom: '1px solid #F3F4F6',
  marginBottom: '40px',
};
const backBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  background: 'none',
  border: 'none',
  cursor: 'pointer',
  color: '#9CA3AF',
  fontWeight: '700',
  fontSize: '11px',
  marginBottom: '16px',
  padding: 0,
};
const siteTitle: React.CSSProperties = {
  fontSize: '32px',
  fontWeight: '750',
  color: '#111827',
  margin: '0 0 12px 0',
  letterSpacing: '-0.5px',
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
const matchCard: React.CSSProperties = {
  textAlign: 'right',
  backgroundColor: '#F9FAFB',
  padding: '16px 24px',
  borderRadius: '14px',
  border: '1px solid #E5E7EB',
};
const scoreLabel: React.CSSProperties = {
  fontSize: '10px',
  fontWeight: '750',
  color: '#9CA3AF',
  textTransform: 'uppercase',
  letterSpacing: '0.5px',
};
const scoreValue: React.CSSProperties = { fontSize: '26px', fontWeight: '750', marginTop: '2px' };
const iconActionBtn: React.CSSProperties = {
  padding: '12px',
  backgroundColor: 'white',
  border: '1px solid #E5E7EB',
  borderRadius: '10px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const piProfileCard: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '24px',
  padding: '24px',
  border: '1px solid #E5E7EB',
  borderRadius: '16px',
  backgroundColor: 'white',
  minHeight: '130px',
  boxSizing: 'border-box',
};
const avatarCircle: React.CSSProperties = {
  width: '48px',
  height: '48px',
  borderRadius: '50%',
  backgroundColor: '#F3F4F6',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
const piName: React.CSSProperties = { fontSize: '18px', fontWeight: '750', margin: 0, color: '#111827' };
const piSubtext: React.CSSProperties = { fontSize: '14px', color: '#6B7280', margin: '6px 0 0 0', lineHeight: '1.5' };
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
  whiteSpace: 'nowrap',
};
const terminalBox: React.CSSProperties = {
  border: '1px solid #E5E7EB',
  borderRadius: '16px',
  overflow: 'hidden',
  backgroundColor: 'white',
};
const terminalHeader: React.CSSProperties = {
  padding: '12px 20px',
  backgroundColor: '#F9FAFB',
  borderBottom: '1px solid #E5E7EB',
  fontSize: '12px',
  fontWeight: '700',
  color: '#6B7280',
};
const emailInput: React.CSSProperties = {
  width: '100%',
  minHeight: '180px',
  padding: '24px',
  border: 'none',
  fontSize: '15px',
  lineHeight: '1.6',
  color: '#374151',
  outline: 'none',
  resize: 'none',
  fontFamily: 'inherit',
};
const terminalFooter: React.CSSProperties = {
  padding: '16px 24px',
  borderTop: '1px solid #E5E7EB',
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
};
const footerNote: React.CSSProperties = { fontSize: '12px', color: '#9CA3AF', margin: 0 };

const orangeSubmitBtn: React.CSSProperties = {
  backgroundColor: '#FB923C',
  color: '#111827',
  border: 'none',
  padding: '12px 20px',
  borderRadius: '10px',
  fontWeight: '750',
  fontSize: '13px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '8px',
  width: '100%',
};

const sentConfirmation: React.CSSProperties = {
  padding: '56px',
  textAlign: 'center',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '12px',
  backgroundColor: '#ECFDF5',
};
const actionCard: React.CSSProperties = {
  padding: '24px',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  backgroundColor: 'white',
};

const featuredActionCard: React.CSSProperties = {
  padding: '24px',
  borderRadius: '16px',
  border: '1.5px solid #FB923C',
  backgroundColor: '#FFF7ED',
  minHeight: '170px',
  boxSizing: 'border-box',
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
  alignItems: 'stretch',
};

const intelCard: React.CSSProperties = {
  padding: '24px',
  borderRadius: '16px',
  backgroundColor: '#F3F4F6',
  border: '1px solid #E5E7EB',
};
const cardHeader: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  fontSize: '14px',
  fontWeight: '750',
  color: '#111827',
  marginBottom: '10px',
};
const cardBody: React.CSSProperties = { fontSize: '13px', color: '#6B7280', lineHeight: '1.5', margin: '0 0 16px 0' };

const outlineActionBtn: React.CSSProperties = {
  width: '100%',
  padding: '12px',
  backgroundColor: 'white',
  border: '1.5px solid #111827',
  borderRadius: '10px',
  fontWeight: '750',
  fontSize: '13px',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};
