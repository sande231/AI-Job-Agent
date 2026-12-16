import assert from "node:assert/strict";
import test from "node:test";

import { countLabel } from "./text.js";

test("countLabel uses the singular only for exactly one", () => {
  assert.equal(countLabel(1, "job"), "1 job");
  assert.equal(countLabel(0, "job"), "0 jobs");
  assert.equal(countLabel(2, "job"), "2 jobs");
  assert.equal(countLabel(1, "match", "matches"), "1 match");
  assert.equal(countLabel(5, "match", "matches"), "5 matches");
});

test("countLabel treats missing or bad counts as zero", () => {
  assert.equal(countLabel(undefined, "job"), "0 jobs");
  assert.equal(countLabel(null, "application"), "0 applications");
  assert.equal(countLabel("3", "job"), "3 jobs");
  assert.equal(countLabel("lots", "job"), "0 jobs");
});
