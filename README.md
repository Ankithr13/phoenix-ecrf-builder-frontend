# Phoenix Engage Clinical

## Project Goals

Phoenix Engage Clinical is an automated clinical trial site matching service that parses study requirements and sponsor necessities to provide accurate matches between sponsor trials and host sites. This project aims to expedite all facets of this process to eliminate wasted time and unnecessary costs for sponsors looking to conduct their trials.

## Structure

This semester, we focused our efforts on the sponsor side of the software. Through our current progress, sponsors can log in and verify their status as a sponsor through authentication before being met with the clinical dashboard. The dashboard features a summarized view of all sponsor trials with options to create new studies, view existing trial details, and track site matching progress.

The sponsor workflow we implemented includes:

- User authentication via Clerk (sponsor role verification)
- Create a new study with protocol criteria
- AI-powered protocol upload that generates structured feasibility questionnaires
- Site matching using three integrated APIs (NPI Registry, CMS Pricing, ClinicalTrials.gov)
- View ranked site recommendations with experience scores and cost estimates
- Site profile pages with CDA document upload and DocuSign integration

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

3. Once in the root of the repository, run:

   ```bash
   npm install
   ```

4. Add the following environment variables to the `.env.local` file:

   ```bash
   NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY
   CLERK_SECRET_KEY
   DOCUSIGN_INTEGRATION_KEY
   DOCUSIGN_USER_ID
   DOCUSIGN_ACCOUNT_ID
   DOCUSIGN_PRIVATE_KEY
   OPENROUTER_API_KEY
   ```

5. Run:

   ```bash
   npm run dev
   ```

6. Once the server starts, you will be given a `localhost:3000` link. Paste that link into your browser to view the application and begin making edits.

## Known Bugs and Errors

### Supabase Integration

No database integration exists. All data is stored in `localStorage` client-side or held in memory only.

This means:

- Generated questionnaires are stored in `localStorage`
- Site matching results are not persisted across sessions
- Uploaded documents are not tracked in a database
- No audit trail of sponsor actions

We only have user authentication and user information stored via Clerk. Hence, the future team must set up Supabase/Convex to store:

| Entity            | Table Name           | Key Fields                                                                                                                                  |
| ----------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Protocols         | `protocols`          | `id`, `study_title`, `sponsor`, `phase`, `indication`, `inclusion_criteria`, `exclusion_criteria`, `uploaded_file_url`, `created_at`        |
| Questionnaires    | `questionnaires`     | `id`, `protocol_id`, `sections` (JSONB), `questions` (JSONB), `llm_response_raw` (JSONB)                                                    |
| Site Matches      | `site_matches`       | `id`, `protocol_id`, `site_npi`, `site_name`, `total_trials`, `indication_match_rate`, `completion_rate`, `cost_per_patient`, `match_score` |
| Documents         | `documents`          | `id`, `protocol_id`, `site_id`, `file_name`, `file_url`, `doc_type`, `envelope_id`, `status`, `signed_file_url`                             |
| Sponsor Decisions | `sponsor_selections` | `id`, `protocol_id`, `selected_site_npi`, `selection_date`, `status`, `notes`                                                               |

### Protocol Upload and AI Questionnaire Generation

The LLM prompt successfully extracts only information present in the protocol, reducing hallucinations compared to open-ended generation. However:

- The prompt is long, around 8 KB
- LLM calls take around 30 seconds per upload
- In rare cases, hallucinated fields still appear
- The model only processes about 20 pages of the protocol

Potential improvements:

- Reduce prompt length by moving the 8-section question template to a separate JSON schema file
- Use `response_format: { type: "json_schema" }` with strict schema definition
- Implement caching using protocol hash matching
- Fine-tune a smaller model for faster inference

### CMS Geographic Cost Adjustment

We currently use a state-level mapping, such as `CA -> 1.18`, instead of exact ZIP-to-locality mapping. This causes all California sites to receive the same cost adjustment, even though locality codes differ regionally.

Additionally, cost calculations use only CPT 99213, office visit, as a proxy:

```text
National Base Cost = 2.11 x 33.4009 = 70.47
```

```text
Local Cost = 70.47 x avg_gpci
```

This is not per-procedure pricing and is only a high-level approximation.

To improve accuracy:

```text
Final Cost per Procedure =
(Procedure RVU x Conversion Factor) x avg_gpci
```

Recommended solution:

- Download full CMS PFS dataset, 31,116 rows
- Store as `public/data/pfs_rvu.csv`
- Create lookup function in `/api/cms-pricing`
- Update `/api/site-match` to sum costs across all required procedures

### ClinicalTrials.gov Site Name Matching

Current fuzzy matching uses:

```javascript
siteName.toLowerCase().includes(facility.toLowerCase());
```

This misses many valid matches because facility names often use abbreviations or formatting differences.

Examples:

- MD Anderson vs. The University of Texas MD Anderson Cancer Center
- Dana Farber vs. Dana-Farber Cancer Institute

Future work should implement stronger string similarity scoring.