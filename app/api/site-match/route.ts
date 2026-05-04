import { NextRequest, NextResponse } from 'next/server';

const BASE_URL = process.env.NEXT_PUBLIC_BASE_URL || 'http://localhost:3000';

const BASE_RVU = 2.11;
const CONVERSION_FACTOR = 33.4009;
const NATIONAL_BASE_COST = parseFloat((BASE_RVU * CONVERSION_FACTOR).toFixed(2));

const STATE_GPCI: Record<string, number> = {
  CA: 1.18, NY: 1.15, MA: 1.12, CT: 1.10, NJ: 1.09,
  IL: 1.05, PA: 1.03, WA: 1.06, CO: 1.02, TX: 0.98,
  FL: 0.97, GA: 0.95, OH: 0.94, MN: 0.96, NC: 0.93,
  MD: 1.04, VA: 1.01, AZ: 0.97, MI: 0.96, MO: 0.93,
};

// Fisher-Yates shuffle so we don't always get alphabetically-first sites
function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export async function POST(req: NextRequest) {
  const body = await req.json();
  const specialty: string = body.specialty || 'Oncology';
  const indication: string = body.indication || 'cancer';

  console.log('\n========== SITE-MATCH START ==========');
  console.log(`[site-match] specialty=${specialty} indication=${indication}`);
  console.log(`[site-match] BASE_URL=${BASE_URL}`);

  // 1. Fetch a large NPI pool so we have enough diversity after filtering
  let npiSites: any[] = [];
  const npiUrl = `${BASE_URL}/api/npi-search?specialty=${encodeURIComponent(specialty)}&limit=200`;
  console.log(`[site-match] Fetching NPI: ${npiUrl}`);

  try {
    const npiRes = await fetch(npiUrl);
    console.log(`[site-match] NPI status: ${npiRes.status}`);
    const npiText = await npiRes.text();
    console.log(`[site-match] NPI response (first 300): ${npiText.slice(0, 300)}`);
    const npiData = JSON.parse(npiText);
    npiSites = npiData.sites ?? [];
    console.log(`[site-match] NPI sites total: ${npiSites.length}`);
  } catch (e: any) {
    console.error(`[site-match] NPI FAILED:`, e.message);
    return NextResponse.json({ error: `Site registry lookup failed: ${e.message}` }, { status: 502 });
  }

  if (npiSites.length === 0) {
    return NextResponse.json({ error: 'No matching sites found. Try a different specialty.' }, { status: 502 });
  }

  // 2. Shuffle so we get geographic/alphabetical diversity, then pick 30
  const shuffled = shuffle(npiSites);

  // Stratify: ensure we get sites from different states
  const byState: Record<string, any[]> = {};
  for (const site of shuffled) {
    const st = site.state || 'XX';
    if (!byState[st]) byState[st] = [];
    byState[st].push(site);
  }

  // Round-robin across states to maximize geographic spread
  const stratified: any[] = [];
  const stateLists = Object.values(byState);
  let maxLen = Math.max(...stateLists.map((l) => l.length));
  for (let i = 0; i < maxLen && stratified.length < 30; i++) {
    for (const stateList of stateLists) {
      if (i < stateList.length && stratified.length < 30) {
        stratified.push(stateList[i]);
      }
    }
  }

  console.log(`[site-match] Stratified pool: ${stratified.length} sites across ${Object.keys(byState).length} states`);

  // 3. Fan out ClinicalTrials requests in parallel for all 30
  const ctPromises = stratified.map(async (site: any, i: number) => {
    const ctUrl = `${BASE_URL}/api/clinical-trials?site=${encodeURIComponent(site.name)}&indication=${encodeURIComponent(indication)}`;
    try {
      const r = await fetch(ctUrl);
      const text = await r.text();
      console.log(`[site-match] CT[${i}] "${site.name}" status=${r.status}`);
      return JSON.parse(text);
    } catch (e: any) {
      console.error(`[site-match] CT[${i}] failed for "${site.name}": ${e.message}`);
      return null;
    }
  });

  const ctResults = await Promise.all(ctPromises);
  console.log(`[site-match] CT done: ${ctResults.filter(Boolean).length}/${stratified.length} succeeded`);

  // 4. Merge, compute cost per patient
  const merged = stratified.map((site: any, i: number) => {
    const ct = ctResults[i];
    const gpci = STATE_GPCI[site.state] ?? 1.0;
    const costPerPatient = parseFloat((NATIONAL_BASE_COST * gpci).toFixed(2));

    return {
      npi: site.npi,
      name: site.name,
      city: site.city,
      state: site.state,
      address: site.address,
      phone: site.phone,
      specialty: site.specialty,
      total_trials: ct?.total_trials ?? 0,
      completed_trials: ct?.completed_trials ?? 0,
      recruiting_trials: ct?.recruiting_trials ?? 0,
      indication_match_rate: ct?.indication_match_rate ?? 0,
      completion_rate: ct?.completion_rate ?? 0,
      cost_per_patient: costPerPatient,
      gpci_factor: gpci,
    };
  });

  // Sort by total_trials desc by default
  merged.sort((a: any, b: any) => b.total_trials - a.total_trials);

  console.log(`[site-match] Returning ${merged.length} sites`);
  console.log('========== SITE-MATCH END ==========\n');

  return NextResponse.json({ sites: merged, total: merged.length, specialty, indication });
}