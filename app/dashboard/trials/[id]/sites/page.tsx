'use client';
import { useEffect, useState, useCallback } from 'react';
import { useParams, useRouter } from 'next/navigation';
import DashboardLayout from '../../../../components/dashboardlayout';
import {
  ArrowLeft, MapPin, Phone, Loader2, ShieldCheck,
  RefreshCw, ChevronUp, ChevronDown, ClipboardList,
  ExternalLink, DollarSign, Info,
} from 'lucide-react';

type SortField = 'name' | 'total_trials' | 'completion_rate' | 'indication_match_rate' | 'cost_per_patient';

interface Site {
  npi: string;
  name: string;
  city: string;
  state: string;
  address: string;
  phone: string;
  specialty: string;
  total_trials: number;
  completed_trials: number;
  recruiting_trials: number;
  indication_match_rate: number;
  completion_rate: number;
  cost_per_patient: number;
  gpci_factor: number;
}

const SORT_LABELS: Record<SortField, string> = {
  name: 'Site Name',
  total_trials: 'Prior Trials',
  completion_rate: 'Completion Rate',
  indication_match_rate: 'Indication Match',
  cost_per_patient: 'Cost / Patient',
};

const METRIC_LEGEND = [
  {
    label: 'Prior Trials',
    color: '#FB923C',
    description:
      'Number of relevant clinical trials this site has previously participated in. More trials generally signals an experienced, research-active site.',
  },
  {
    label: 'Completion Rate',
    color: '#10B981',
    description:
      'Share of prior trials at this site that reached full completion. A higher rate indicates the site reliably follows through on its commitments.',
  },
  {
    label: 'Indication Match',
    color: '#6366F1',
    description:
      'How closely this site\'s historical trial portfolio aligns with your target indication. Higher means more relevant therapeutic experience.',
  },
  {
    label: 'Recruiting Now',
    color: '#F59E0B',
    description:
      'Number of trials this site is currently actively enrolling patients for — a signal of current operational capacity.',
  },
  {
    label: 'Cost / Patient',
    color: '#111827',
    description:
      'Estimated per-visit cost for a patient at this site, adjusted for regional healthcare pricing. Useful for budgeting across geographically diverse sites.',
  },
];

export default function SitesMatchPage() {
  const params = useParams();
  const router = useRouter();
  const trialId = typeof params.id === 'string' ? params.id : '';

  const [sites, setSites] = useState<Site[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [specialty, setSpecialty] = useState('Oncology');
  const [indication, setIndication] = useState('cancer');
  const [primarySort, setPrimarySort] = useState<SortField>('total_trials');
  const [secondarySort, setSecondarySort] = useState<SortField>('completion_rate');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');

  const phoenixOrange = '#FB923C';
  const phoenixGray = '#6B7280';
  const phoenixBlack = '#111827';

  const fetchSites = useCallback(async (spec: string, ind: string) => {
    setLoading(true);
    setError('');
    try {
      const res = await fetch('/api/site-match', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ specialty: spec, indication: ind }),
      });
      const text = await res.text();
      if (!res.ok) {
        let msg = 'Failed to fetch sites';
        try { msg = JSON.parse(text).error || msg; } catch { /* use raw */ }
        throw new Error(msg);
      }
      const data = JSON.parse(text);
      setSites(data.sites ?? []);
    } catch (e: any) {
      setError(e.message || 'Unknown error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let spec = 'Oncology';
    let ind = 'cancer';
    try {
      const stored = sessionStorage.getItem(`trial_${trialId}_match`);
      if (stored) {
        const parsed = JSON.parse(stored);
        spec = parsed.specialty || spec;
        ind = parsed.indication || ind;
      }
    } catch { /* ignore */ }
    setSpecialty(spec);
    setIndication(ind);
    fetchSites(spec, ind);
  }, [trialId, fetchSites]);

  const sorted = [...sites].sort((a, b) => {
    const dir = sortDir === 'desc' ? -1 : 1;
    const av = a[primarySort];
    const bv = b[primarySort];
    if (typeof av === 'string' && typeof bv === 'string') {
      return av.localeCompare(bv) * dir;
    }
    const primary = ((av as number) - (bv as number)) * dir;
    if (primary !== 0) return primary;
    return (b[secondarySort] as number) - (a[secondarySort] as number);
  });

  function toggleSort(field: SortField) {
    if (field === primarySort) {
      setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'));
    } else {
      setSecondarySort(primarySort);
      setPrimarySort(field);
      setSortDir('desc');
    }
  }

  const avgCost = sites.length
    ? `$${(sites.reduce((s, x) => s + x.cost_per_patient, 0) / sites.length).toFixed(2)}`
    : '—';
  const avgTrials = sites.length
    ? String(Math.round(sites.reduce((s, x) => s + x.total_trials, 0) / sites.length))
    : '—';
  const statesRepresented = [...new Set(sites.map((s) => s.state).filter(Boolean))].length;

  return (
    <DashboardLayout role="Sponsor">
      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>

      {/* Header */}
      <header style={headerSection}>
        <div>
          <button onClick={() => router.push(`/dashboard/trials/${trialId}`)} style={backBtn}>
            <ArrowLeft size={14} /> Back to Trial
          </button>
          <h1 style={pageTitle}>Site Recommendations</h1>
          <p style={{ color: phoenixGray, fontSize: '14px', margin: '4px 0 0 0', fontWeight: '600' }}>
            {specialty} · {indication} indication
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          {!loading && (
            <div style={countPill}>
              {sites.length} sites · {statesRepresented} states
            </div>
          )}
          <button onClick={() => fetchSites(specialty, indication)} style={reloadBtn} disabled={loading}>
            <RefreshCw size={15} style={{ animation: loading ? 'spin 1s linear infinite' : 'none' }} />
            Refresh
          </button>
        </div>
      </header>

      {/* Sort bar */}
      {!loading && !error && sites.length > 0 && (
        <div style={sortBar}>
          <span style={sortLabelStyle}>Sort by:</span>
          {(Object.keys(SORT_LABELS) as SortField[]).map((field) => (
            <button
              key={field}
              onClick={() => toggleSort(field)}
              style={{
                ...sortChip,
                backgroundColor: primarySort === field ? phoenixBlack : 'white',
                color: primarySort === field ? 'white' : phoenixBlack,
                border: primarySort === field ? 'none' : '1px solid #E5E7EB',
              }}
            >
              {SORT_LABELS[field]}
              {primarySort === field && (
                sortDir === 'desc'
                  ? <ChevronDown size={13} style={{ marginLeft: 4 }} />
                  : <ChevronUp size={13} style={{ marginLeft: 4 }} />
              )}
            </button>
          ))}
          <span style={{ ...sortLabelStyle, marginLeft: '8px' }}>
            Secondary: <strong style={{ color: phoenixBlack }}>{SORT_LABELS[secondarySort]}</strong>
          </span>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div style={centeredState}>
          <Loader2 size={36} color={phoenixOrange} style={{ animation: 'spin 1s linear infinite' }} />
          <p style={{ color: phoenixGray, fontWeight: '700', marginTop: '16px', fontSize: '15px' }}>
            Scanning site registry and performance data…
          </p>
          <p style={{ color: '#9CA3AF', fontSize: '12px', margin: '6px 0 0 0', fontWeight: '600' }}>
            Checking trial history, regional pricing, and enrollment capacity across the US
          </p>
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <div style={errorBox}>
          <p style={{ margin: 0, fontWeight: '700', color: '#B91C1C' }}>{error}</p>
          <button onClick={() => fetchSites(specialty, indication)} style={{ ...reloadBtn, marginTop: '12px' }}>
            Retry
          </button>
        </div>
      )}

      {/* Results */}
      {!loading && !error && (
        <div style={{ display: 'grid', gridTemplateColumns: '1.8fr 1fr', gap: '40px' }}>

          {/* Site cards */}
          <section style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {sorted.map((site) => (
              <div key={site.npi} style={cardStyle}>

                {/* Top row */}
                <div style={{ marginBottom: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <h3 style={siteNameStyle}>{site.name}</h3>
                    <span style={specialtyTag}>{site.specialty}</span>
                  </div>
                  <div style={metaRow}>
                    <span style={metaChip}>
                      <MapPin size={12} /> {site.city}, {site.state}
                    </span>
                    {site.phone && (
                      <span style={metaChip}>
                        <Phone size={12} /> {site.phone}
                      </span>
                    )}
                  </div>
                </div>

                {/* Stats grid: 4 cols top row + cost spanning full width below */}
                <div style={statsRow}>
                  <StatBox label="Prior Trials" value={String(site.total_trials)} accent="#FB923C" />
                  <StatBox label="Completion" value={pct(site.completion_rate)} accent="#10B981" />
                  <StatBox label="Indication Match" value={pct(site.indication_match_rate)} accent="#6366F1" />
                  <StatBox label="Recruiting Now" value={String(site.recruiting_trials)} accent="#F59E0B" />
                  <div style={{ ...costBar, borderTop: `3px solid ${phoenixBlack}` }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <DollarSign size={13} color={phoenixBlack} />
                      <span style={statBoxLabel}>Est. Cost per Patient Visit</span>
                    </div>
                    <span style={{ ...statBoxValue, color: phoenixBlack, fontSize: '20px' }}>
                      ${site.cost_per_patient.toFixed(2)}
                      <span style={{ fontSize: '12px', fontWeight: '600', color: phoenixGray, marginLeft: '6px' }}>
                        ({site.state} region · GPCI {site.gpci_factor.toFixed(2)}×)
                      </span>
                    </span>
                  </div>
                </div>

                {/* CTAs */}
                <div style={{ display: 'flex', gap: '10px', marginTop: '16px' }}>
                  <button
                    onClick={() => router.push(`/dashboard/site/${site.npi}`)}
                    style={outlineBtn}
                  >
                    View Profile <ExternalLink size={14} />
                  </button>
                  <button
                    onClick={() => router.push(`/dashboard/site/${site.npi}/questionnaire`)}
                    style={orangeBtn}
                  >
                    Send Questionnaire <ClipboardList size={14} />
                  </button>
                </div>
              </div>
            ))}

            {sorted.length === 0 && (
              <p style={{ color: phoenixGray, fontWeight: '600', textAlign: 'center', marginTop: '40px' }}>
                No sites found. Try refreshing to get a new sample.
              </p>
            )}
          </section>

          {/* Sidebar */}
          <aside style={{ display: 'flex', flexDirection: 'column', gap: '20px', position: 'sticky' as const, top: '40px', alignSelf: 'start' }}>

            {/* Summary card */}
            <div style={summaryCard}>
              <h4 style={summaryTitle}>Report Summary</h4>
              <SummaryRow label="Trial" value={String(trialId)} />
              <SummaryRow label="Specialty" value={specialty} />
              <SummaryRow label="Indication" value={indication} />
              <SummaryRow label="Sites Found" value={String(sites.length)} />
              <SummaryRow label="States Covered" value={String(statesRepresented)} />
              <SummaryRow label="Avg Cost / Patient" value={avgCost} />
              <SummaryRow label="Avg Prior Trials" value={avgTrials} last />
            </div>

            {/* Legend */}
            <div style={legendCard}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
                <Info size={15} color={phoenixOrange} />
                <span style={legendTitle}>Understanding these metrics</span>
              </div>
              {METRIC_LEGEND.map((m, idx) => (
                <div key={m.label} style={{
                  ...legendRow,
                  borderBottom: idx === METRIC_LEGEND.length - 1 ? 'none' : '1px solid #F3F4F6',
                  paddingBottom: idx === METRIC_LEGEND.length - 1 ? 0 : '14px',
                  marginBottom: idx === METRIC_LEGEND.length - 1 ? 0 : '14px',
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <div style={{ width: '9px', height: '9px', borderRadius: '50%', backgroundColor: m.color, flexShrink: 0 }} />
                    <span style={legendLabel}>{m.label}</span>
                  </div>
                  <p style={legendDesc}>{m.description}</p>
                </div>
              ))}
            </div>

            <div style={compliancePill}>
              <ShieldCheck size={14} color="#10B981" />
              <span style={{ fontSize: '11px', fontWeight: '750', color: '#065F46' }}>
                HIPAA COMPLIANT · VERIFIED PUBLIC DATA
              </span>
            </div>
          </aside>
        </div>
      )}
    </DashboardLayout>
  );
}

/* ---- Sub-components ---- */

function StatBox({ label, value, accent }: { label: string; value: string; accent: string }) {
  return (
    <div style={{ ...statBox, borderTop: `3px solid ${accent}` }}>
      <div style={statBoxLabel}>{label}</div>
      <div style={{ ...statBoxValue, color: accent }}>{value}</div>
    </div>
  );
}

function SummaryRow({ label, value, last }: { label: string; value: string; last?: boolean }) {
  return (
    <div style={{
      display: 'flex', justifyContent: 'space-between', padding: '11px 0',
      borderBottom: last ? 'none' : '1px solid #F3F4F6',
    }}>
      <span style={{ fontSize: '12px', color: '#6B7280', fontWeight: '600' }}>{label}</span>
      <span style={{ fontSize: '12px', color: '#111827', fontWeight: '750' }}>{value}</span>
    </div>
  );
}

function pct(n: number) {
  return `${Math.round(n * 100)}%`;
}

/* ---- Styles ---- */

const headerSection: React.CSSProperties = { display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', paddingBottom: '28px', borderBottom: '1px solid #F3F4F6', marginBottom: '24px' };
const backBtn: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '6px', background: 'none', border: 'none', cursor: 'pointer', color: '#9CA3AF', fontWeight: '750', fontSize: '11px', textTransform: 'uppercase', letterSpacing: '1px', marginBottom: '10px', padding: 0 };
const pageTitle: React.CSSProperties = { fontSize: '32px', fontWeight: '750', color: '#111827', margin: 0, letterSpacing: '-0.5px' };
const countPill: React.CSSProperties = { backgroundColor: '#F3F4F6', color: '#6B7280', padding: '6px 14px', borderRadius: '20px', fontSize: '12px', fontWeight: '750' };
const reloadBtn: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 14px', borderRadius: '10px', fontSize: '13px', fontWeight: '700', color: '#111827', backgroundColor: 'white', border: '1px solid #E5E7EB', cursor: 'pointer' };

const sortBar: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '24px' };
const sortLabelStyle: React.CSSProperties = { fontSize: '11px', fontWeight: '750', color: '#9CA3AF', textTransform: 'uppercase', letterSpacing: '0.5px' };
const sortChip: React.CSSProperties = { padding: '6px 14px', borderRadius: '20px', fontSize: '12px', fontWeight: '750', cursor: 'pointer', display: 'flex', alignItems: 'center' };

const centeredState: React.CSSProperties = { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: '320px' };
const errorBox: React.CSSProperties = { backgroundColor: '#FEF2F2', border: '1px solid #FECACA', borderRadius: '16px', padding: '28px', textAlign: 'center' };

const cardStyle: React.CSSProperties = { backgroundColor: 'white', padding: '28px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const siteNameStyle: React.CSSProperties = { fontSize: '19px', fontWeight: '750', color: '#111827', margin: '0 0 8px 0' };
const metaRow: React.CSSProperties = { display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' };
const metaChip: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '4px', fontSize: '12px', color: '#6B7280', fontWeight: '600' };
const specialtyTag: React.CSSProperties = { flexShrink: 0, backgroundColor: '#FFF7ED', color: '#FB923C', border: '1px solid #FFBF65', padding: '3px 10px', borderRadius: '20px', fontSize: '11px', fontWeight: '750' };

const statsRow: React.CSSProperties = { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '10px', padding: '16px', backgroundColor: '#F9FAFB', borderRadius: '14px' };
const statBox: React.CSSProperties = { backgroundColor: 'white', borderRadius: '10px', padding: '12px 14px' };
const costBar: React.CSSProperties = { gridColumn: '1 / -1', backgroundColor: 'white', borderRadius: '10px', padding: '12px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' };
const statBoxLabel: React.CSSProperties = { fontSize: '10px', fontWeight: '750', color: '#9CA3AF', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' };
const statBoxValue: React.CSSProperties = { fontSize: '17px', fontWeight: '750' };

const outlineBtn: React.CSSProperties = { flex: 1, padding: '11px', border: '1.5px solid #111827', borderRadius: '10px', backgroundColor: 'white', color: '#111827', fontWeight: '750', fontSize: '13px', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px' };
const orangeBtn: React.CSSProperties = { flex: 1, padding: '11px', border: 'none', borderRadius: '10px', backgroundColor: '#FB923C', color: '#111827', fontWeight: '750', fontSize: '13px', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px' };

const summaryCard: React.CSSProperties = { backgroundColor: 'white', padding: '24px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const summaryTitle: React.CSSProperties = { fontWeight: '750', fontSize: '15px', margin: '0 0 12px 0', color: '#111827' };

const legendCard: React.CSSProperties = { backgroundColor: 'white', padding: '24px', borderRadius: '20px', border: '1px solid #E5E7EB' };
const legendTitle: React.CSSProperties = { fontSize: '13px', fontWeight: '750', color: '#111827' };
const legendRow: React.CSSProperties = {};
const legendLabel: React.CSSProperties = { fontSize: '12px', fontWeight: '750', color: '#111827' };
const legendDesc: React.CSSProperties = { fontSize: '12px', color: '#6B7280', lineHeight: '1.6', margin: '0 0 0 17px', fontWeight: '500' };

const compliancePill: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: '8px', backgroundColor: '#ECFDF5', padding: '10px 14px', borderRadius: '10px', border: '1px solid #D1FAE5' };