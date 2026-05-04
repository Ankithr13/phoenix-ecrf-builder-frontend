import { NextRequest, NextResponse } from 'next/server';

const CT_API_BASE = 'https://clinicaltrials.gov/api/v2/studies';

interface LocationEntry {
  nct_id: string;
  status: string;
  conditions: string[];
  facility: string;
  city: string;
  state: string;
}

async function fetchLocations(condition: string, limit = 150): Promise<LocationEntry[]> {
  const params = new URLSearchParams({
    'query.term': condition,
    'filter.overallStatus': 'COMPLETED,RECRUITING,ACTIVE_NOT_RECRUITING',
    pageSize: String(Math.min(limit, 200)),
    format: 'json',
  });

  const res = await fetch(`${CT_API_BASE}?${params}`);
  if (!res.ok) return [];

  const data = await res.json();
  const studies: any[] = data.studies ?? [];
  const entries: LocationEntry[] = [];

  for (const study of studies) {
    const protocol = study.protocolSection ?? {};
    const locs: any[] = protocol.contactsLocationsModule?.locations ?? [];
    const nctId: string = protocol.identificationModule?.nctId ?? '';
    const status: string = protocol.statusModule?.overallStatus ?? '';
    const conditions: string[] = protocol.conditionsModule?.conditions ?? [];

    for (const loc of locs) {
      if (loc.country !== 'United States') continue;
      const facility: string = loc.facility ?? '';
      if (!facility) continue;
      entries.push({ nct_id: nctId, status, conditions, facility, city: loc.city ?? '', state: loc.state ?? '' });
    }
  }

  return entries;
}

export async function GET(req: NextRequest) {
  const { searchParams } = new URL(req.url);
  const siteName = searchParams.get('site');
  const indication = searchParams.get('indication') || 'cancer';

  const locations = await fetchLocations(indication, 150);

  if (siteName) {
    // Single-site metrics mode (used in site-match orchestration)
    const nameLower = siteName.toLowerCase();
    const keywords = nameLower.split(/\s+/).filter((w) => w.length > 3);

    const matched = locations.filter((e) => {
      const fl = e.facility.toLowerCase();
      if (fl.includes(nameLower)) return true;
      return keywords.some((kw) => fl.includes(kw));
    });

    const seen = new Set<string>();
    const unique = matched.filter((e) => {
      if (seen.has(e.nct_id)) return false;
      seen.add(e.nct_id);
      return true;
    });

    const total = unique.length;
    const completed = unique.filter((e) => e.status === 'COMPLETED').length;
    const recruiting = unique.filter((e) => e.status === 'RECRUITING').length;
    const indicationMatches = unique.filter((e) =>
      e.conditions.some((c) => c.toLowerCase().includes(indication.toLowerCase()))
    ).length;

    return NextResponse.json({
      site_name: siteName,
      total_trials: total,
      completed_trials: completed,
      recruiting_trials: recruiting,
      indication_match_rate: total > 0 ? parseFloat((indicationMatches / total).toFixed(3)) : 0,
      completion_rate: total > 0 ? parseFloat((completed / total).toFixed(3)) : 0,
    });
  }

  // Top-sites mode — aggregate by facility
  const siteMap: Record<string, any> = {};

  for (const entry of locations) {
    if (!entry.state || entry.state.length > 2) continue;
    const key = entry.facility;
    if (!siteMap[key]) {
      siteMap[key] = {
        name: key,
        city: entry.city,
        state: entry.state,
        nct_ids: new Set<string>(),
        completed: 0,
        recruiting: 0,
        conditions: new Set<string>(),
      };
    }
    siteMap[key].nct_ids.add(entry.nct_id);
    if (entry.status === 'COMPLETED') siteMap[key].completed++;
    if (entry.status === 'RECRUITING') siteMap[key].recruiting++;
    entry.conditions.forEach((c) => siteMap[key].conditions.add(c.toLowerCase()));
  }

  const sites = Object.values(siteMap).map((s) => {
    const total = s.nct_ids.size;
    const indMatches = [...s.conditions].filter(
      (c) => c.includes('cancer') || c.includes('tumor') || c.includes('malignancy')
    ).length;
    return {
      name: s.name,
      city: s.city,
      state: s.state,
      total_trials: total,
      completed_trials: s.completed,
      recruiting_trials: s.recruiting,
      indication_match_rate: s.conditions.size > 0 ? parseFloat((indMatches / s.conditions.size).toFixed(3)) : 0,
      completion_rate: total > 0 ? parseFloat((s.completed / total).toFixed(3)) : 0,
    };
  });

  sites.sort((a, b) => b.total_trials - a.total_trials);
  return NextResponse.json({ sites: sites.slice(0, 50) });
}