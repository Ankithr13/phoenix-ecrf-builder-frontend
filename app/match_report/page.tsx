'use client';
import { useRouter } from 'next/navigation';
import DashboardLayout from '../components/dashboardlayout';
import { ArrowLeft, ExternalLink, Bookmark, CheckCircle2, AlertCircle, Info } from 'lucide-react';

export default function MatchReportPage() {
  const router = useRouter();

  // Mock data representing the LLM's parsed output
  const topMatches = [
    {
      id: 1,
      name: "Site 1 | Boston, MA",
      score: 94,
      reasoning: "High historical enrollment in Phase III Oncology. Facility has the required -80C cold chain storage specified in your protocol.",
      status: "Verified Capacity",
    },
    {
      id: 2,
      name: "Site 2 | Austin, TX",
      score: 88,
      reasoning: "PI has 12 years of experience in immunotherapy. Matches 90% of your exclusion criteria keywords.",
      status: "Highly Compatible",
    },
    {
      id: 3,
      name: "Site 3 | Chicago, IL",
      score: 82,
      reasoning: "Good match for patient demographics, though facility equipment list is pending a manual update check.",
      status: "Matches Specs",
    }
  ];

  return (
    <DashboardLayout role="Sponsor">
      {/* Navigation Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
        <button 
          onClick={() => router.back()}
          style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'none', border: 'none', cursor: 'pointer', color: '#6B7280', fontWeight: '600' }}
        >
          <ArrowLeft size={18} /> Edit Criteria
        </button>
        <div style={{ display: 'flex', gap: '12px' }}>
          <span style={{ fontSize: '14px', color: '#6B7280' }}>Report ID: **PHX-8821**</span>
        </div>
      </div>

      <header style={{ marginBottom: '40px' }}>
        <h2 style={{ fontSize: '32px', fontWeight: '800' }}>Your Top Matches</h2>
        <p style={{ color: '#6B7280' }}>Based on your uploaded protocol and specific requirements, these sites show the highest compatibility scores.</p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px' }}>
        
        {/* Main Results List */}
        <section style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {topMatches.map((site) => (
            <div 
              key={site.id}
              style={{
                backgroundColor: 'white',
                padding: '24px',
                borderRadius: '20px',
                border: '1px solid #E5E7EB',
                display: 'flex',
                flexDirection: 'column',
                gap: '16px',
                boxShadow: '0 2px 4px rgba(0,0,0,0.02)'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <h3 style={{ fontSize: '20px', fontWeight: '700', margin: 0 }}>{site.name}</h3>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '4px' }}>
                    <CheckCircle2 size={16} color="#10B981" />
                    <span style={{ fontSize: '14px', color: '#10B981', fontWeight: '600' }}>{site.status}</span>
                  </div>
                </div>
                
                {/* Match Score Gauge */}
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: '28px', fontWeight: '800', color: site.score > 90 ? '#10B981' : '#FFBF65' }}>
                    {site.score}%
                  </div>
                  <div style={{ fontSize: '12px', fontWeight: '700', color: '#9CA3AF', textTransform: 'uppercase' }}>Match Score</div>
                </div>
              </div>

              {/* LLM Reasoning Box */}
              <div style={{ backgroundColor: '#F9FAFB', padding: '16px', borderRadius: '12px', borderLeft: '4px solid #FFBF65' }}>
                <p style={{ margin: 0, fontSize: '14px', color: '#4B5563', lineHeight: '1.5' }}>
                  <strong>LLM Analysis:</strong> {site.reasoning}
                </p>
              </div>

              <div style={{ display: 'flex', gap: '12px', marginTop: '8px' }}>
                <button style={{ flex: 1, padding: '12px', backgroundColor: '#FFBF65', border: 'none', borderRadius: '10px', fontWeight: '700', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
                  View Site Profile <ExternalLink size={16} />
                </button>
                <button style={{ padding: '12px', backgroundColor: 'white', border: '1px solid #E5E7EB', borderRadius: '10px', cursor: 'pointer' }}>
                  <Bookmark size={20} color="#6B7280" />
                </button>
              </div>
            </div>
          ))}
        </section>

        {/* Sidebar: Match Summary */}
        <aside style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div style={{ backgroundColor: '#FFF7ED', padding: '24px', borderRadius: '20px', border: '1px solid #FFEDD5' }}>
            <h4 style={{ fontWeight: '700', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Info size={18} /> Analysis Overview
            </h4>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={statRow}>
                <span style={{ color: '#6B7280' }}>Sites Analyzed</span>
                <span style={{ fontWeight: '700' }}>1,284</span>
              </div>
              <div style={statRow}>
                <span style={{ color: '#6B7280' }}>Protocol Match</span>
                <span style={{ fontWeight: '700' }}>High</span>
              </div>
              <div style={statRow}>
                <span style={{ color: '#6B7280' }}>Specs Compliance</span>
                <span style={{ fontWeight: '700' }}>Verified</span>
              </div>
            </div>
          </div>

          <div style={{ padding: '20px', backgroundColor: '#F9FAFB', borderRadius: '20px', border: '1px solid #E5E7EB' }}>
            <h4 style={{ fontSize: '14px', fontWeight: '700', color: '#374151', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <AlertCircle size={16} color="#6B7280" /> Recommendation
            </h4>
            <p style={{ fontSize: '13px', color: '#6B7280', lineHeight: '1.5', margin: 0 }}>
              Based on the **94% score** for Site 1, we recommend initiating contact for feasibility within the next **48 hours**.
            </p>
          </div>
        </aside>
      </div>
    </DashboardLayout>
  );
}

const statRow = {
  display: 'flex',
  justifyContent: 'space-between',
  fontSize: '14px',
};