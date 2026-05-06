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

  const siteId = typeof params.id === 'string' ? params.id : '1';

  const [isBookmarked, setIsBookmarked] = useState(false);
  const [invitationStep, setInvitationStep] = useState<'view' | 'sent'>('view');
  const [hasQuestionnaire, setHasQuestionnaire] = useState(false);

  // CDA status from DB (DocuSign integration)
  const [cdaStatus, setCdaStatus] = useState<string>('pending');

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

  const siteDatabase: Record<string, Site> = {
    '1': {
      name: 'Mayo Clinic',
      location: 'Rochester, MN',
      pi: 'Dr. Sarah Jenkins',
      score: 94,
      specialty: 'Oncology',
      experience: '15+ Years',
    },
    '2': {
      name: 'MD Anderson',
      location: 'Houston, TX',
      pi: 'Dr. James Aris',
      score: 88,
      specialty: 'Immunotherapy',
      experience: '12 Years',
    },
  };

  const site = siteDatabase[siteId] || siteDatabase['1'];

  // Fetch real CDA/module status from DB (DocuSign integration)
  useEffect(() => {
    async function fetchSiteStatus() {
      try {
        const res = await fetch(`/api/docusign/site/${siteId}`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.site) {
          setCdaStatus(data.site.cda_status || 'pending');
        }
      } catch {
        /* fall back to defaults */
      }
    }
    fetchSiteStatus();
  }, [siteId]);

  useEffect(() => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    setIsBookmarked(savedBookmarks.includes(Number(siteId)));

    const savedQuestionnaire = localStorage.getItem(`questionnaire_${siteId}`);
    setHasQuestionnaire(!!savedQuestionnaire);
  }, [siteId]);

  const toggleBookmark = () => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    const newBookmarks = isBookmarked
      ? savedBookmarks.filter((id: number) => id !== Number(siteId))
      : [...savedBookmarks, Number(siteId)];
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
    setIsBookmarked(!isBookmarked);
  };

  const deleteSite = () => {
    if (confirm('Remove this site from consideration? This cannot be undone.')) {
      const deleted = JSON.parse(localStorage.getItem('deletedSites') || '[]');
      localStorage.setItem('deletedSites', JSON.stringify([...deleted, Number(siteId)]));
      router.push('/dashboard/match-report');
    }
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
            <button onClick={deleteSite} style={iconActionBtn}>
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
          {/* CDA Card with DocuSign status */}
          <div style={featuredActionCard}>
            <div>
              <div style={cardHeader}>
                <FileSignature size={16} color={phoenixOrange} /> CDA Agreement
              </div>
              <p style={cardBody}>
                {cdaStatus === 'completed'
                  ? 'CDA fully executed. Protocol access granted.'
                  : cdaStatus === 'sent'
                    ? 'CDA sent for signature — awaiting PI response.'
                    : 'Sign confidentiality agreements for this trial.'}
              </p>
              {cdaStatus !== 'pending' && (
                <div
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '4px 12px',
                    borderRadius: '20px',
                    fontSize: '12px',
                    fontWeight: '700',
                    marginBottom: '12px',
                    backgroundColor: cdaStatus === 'completed' ? '#D1FAE5' : '#DBEAFE',
                    color: cdaStatus === 'completed' ? '#065F46' : '#1E40AF',
                  }}
                >
                  {cdaStatus === 'completed' ? '✅ Signed' : '📨 Sent'}
                </div>
              )}
            </div>
            <button style={orangeSubmitBtn} onClick={() => router.push(`/dashboard/site/${siteId}/cda`)}>
              {cdaStatus === 'completed' ? 'View Signed CDA' : cdaStatus === 'sent' ? 'Check Status' : 'Review & Sign'}
            </button>
          </div>

          {/* Feasibility Questionnaire Box */}
          <div style={{ ...cardStyle, border: '2px solid #FB923C', backgroundColor: '#FFF7ED' }}>
            <div>
              <h3
                style={{
                  fontSize: '16px',
                  fontWeight: '750',
                  marginBottom: '12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <ClipboardCheck size={18} /> Feasibility
              </h3>
              <p style={{ fontSize: '13px', color: '#6B7280', marginBottom: '20px', lineHeight: '1.5' }}>
                Complete the site assessment to verify enrollment capabilities and facility equipment.
              </p>
            </div>
            <button onClick={() => router.push(`/dashboard/site/${siteId}/questionnaire`)} style={primaryBtn}>
              {hasQuestionnaire ? 'Edit Questionnaire' : 'Start Questionnaire'}
            </button>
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

const cardStyle: React.CSSProperties = {
  padding: '24px',
  borderRadius: '16px',
  border: '1px solid #E5E7EB',
  backgroundColor: 'white',
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
  minHeight: '170px',
  boxSizing: 'border-box',
};

const primaryBtn: React.CSSProperties = {
  backgroundColor: '#111827',
  color: 'white',
  border: 'none',
  padding: '12px 20px',
  borderRadius: '10px',
  fontWeight: '750',
  fontSize: '13px',
  cursor: 'pointer',
  width: '100%',
};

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
