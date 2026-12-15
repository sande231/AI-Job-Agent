import assert from "node:assert/strict";
import test from "node:test";

import {
  STATUSES,
  canMarkAsApplied,
  countByStatus,
  filterApplications,
  formatResponseRate,
  isSubmitted,
  statusClass,
  statusOptions,
  todayIso,
} from "./lifecycle.js";

test("the lifecycle has the eight statuses in order", () => {
  assert.deepEqual(STATUSES, [
    "Saved", "Preparing", "Applied", "Assessment",
    "Interview", "Offer", "Rejected", "Withdrawn",
  ]);
});

test("Saved and Preparing are never submitted", () => {
  assert.equal(isSubmitted({ status: "Saved" }), false);
  assert.equal(isSubmitted({ status: "Preparing", date_applied: "2026-01-01" }), false);
  assert.equal(isSubmitted({ status: "Applied" }), true);
  assert.equal(isSubmitted({ status: "Rejected" }), true);
  assert.equal(isSubmitted({ status: "Withdrawn" }), false);
  assert.equal(isSubmitted({ status: "Withdrawn", date_applied: "2026-01-01" }), true);
});

test("only Saved and Preparing can be marked as applied", () => {
  assert.equal(canMarkAsApplied({ status: "Saved" }), true);
  assert.equal(canMarkAsApplied({ status: "Preparing" }), true);
  assert.equal(canMarkAsApplied({ status: "Applied" }), false);
  assert.equal(canMarkAsApplied({ status: "Withdrawn" }), false);
});

test("the dropdown never offers Applied before Mark as Applied", () => {
  assert.deepEqual(statusOptions({ status: "Saved" }), ["Saved", "Preparing", "Withdrawn"]);
  assert.deepEqual(statusOptions({ status: "Interview" }), STATUSES);
  assert.deepEqual(statusOptions({ status: "Pending" })[0], "Pending");
});

test("statusClass makes safe CSS class names", () => {
  assert.equal(statusClass("Preparing"), "status preparing");
  assert.equal(statusClass("Bad <x>"), "status badx");
  assert.equal(statusClass(null), "status unknown");
});

test("counts and filters by status", () => {
  const apps = [
    { id: 1, status: "Saved" },
    { id: 2, status: "Applied" },
    { id: 3, status: "Saved" },
  ];

  const counts = countByStatus(apps);
  assert.equal(counts.All, 3);
  assert.equal(counts.Saved, 2);
  assert.equal(counts.Offer, 0);

  assert.deepEqual(filterApplications(apps, "Saved").map((a) => a.id), [1, 3]);
  assert.equal(filterApplications(apps, "All").length, 3);
});

test("todayIso uses the local date", () => {
  assert.equal(todayIso(new Date(2026, 0, 5, 23, 30)), "2026-01-05");
});

test("response rate shows a dash before anything is submitted", () => {
  assert.equal(formatResponseRate(42.9), "42.9%");
  assert.equal(formatResponseRate(0), "0%");
  assert.equal(formatResponseRate(null), "—");
});
