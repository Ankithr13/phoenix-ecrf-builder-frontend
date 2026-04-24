import { NextRequest, NextResponse } from 'next/server';

// Run on Node (not Edge) so we can use pdfjs-dist / mammoth.
export const runtime = 'nodejs';
export const maxDuration = 60;

const OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY!;
const OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions';
const MODEL = 'openai/gpt-4o-mini';

// ─────────────────────────────────────────────────────────────
// Text extraction
// ─────────────────────────────────────────────────────────────

async function extractText(file: File): Promise<string> {
  const name = file.name.toLowerCase();
  const buf = Buffer.from(await file.arrayBuffer());

  if (name.endsWith('.pdf')) {
    // Use pdfjs-dist (Mozilla's PDF.js) directly — more reliable than pdf-parse
    // in Next.js / Turbopack environments. Requires `serverExternalPackages: ["pdfjs-dist"]`
    // in next.config.ts so worker paths resolve correctly.
    const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');
    const uint8 = new Uint8Array(buf);
    const doc = await pdfjs.getDocument({
      data: uint8,
      disableWorker: true,
      isEvalSupported: false,
      useSystemFonts: true,
    } as Parameters<typeof pdfjs.getDocument>[0]).promise;

    // Only extract up to 30 pages — our chunker uses just the first 5 chunks
    // (~25 pages of text) so going further is wasted work.
    const maxPages = Math.min(doc.numPages, 30);

    // Extract all pages in parallel instead of sequentially (big speedup)
    const pageTexts = await Promise.all(
      Array.from({ length: maxPages }, async (_, i) => {
        const page = await doc.getPage(i + 1);
        const content = await page.getTextContent();
        return content.items.map((item) => ('str' in item ? item.str : '')).join(' ');
      })
    );

    return pageTexts.join('\n');
  }

  if (name.endsWith('.docx')) {
    const mammoth = await import('mammoth');
    const { value } = await mammoth.extractRawText({ buffer: buf });
    return value || '';
  }

  // .doc legacy — best handled by the Python service; fall back to raw text
  if (name.endsWith('.doc')) {
    return buf.toString('utf8').replace(/[^\x20-\x7E\n]+/g, ' ');
  }

  // Plain text / unknown
  return buf.toString('utf8');
}

// ─────────────────────────────────────────────────────────────
// Chunking (same algorithm as the Python version)
// ─────────────────────────────────────────────────────────────

function chunkText(text: string, chunkSize = 1000, overlap = 200): string[] {
  const words = text.split(/\s+/);
  const chunks: string[] = [];
  const step = chunkSize - overlap;
  for (let i = 0; i < words.length; i += step) {
    chunks.push(words.slice(i, i + chunkSize).join(' '));
  }
  return chunks;
}

// ─────────────────────────────────────────────────────────────
// LLM call helper — one focused call returning parsed JSON
// ─────────────────────────────────────────────────────────────

type LLMError = { __error__: string; detail?: unknown };

async function callOpenRouter(
  systemPrompt: string,
  userPrompt: string,
  label: string
): Promise<Record<string, unknown> | LLMError> {
  try {
    const res = await fetch(OPENROUTER_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${OPENROUTER_API_KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: MODEL,
        messages: [
          { role: 'system', content: systemPrompt },
          { role: 'user', content: userPrompt },
        ],
        response_format: { type: 'json_object' },
        temperature: 0.1,
      }),
    });

    if (!res.ok) {
      const body = await res.text();
      console.error(`[${label}] HTTP ${res.status}:`, body);
      return { __error__: `${label} failed (HTTP ${res.status}): ${body.slice(0, 200)}` };
    }

    const data = await res.json();
    const content = data?.choices?.[0]?.message?.content ?? '';
    return JSON.parse(content);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    console.error(`[${label}] exception:`, msg);
    return { __error__: `${label} exception: ${msg}` };
  }
}

// ─────────────────────────────────────────────────────────────
// Stage 1: summary extraction
// ─────────────────────────────────────────────────────────────

const SUMMARY_SYSTEM =
  'You are a clinical trial protocol parser. Extract ONLY information that is explicitly stated ' +
  'in the protocol text. Never invent values. If a field is not present, use an empty string or ' +
  'empty array. Return only valid JSON matching the requested schema.';

function buildSummaryPrompt(relevantText: string): string {
  return `Extract the protocol summary as a JSON object with EXACTLY this shape:

{
  "study_title": "",
  "protocol_id": "",
  "sponsor": "",
  "phase": "",
  "indication": "",
  "objectives": [],
  "methodology": "",
  "duration": "",
  "number_of_patients": 0,
  "inclusion_criteria": [],
  "exclusion_criteria": [],
  "required_specialties": [],
  "required_certifications": [],
  "required_experience": [],
  "required_procedures": [],
  "required_equipment": [],
  "enrollment_start": "",
  "enrollment_period": ""
}

Rules:
- Only use facts stated in the text below.
- If a field isn't stated, leave the string empty or the array empty. Do NOT guess.
- "number_of_patients" is an integer; use 0 if not stated.

Protocol text:
"""
${relevantText}
"""

Return ONLY the JSON object.`;
}

// ─────────────────────────────────────────────────────────────
// Stage 2: section specs (fully dynamic questions)
// ─────────────────────────────────────────────────────────────

type SectionSpec = {
  id: string;
  order: number;
  title: string;
  description: string;
  focus: string;
};

const SECTION_SPECS: SectionSpec[] = [
  {
    id: 'section_1',
    order: 1,
    title: 'Contact Details & Practice Setting',
    description: 'Information about the PI and site practice setting.',
    focus:
      'Questions about principal investigator contact info (name, title, email, phone), ' +
      'site name/address, and practice setting type (hospital, private practice, academic, etc.). ' +
      'These are mostly generic site-identification questions; tailor any specialty-setting ' +
      'questions based on the required_specialties in the summary.',
  },
  {
    id: 'section_2',
    order: 2,
    title: 'Investigator Interest & Experience',
    description: 'PI interest in the study and relevant prior experience.',
    focus:
      'Questions about investigator interest in this specific protocol and prior experience with: ' +
      'the indication, the study phase, the required procedures, and the required certifications. ' +
      'Use required_experience, required_certifications, and phase from the summary to make questions specific.',
  },
  {
    id: 'section_3',
    order: 3,
    title: 'Patient Population & Recruitment',
    description: 'Patient database, recruitment capacity, and recruitment strategy.',
    focus:
      "Questions about: number of patients matching the indication in the site's database, " +
      'realistic enrollment projection, and recruitment techniques. ' +
      'Use the indication, inclusion_criteria, exclusion_criteria, and number_of_patients ' +
      'from the summary to ground the questions (e.g. reference specific inclusion criteria ' +
      'when asking about matching patients).',
  },
  {
    id: 'section_4',
    order: 4,
    title: 'Facilities & Equipment',
    description: 'Availability of required facilities, equipment, and procedures.',
    focus:
      'Questions confirming the site has each required_equipment item and can perform each ' +
      'required_procedure from the summary. Also ask about document storage and monitor space. ' +
      'Each piece of required equipment/procedure should get its own boolean question if there are few, ' +
      "or be combined into a multiple_choice 'which do you have' question if there are many (>5).",
  },
  {
    id: 'section_5',
    order: 5,
    title: 'Regulatory & Contract',
    description: 'IRB process, contracting, and competing studies.',
    focus:
      'Questions about IRB type (central/local), typical contract turnaround time, ' +
      'number of competing studies for this indication, and regulatory experience ' +
      'relevant to the study phase.',
  },
];

const SECTION_SYSTEM =
  'You are a clinical trial feasibility expert designing site-qualification questionnaires. ' +
  'You generate questions that are specific to the provided protocol summary — referencing ' +
  'actual inclusion criteria, procedures, equipment, etc. from the summary. ' +
  'You never fabricate protocol facts; if the summary is empty for a field, ask a generic version of the question. ' +
  'Return only valid JSON matching the requested schema.';

const ALLOWED_TYPES = ['text', 'email', 'phone', 'number', 'boolean', 'single_choice', 'multiple_choice'] as const;
type QType = (typeof ALLOWED_TYPES)[number];

function buildSectionPrompt(spec: SectionSpec, summary: Record<string, unknown>, relevantText: string): string {
  const qIdPrefix = spec.id.replace('section_', 'q');
  return `Generate the questions for ONE section of a site feasibility questionnaire.

Section:
  id: "${spec.id}"
  order: ${spec.order}
  title: "${spec.title}"
  description: "${spec.description}"
  focus: ${spec.focus}

Protocol summary (ground truth — use this to make questions specific):
${JSON.stringify(summary, null, 2)}

Excerpt from protocol (for additional context only):
"""
${relevantText.slice(0, 2500)}
"""

Return a JSON object with EXACTLY this shape:

{
  "id": "${spec.id}",
  "title": "${spec.title}",
  "description": "${spec.description}",
  "order": ${spec.order},
  "questions": [
    {
      "id": "${qIdPrefix}_1",
      "category": "string_snake_case",
      "type": "one of: ${ALLOWED_TYPES.join(', ')}",
      "question": "the question text",
      "required": true,
      "order": 1,
      "options": ["only for single_choice or multiple_choice"],
      "validation": { "min": 0 }
    }
  ]
}

Rules:
1. Generate between 3 and 8 questions that fit the section focus.
2. Question IDs must be "${qIdPrefix}_1", "${qIdPrefix}_2", etc.
3. \`type\` must be one of: ${ALLOWED_TYPES.join(', ')}.
4. Include \`options\` ONLY for single_choice and multiple_choice.
5. Include \`validation\` ONLY for number types (e.g. { "min": 0 }).
6. Ground questions in the summary when possible — e.g. if required_equipment includes "MRI scanner",
   ask "Does your site have an MRI scanner available for this study?" rather than a generic equipment question.
7. Do NOT invent protocol facts. If the summary doesn't mention something, write a generic version.

Return ONLY the JSON object.`;
}

// ─────────────────────────────────────────────────────────────
// Normalize / guard against schema drift
// ─────────────────────────────────────────────────────────────

type Question = {
  id: string;
  category: string;
  type: QType;
  question: string;
  required: boolean;
  order: number;
  options?: string[];
  validation?: Record<string, number>;
};

type Section = {
  id: string;
  title: string;
  description: string;
  order: number;
  questions: Question[];
  _generation_error?: string;
};

function normalizeSection(raw: Record<string, unknown> | LLMError, spec: SectionSpec): Section {
  if (!raw || typeof raw !== 'object' || '__error__' in raw) {
    return {
      id: spec.id,
      title: spec.title,
      description: spec.description,
      order: spec.order,
      questions: [],
      _generation_error: raw && '__error__' in raw ? String((raw as LLMError).__error__) : 'unknown',
    };
  }

  const rawQuestions = Array.isArray((raw as { questions?: unknown }).questions)
    ? (raw as { questions: unknown[] }).questions
    : [];

  const qIdPrefix = spec.id.replace('section_', 'q');
  const cleaned: Question[] = [];

  rawQuestions.forEach((qUnknown, idx) => {
    if (!qUnknown || typeof qUnknown !== 'object') return;
    const q = qUnknown as Record<string, unknown>;

    const rawType = typeof q.type === 'string' ? q.type : 'text';
    const type: QType = (ALLOWED_TYPES as readonly string[]).includes(rawType) ? (rawType as QType) : 'text';

    const cq: Question = {
      id: typeof q.id === 'string' ? q.id : `${qIdPrefix}_${idx + 1}`,
      category: typeof q.category === 'string' ? q.category : 'general',
      type,
      question: typeof q.question === 'string' ? q.question : '',
      required: Boolean(q.required ?? true),
      order: typeof q.order === 'number' ? q.order : idx + 1,
    };

    if ((type === 'single_choice' || type === 'multiple_choice') && Array.isArray(q.options)) {
      cq.options = q.options.filter((o): o is string => typeof o === 'string');
    }
    if (type === 'number' && q.validation && typeof q.validation === 'object') {
      cq.validation = q.validation as Record<string, number>;
    }

    cleaned.push(cq);
  });

  return {
    id: spec.id,
    title: spec.title,
    description: spec.description,
    order: spec.order,
    questions: cleaned,
  };
}

// ─────────────────────────────────────────────────────────────
// Orchestration
// ─────────────────────────────────────────────────────────────

const EMPTY_SUMMARY = {
  study_title: '',
  protocol_id: '',
  sponsor: '',
  phase: '',
  indication: '',
  objectives: [],
  methodology: '',
  duration: '',
  number_of_patients: 0,
  inclusion_criteria: [],
  exclusion_criteria: [],
  required_specialties: [],
  required_certifications: [],
  required_experience: [],
  required_procedures: [],
  required_equipment: [],
  enrollment_start: '',
  enrollment_period: '',
};

async function generateQuestionnaire(chunks: string[]) {
  const relevantText = chunks.slice(0, 5).join('\n\n');

  // Stage 1 — summary (must finish first so sections can be grounded)
  const summaryRaw = await callOpenRouter(SUMMARY_SYSTEM, buildSummaryPrompt(relevantText), 'summary');

  let summary: Record<string, unknown>;
  let summaryError: string | undefined;
  if (summaryRaw && '__error__' in summaryRaw) {
    summary = { ...EMPTY_SUMMARY };
    summaryError = String((summaryRaw as LLMError).__error__);
  } else {
    summary = summaryRaw as Record<string, unknown>;
  }

  // Stage 2 — fan out all 5 sections in parallel
  const sectionResults = await Promise.all(
    SECTION_SPECS.map((spec) =>
      callOpenRouter(SECTION_SYSTEM, buildSectionPrompt(spec, summary, relevantText), `section_${spec.order}`)
    )
  );

  const sections = sectionResults.map((raw, i) => normalizeSection(raw, SECTION_SPECS[i]));

  // Collect any per-section generation errors
  const sectionErrors = sections.filter((s) => s._generation_error).map((s) => `${s.title}: ${s._generation_error}`);

  const result: {
    protocolSummary: Record<string, unknown>;
    sections: Section[];
    _summary_error?: string;
    _section_errors?: string[];
    _all_failed?: boolean;
  } = {
    protocolSummary: summary,
    sections,
  };

  if (summaryError) result._summary_error = summaryError;
  if (sectionErrors.length > 0) result._section_errors = sectionErrors;
  // Flag the case where everything failed — likely API key / credit issue
  if (sectionErrors.length === SECTION_SPECS.length) result._all_failed = true;

  return result;
}

// ─────────────────────────────────────────────────────────────
// POST handler
// ─────────────────────────────────────────────────────────────

export async function POST(request: NextRequest) {
  try {
    if (!OPENROUTER_API_KEY) {
      return NextResponse.json({ error: 'OPENROUTER_API_KEY is not set in .env.local' }, { status: 500 });
    }

    const formData = await request.formData();
    const file = formData.get('file');

    if (!file || !(file instanceof File)) {
      return NextResponse.json({ error: 'No file provided' }, { status: 400 });
    }

    const extension = file.name.toLowerCase().split('.').pop() ?? '';
    if (!['pdf', 'docx', 'doc'].includes(extension)) {
      return NextResponse.json(
        { error: 'Unsupported file type. Please upload a PDF, DOCX, or DOC file.' },
        { status: 400 }
      );
    }

    const text = await extractText(file);
    if (!text.trim()) {
      return NextResponse.json({ error: 'No extractable text found in document.' }, { status: 422 });
    }

    const chunks = chunkText(text);
    const llmResult = await generateQuestionnaire(chunks);

    return NextResponse.json({
      file_name: file.name,
      total_words: text.split(/\s+/).length,
      total_chunks: chunks.length,
      full_questionnaire: llmResult,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    console.error('parse-protocol error:', message);
    return NextResponse.json({ error: 'Protocol parsing failed', detail: message }, { status: 500 });
  }
}
