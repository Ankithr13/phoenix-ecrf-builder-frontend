'use client';
import { useParams, useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import DashboardLayout from '../../../components/dashboardlayout';
import { 
  ArrowLeft, MapPin, User, FileSignature, 
  CheckCircle2, Bookmark, Trash2, Send, ClipboardCheck, 
  ShieldCheck, Globe, Building2, ExternalLink
} from 'lucide-react';

export default function SiteProfilePage() {
  const params = useParams();
  const router = useRouter();

  const [isBookmarked, setIsBookmarked] = useState(false);
  const [invitationStep, setInvitationStep] = useState<'view' | 'sent'>('view');
  
  const phoenixOrange = '#FB923C';
  const phoenixBlack = '#111827';
  const phoenixGray = '#6B7280';

  const siteDatabase: Record<string, any> = {
    '1': { name: 'Mayo Clinic', location: 'Rochester, MN', pi: 'Dr. Sarah Jenkins', score: 94, specialty: 'Oncology', experience: '15+ Years' },
    '2': { name: 'MD Anderson', location: 'Houston, TX', pi: 'Dr. James Aris', score: 88, specialty: 'Immunotherapy', experience: '12 Years' },
  };

  const site = siteDatabase[params.id as string] || siteDatabase['1'];

  useEffect(() => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    setIsBookmarked(savedBookmarks.includes(Number(params.id)));
  }, [params.id]);

  const toggleBookmark = () => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    let newBookmarks = isBookmarked 
      ? savedBookmarks.filter((id: number) => id !== Number(params.id))
      : [...savedBookmarks, Number(params.id)];
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
    setIsBookmarked(!isBookmarked);
  };

  return (
    <DashboardLayout role="Sponsor">
      <header style={headerSection}>
        <div style={{ flex: 1 }}>
          <button onClick={() => router.back()} style={backBtnStyle}>
            <ArrowLeft size={14} /> Back to Search
          </button>
          <h1 style={siteTitle}>{site.name}</h1>
          <div style={metaGrid}>
            <div style={metaItem}><MapPin size={14} color={phoenixOrange} /> {site.location}</div>
            <div style={metaItem}><Globe size={14} color={phoenixOrange} /> mayo.edu/research</div>
            <div style={metaItem}><Building2 size={14} color={phoenixOrange} /> Tier 1 Center</div>
          </div>
        </div>
        
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <div style={matchCard}>
            <div style={scoreLabel}>Compatibility Score</div>
            <div style={{ ...scoreValue, color: '#10B981' }}>{site.score}%</div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <button onClick={toggleBookmark} style={iconActionBtn}>
              <Bookmark size={16} fill={isBookmarked ? phoenixBlack : "none"} color={isBookmarked ? phoenixBlack : phoenixGray} />
            </button>
            <button style={iconActionBtn}><Trash2 size={16} color="#EF4444" /></button>
          </div>
        </div>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 310px', gap: '40px', marginBottom: '16px' }}>
        <h3 style={sectionTitleFixed}>Principal Investigator</h3>
        <h3 style={sectionTitleFixed}>Next Steps</h3>
      </div>

      <div style={layoutGrid}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
          <div style={piProfileCard}>
            <div style={avatarCircle}><User size={24} color={phoenixGray} /></div>
            <div style={{ flex: 1 }}>
              <h4 style={piName}>{site.pi}</h4>
              <p style={piSubtext}>Lead investigator for <strong>{site.specialty}</strong> research with {site.experience} of experience.</p>
            </div>
            <button style={textLinkBtn}>Review CV <ExternalLink size={12} /></button>
          </div>

          <section>
            <h3 style={{ ...sectionTitleFixed, marginBottom: '16px' }}>Site Correspondence</h3>
            <div style={terminalBox}>
              {invitationStep === 'view' ? (
                <>
                  <div style={terminalHeader}>Draft Invitation to {site.pi}</div>
                  <textarea 
                    style={emailInput}
                    defaultValue={`Dear ${site.pi},\n\nWe have selected ${site.name} as a priority site for Protocol PX-2026.`}
                  />
                  <div style={terminalFooter}>
                    <p style={footerNote}>Attached: <strong>PX-2026_Brief.pdf</strong></p>
                    <button onClick={() => setInvitationStep('sent')} style={orangeSubmitBtn}>
                      Send to Site Administration <Send size={14} />
                    </button>
                  </div>
                </>
              ) : (
                <div style={sentConfirmation}>
                  <CheckCircle2 size={20} color="#10B981" />
                  <span style={{ fontWeight: '700', fontSize: '14px', color: '#065F46' }}>The invitation was successfully delivered.</span>
                </div>
              )}
            </div>
          </section>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={featuredActionCard}>
            <div style={cardHeader}><FileSignature size={16} color={phoenixOrange} /> CDA Agreement</div>
            <p style={cardBody}>Sign confidentiality agreements for this trial.</p>
            <button 
                style={orangeSubmitBtn}
                onClick={() => router.push(`/dashboard/site/${params.id}/cda`)}
            >
                Review & Sign
            </button>
          </div>

          <div style={actionCard}>
            <div style={cardHeader}><ClipboardCheck size={16} /> Feasibility Review</div>
            <p style={cardBody}>Analyze equipment and patient demographics to confirm site compatibility.</p>
            <button style={outlineActionBtn}>Start Assessment</button>
          </div>

          <div style={intelCard}>
            <div style={cardHeader}><ShieldCheck size={16} /> Facility Safeguards</div>
            <p style={cardBody}>Verified 2026: Equipped with emergency backup power and real-time freezer monitoring.</p>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

const layoutGrid = { display: 'grid', gridTemplateColumns: '1fr 310px', gap: '40px', alignItems: 'start' };
const sectionTitleFixed = { fontSize: '11px', fontWeight: '800', color: '#9CA3AF', textTransform: 'uppercase' as const, letterSpacing: '1px', margin: 0, lineHeight: '1' };
const headerSection = { display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', paddingBottom: '24px', borderBottom: '1px solid #F3F4F6', marginBottom: '32px' };
const backBtnStyle = { display: 'flex', alignItems: 'center', gap: '6px', background: 'none', border: 'none', cursor: 'pointer', color: '#9CA3AF', fontWeight: '700', fontSize: '11px', marginBottom: '12px', padding: 0 };
const siteTitle = { fontSize: '32px', fontWeight: '900', color: '#111827', margin: '0 0 8px 0', letterSpacing: '-0.5px' };
const metaGrid = { display: 'flex', gap: '20px' };
const metaItem = { display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px', fontWeight: '600', color: '#6B7280' };
const matchCard = { textAlign: 'right' as const, backgroundColor: '#F9FAFB', padding: '12px 20px', borderRadius: '12px', border: '1px solid #E5E7EB' };
const scoreLabel = { fontSize: '10px', fontWeight: '800', color: '#9CA3AF', textTransform: 'uppercase' as const, letterSpacing: '0.5px' };
const scoreValue = { fontSize: '24px', fontWeight: '900', marginTop: '2px' };
const iconActionBtn = { padding: '10px', backgroundColor: 'white', border: '1px solid #E5E7EB', borderRadius: '10px', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' };
const piProfileCard = { display: 'flex', alignItems: 'center', gap: '16px', padding: '16px', border: '1px solid #E5E7EB', borderRadius: '12px', backgroundColor: 'white', minHeight: '120px', boxSizing: 'border-box' as const };
const avatarCircle = { width: '40px', height: '40px', borderRadius: '50%', backgroundColor: '#F3F4F6', display: 'flex', alignItems: 'center', justifyContent: 'center' };
const piName = { fontSize: '16px', fontWeight: '800', margin: 0, color: '#111827' };
const piSubtext = { fontSize: '13px', color: '#6B7280', margin: '4px 0 0 0', lineHeight: '1.4' };
const textLinkBtn = { background: 'none', border: 'none', color: '#FB923C', fontWeight: '800', fontSize: '12px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '4px', whiteSpace: 'nowrap' as const };
const terminalBox = { border: '1px solid #E5E7EB', borderRadius: '12px', overflow: 'hidden', backgroundColor: 'white' };
const terminalHeader = { padding: '8px 16px', backgroundColor: '#F9FAFB', borderBottom: '1px solid #E5E7EB', fontSize: '12px', fontWeight: '700', color: '#6B7280' };
const emailInput = { width: '100%', minHeight: '130px', padding: '16px', border: 'none', fontSize: '14px', lineHeight: '1.6', color: '#374151', outline: 'none', resize: 'none' as const, fontFamily: 'inherit' };
const terminalFooter = { padding: '12px 16px', borderTop: '1px solid #E5E7EB', display: 'flex', justifyContent: 'space-between', alignItems: 'center' };
const footerNote = { fontSize: '11px', color: '#9CA3AF', margin: 0 };
const orangeSubmitBtn = { backgroundColor: '#FB923C', color: '#111827', border: 'none', padding: '10px 18px', borderRadius: '8px', fontWeight: '900', fontSize: '13px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '8px' };
const sentConfirmation = { padding: '24px', textAlign: 'center' as const, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '12px', backgroundColor: '#ECFDF5' };
const actionCard = { padding: '16px', borderRadius: '12px', border: '1px solid #E5E7EB', backgroundColor: 'white' };
const featuredActionCard = { padding: '16px', borderRadius: '12px', border: '1.5px solid #FB923C', backgroundColor: '#FFF7ED', minHeight: '120px', boxSizing: 'border-box' as const };
const intelCard = { padding: '16px', borderRadius: '12px', backgroundColor: '#F3F4F6', border: '1px solid #E5E7EB' };
const cardHeader = { display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', fontWeight: '800', color: '#111827', marginBottom: '8px' };
const cardBody = { fontSize: '12px', color: '#6B7280', lineHeight: '1.5', margin: '0 0 12px 0' };
const outlineActionBtn = { width: '100%', padding: '10px', backgroundColor: 'white', border: '1.5px solid #111827', borderRadius: '8px', fontWeight: '800', fontSize: '12px', cursor: 'pointer' };