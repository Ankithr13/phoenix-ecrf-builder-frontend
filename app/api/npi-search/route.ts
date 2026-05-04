import { NextRequest, NextResponse } from 'next/server';

const NPI_API_BASE = 'https://npiregistry.cms.hhs.gov/api/';

const SEARCH_TERMS: Record<string, string[]> = {
  Oncology: [
    'Oncology',
    'Medical Oncology',
    'Radiation Oncology',
    'Hematology & Oncology',
    'Surgical Oncology',
    'Gynecologic Oncology',
    'Neurooncology',
    'Pediatric Hematology-Oncology',
  ],
  Cardiology: ['Cardiology', 'Cardiovascular', 'Interventional Cardiology', 'Clinical Cardiac Electrophysiology'],
  Neurology: ['Neurology', 'Neurological Surgery', 'Clinical Neurophysiology', 'Neurodevelopmental Disabilities'],
  Pediatrics: ['Pediatrics', 'Pediatric Medicine', 'Adolescent Medicine', 'Developmental-Behavioral Pediatrics'],
};

const EXCLUDE_KEYWORDS = [
  'TRANSPORTATION', 'AMBULANCE', 'HOME HEALTH', 'HOSPICE', 'HOME INFUSION',
  'NURSING CARE', 'CASE MANAGEMENT', 'PERSONAL CARE', 'ASSISTED LIVING',
  'NURSING HOME', 'DURABLE MEDICAL', 'SUPPLIES', 'PHARMACY', 'HOMEMAKER',
  'COMPANION', 'ADULT DAY', 'RESPITE', 'PHYSICAL THERAPY',
  'OCCUPATIONAL THERAPY', 'SPEECH THERAPY',
];

const INCLUDE_KEYWORDS = [
  'CANCER', 'ONCOLOGY', 'HOSPITAL', 'MEDICAL CENTER', 'CLINIC', 'HEALTH SYSTEM',
  'UNIVERSITY', 'RESEARCH', 'INFUSION', 'TREATMENT CENTER', 'MEDICAL GROUP',
  'PHYSICIANS', 'HEALTHCARE', 'HEMATOLOGY', 'TUMOR', 'RADIATION',
];

function siteRelevanceScore(name: string): number {
  const u = name.toUpperCase();
  if (u.includes('CANCER') || u.includes('ONCOLOGY')) return 0;
  if (u.includes('HOSPITAL') || u.includes('MEDICAL CENTER')) return 1;
  if (u.includes('CLINIC') || u.includes('HEALTH SYSTEM')) return 2;
  return 3;
}

function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export async function GET(req: NextRequest) {
  const { searchParams } = new URL(req.url);
  const specialty = searchParams.get('specialty') || 'Oncology';
  const limit = Math.min(parseInt(searchParams.get('limit') || '200'), 200);

  const terms = SEARCH_TERMS[specialty] ?? [specialty];

  console.log(`[npi-search] Fetching ${terms.length} terms in parallel for specialty="${specialty}"`);

  // Fire all search terms in parallel — each returns up to 200 results
  const fetchPromises = terms.map(async (term) => {
    const params = new URLSearchParams({
      version: '2.1',
      taxonomy_description: term,
      limit: '200',
    });
    try {
      const res = await fetch(`${NPI_API_BASE}?${params}`);
      if (!res.ok) {
        console.warn(`[npi-search] term="${term}" returned ${res.status}`);
        return [];
      }
      const data = await res.json();
      const results: any[] = data.results ?? [];
      console.log(`[npi-search] term="${term}" → ${results.length} raw results`);
      return results;
    } catch (e: any) {
      console.warn(`[npi-search] term="${term}" failed: ${e.message}`);
      return [];
    }
  });

  const allResultArrays = await Promise.all(fetchPromises);

  // Deduplicate by NPI across all term results
  const seenNpis = new Set<string>();
  const allResults: any[] = [];

  for (const results of allResultArrays) {
    for (const r of results) {
      if (r.enumeration_type !== 'NPI-2') continue;
      if (r.basic?.status !== 'A') continue;
      const npi: string = r.number;
      if (seenNpis.has(npi)) continue;
      seenNpis.add(npi);
      allResults.push(r);
    }
  }

  console.log(`[npi-search] ${allResults.length} unique active orgs across all terms`);

  // Filter to clinical sites
  const filtered = allResults.filter((r) => {
    const name = (r.basic?.organization_name ?? '').toUpperCase();
    if (EXCLUDE_KEYWORDS.some((kw) => name.includes(kw))) return false;

    const taxonomies: any[] = r.taxonomies ?? [];
    const hasClinicalTaxonomy = taxonomies.some((t) => {
      if (!t) return false;
      const desc = (t.desc ?? '').toUpperCase();
      return ['ONCOLOGY', 'CANCER', 'CLINIC', 'HOSPITAL', 'MEDICAL', 'RADIATION', 'HEMATOLOGY'].some(
        (kw) => desc.includes(kw)
      );
    });

    const nameIsClinical = INCLUDE_KEYWORDS.some((kw) => name.includes(kw));
    return hasClinicalTaxonomy || nameIsClinical;
  });

  console.log(`[npi-search] ${filtered.length} sites after clinical filter`);

  // Shuffle so callers don't always get alphabetical order
  const shuffled = shuffle(filtered);

  // Sort by relevance within the shuffled pool so best sites bubble up
  shuffled.sort((a, b) => {
    const na = a.basic?.organization_name ?? '';
    const nb = b.basic?.organization_name ?? '';
    return siteRelevanceScore(na) - siteRelevanceScore(nb);
  });

  const sites = shuffled.slice(0, limit).map((r) => {
    const basic = r.basic ?? {};
    const addresses: any[] = r.addresses ?? [];
    const locAddr = addresses.find((a) => a.address_purpose === 'LOCATION') ?? addresses[0] ?? {};
    const taxonomies: any[] = r.taxonomies ?? [];
    const primaryTax = taxonomies.find((t) => t?.primary) ?? taxonomies.find((t) => t?.desc) ?? null;

    return {
      npi: r.number,
      name: basic.organization_name ?? '',
      city: locAddr.city ?? '',
      state: locAddr.state ?? '',
      address: locAddr.address_1 ?? '',
      zip: locAddr.postal_code ?? '',
      phone: locAddr.telephone_number ?? '',
      specialty: primaryTax?.desc ?? specialty,
    };
  });

  console.log(`[npi-search] Returning ${sites.length} sites`);
  return NextResponse.json({ sites, total: sites.length });
}