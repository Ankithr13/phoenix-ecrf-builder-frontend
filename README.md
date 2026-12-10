# Phoenix Engage Clinical

> **Looking for the eCRF Builder (Fall 2026)?** It lives in
> [`ecrf-prototype/`](ecrf-prototype/README.md) and runs live at
> <https://phoenix-ecrf.up.railway.app>. This file and the Next.js app at the
> repository root describe the earlier Phoenix Engage site-matching project.

## Project Goals

Phoenix Engage Clinical is an automated clinical trial site matching service that parses study requirements and sponsor necessities to provide accurate matches between sponsor trials and host sites. This project aims to expedite all facets of this process to eliminate wasted time and unnecessary costs for sponsors looking to conduct their trials.

---

## Structure

This semester, we focused our efforts on the sponsor side of the software. Through our current progress, sponsors can log in and verify their status as a sponsor through authentication before being met with the clinical dashboard. The dashboard features a summarized view of all sponsor trials with options to create new studies, view existing trial details, and track site matching progress.

The sponsor workflow we implemented includes:

- User authentication via Clerk (sponsor role verification)
- Create a new study with protocol criteria
- AI-powered protocol upload that generates structured feasibility questionnaires
- Site matching using three integrated APIs (NPI Registry, CMS Pricing, ClinicalTrials.gov)
- View ranked site recommendations with experience scores and cost estimates
- Site profile pages with CDA document upload and DocuSign integration

The technical architecture of the project follows:

- The app runs on React, Typescript, and Next.js
- Clerk: Used for user authentication and sponsor role verification
- OpenRouter (GPT 4o-mini): Powers the document parsing, summary generation, questionnaire generation, and site matching feature
 - Site matching also runs on three integrated APIs (NPI Registry, CMS Pricing, and ClinicalTrials.gov) to fetch information and make matches
- DocuSign API: Integrated into the app to allow for in-app CDA signing
- Supabase, PostgreSQL: Intended tools for information storage and querying throughout the entire site
 - We did not get to this part because of the complexity of implementing the other parts of the architecture

---

## How to Run

All finished code from this semester is stored in the `dev` branch of the repository. To run the current project, follow these steps:

1. Clone the repository onto your machine.

2. Download the ESLint and Prettier extensions. Copy this code into `.vscode/settings.json`:

```json
{
  "editor.formatOnSave": true,
  "[javascript]": {
    "editor.defaultFormatter": "esbenp.prettier-vscode"
  },
  "[typescript]": {
    "editor.defaultFormatter": "esbenp.prettier-vscode"
  }
}
```

3. Once in the root of the repository, run `npm install`.

4. Add the following to your `.env.local` file:
   - `DOCUSIGN_INTEGRATION_KEY`
   - `DOCUSIGN_USER_ID`
   - `DOCUSIGN_ACCOUNT_ID`
   - `DOCUSIGN_PRIVATE_KEY`

5. Configure `.env.local` with Clerk variables as described in the [Authentication](#feature-authentication--role-based-access-sign-in-sign-up-admin) section below.

6. Add `OPENROUTER_API_KEY` to the `.env.local` file.

7. Run `npm run dev` to access the development environment. Once the server starts, you will be given a `localhost:3000` link. Paste that link into your browser to view the application and begin making edits.

---

## Known Bugs and Errors

### Site Matching 

In the midst of merging all of our code, we did not realize that the site matching feature had been removed from the latest version. This feature should be able to fit into the latest build without conflict. However, to verify that the fix works, we need to be able to get past the authentication, which is tricky to run at the moment because of Clerk's env variables being accessible only to the person who holds the current API key. Instructions on how to generate a new key are laid out in the features. The code for site matching is accessible under a previous commit, titled "site matching features with API routes." It is just too risky for us to fix it at this moment, when we cannot see if the change is breaking or not.

### Supabase Integration

No database integration exists. All data is stored in `localStorage` (client-side) or held in memory only. This means:

- Generated questionnaires are stored in `localStorage`
- Site matching results are not persisted across sessions
- Uploaded documents are not tracked in a database
- No audit trail of sponsor actions

We only have user authentication/user information stored via Clerk. Hence, the future team must set up Supabase/Convex to store:

| Entity | Table Name | Key Fields |
|--------|------------|------------|
| Protocols | `protocols` | `id`, `study_title`, `sponsor`, `phase`, `indication`, `inclusion_criteria`, `exclusion_criteria`, `uploaded_file_url`, `created_at` |
| Questionnaires | `questionnaires` | `id`, `protocol_id`, `sections` (JSONB), `questions` (JSONB), `llm_response_raw` (JSONB) |
| Site Matches | `site_matches` | `id`, `protocol_id`, `site_npi`, `site_name`, `total_trials`, `indication_match_rate`, `completion_rate`, `cost_per_patient`, `match_score` |
| Documents | `documents` | `id`, `protocol_id`, `site_id`, `file_name`, `file_url`, `doc_type` (protocol/CDA/contract/budget), `envelope_id`, `status` (pending/sent/completed), `signed_file_url` |
| Sponsor Decisions | `sponsor_selections` | `id`, `protocol_id`, `selected_site_npi`, `selection_date`, `status` (bookmarked/rejected/accepted), `notes` |

### Protocol Upload and AI Questionnaire Generation

The LLM prompt successfully extracts only information present in the protocol (reducing hallucinations compared to open-ended generation). However, the prompt is long (~8KB) and the LLM call takes 30 seconds per upload. In rare cases, the model still hallucinates fields not present in the protocol. The model also only takes in about 20 pages of the protocol, so there is still room to make the LLM calls more efficient.

**Potential improvements:**

- Reduce prompt length by moving the 8-section question template to a separate JSON schema file
- Use `response_format: { type: 'json_schema' }` with a strict schema definition (currently using `json_object`)
- Implement caching: if the same protocol (hash) is uploaded twice, return cached result without calling LLM
- Consider fine-tuning a smaller model for faster inference

### CMS Geographic Cost Adjustment

We use a state-level mapping (e.g., `CA → 1.18`) instead of an exact zip-to-locality mapping. This means all sites in California get the same cost adjustment, even though Northern and Southern California have different locality codes. Future implementation may need a proper zip-to-locality database.

Currently, we calculate a single average cost per patient using only the office visit procedure (CPT 99213) as a proxy. Without per-procedure pricing, we might recommend a site that's cheap for office visits but expensive for the actual treatments needed.

```
National Base Cost (office visit) = 2.11 RVU × $33.4009 = $70.47
Local Cost = $70.47 × avg_gpci (e.g., 0.977 for SF) = $68.85
```

This is **NOT** per-procedure pricing. We assume every patient visit costs the same regardless of what procedures are performed (chemotherapy infusion, IV therapy, lab work, etc.). This is a simplification that works for high-level site comparison but lacks precision.

To get accurate costs, we need to calculate for each procedure code in the protocol:

```
Final Cost per Procedure = (Procedure RVU × Conversion Factor) × avg_gpci
```

**A possible solution:**

1. Download the full PFS dataset (31,116 rows) from CMS: https://pfs.data.cms.gov/dataset/7c7df311-5315-4f38-b9ed-fd62f8bebe11. This contains RVUs for every CPT/HCPCS code.
2. Store locally as `public/data/pfs_rvu.csv`
3. Create a lookup function in `/api/cms-pricing`
4. Update `/api/site-match` to sum costs for all required procedures

### ClinicalTrials.gov Site Name Matching

The fuzzy matching (`siteName.toLowerCase().includes(facility.toLowerCase())`) misses many trials because facility names in ClinicalTrials.gov often use abbreviations or different formats. Implementing string similarity scoring could be useful for this issue.

Examples of this bug:
- MD Anderson is stored as *The University of Texas MD Anderson Cancer Center* — contains the same keywords but has a length mismatch
- Dana Farber is stored as *Dana-Farber Cancer Institute* — our search term is missing a hyphen

---

## Features

### User Interface: Design System

The design system for Phoenix Engage prioritizes simplicity and organization. No pre-existing styling packages were used, but the design of future pages should mirror some of the current pages in content organization and color styles. The website's primary colors are orange, white, and black, and features are condensed into labeled boxes for simplicity and ease of use. Some notable features include:

- **Agenda:** Organized in boxes that resemble a Kanban board and Notion's primary layout.
- **Main dashboard:** Places each critical feature into boxes and condenses information so that the user sees the most important information as soon as they open the website (e.g., price-per-patient, critical tasks, and active sites).

The use cases for each color in the design are as follows:

| Color | Use |
|-------|-----|
| `#FFD8B4` | Backgrounds (e.g., dashboard side menu) |
| `#FB923C` | Action buttons |
| `#111827` | Text |
| `#6B7280` | Sub-text |

The next team should generally follow this design system; however, if there are any issues with accessibility or inconsistencies, they should be free to make changes as they see fit, as long as they do not deviate too much from the original design. Additionally, a logo has been provided in the project's Google Drive folder that may be used in future PEC branding and presentations.

---

### Feature: Protocol Upload and AI Questionnaire Generation
`/api/upload_protocol`

Using an LLM allows for dynamic questionnaire generation from any protocol. There is no longer a need to manually write and hardcode questions.

**What it does:**

- Accepts PDF or DOCX files
- Extracts text using `pdf2json` (for PDFs) and `mammoth` (for DOCX)
- Sends extracted text to OpenRouter (GPT-4o-mini) to generate a JSON-structured feasibility questionnaire
- Returns a JSON object containing `protocolSummary` (study title, sponsor, phase, criteria) and `sections` (8 sections with questions covering PI details, patient population, equipment, regulatory, etc.)

**Required environment variables in `.env.local`:**

- `OPENROUTER_API_KEY` — API key for OpenRouter (GPT-4o-mini) to generate feasibility questionnaires from study protocols. Example: `sk-or-v1-xxxxx`

---

### Feature: NPI Registry Search
`/api/npi-search`

The NPI API's `taxonomy_description` parameter is a simple text match, not a semantic search, so a facility with "Radiation Oncology" as taxonomy will **NOT** appear when searching "Oncology". This means we need to use oncology-related terms to capture all relevant sites. This could still use some experimentation (we mainly tested oncology trials).

**What it does:**

- Searches the CMS NPI Registry for organizations (NPI-2) matching a specialty (e.g., Oncology)
- Uses multiple search terms because the API only matches exact taxonomy descriptions — searching only "Oncology" misses centers labeled "Radiation Oncology" or "Hematology & Oncology"
- Filters out non-clinical facilities (transportation, home health, pharmacies, nursing homes)
- Returns site name, address, phone, specialty, and NPI

**Filtering logic:**

- Keep only NPI-2 (organizations, not individual providers)
- Keep only active status (`"A"`)
- Remove keywords like `TRANSPORTATION`, `HOME HEALTH`, `PHARMACY`
- Keep keywords like `CANCER`, `HOSPITAL`, `CLINIC`, `RESEARCH`

---

### Feature: CMS Geographic Cost Adjustment
`/api/cms-pricing`

The CMS Open Data API returns 403/404 errors when accessed programmatically (requires authentication or specific headers). The direct CSV download URL works reliably and the CSV is small (~7KB) and can be cached locally, making lookups faster and more reliable than API calls.

**What it does:**

- Reads a local CSV file (`public/data/gpci.csv`) containing Medicare locality data
- Returns the average GPCI factor for a given locality code (e.g., `0111205` = San Francisco)
- Calculates: `Local Cost = National Base Cost × Avg GPCI`

**CSV Structure:**

| Column | Description | Example |
|--------|-------------|---------|
| `year` | Calendar year | `2026` |
| `gpci_work` | Geographic adjustment for physician work | `1.095` |
| `gpci_pe` | Geographic adjustment for practice expense | `1.410` |
| `gpci_mp` | Geographic adjustment for malpractice | `0.425` |
| `locality` | 7-digit Medicare locality code | `0111205` |
| `loc_description` | Human-readable region name | `SAN FRANCISCO-OAKLAND-BERKELEY` |
| `mac` | Medicare Administrative Carrier code | `01112` |
| `mac_description` | Carrier name | `NORTHERN CALIFORNIA` |

**Key terms defined:**

- **GPCI (Geographic Practice Cost Index):** A multiplier that adjusts Medicare payments based on local costs (labor, rent, supplies). Example: San Francisco avg GPCI = 0.977 → costs are ~2.3% lower than national average.
- **Locality:** A specific geographic area (counties grouped together) that shares the same Medicare payment rates. Example: `0111205` = San Francisco + Oakland + Berkeley area.
- **RVU (Relative Value Unit):** Measures physician work, practice expense, and malpractice risk for a procedure. Example: Office visit (99213) = 2.11 RVUs.
- **Conversion Factor:** Dollar value per RVU set annually by CMS. Example: 2026 = $33.4009.
- **Facility vs Non-Facility:** Facility = hospital setting (lower physician payment because the hospital covers overhead). Non-facility = private practice (higher payment). Example: Non-facility $95.15 vs. Facility $57.45 for a standard office visit.

---

### Feature: Clinical Trials Experience
`/api/clinical-trials`

**What it does:**

- Queries ClinicalTrials.gov API for studies matching an indication (e.g., `"cancer"`)
- Extracts facility names, locations, and trial statuses from the `contactsLocationsModule`
- For a given site name, returns:
  - `total_trials`: Number of trials at that site
  - `indication_match_rate`: % of trials that are cancer-related (higher = more relevant experience)
  - `completion_rate`: % of trials completed vs. active/recruiting
  - `recruiting_trials`: Current active trials (signal of operational capacity)

---

### Feature: Authentication & Role-Based Access
`/sign-in`, `/sign-up`, `/admin`

**What it does:**

- Authenticates users through Clerk with email/password or Google OAuth
- Enforces role separation at login — users select Sponsor or Site during sign-up, which determines their dashboard view
- Admin role is verified via Clerk organization membership (`org:admin`). Admin users see an additional "Admin Panel" link in the sidebar that is hidden from all other roles
- The admin panel (`/admin`) provides a management interface only accessible to org admins

**Implementation notes:**

- `ClerkProvider` wraps the entire app in `app/layout.tsx` — removing this will break all authentication
- Role is stored in Clerk user metadata and checked client-side via `useOrganization()` in `app/components/dashboardlayout.tsx`
- Middleware (`middleware.ts`) protects all `/dashboard` and `/admin` routes — unauthenticated users are redirected to `/sign-in`
- Google OAuth requires the Google social connection to be enabled in the Clerk dashboard

> **Known limitation:** Role assignment on sign-up is currently stored as user metadata but not yet enforced server-side on API routes. A malicious user could technically call sponsor-only API endpoints without being a sponsor. Future teams should add server-side role checks to sensitive API routes using Clerk's `auth()` helper.

**Environment Variables:**

All secrets must be added to a `.env.local` file in the project root (never commit this file).

| Variable | Where to find / What to do |
|----------|---------------------------|
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk Dashboard → API Keys |
| `CLERK_SECRET_KEY` | Clerk Dashboard → API Keys |
| `NEXT_PUBLIC_CLERK_SIGN_IN_URL` | Set to `/sign-in` |
| `NEXT_PUBLIC_CLERK_SIGN_UP_URL` | Set to `/sign-up` |
| `NEXT_PUBLIC_CLERK_AFTER_SIGN_IN_URL` | Set to `/dashboard` |
| `NEXT_PUBLIC_BASE_URL` | Set to `http://localhost:3000` (dev) or your deployed URL |

---

### Feature: CDA Upload and DocuSign eSignature Integration
`/api/docusign/*`

**What it does:**

- Allows sponsors to upload CDA PDFs for matched clinical sites
- Stores uploaded CDA files locally in the `uploads/` folder
- Creates a document record in the local SQLite database
- Pre-fills PI signer name and email from the site record when available
- Allows sponsors to add an optional delegate signer
- Sends the CDA to DocuSign for electronic signature
- Stores the returned DocuSign envelope ID in the database
- Updates the site CDA status to `sent`
- Polls DocuSign for envelope status while waiting for signatures
- Allows sponsors to download the completed signed PDF
- Uses the webhook route to save completed signed documents to the local `tmf/` folder
- Marks the CDA as `completed` after DocuSign reports that the envelope is complete

**Implementation notes:**

- The DocuSign logic is implemented in `app/lib/docusign.ts` using the `docusign-esign` package
- The integration uses JWT authentication with DocuSign's demo environment
- Uploaded CDA files are sent as DocuSign envelopes with one or more signers
- The primary signer is usually the site PI, and an optional delegate signer can be added with a second routing order
- Signature tabs are currently placed on page 1 using fixed x/y coordinates
- The CDA frontend workflow lives in `app/dashboard/site/[id]/cda/page.tsx`

**API routes:**

- `/api/docusign/upload`
- `/api/docusign/send`
- `/api/docusign/status/[envelopeId]`
- `/api/docusign/download/[envelopeId]`
- `/api/docusign/webhook`

**Required environment variables in `.env.local`:**

| Variable | Description |
|----------|-------------|
| `DOCUSIGN_INTEGRATION_KEY` | DocuSign app/integration key from the DocuSign developer dashboard |
| `DOCUSIGN_USER_ID` | DocuSign user GUID used for JWT impersonation |
| `DOCUSIGN_ACCOUNT_ID` | DocuSign account ID where envelopes are created |
| `DOCUSIGN_PRIVATE_KEY` | RSA private key for JWT authentication. Store as a PEM string with escaped newlines |

Example:

```env
DOCUSIGN_INTEGRATION_KEY=your_integration_key
DOCUSIGN_USER_ID=your_user_id
DOCUSIGN_ACCOUNT_ID=your_account_id
DOCUSIGN_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
```

> **Alternative private key setup:** If `DOCUSIGN_PRIVATE_KEY` is not set, the code looks for a `private.key` file in the project root.

**Current limitations:**

The current integration uses DocuSign's demo environment, not production. Local file storage is used for both uploaded and completed documents, so production should move these files to durable cloud storage.

---

## Fall 2026: Next Steps

The next team's work should continue from Modules 4–6 of the Phoenix workflow in the Google Drive folder. The team should focus on developing the interface and functionalities for sites who register with Phoenix Engage. One of the key features that should also be developed in this stage of the project is the budget negotiation feature. Details are included in the Phoenix workflow document of how that should be structured.

To start efficiently, the next team should follow the setup instructions, view the website in its current state, and use the Phoenix workflow diagram to plan out the next features. Model the site-side interface off of the sponsor interface, adjusting its structure to include key features for sites.

Because this project will be picked up by another team next semester, the website has not been deployed. Deployment will be handled by the incoming team once the clinical trial site functionalities have been implemented.
