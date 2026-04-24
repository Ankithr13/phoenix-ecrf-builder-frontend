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
  protocol_id?: string;
  sponsor?: string;
  phase?: string;
  indication?: string;
  objectives?: string[];
  methodology?: string;
  duration?: string;
  number_of_patients?: number;
  inclusion_criteria?: string[];
  exclusion_criteria?: string[];
  required_specialties?: string[];
  required_certifications?: string[];
  required_experience?: string[];
  required_procedures?: string[];
  required_equipment?: string[];
  enrollment_start?: string;
  enrollment_period?: string;
};

// A response is { question_id: answer } — answer can be string, number, boolean, or string[]
type ResponseValue = string | number | boolean | string[];
type SiteResponses = Record<string, ResponseValue>;

// The questionnaire that was sent to the site (so we know what each question_id meant)
type Question = {
  id: string;
  category?: string;
  type: string;
  question: string;
  options?: string[];
};
type Section = {
  id: string;
  title: string;
  questions: Question[];
};

type ScoreRequest = {
  summary: ProtocolSummary;
  sections: Section[]; // the questionnaire that was sent
  responses: SiteResponses; // the site's answers
};

// Scoring rubric — five categories, weighted
const CATEGORIES = [
  { key: 'investigator_fit', label: 'Investigator fit & experience', weight: 25 },
  { key: 'patient_population', label: 'Patient population & recruitment', weight: 30 },
  { key: 'facilities', label: 'Facilities & equipment', weight: 25 },
  { key: 'regulatory', label: 'Regulatory & contracting', weight: 10 },
  { key: 'operational', label: 'Operational readiness', weight: 10 },
] as const;

type CategoryKey = (typeof CATEGORIES)[number]['key'];

type CategoryScore = {
  key: CategoryKey;
  label: string;
  weight: number;
  raw_score: number; // 0–100 from the LLM
  reasoning: string;
};

type ScoreResult = {
  overall_score: number; // 0–100, deterministic weighted sum
  verdict: 'strong_fit' | 'moderate_fit' | 'weak_fit' | 'poor_fit';
  categories: CategoryScore[];
  missing: string[]; // protocol requirements the site doesn't meet
  red_flags: string[]; // concerning answers
  strengths: string[]; // things the site does well
};

// ─────────────────────────────────────────────────────────────
// Build a compact "what the site said" view for the LLM
// ─────────────────────────────────────────────────────────────

function buildSiteAnswersView(sections: Section[], responses: SiteResponses): string {
  const lines: string[] = [];
  for (const section of sections) {
    lines.push(`\n## ${section.title}`);
    for (const q of section.questions) {
      const answer = responses[q.id];
      const answerStr =
        answer === undefined ? '(not answered)' : Array.isArray(answer) ? answer.join(', ') : String(answer);
      lines.push(`- Q: ${q.question}\n  A: ${answerStr}`);
    }
  }
  return lines.join('\n');
}

// ─────────────────────────────────────────────────────────────
// LLM scoring call — returns structured per-category judgments
// ─────────────────────────────────────────────────────────────

const SCORING_SYSTEM =
  'You are a clinical trial feasibility reviewer evaluating whether a clinical site is a good fit ' +
  "for a specific protocol. You score rigorously based on evidence from the site's responses. " +
  'You never invent facts the site did not state. A missing answer is not evidence of capability. ' +
  'Return only valid JSON.';

function buildScoringPrompt(summary: ProtocolSummary, siteAnswers: string): string {
  return `Score this clinical site against the protocol below.

PROTOCOL SUMMARY:
${JSON.stringify(summary, null, 2)}

SITE'S QUESTIONNAIRE RESPONSES:
${siteAnswers}

Evaluate the site on each of these 5 categories. For each category, give:
- raw_score: 0–100 (be rigorous; 100 = perfect fit with strong evidence, 50 = acceptable, 0 = unfit or no evidence)
- reasoning: 1–2 sentences citing specific answers

Then produce three short lists:
- missing: protocol requirements the site explicitly does NOT meet (cite the requirement)
- red_flags: answers that are concerning (e.g. unrealistic enrollment projection, lack of PI experience in this indication)
- strengths: answers that are especially strong

Return JSON with EXACTLY this shape:

{
  "categories": {
    "investigator_fit":   { "raw_score": 0, "reasoning": "" },
    "patient_population": { "raw_score": 0, "reasoning": "" },
    "facilities":         { "raw_score": 0, "reasoning": "" },
    "regulatory":         { "raw_score": 0, "reasoning": "" },
    "operational":        { "raw_score": 0, "reasoning": "" }
  },
  "missing":    [],
  "red_flags":  [],
  "strengths":  []
}

Scoring guidance:
- investigator_fit: PI experience with this phase, indication, required procedures, required certifications.
- patient_population: size of relevant patient database vs needed enrollment, realistic enrollment projection, quality of recruitment plan.
- facilities: presence of each required_equipment item and ability to perform each required_procedure.
- regulatory: IRB setup and prior regulatory experience relevant to this protocol's phase.
- operational: competing studies, document storage, monitor accommodations, contract turnaround.

Return ONLY the JSON object.`;
}

type LLMScoringOutput = {
  categories: Record<CategoryKey, { raw_score: number; reasoning: string }>;
  missing: string[];
  red_flags: string[];
  strengths: string[];
};

async function callScoringLLM(summary: ProtocolSummary, siteAnswers: string): Promise<LLMScoringOutput> {
  const res = await fetch(OPENROUTER_URL, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${OPENROUTER_API_KEY}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: MODEL,
      messages: [
        { role: 'system', content: SCORING_SYSTEM },
        { role: 'user', content: buildScoringPrompt(summary, siteAnswers) },
      ],
      response_format: { type: 'json_object' },
      temperature: 0.1,
    }),
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Scoring LLM returned ${res.status}: ${body}`);
  }

  const data = await res.json();
  const content = data?.choices?.[0]?.message?.content ?? '';
  return JSON.parse(content) as LLMScoringOutput;
}

// ─────────────────────────────────────────────────────────────
// Deterministic weighted sum + normalization
// ─────────────────────────────────────────────────────────────

function clamp(n: number, lo: number, hi: number): number {
  if (Number.isNaN(n)) return lo;
  return Math.max(lo, Math.min(hi, n));
}

function computeOverallScore(llmOutput: LLMScoringOutput): ScoreResult {
  const categories: CategoryScore[] = CATEGORIES.map((cat) => {
    const catOut = llmOutput.categories?.[cat.key] ?? { raw_score: 0, reasoning: 'No assessment.' };
    return {
      key: cat.key,
      label: cat.label,
      weight: cat.weight,
      raw_score: clamp(Number(catOut.raw_score), 0, 100),
      reasoning: typeof catOut.reasoning === 'string' ? catOut.reasoning : '',
    };
  });

  // weighted average → weights sum to 100, so this is a direct 0–100 score
  const totalWeight = categories.reduce((s, c) => s + c.weight, 0);
  const weightedSum = categories.reduce((s, c) => s + c.raw_score * c.weight, 0);
  const overall = Math.round(weightedSum / totalWeight);

  let verdict: ScoreResult['verdict'];
  if (overall >= 80) verdict = 'strong_fit';
  else if (overall >= 60) verdict = 'moderate_fit';
  else if (overall >= 40) verdict = 'weak_fit';
  else verdict = 'poor_fit';

  return {
    overall_score: overall,
    verdict,
    categories,
    missing: Array.isArray(llmOutput.missing) ? llmOutput.missing : [],
    red_flags: Array.isArray(llmOutput.red_flags) ? llmOutput.red_flags : [],
    strengths: Array.isArray(llmOutput.strengths) ? llmOutput.strengths : [],
  };
}

// ─────────────────────────────────────────────────────────────
// POST /api/score-site
// ─────────────────────────────────────────────────────────────

export async function POST(request: NextRequest) {
  try {
    if (!OPENROUTER_API_KEY) {
      return NextResponse.json({ error: 'OPENROUTER_API_KEY is not set in .env.local' }, { status: 500 });
    }

    const body = (await request.json()) as Partial<ScoreRequest>;

    if (!body.summary || typeof body.summary !== 'object') {
      return NextResponse.json({ error: '`summary` is required' }, { status: 400 });
    }
    if (!Array.isArray(body.sections)) {
      return NextResponse.json({ error: '`sections` array is required' }, { status: 400 });
    }
    if (!body.responses || typeof body.responses !== 'object') {
      return NextResponse.json({ error: '`responses` object is required' }, { status: 400 });
    }

    const siteAnswers = buildSiteAnswersView(body.sections, body.responses);
    const llmOutput = await callScoringLLM(body.summary, siteAnswers);
    const result = computeOverallScore(llmOutput);

    return NextResponse.json(result);
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    console.error('score-site error:', message);
    return NextResponse.json({ error: 'Scoring failed', detail: message }, { status: 500 });
  }
}
