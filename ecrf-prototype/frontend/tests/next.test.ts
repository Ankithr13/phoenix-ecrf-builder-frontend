/* The ?next= check on the login page: only a path on this site. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { safeNext } from "../src/auth/next.ts";

test("a path on this site is kept, with its query", () => {
  assert.equal(safeNext("/"), "/");
  assert.equal(safeNext("/site/s/1/patients/BGH-001"), "/site/s/1/patients/BGH-001");
  assert.equal(safeNext("/review/3?tab=flags#f12"), "/review/3?tab=flags#f12");
});

test("nothing given goes to the default page", () => {
  assert.equal(safeNext(null), "/");
  assert.equal(safeNext(""), "/");
  assert.equal(safeNext(null, "/studies"), "/studies");
});

test("another site is never a destination", () => {
  for (const bad of [
    "https://evil.example", "http://evil.example/login", "//evil.example", "///evil.example",
    "/\\evil.example", "\\\\evil.example", "javascript:alert(1)", "evil.example", "review/3",
    "/\t/evil.example", "/\n/evil.example", " /review",
  ]) {
    assert.equal(safeNext(bad), "/", JSON.stringify(bad));
  }
});
