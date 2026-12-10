/* serverTime reads the server's zone-less timestamps as UTC.
   `npm test` (Node 22.6 or later: the TypeScript is run with type stripping). */
import assert from "node:assert/strict";
import { test } from "node:test";

// A zone west of UTC, so reading naive text as local time would show.
process.env.TZ = "America/New_York";

const { serverTime, dateTimeText } = await import("../src/format.ts");

test("a timestamp with no zone is read as UTC, not local time", () => {
  assert.equal(serverTime("2026-12-10T14:03:00").toISOString(), "2026-12-10T14:03:00.000Z");
  // What new Date() alone does with the same text, which is the bug this fixes.
  assert.notEqual(new Date("2026-12-10T14:03:00").toISOString(), "2026-12-10T14:03:00.000Z");
});

test("microseconds, as Python's isoformat writes them, are accepted", () => {
  assert.equal(serverTime("2026-12-10T14:03:00.123456").toISOString(), "2026-12-10T14:03:00.123Z");
});

test("a timestamp that names its zone is left as it is", () => {
  assert.equal(serverTime("2026-12-10T14:03:00Z").toISOString(), "2026-12-10T14:03:00.000Z");
  assert.equal(serverTime("2026-12-10T14:03:00+00:00").toISOString(), "2026-12-10T14:03:00.000Z");
  assert.equal(serverTime("2026-12-10T09:03:00-05:00").toISOString(), "2026-12-10T14:03:00.000Z");
});

test("the shown text is the local time of the UTC instant", () => {
  assert.equal(dateTimeText("2026-12-10T14:03:00"), new Date("2026-12-10T14:03:00Z").toLocaleString());
});
