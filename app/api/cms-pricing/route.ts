import { NextRequest, NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { parse } from 'csv-parse/sync';

const CONVERSION_FACTOR = 33.4009;

interface GpciRow {
  work_gpci: number;
  pe_gpci: number;
  mp_gpci: number;
  description: string;
}

// In-memory cache — populated once per server lifecycle
let gpciCache: Record<string, GpciRow> | null = null;

function loadGpci(): Record<string, GpciRow> {
  if (gpciCache) return gpciCache;

  const csvPath = path.join(process.cwd(), 'public', 'data', 'gpci.csv');
  if (!fs.existsSync(csvPath)) {
    console.log('GPCI file not found at:', csvPath);
    gpciCache = {};
    return gpciCache;
  }

  const raw = fs.readFileSync(csvPath, 'utf-8');
  const rows: any[] = parse(raw, { columns: true, skip_empty_lines: true });

  const result: Record<string, GpciRow> = {};
  for (const row of rows) {
    const code: string = (row.locality ?? '').trim();
    if (!code || code === '0000000') continue;
    result[code] = {
      work_gpci: parseFloat(row.gpci_work ?? '1') || 1,
      pe_gpci: parseFloat(row.gpci_pe ?? '1') || 1,
      mp_gpci: parseFloat(row.gpci_mp ?? '1') || 1,
      description: row.loc_description ?? '',
    };
  }

  gpciCache = result;
  return gpciCache;
}

function avgGpci(row: GpciRow): number {
  return (row.work_gpci + row.pe_gpci + row.mp_gpci) / 3;
}

export async function GET(req: NextRequest) {
  const { searchParams } = new URL(req.url);
  const locality = searchParams.get('locality');

  const gpci = loadGpci();

  // No locality → return all locality codes and their average GPCI
  if (!locality) {
    const summary = Object.entries(gpci).map(([code, row]) => ({
      locality: code,
      description: row.description,
      avg_gpci: parseFloat(avgGpci(row).toFixed(4)),
    }));
    return NextResponse.json({ localities: summary, count: summary.length });
  }

  // FIXED: Check if gpci is null or if locality doesn't exist
  if (!gpci || !gpci[locality]) {
    return NextResponse.json({ error: 'Locality not found' }, { status: 404 });
  }

  const row = gpci[locality];
  const factor = avgGpci(row);

  // Base cost per patient: national average office visit (99213) equivalent
  // RVU ≈ 2.11 non-facility. Adjusted by locality GPCI.
  const BASE_RVU = 2.11;
  const baseCost = parseFloat((BASE_RVU * CONVERSION_FACTOR).toFixed(2));
  const localCost = parseFloat((baseCost * factor).toFixed(2));

  return NextResponse.json({
    locality,
    description: row.description,
    work_gpci: row.work_gpci,
    pe_gpci: row.pe_gpci,
    mp_gpci: row.mp_gpci,
    avg_gpci: parseFloat(factor.toFixed(4)),
    base_cost_per_patient: baseCost,
    adjusted_cost_per_patient: localCost,
  });
}