/* Runs the shared cases in ../../shared/derive-cases.json against
   src/derive.ts. backend/tests/test_derive.py runs the same file against
   the Python copy, so the two cannot drift apart unnoticed.
   `npm test` (Node 22.6 or later: the TypeScript is run with type stripping). */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { compute, fieldValue } from "../src/derive.ts";

type Inputs = Record<string, [number, string | null]>;
interface ComputeCase {
  name: string;
  inputs: Inputs;
  subject?: { birth_year: number; sex: string };
  year?: number;
  expected: { key: string; value: number; unit: string }[];
}
interface FieldCase { name: string; key: string; value: number; unit: string | null; type: string; expected: number | null }

const cases = JSON.parse(readFileSync(new URL("../../shared/derive-cases.json", import.meta.url), "utf8")) as {
  compute: ComputeCase[];
  field_value: FieldCase[];
};

for (const c of cases.compute) {
  test(`compute: ${c.name}`, () => {
    const values = Object.fromEntries(Object.entries(c.inputs).map(([k, [value, unit]]) => [k, { value, unit }]));
    const got = compute(values, c.subject ?? null, c.year).map(({ key, value, unit }) => ({ key, value, unit }));
    assert.deepEqual(got, c.expected);
  });
}

for (const c of cases.field_value) {
  test(`field value: ${c.name}`, () => {
    assert.equal(fieldValue(c.key, c.value, { unit: c.unit, type: c.type as never }), c.expected);
  });
}
