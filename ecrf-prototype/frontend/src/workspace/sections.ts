export const SECTIONS = {
  dashboard: { title: "Dashboard", description: "Track studies, review protocols, and follow up on work that needs you." },
  studies: { title: "Studies", description: "Organise protocol documents by study." },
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

