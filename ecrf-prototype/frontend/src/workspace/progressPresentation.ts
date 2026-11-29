/** Read the optional count supplied by the hospital-progress API. */
export function skippedVisits(row: object): number | null {
  const value = (row as { skipped?: unknown }).skipped;
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : null;
}
