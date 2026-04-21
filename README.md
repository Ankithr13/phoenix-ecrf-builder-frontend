# Phoenix Clinical Platform

## UI Architecture & Directory Structure

The UI is built with Next.js App Router. The codebase follows a feature-based organization strategy where pages and their specific styles are co-located.

```text
app/
├── components/          # Shared, reusable UI components (e.g., AppLayout)
├── utils/               # Shared utilities, store, and formatters
├── globals.css          # Global styles, CSS variables, and shared component styles
├── layout.tsx           # Root layout wrapper for the application
├── login/               # Authentication pages
│   ├── page.tsx
│   └── Login.css
├── sponsor/             # Sponsor-facing workflows and dashboards
│   ├── discovery/       # Site Discovery page
│   ├── feasibility/     # Feasibility Tracker page
│   ├── studies/         # Active Studies list & Study Dashboard
│   │   ├── page.tsx
│   │   └── [studyId]/   # Individual Study Dashboard & Site Detail routes
│   └── tasks/           # Sponsor Tasks page
└── site/                # Site-facing workflows
    ├── tasks/           # Site Tasks page
    └── study/           # Site-specific study views
```

**Key Architectural Decisions:**
- **Co-located CSS:** Page-specific styles (e.g., `SponsorDashboard.css`) are kept alongside their corresponding `page.tsx`.
- **Global Variables:** Design system tokens (colors, typography, spacing) are maintained in `globals.css` using CSS variables (e.g. `var(--text-primary)`).
- **Shared Styles:** Cross-page styles (like `.action-btn` or layout classes) are elevated to `globals.css` to prevent duplication.
