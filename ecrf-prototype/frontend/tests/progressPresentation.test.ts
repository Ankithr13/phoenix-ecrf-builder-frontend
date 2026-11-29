import assert from "node:assert/strict";
import test from "node:test";
import { skippedVisits } from "../src/workspace/progressPresentation.ts";

test("skipped visits preserve server counts, including zero", () => {
  assert.equal(skippedVisits({ skipped: 0 }), 0);
  assert.equal(skippedVisits({ skipped: 3 }), 3);
});

test("older or invalid responses leave skipped visits unavailable", () => {
  for (const row of [{}, { skipped: null }, { skipped: "3" }, { skipped: -1 }, { skipped: 1.5 }]) {
    assert.equal(skippedVisits(row), null);
  }
});
