import { NextRequest, NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import os from 'os';
import mammoth from 'mammoth';
import PDFParser from 'pdf2json';
import fetch from 'node-fetch';

const OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY;

interface OpenRouterResponse {
  choices: Array<{
    message: {
      content: string;
    };
  }>;
}

// Extract text from PDF using pdf2json
async function extractTextFromPDF(filePath: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const pdfParser = new PDFParser();
    pdfParser.on('pdfParser_dataError', (errData: Error | { parserError: Error }) =>
      reject('parserError' in errData ? errData.parserError : errData)
    );
    pdfParser.on('pdfParser_dataReady', () => {
      const text = pdfParser.getRawTextContent();
      resolve(text);
    });
    pdfParser.loadPDF(filePath);
  });
}

// Extract text from DOCX using mammoth
async function extractTextFromDocx(filePath: string): Promise<string> {
  const result = await mammoth.extractRawText({ path: filePath });
  return result.value; // returns plain text
}

// Chunk text into manageable pieces
function chunkText(text: string, chunkSize = 1000, overlap = 200): string[] {
  const words = text.split(/\s+/);
  const chunks: string[] = [];
  for (let i = 0; i < words.length; i += chunkSize - overlap) {
    chunks.push(words.slice(i, i + chunkSize).join(' '));
  }
  console.log('Text extracted, total words:', text.split(' ').length);
  console.log('Chunks created:', chunks.length);
  return chunks;
}

// Call OpenRouter LLM with new prompt
async function callLLM(chunks: string[]) {
  // ensures the api key is added!
  if (!OPENROUTER_API_KEY) {
    throw new Error('OPENROUTER_API_KEY is not set');
  }

  const relevantText = chunks.slice(0, 5).join('\n\n');

  const prompt = `
You are a clinical trial feasibility expert. Based on the provided protocol text, generate a comprehensive site feasibility questionnaire. If you find no information to generate a question, do not include it or the possible responses set below as examples. Only use information from the protocol. 

First, extract the following protocol information and return it as a JSON object:

{
  "protocolSummary": {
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
  },
  "sections": [
    {{
      "id": "section_1",
      "title": "Contact Details & Practice Setting",
      "description": "Please provide information about your practice and contact details.",
      "order": 1,
      "questions": [
        {{
          "id": "q1_1",
          "category": "contact_details",
          "type": "text",
          "question": "Principal Investigator Full Name",
          "required": true,
          "order": 1
        }},
        {{
          "id": "q1_2",
          "category": "contact_details",
          "type": "text",
          "question": "Principal Investigator Title",
          "required": true,
          "order": 2
        }},
        {{
          "id": "q1_3",
          "category": "contact_details",
          "type": "email",
          "question": "Principal Investigator Email",
          "required": true,
          "order": 3
        }},
        {{
          "id": "q1_4",
          "category": "contact_details",
          "type": "phone",
          "question": "Principal Investigator Phone",
          "required": true,
          "order": 4
        }},
        {{
          "id": "q1_5",
          "category": "practice_setting",
          "type": "single_choice",
          "question": "Please indicate the practice setting where recruitment and treatment will occur",
          "options": [
            "Hospital Outpatient Clinic",
            "Private Practice",
            "University/Academic Medical Center",
            "Dedicated Research Center/Phase 1 Unit",
            "Group Practice",
            "Site Management Organization (SMO)",
            "Other (please specify)"
          ],
          "required": true,
          "order": 5
        }},
        {{
          "id": "q1_6",
          "category": "practice_setting",
          "type": "text",
          "question": "PI's Main Specialty",
          "required": true,
          "order": 6
        }},
        {{
          "id": "q1_7",
          "category": "practice_setting",
          "type": "text",
          "question": "PI's Secondary Specialty (if applicable)",
          "required": false,
          "order": 7
        }}
      ]
    }},
    {{
      "id": "section_2",
      "title": "Investigator Interest & Experience",
      "description": "Please indicate your interest in this study and relevant experience.",
      "order": 2,
      "questions": [
        {{
          "id": "q2_1",
          "category": "investigator_interest",
          "type": "boolean",
          "question": "After reviewing the protocol synopsis, are you interested in participating in this study?",
          "required": true,
          "order": 1
        }},
        {{
          "id": "q2_2",
          "category": "investigator_interest",
          "type": "multiple_choice",
          "question": "If not interested, please indicate the reason(s):",
          "options": [
            "Insufficient patient population",
            "Competing clinical trial(s)",
            "Study design concerns",
            "Inclusion/Exclusion criteria too restrictive",
            "Staffing issues",
            "Investigational product concerns",
            "Facility/equipment limitations",
            "Other (please specify)"
          ],
          "required": false,
          "order": 2
        }},
        {{
          "id": "q2_3",
          "category": "staff_experience",
          "type": "multiple_choice",
          "question": "Does the PI have experience with the following? (Select all that apply)",
          "options": [
            "Gene therapy/gene editing trials",
            "Phase 1/2 trials",
            "Phase 3 trials",
            "Observational studies",
            "Trials in this specific indication",
            "No prior clinical trial experience"
          ],
          "required": true,
          "order": 3
        }}
      ]
    }},
    {{
      "id": "section_3",
      "title": "Patient Population & Recruitment",
      "description": "Please provide information about your patient population and recruitment capabilities.",
      "order": 3,
      "questions": [
        {{
          "id": "q3_1",
          "category": "patient_population",
          "type": "number",
          "question": "How many patients with this indication do you have in your database?",
          "required": true,
          "order": 1,
          "validation": {{"min": 0}}
        }},
        {{
          "id": "q3_2",
          "category": "patient_population",
          "type": "number",
          "question": "Of these, how many meet the key inclusion criteria?",
          "required": true,
          "order": 2,
          "validation": {{"min": 0}}
        }},
        {{
          "id": "q3_3",
          "category": "recruitment",
          "type": "number",
          "question": "What is the realistic number of subjects you believe your site could enroll in the first year?",
          "required": true,
          "order": 3,
          "validation": {{"min": 0}}
        }},
        {{
          "id": "q3_4",
          "category": "recruitment",
          "type": "percentage",
          "question": "What is your estimated screen failure rate?",
          "required": true,
          "order": 4,
          "validation": {{"min": 0, "max": 100}}
        }},
        {{
          "id": "q3_5",
          "category": "recruitment",
          "type": "multiple_choice",
          "question": "What recruitment techniques do you plan to use?",
          "options": [
            "Patient database review",
            "Social media",
            "Patient advocacy groups",
            "Doctor to patient letter",
            "Physician referrals",
            "Patient-facing posters",
            "Other (please specify)"
          ],
          "required": true,
          "order": 5
        }}
      ]
    }},
    {{
      "id": "section_4",
      "title": "Facilities & Equipment",
      "description": "Please confirm the availability of required facilities and equipment.",
      "order": 4,
      "questions": [
        {{
          "id": "q4_1",
          "category": "facilities_equipment",
          "type": "equipment_checklist",
          "question": "Please indicate which of the following equipment is available at your site:",
          "options": [
            "12-lead ECG machine (calibrated)",
            "-80°C freezer",
            "-20°C freezer",
            "Refrigerated centrifuge",
            "Class II biosafety cabinet",
            "Emergency equipment/crash cart",
            "Local laboratory capable of required tests",
            "Fibroscan/transient elastography",
            "PET/CT imaging capabilities",
            "Secure investigational product storage"
          ],
          "required": true,
          "order": 1
        }},
        {{
          "id": "q4_2",
          "category": "facilities_equipment",
          "type": "boolean",
          "question": "Do you have adequate storage for study documents and materials?",
          "required": true,
          "order": 2
        }},
        {{
          "id": "q4_3",
          "category": "facilities_equipment",
          "type": "boolean",
          "question": "Do you have space for onsite monitor accommodations?",
          "required": true,
          "order": 3
        }}
      ]
    }},
    {{
      "id": "section_5",
      "title": "Staff & Training",
      "description": "Please provide information about your research staff.",
      "order": 5,
      "questions": [
        {{
          "id": "q5_1",
          "category": "staff_experience",
          "type": "boolean",
          "question": "Do you have an adequate number of qualified staff to conduct this trial?",
          "required": true,
          "order": 1
        }},
        {{
          "id": "q5_2",
          "category": "staff_experience",
          "type": "boolean",
          "question": "Have the PI and research staff received ICH/GCP training?",
          "required": true,
          "order": 2
        }},
        {{
          "id": "q5_3",
          "category": "staff_experience",
          "type": "text",
          "question": "If yes, please indicate training source (e.g., CITI):",
          "required": false,
          "order": 3
        }}
      ]
    }},
    {{
      "id": "section_6",
      "title": "Regulatory & Contract",
      "description": "Please provide information about your regulatory and contracting processes.",
      "order": 6,
      "questions": [
        {{
          "id": "q6_1",
          "category": "regulatory_contract",
          "type": "single_choice",
          "question": "Does your site use a Central IRB or Local IRB?",
          "options": ["Central IRB", "Local IRB", "Both"],
          "required": true,
          "order": 1
        }},
        {{
          "id": "q6_2",
          "category": "regulatory_contract",
          "type": "single_choice",
          "question": "What is your average turnaround time for IRB approval?",
          "options": [
            "1-2 weeks",
            "2-4 weeks",
            "4-6 weeks",
            "6-8 weeks",
            "More than 8 weeks"
          ],
          "required": true,
          "order": 2
        }},
        {{
          "id": "q6_3",
          "category": "regulatory_contract",
          "type": "single_choice",
          "question": "What is your average turnaround time for contract/budget negotiation?",
          "options": [
            "1-2 weeks",
            "2-4 weeks",
            "4-6 weeks",
            "6-8 weeks",
            "More than 8 weeks"
          ],
          "required": true,
          "order": 3
        }},
        {{
          "id": "q6_4",
          "category": "regulatory_contract",
          "type": "boolean",
          "question": "Can you begin IRB submission prior to fully executed contract?",
          "required": true,
          "order": 4
        }}
      ]
    }},
    {{
      "id": "section_7",
      "title": "Competing Studies",
      "description": "Please provide information about competing trials.",
      "order": 7,
      "questions": [
        {{
          "id": "q7_1",
          "category": "competing_studies",
          "type": "number",
          "question": "How many competing studies for this patient population are currently active at your site?",
          "required": true,
          "order": 1,
          "validation": {{"min": 0}}
        }},
        {{
          "id": "q7_2",
          "category": "competing_studies",
          "type": "textarea",
          "question": "Please provide details of competing studies and their enrollment timelines:",
          "required": false,
          "order": 2
        }}
      ]
    }},
    {{
      "id": "section_8",
      "title": "Additional Information",
      "description": "Please provide any additional information or comments.",
      "order": 8,
      "questions": [
        {{
          "id": "q8_1",
          "category": "additional_info",
          "type": "textarea",
          "question": "Please provide any additional comments regarding your site's ability to conduct this study:",
          "required": false,
          "order": 1
        }},
        {{
          "id": "q8_2",
          "category": "additional_info",
          "type": "textarea",
          "question": "Please provide contact details for any other investigators who might be interested in this study:",
          "required": false,
          "order": 2
        }}
      ]
    }}
  ]
}

Base your response on this protocol text:
${relevantText}

Return ONLY the JSON object, no extra text.
`;
  console.log('Calling LLM with first', relevantText.length, 'text...');

  const res = await fetch('https://openrouter.ai/api/v1/chat/completions', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${OPENROUTER_API_KEY}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: 'openai/gpt-4o-mini',
      max_tokens: 8000,
      messages: [{ role: 'user', content: prompt }],
      response_format: { type: 'json_object' },
    }),
  });

  if (!res.ok) {
    return { error: 'LLM request failed', status: res.status, text: await res.text() };
  }

  const result = (await res.json()) as OpenRouterResponse;

  if (
    typeof result === 'object' &&
    result !== null &&
    'choices' in result &&
    Array.isArray((result as { choices: unknown[] }).choices) &&
    (result as { choices: Array<{ message: { content: string } }> }).choices[0]?.message?.content
  ) {
    const content = (result as { choices: Array<{ message: { content: string } }> }).choices[0].message.content;

    try {
      return JSON.parse(content);
    } catch {
      console.error('JSON parse failed:', content);
      return { error: 'Invalid JSON from LLM', raw: content };
    }
  } else {
    throw new Error('Unexpected LLM response format');
  }
}

// -------------------------
// API Handler
// -------------------------
export async function POST(req: NextRequest) {
  const formData = await req.formData();
  const file = formData.get('file') as File;

  if (!file) {
    return NextResponse.json({ error: 'No file uploaded' }, { status: 400 });
  }

  const ext = path.extname(file.name).toLowerCase();
  if (!['.pdf', '.docx'].includes(ext)) {
    return NextResponse.json({ error: 'Unsupported file type' }, { status: 400 });
  }

  const tmpPath = path.join(os.tmpdir(), file.name);
  const buffer = Buffer.from(await file.arrayBuffer());
  fs.writeFileSync(tmpPath, buffer);

  let text = '';
  if (ext === '.pdf') text = await extractTextFromPDF(tmpPath);
  else text = await extractTextFromDocx(tmpPath);

  if (!text.trim()) return NextResponse.json({ error: 'No extractable text found' }, { status: 400 });

  const chunks = chunkText(text);
  const llmResult = await callLLM(chunks);
  console.log('API RESPONSE:', llmResult);
  return NextResponse.json({
    file_name: file.name,
    total_words: text.split(/\s+/).length,
    total_chunks: chunks.length,
    full_questionnaire: llmResult,
  });
}
