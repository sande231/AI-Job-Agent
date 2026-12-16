import assert from "node:assert/strict";
import test from "node:test";

import {
  formatInterviewDate,
  parseInterviewDate,
  sortByInterviewDate,
} from "./interviewDates.js";

const local = (...args) => new Date(...args).getTime();

test("reads every stored date-and-time format as local time", () => {
  const expected = local(2026, 11, 18, 14, 0, 0);

  for (const text of [
    "2026-12-18 14:00:00",
    "2026-12-18 14:00",
    "2026-12-18T14:00:00",
    "2026-12-18T14:00",
    "2026-12-18 14:00:00.250000",
    "  2026-12-18   14:00 ",
    "12/18/2026 2:00 PM",
    "12/18/2026 at 2:00 pm",
    "December 18, 2026 at 2:00 PM",
    "Dec 18, 2026 at 2:00 PM",
    "2026-12-18 2:00 PM",
  ]) {
    const parsed = parseInterviewDate(text);
    assert.ok(parsed, text);
    assert.equal(parsed.date.getTime(), expected, text);
    assert.equal(parsed.hasTime, true, text);
  }
});

test("12 AM and 12 PM are midnight and noon", () => {
  assert.equal(parseInterviewDate("12/18/2026 12:00 AM").date.getHours(), 0);
  assert.equal(parseInterviewDate("12/18/2026 12:30 PM").date.getHours(), 12);
});

test("a date without a time stays on that local day (no UTC shift)", () => {
  for (const text of ["2026-12-18", "12/18/2026", "December 18, 2026"]) {
    const parsed = parseInterviewDate(text);
    assert.equal(parsed.hasTime, false, text);
    assert.equal(parsed.date.getDate(), 18, text);
    assert.equal(parsed.date.getMonth(), 11, text);
  }
});

test("timezone-aware ISO dates are understood", () => {
  const parsed = parseInterviewDate("2026-12-18T14:00:00Z");
  assert.equal(parsed.date.getTime(), Date.UTC(2026, 11, 18, 14, 0, 0));
  assert.equal(parsed.hasTime, true);
});

test("non-dates and impossible dates are rejected", () => {
  for (const value of [
    null, undefined, "", "  ", "tomorrow", "next Tuesday", 20261218,
    "2026-13-01 10:00", "2026-02-30", "2026-12-18 25:00", "2026-12-18 10:61",
    "12/18/2026 13:00 PM", "Smarch 18, 2026",
  ]) {
    assert.equal(parseInterviewDate(value), null, String(value));
  }
});

test("formatting is consistent, and unreadable text is shown as stored", () => {
  assert.equal(formatInterviewDate("2026-12-18 14:00:00", "en-US"), "Dec 18, 2026, 2:00 PM");
  assert.equal(formatInterviewDate("12/18/2026 at 2:00 PM", "en-US"), "Dec 18, 2026, 2:00 PM");
  assert.equal(formatInterviewDate("2026-12-18", "en-US"), "Dec 18, 2026");
  assert.equal(formatInterviewDate("next Tuesday", "en-US"), "next Tuesday");
  assert.equal(formatInterviewDate(null), "Not scheduled");
  assert.equal(formatInterviewDate(""), "Not scheduled");
});

test("events sort by real time, unreadable dates last", () => {
  const events = [
    { id: 1, interview_date: "2026-12-20 09:00:00" },
    { id: 2, interview_date: "soon" },
    { id: 3, interview_date: "12/18/2026 at 2:00 PM" },
    { id: 4, interview_date: "2026-12-18T09:00" },
    { id: 5, interview_date: null },
  ];

  assert.deepEqual(sortByInterviewDate(events).map((e) => e.id), [4, 3, 1, 2, 5]);
  assert.deepEqual(events.map((e) => e.id), [1, 2, 3, 4, 5]);
});
