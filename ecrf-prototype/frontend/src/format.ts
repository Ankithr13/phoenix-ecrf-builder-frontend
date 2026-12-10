/* Small display helpers shared by more than one page. */

import type { Role } from "./api/types";

export const ROLE_LABEL: Record<Role, string> = {
  admin: "Admin", builder: "Database builder", data_manager: "Data manager", monitor: "Monitor",
  read_only: "Read only", investigator: "Investigator", site_coordinator: "Site coordinator",
  site_data_entry: "Site data entry",
};

/* A cost the server could not work out because prices are not configured
   comes back as null. It is never shown as $0. */
export function costText(usd: number | null | undefined): string {
  return typeof usd === "number" ? `$${usd.toFixed(4)}` : "cost not configured";
}

/* The server stores timestamps as naive UTC and sends them without a zone,
   e.g. "2026-12-10T14:03:00". new Date() reads text like that as local time,
   which shows every timestamp hours off. A date-time with no zone is
   therefore read as UTC here; one that names its zone is left as it is.
   Every server timestamp shown on screen goes through this. A bare
   calendar date (YYYY-MM-DD, such as an enrolment or visit date) is a day,
   not an instant, and must not be passed here or it would shift. */
export function serverTime(iso: string): Date {
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/i.test(iso);
  return new Date(iso.includes("T") && !hasZone ? `${iso}Z` : iso);
}

/* A server timestamp as local date and time. */
export function dateTimeText(iso: string): string {
  return serverTime(iso).toLocaleString();
}

/* A server timestamp as a local date. */
export function dateText(iso: string): string {
  return serverTime(iso).toLocaleDateString();
}
