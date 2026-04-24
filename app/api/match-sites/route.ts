import { NextRequest, NextResponse } from 'next/server';

export const runtime = 'nodejs';
export const maxDuration = 30;

const OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY!;
const OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions';
const MODEL = 'openai/gpt-4o-mini';

// ─────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────

type ProtocolSummary = {
  study_title?: string;
  phase?: string;
  indication?: string;
  required_specialties?: string[];
  required_procedures?: string[];
  required_equipment?: string[];
  number_of_patients?: number;
  inclusion_criteria?: string[];
};

type MatchedSite = {
  id: number;
  name: string;
  city: string;
  state: string;
  type: string; // e.g. "Academic Medical Center", "Private Practice"
  prior_trials_estimate: number;
  match_reasons: string[];
  contact_email: string; // fake @example.com — for the demo send-button
  pi_name: string;
  pi_specialty: string;
};

const SYSTEM_PROMPT =
  'You are helping a clinical trial sponsor identify candidate clinical research sites for a study. ' +
  'Suggest well-known, real US academic medical centers and research hospitals that have visible ' +
  'research programs in the relevant specialty. Be conservative — only suggest large, established ' +
  'institutions with published research presence. Return only valid JSON.';

function buildPrompt(summary: ProtocolSummary): string {
  return `Suggest 5 candidate clinical research sites for this protocol.

PROTOCOL:
- Indication: ${summary.indication || '(not specified)'}
- Phase: ${summary.phase || '(not specified)'}
- Required specialties: ${(summary.required_specialties || []).join(', ') || '(not specified)'}
- Required procedures: ${(summary.required_procedures || []).join(', ') || '(not specified)'}
- Required equipment: ${(summary.required_equipment || []).join(', ') || '(not specified)'}
- Target enrollment: ${summary.number_of_patients || '(not specified)'} patients

Return JSON with EXACTLY this shape:

{
  "sites": [
    {
      "id": 1,
      "name": "Full institution name",
      "city": "City",
      "state": "Two-letter state code",
      "type": "Academic Medical Center | Hospital System | Research Center | Private Practice",
      "prior_trials_estimate": 0,
      "match_reasons": ["Short reason 1", "Short reason 2", "Short reason 3"],
      "contact_email": "research-office@example.com",
      "pi_name": "Dr. First Last",
      "pi_specialty": "Specialty matching the protocol"
    }
  ]
}

Rules:
1. Suggest 5 sites — diverse geographic locations across the US.
2. Pick large, well-known academic medical centers or research hospitals that plausibly run trials in this specialty (e.g. Mass General, Mayo Clinic, MD Anderson, etc.). Vary the institutions across protocols.
3. "prior_trials_estimate" is an APPROXIMATE number — it's okay to estimate based on institution size and specialty fit. Use a number between 3 and 25.
4. "match_reasons" should be 2-4 short phrases (not full sentences) explaining why this site fits THIS protocol — reference the indication, specialty, equipment, or phase.
5. "contact_email" should be a plausible institutional research office email at example.com (NOT a real address). Format: research-[institution-slug]@example.com
6. "pi_name" should be a placeholder Dr. name (NOT a real specific person — keep names generic like "Dr. Sarah Chen", "Dr. Michael Patel"). Vary across sites.
7. "pi_specialty" should match the protocol's required specialties.

Return ONLY the JSON object.`;
}

export async function POST(request: NextRequest) {
  try {
    if (!OPENROUTER_API_KEY) {
      return NextResponse.json({ error: 'OPENROUTER_API_KEY is not set in .env.local' }, { status: 500 });
    }

    const body = (await request.json()) as { summary?: ProtocolSummary };

    if (!body.summary || typeof body.summary !== 'object') {
      return NextResponse.json({ error: '`summary` is required' }, { status: 400 });
    }

    const res = await fetch(OPENROUTER_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${OPENROUTER_API_KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: MODEL,
        messages: [
          { role: 'system', content: SYSTEM_PROMPT },
          { role: 'user', content: buildPrompt(body.summary) },
        ],
        response_format: { type: 'json_object' },
        temperature: 0.4, // a touch of variation so different protocols get different sites
      }),
    });

    if (!res.ok) {
      const errBody = await res.text();
      console.error(`match-sites HTTP ${res.status}:`, errBody);
      return NextResponse.json(
        { error: `LLM call failed (HTTP ${res.status})`, detail: errBody.slice(0, 300) },
        { status: 502 }
      );
    }

    const data = await res.json();
    const content = data?.choices?.[0]?.message?.content ?? '';
    const parsed = JSON.parse(content) as { sites?: MatchedSite[] };

    // Normalize / guard against schema drift
    const sites: MatchedSite[] = Array.isArray(parsed.sites)
      ? parsed.sites
          .filter((s) => s && typeof s === 'object')
          .map((s, i) => ({
            id: typeof s.id === 'number' ? s.id : i + 1,
            name: typeof s.name === 'string' ? s.name : 'Unknown Site',
            city: typeof s.city === 'string' ? s.city : '',
            state: typeof s.state === 'string' ? s.state : '',
            type: typeof s.type === 'string' ? s.type : 'Research Center',
            prior_trials_estimate: typeof s.prior_trials_estimate === 'number' ? s.prior_trials_estimate : 5,
            match_reasons: Array.isArray(s.match_reasons)
              ? s.match_reasons.filter((r): r is string => typeof r === 'string')
              : [],
            contact_email: typeof s.contact_email === 'string' ? s.contact_email : 'research@example.com',
            pi_name: typeof s.pi_name === 'string' ? s.pi_name : 'Dr. Jane Doe',
            pi_specialty: typeof s.pi_specialty === 'string' ? s.pi_specialty : '',
          }))
      : [];

    return NextResponse.json({ sites });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    console.error('match-sites error:', message);
    return NextResponse.json({ error: 'Site matching failed', detail: message }, { status: 500 });
  }
}
