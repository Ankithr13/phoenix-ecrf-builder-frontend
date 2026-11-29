export const SECTIONS = {
  dashboard: { title: "Dashboard", description: "Track protocols, review forms, and follow up on work that needs you." },
  protocols: { title: "Protocols", description: "Find uploaded protocols and continue extraction or form review." },
  upload: { title: "Upload Protocol", description: "Choose a protocol PDF, preview it, then continue to extraction." },
  ecrfs: { title: "eCRF Management", description: "Find forms awaiting extraction, review, or finalization." },
  "ecrf-status": { title: "eCRF Status", description: "Follow hospital updates and progress on assigned forms." },
  data: { title: "Clinical Data Review", description: "Verify completed forms submitted by hospitals." },
  reports: { title: "Analytics & Reports", description: "Open available protocol reports and analysis results." },
  queries: { title: "Queries", description: "Follow hospital questions and responses." },
  notifications: { title: "Notifications", description: "Keep track of hospital queries and form completion updates." },
};

export type WorkspaceSection = keyof typeof SECTIONS;
export const workspaceTitle = (section: string) => SECTIONS[section as WorkspaceSection]?.title;
