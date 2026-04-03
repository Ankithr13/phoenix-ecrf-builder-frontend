'use client';
import { useParams, useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import DashboardLayout from '../../../components/dashboardlayout';
import { 
  ArrowLeft, MapPin, User, FileSignature, 
  CheckCircle2, Star, Trash2, Send, Info, ClipboardCheck 
} from 'lucide-react';

interface SiteInfo {
  name: string;
  location: string;
  pi: string;
  score: number;
  specialty: string;
}

export default function SiteProfilePage() {
  const params = useParams();
  const router = useRouter();

  // 1. State for interactions
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [invitationStep, setInvitationStep] = useState<'view' | 'sent'>('view');
  
  // CDA status from DB
  const [cdaStatus, setCdaStatus] = useState<string>('pending');

  // 2. Mock database (fallback)
  const siteDatabase: Record<string, SiteInfo> = {
    '1': { name: 'Mayo Clinic', location: 'Rochester, MN', pi: 'Dr. Sarah Jenkins', score: 94, specialty: 'Oncology' },
    '2': { name: 'MD Anderson', location: 'Houston, TX', pi: 'Dr. James Aris', score: 88, specialty: 'Immunotherapy' },
    '3': { name: 'Johns Hopkins', location: 'Baltimore, MD', pi: 'Dr. Linda Wu', score: 82, specialty: 'Demographics' },
  };

  const site = siteDatabase[params.id as string] || siteDatabase['1'];

  // Fetch real CDA/module status from DB
  useEffect(() => {
    async function fetchSiteStatus() {
      try {
        const res = await fetch(`/api/docusign/site/${params.id}`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.site) {
          setCdaStatus(data.site.cda_status || 'pending');
        }
      } catch { /* fall back to defaults */ }
    }
    fetchSiteStatus();
  }, [params.id]);

  // 3. Sync Bookmarks & Persistence
  useEffect(() => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    setIsBookmarked(savedBookmarks.includes(Number(params.id)));
  }, [params.id]);

  const toggleBookmark = () => {
    const savedBookmarks = JSON.parse(localStorage.getItem('bookmarkedSites') || '[]');
    let newBookmarks;
    if (isBookmarked) {
      newBookmarks = savedBookmarks.filter((id: number) => id !== Number(params.id));
    } else {
      newBookmarks = [...savedBookmarks, Number(params.id)];
    }
    localStorage.setItem('bookmarkedSites', JSON.stringify(newBookmarks));
    setIsBookmarked(!isBookmarked);
  };

  const deleteSite = () => {
    if (confirm("Remove this site from consideration? This cannot be undone.")) {
      const deleted = JSON.parse(localStorage.getItem('deletedSites') || '[]');
      localStorage.setItem('deletedSites', JSON.stringify([...deleted, Number(params.id)]));
      router.push('/dashboard/match-report');
    }
  };

  // used for questionnaire
  
  const [hasQuestionnaire, setHasQuestionnaire] = useState(false);
  
  useEffect(() => {
    const saved = localStorage.getItem(`questionnaire_${params.id}`);
    setHasQuestionnaire(!!saved);
  }, [params.id]);

  return (
    <DashboardLayout role="Sponsor">
      {/* Top Navigation */}
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '20px' }}>
        <button onClick={() => router.back()} style={backBtnStyle}>
          <ArrowLeft size={18} /> Back to Report
        </button>
        <div style={{ display: 'flex', gap: '12px' }}>
          <button onClick={toggleBookmark} style={{ ...actionBtn, color: isBookmarked ? '#FFBF65' : '#6B7280' }}>
            <Star size={18} fill={isBookmarked ? "#FFBF65" : "none"} /> 
            {isBookmarked ? "Bookmarked" : "Bookmark"}
          </button>
          <button onClick={deleteSite} style={{ ...actionBtn, color: '#EF4444' }}>
            <Trash2 size={18} /> Remove
          </button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        <div>
          {/* Main Site Info */}
          <section style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <div>
                <h2 style={{ fontSize: '32px', fontWeight: '800', margin: 0 }}>{site.name}</h2>
                <p style={{ color: '#6B7280', display: 'flex', alignItems: 'center', gap: '5px', marginTop: '8px' }}>
                  <MapPin size={16} /> {site.location}
                </p>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: '36px', fontWeight: '900', color: site.score > 90 ? '#10B981' : '#FFBF65' }}>{site.score}%</div>
                <div style={{ fontSize: '12px', fontWeight: '800', color: '#9CA3AF' }}>MATCH SCORE</div>
              </div>
            </div>
          </section>

          {/* PI Section */}
          <section style={{ ...cardStyle, marginTop: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: '800', marginBottom: '20px' }}>Principal Investigator</h3>
            <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
              <div style={avatarStyle}>
                <User size={40} color="#D1D5DB" />
              </div>
              <div>
                <h4 style={{ fontSize: '20px', fontWeight: '700', margin: 0 }}>{site.pi}</h4>
                <p style={{ color: '#FFBF65', fontWeight: '600', margin: '4px 0 0 0' }}>Lead Clinical Researcher</p>
              </div>
            </div>
          </section>

          {/* Outreach Section */}
          <section style={{ ...cardStyle, marginTop: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: '800', marginBottom: '16px' }}>Site Contact Letter</h3>
            {invitationStep === 'view' ? (
              <>
                <textarea
                  style={textAreaStyle}
                  defaultValue={`Dear ${site.pi},\n\nWe are impressed by ${site.name}'s facility capabilities. We would like to formally invite you to participate in Protocol PX-2026...`}
                />
                <button onClick={() => setInvitationStep('sent')} style={primaryBtn}>
                  <Send size={18} /> Send Invitation & Documents
                </button>
              </>
            ) : (
              <div style={{ textAlign: 'center', padding: '20px' }}>
                <CheckCircle2 size={48} color="#10B981" style={{ marginBottom: '12px' }} />
                <h4 style={{ fontSize: '20px', fontWeight: '700' }}>Invitation Delivered</h4>
                <p style={{ color: '#6B7280' }}>Email sent to {site.pi}. CDA and Questionnaire generated.</p>
              </div>
            )}
          </section>
        </div>

        {/* Sidebar */}
        <aside style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* Regulatory Box */}
          <div style={{ 
            ...cardStyle, 
            border: cdaStatus === 'completed' ? '2px solid #10B981' : '1px solid #E5E7EB', 
            backgroundColor: cdaStatus === 'completed' ? '#F0FDF4' : '#F9FAFB' 
          }}>
            <h3 style={{ fontSize: '16px', fontWeight: '800', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <FileSignature size={18} /> Regulatory
            </h3>
            <p style={{ fontSize: '13px', color: '#6B7280', marginBottom: '12px', lineHeight: '1.5' }}>
              {cdaStatus === 'completed' 
                ? 'CDA fully executed. Protocol access granted.'
                : cdaStatus === 'sent'
                ? 'CDA sent for signature — awaiting PI response.'
                : 'CDA required for protocol access.'}
            </p>
            {cdaStatus !== 'pending' && (
              <div style={{
                display: 'inline-flex', alignItems: 'center', gap: '6px',
                padding: '4px 12px', borderRadius: '20px', fontSize: '12px', fontWeight: '700',
                marginBottom: '12px',
                backgroundColor: cdaStatus === 'completed' ? '#D1FAE5' : cdaStatus === 'sent' ? '#DBEAFE' : '#F3F4F6',
                color: cdaStatus === 'completed' ? '#065F46' : cdaStatus === 'sent' ? '#1E40AF' : '#6B7280',
              }}>
                {cdaStatus === 'completed' ? '✅ Signed' : cdaStatus === 'sent' ? '📨 Sent' : '⏳ Pending'}
              </div>
            )}
            <button 
              onClick={() => router.push(`/dashboard/site/${params.id}/cda`)} 
              style={{ ...secondaryBtn, width: '100%' }}
            >
              {cdaStatus === 'completed' ? 'View Signed CDA' : cdaStatus === 'sent' ? 'Check CDA Status' : 'Access CDA via DocuSign'}
            </button>
          </div>

          {/* NEW: Feasibility Questionnaire Box */}
          <div style={{ ...cardStyle, border: '2px solid #FFBF65', backgroundColor: '#FFF7ED' }}>
            <h3 style={{ fontSize: '16px', fontWeight: '800', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ClipboardCheck size={18} /> Feasibility
            </h3>
            <p style={{ fontSize: '13px', color: '#6B7280', marginBottom: '20px', lineHeight: '1.5' }}>
              Complete the site assessment to verify enrollment capabilities and facility equipment.
            </p>
            <button
              onClick={() => router.push(`/dashboard/site/${params.id}/questionnaire`)}
              style={primaryBtn}
            >
              {hasQuestionnaire ? 'Edit Questionnaire' : 'Start Questionnaire'}
            </button>
          </div>

          <div style={{ ...cardStyle, backgroundColor: '#F9FAFB' }}>
            <h4 style={{ fontSize: '14px', fontWeight: '800', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Info size={16} /> Site Note
            </h4>
            <p style={{ fontSize: '13px', color: '#6B7280', margin: 0 }}>
              Site 1 maintains 24/7 monitoring on all cold-chain storage.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

// Styles
const cardStyle = { backgroundColor: 'white', padding: '24px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const actionBtn = { display: 'flex', alignItems: 'center', gap: '8px', background: 'white', border: '1px solid #E5E7EB', padding: '8px 16px', borderRadius: '10px', cursor: 'pointer', fontWeight: '700', fontSize: '14px' };
const backBtnStyle = { display: 'flex', alignItems: 'center', gap: '8px', background: 'none', border: 'none', cursor: 'pointer', color: '#6B7280', fontWeight: '600' };
const avatarStyle = { width: '70px', height: '70px', backgroundColor: '#F3F4F6', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center' };
const primaryBtn = { width: '100%', backgroundColor: '#FFBF65', color: 'black', padding: '14px', borderRadius: '10px', fontWeight: '700', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px' };
const secondaryBtn = { backgroundColor: 'white', border: '1px solid #111827', color: '#111827', padding: '12px', borderRadius: '10px', fontWeight: '700', cursor: 'pointer' };
const textAreaStyle = { width: '100%', height: '140px', padding: '12px', borderRadius: '10px', border: '1px solid #E5E7EB', marginBottom: '12px', fontFamily: 'inherit', fontSize: '14px', lineHeight: '1.5', resize: 'none' as const };