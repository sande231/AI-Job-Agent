// Phase 2E.1-2E.3: interview logic (items, time zones, grouping, summary,
// filters, calendar, schedule form).
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  DEFAULT_FILTERS,
  activeChips,
  addDays,
  applicationMoment,
  attentionReasons,
  buildItems,
  dayKey,
  daylightSavingProblem,
  filterItems,
  formFromApplicationDate,
  formFromRound,
  formatWhen,
  groupItems,
  hasPassed,
  itemsByDay,
  monthGrid,
  moveFocus,
  nextAction,
  relativeText,
  reminderInfo,
  extraTypeLabel,
  typeLabel,
  removeChip,
  rescheduleSummary,
  roundMoment,
  roundName,
  sanitizeFilters,
  sanitizeView,
  scheduleErrors,
  schedulePayload,
  schedulableOptions,
  sortItems,
  statusChangeNotice,
  summaryCounts,
  wallTime,
  zonedTimeToDate,
} from "./interviews.js";

const here = fileURLToPath(new URL("./interviews.js", import.meta.url));

// Runs code in a child process with a fixed local time zone.
function inZone(zone, body) {
  const script = `import * as lib from ${JSON.stringify(here)}; const out = (() => { ${body} })(); console.log(JSON.stringify(out));`;
  return JSON.parse(execFileSync(process.execPath, ["--input-type=module", "-e", script], { env: { ...process.env, TZ: zone } }).toString());
}

const NOW = new Date(2026, 11, 16, 15, 0); // Wed Dec 16 2026, 3:00 PM local
const key = (days) => dayKey(addDays(NOW, days));
const app = (id, extra = {}) => ({ id, title: `Role ${id}`, company: `Company ${id}`, status: "Interview", interview_date: null, ...extra });
const round = (id, applicationId, extra = {}) => ({
  id, application_id: applicationId, round_number: 1, round_label: "", interview_type: "video", scheduled_at: null, time_zone: null, state: "scheduled", outcome: null,
  location: "", meeting_link: "", notes: "", follow_up_date: null, revision: 1, ...extra,
});

function sample() {
  return buildItems(
    {
      applications: [
        app(1, { interview_date: `${key(0)} 10:00:00` }),
        app(2, { interview_date: `${key(1)} 09:00:00` }),
        app(3, { interview_date: key(3) }),
        app(4, { interview_date: `${key(-2)} 11:00:00` }),
        app(5),
        app(6, { interview_date: "next Tuesday" }),
        app(7, { interview_date: `${key(10)} 13:00:00` }),
      ],
      rounds: [
        round(11, 1, { scheduled_at: `${key(0)} 10:00:00` }),
        round(12, 2, { scheduled_at: `${key(1)} 09:00:00`, round_number: 2, round_label: "Technical" }),
        round(13, 4, { scheduled_at: `${key(-2)} 11:00:00` }),
        round(14, 7, { scheduled_at: `${key(10)} 13:00:00`, state: "cancelled" }),
        round(15, 7, { scheduled_at: `${key(20)} 13:00:00`, round_number: 2 }),
      ],
      preparation: { 1: { done: 3, total: 9, percent: 33 }, 2: { done: 9, total: 9, percent: 100 } },
    },
    { zone: "" },
  );
}

test("items: rounds, an older date without details, no date, an unreadable date, a date matching no round", () => {
  const items = sample();
  const byKey = Object.fromEntries(items.map((item) => [item.key, item]));
  assert.equal(byKey.r11.kind, "round");
  assert.equal(byKey.a3.kind, "legacy");
  assert.equal(byKey.a3.moment.hasTime, false, "a date-only record never gets a time");
  assert.equal(byKey.a5.kind, "missing");
  assert.equal(byKey.a6.moment.invalid, true);
  assert.equal(byKey.r14.state, "cancelled");
  assert.equal(byKey.x7.kind, "external", "the application's date matches no active round");
  assert.deepEqual(byKey.r12.prep, { done: 9, total: 9, percent: 100 });
  assert.equal(byKey.r13.prep, null, "no checklist saved yet");
  assert.equal(roundName(byKey.r12), "Round 2: Technical");
  assert.equal(roundName(byKey.r11), "Interview");
});

test("groups: today, tomorrow, upcoming, past (newest first), not scheduled, cancelled", () => {
  const groups = groupItems(filterItems(sample(), { ...DEFAULT_FILTERS, showCancelled: true }, NOW), NOW);
  assert.deepEqual(groups.map((group) => group.id), ["today", "tomorrow", "upcoming", "past", "unscheduled", "cancelled"]);
  assert.deepEqual(groups[0].items.map((item) => item.key), ["r11"]);
  assert.deepEqual(groups[1].items.map((item) => item.key), ["r12"]);
  assert.deepEqual(groups[2].items.map((item) => item.key), ["a3", "x7", "r15"]);
  assert.deepEqual(groups[3].items.map((item) => item.key), ["r13"]);
  assert.deepEqual(groups[4].items.map((item) => item.key), ["a5", "a6"]);
  assert.deepEqual(groups[5].items.map((item) => item.key), ["r14"]);
  const hidden = groupItems(filterItems(sample(), DEFAULT_FILTERS, NOW), NOW);
  assert.ok(!hidden.some((group) => group.id === "cancelled"), "cancelled are hidden by default");
});

test("summary counts follow their written definitions; cancelled never count", () => {
  const counts = Object.fromEntries(summaryCounts(sample(), NOW).map((item) => [item.id, item.value]));
  // upcoming: r12 (tomorrow), a3 (date only), x7, r15 - r11 started at 10:00 today.
  assert.deepEqual(counts, { upcoming: 4, today: 1, week: 2, past: 2, attention: 5 });
  const reasons = attentionReasons(sample().find((item) => item.key === "r13"), NOW);
  assert.deepEqual(reasons.map((reason) => reason.code), ["outcome"]);
  for (const item of summaryCounts([], NOW)) assert.ok(item.hint.length > 20, "every count is explained");
});

test("a past interview is never treated as completed", () => {
  const past = sample().find((item) => item.key === "r13");
  assert.equal(past.state, "scheduled");
  assert.equal(nextAction(past, NOW).kind, "outcome");
  const done = { ...past, state: "completed", outcome: "awaiting", round: { ...past.round, state: "completed", follow_up_date: key(0) } };
  assert.equal(nextAction(done, NOW).label, "Follow up");
  assert.deepEqual(attentionReasons(done, NOW).map((reason) => reason.code), ["follow-up"]);
  assert.equal(nextAction({ ...done, outcome: "offer" }, NOW).label, "Notes and follow-up");
});

test("next actions per situation", () => {
  const items = Object.fromEntries(sample().map((item) => [item.key, item]));
  assert.equal(nextAction(items.r12, NOW).kind, "prepare");
  assert.equal(nextAction(items.a5, NOW).kind, "schedule");
  assert.equal(nextAction(items.x7, NOW).kind, "add-round");
  assert.equal(nextAction(items.a3, NOW).kind, "prepare");
  assert.equal(nextAction(items.r14, NOW).kind, "details");
});

test("search (company and position), filters, chips and sorting", () => {
  const items = sample();
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, query: "company 2" }, NOW).map((item) => item.key), ["r12"]);
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, query: "ROLE 4" }, NOW).map((item) => item.key), ["r13"]);
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, summary: "today" }, NOW).map((item) => item.key), ["r11"]);
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, prep: "done" }, NOW).map((item) => item.key), ["r12"]);
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, prep: "in_progress" }, NOW).map((item) => item.key), ["r11"]);
  assert.deepEqual(filterItems(items, { ...DEFAULT_FILTERS, states: ["cancelled"] }, NOW).map((item) => item.key), ["r14"]);
  const sorted = sortItems(items, "soonest").map((item) => item.key);
  assert.deepEqual(sorted.slice(-2), ["a5", "a6"], "no usable date sorts last");
  assert.equal(sortItems(items, "latest")[0].key, "r15");
  assert.equal(sortItems(items, "prep")[0].prep, null);

  const chips = activeChips({ ...DEFAULT_FILTERS, query: "acme", types: ["video"], prep: "done", summary: "week" });
  assert.deepEqual(chips.map((chip) => chip.label), ["Search: acme", "Next 7 days", "Video call", "Preparation: All tasks done"]);
  assert.deepEqual(removeChip({ ...DEFAULT_FILTERS, types: ["video", "panel"] }, "type:video").types, ["panel"]);
  assert.deepEqual(sanitizeFilters({ types: ["video", "x"], states: ["bogus"], prep: "zzz", showCancelled: "yes" }), { ...DEFAULT_FILTERS, types: ["video"] });
  assert.equal(sanitizeView("bogus", true), "list", "phones default to the list");
  assert.equal(sanitizeView("bogus", false), "calendar");
});

test("calendar grid: 42 days from Sunday, today marked, months and keyboard moves", () => {
  const grid = monthGrid(new Date(2026, 11, 1), NOW);
  assert.equal(grid.length, 42);
  assert.equal(grid[0].key, "2026-11-29");
  assert.equal(grid.find((cell) => cell.isToday).key, "2026-12-16");
  assert.equal(grid.filter((cell) => cell.inMonth).length, 31);
  assert.equal(moveFocus("ArrowRight", "2026-12-31"), "2027-01-01");
  assert.equal(moveFocus("ArrowUp", "2026-12-03"), "2026-11-26");
  assert.equal(moveFocus("Home", "2026-12-16"), "2026-12-13");
  assert.equal(moveFocus("End", "2026-12-16"), "2026-12-19");
  assert.equal(moveFocus("PageDown", "2027-01-31"), "2027-02-28", "clamped to the month's last day");
  assert.equal(moveFocus("PageUp", "2026-12-16", { shift: true }), "2025-12-16");
  assert.equal(moveFocus("x", "2026-12-16"), null);
  const byDay = itemsByDay(sample());
  assert.deepEqual(byDay.get(key(0)).map((item) => item.key), ["r11"]);
  assert.ok(!byDay.has("next Tuesday"));
});

test("several interviews on one day are all kept, in time order", () => {
  const items = buildItems({
    applications: [app(1), app(2), app(3)],
    rounds: [round(1, 1, { scheduled_at: "2026-12-20 15:00:00" }), round(2, 2, { scheduled_at: "2026-12-20 09:00:00" }), round(3, 3, { scheduled_at: "2026-12-20" })],
  }, { zone: "" });
  assert.deepEqual(itemsByDay(items).get("2026-12-20").map((item) => item.key), ["r3", "r2", "r1"], "date-only first, then by time");
});

test("time zones: a time entered elsewhere converts with daylight saving", () => {
  assert.equal(zonedTimeToDate(2030, 1, 15, 10, 0, "America/Los_Angeles").toISOString(), "2030-01-15T18:00:00.000Z");
  assert.equal(zonedTimeToDate(2030, 7, 15, 10, 0, "America/Los_Angeles").toISOString(), "2030-07-15T17:00:00.000Z");
  assert.equal(wallTime(new Date("2030-07-15T17:00:00Z"), "America/New_York"), "2030-07-15 13:00");

  const result = inZone("America/New_York", `
    const r = { scheduled_at: "2030-07-15 10:00:00", time_zone: "America/Los_Angeles" };
    const m = lib.roundMoment(r, "America/New_York");
    const local = lib.roundMoment({ scheduled_at: "2030-07-15 10:00:00", time_zone: "America/New_York" }, "America/New_York");
    return { hours: m.date.getHours(), foreign: m.foreignZone, original: lib.originalZoneText(m), localHours: local.date.getHours(), localForeign: local.foreignZone };
  `);
  assert.deepEqual(result, { hours: 13, foreign: true, original: "10:00 AM in America/Los Angeles", localHours: 10, localForeign: false });
});

test("daylight saving: missing and repeated times are caught", () => {
  assert.match(daylightSavingProblem("2027-03-14", "02:30", "America/New_York"), /does not exist/);
  assert.match(daylightSavingProblem("2027-11-07", "01:30", "America/New_York"), /happens twice/);
  assert.equal(daylightSavingProblem("2027-03-14", "03:30", "America/New_York"), "");
  const { errors } = scheduleErrors({ applicationId: "1", date: "2027-03-14", time: "02:30", timeZone: "America/New_York" }, { now: NOW, zone: "America/New_York" });
  assert.match(errors.time, /does not exist/);
  const repeated = scheduleErrors({ applicationId: "1", date: "2027-11-07", time: "01:30", timeZone: "America/New_York" }, { now: NOW, zone: "America/New_York" });
  assert.deepEqual(repeated.errors, {});
  assert.match(repeated.warnings.time, /twice/);
});

test("midnight boundaries in the local time zone", () => {
  const result = inZone("America/New_York", `
    const now = new Date(2026, 11, 16, 23, 59);
    const items = lib.buildItems({ applications: [{ id: 1, title: "A", company: "A", status: "Interview" }, { id: 2, title: "B", company: "B", status: "Interview" }, { id: 3, title: "C", company: "C", status: "Interview" }],
      rounds: [
        { id: 1, application_id: 1, round_number: 1, scheduled_at: "2026-12-17 00:00:00", state: "scheduled" },
        { id: 2, application_id: 2, round_number: 1, scheduled_at: "2026-12-16", state: "scheduled" },
        { id: 3, application_id: 3, round_number: 1, scheduled_at: "2026-12-16 23:30:00", state: "scheduled" },
      ] }, { zone: "America/New_York" });
    const groups = Object.fromEntries(items.map((i) => [i.key, lib.groupOf(i, now)]));
    const after = new Date(2026, 11, 17, 0, 1);
    return { groups, past: items.map((i) => lib.hasPassed(i.moment, now)), afterMidnight: Object.fromEntries(items.map((i) => [i.key, lib.groupOf(i, after)])) };
  `);
  assert.deepEqual(result.groups, { r1: "tomorrow", r2: "today", r3: "today" });
  assert.deepEqual(result.past, [false, false, true], "a date-only interview is not past until its day ends");
  assert.deepEqual(result.afterMidnight, { r1: "today", r2: "past", r3: "past" });
});

test("dates are shown without inventing a time", () => {
  assert.equal(formatWhen(null, NOW), "Date not scheduled");
  assert.equal(formatWhen(applicationMoment("2026-12-18"), NOW), "Fri, Dec 18 · Time not set");
  assert.equal(formatWhen(roundMoment({ scheduled_at: "2026-12-18 14:00:00" }, ""), NOW), "Fri, Dec 18, 2:00 PM");
  assert.equal(formatWhen(applicationMoment("2027-01-04 09:00"), NOW), "Mon, Jan 4, 2027, 9:00 AM");
  assert.match(formatWhen(applicationMoment("soon"), NOW), /not a date this app can read/);
  assert.equal(relativeText(applicationMoment("2026-12-19"), NOW), "in 3 days");
  assert.equal(relativeText(applicationMoment("2026-12-17"), NOW), "tomorrow");
  assert.equal(relativeText(roundMoment({ scheduled_at: "2026-12-16 17:30:00" }, ""), NOW), "in 3 hours");
  assert.equal(relativeText(roundMoment({ scheduled_at: "2026-12-16 14:40:00" }, ""), NOW), "20 minutes ago");
  assert.equal(relativeText(roundMoment({ scheduled_at: "2026-12-17 10:00:00" }, ""), NOW), "tomorrow", "hours only on the same day");
  assert.equal(hasPassed(applicationMoment("2026-12-16"), NOW), false);
  assert.equal(roundMoment({ scheduled_at: "2026-02-30 10:00:00" }, "").invalid, true);
});

test("schedule form: validation, payload, never a time for date-only", () => {
  const ok = { applicationId: "4", date: "2026-12-22", time: "14:30", timeZone: "", interviewType: "technical", roundLabel: " Final ", duration: "45", location: "", meetingLink: "https://meet.example.org/x", interviewerDetails: "", notes: " Bring ID " };
  assert.deepEqual(scheduleErrors(ok, { now: NOW, zone: "America/New_York" }).errors, {});
  assert.deepEqual(schedulePayload(ok, { zone: "America/New_York" }), {
    scheduled_date: "2026-12-22", scheduled_time: "14:30", time_zone: "America/New_York", interview_type: "technical", round_label: "Final",
    duration_minutes: 45, location: "", meeting_link: "https://meet.example.org/x", interviewer_details: "", notes: "Bring ID",
  });
  const dateOnly = schedulePayload({ ...ok, noTime: true, time: "14:30" }, { zone: "America/New_York" });
  assert.equal(dateOnly.scheduled_time, null);
  assert.equal(dateOnly.time_zone, null);
  assert.equal(schedulePayload({ ...ok, noDate: true }).scheduled_date, null);
  assert.deepEqual(Object.keys(schedulePayload(ok, { fields: ["scheduled_date", "scheduled_time", "time_zone"] })), ["scheduled_date", "scheduled_time", "time_zone"]);

  const bad = scheduleErrors({ applicationId: "", date: "2026-02-30", time: "", meetingLink: "javascript:x", duration: "2", notes: "x".repeat(5001) }, { now: NOW, zone: "" }).errors;
  assert.deepEqual(Object.keys(bad).sort(), ["applicationId", "date", "duration", "meetingLink", "notes", "time"]);
  const past = scheduleErrors({ ...ok, date: "2026-12-01" }, { now: NOW, zone: "" });
  assert.deepEqual(past.errors, {});
  assert.match(past.warnings.date, /will not be marked as completed/);
});

test("form values from a round and from a saved application date", () => {
  const form = formFromRound(round(1, 9, { scheduled_at: "2026-12-22 09:05:00", time_zone: "Europe/London", round_label: "Panel", duration_minutes: 30 }));
  assert.deepEqual([form.applicationId, form.date, form.time, form.noTime, form.timeZone, form.duration], ["9", "2026-12-22", "09:05", false, "Europe/London", "30"]);
  assert.equal(formFromRound(round(1, 9, { scheduled_at: "2026-12-22" })).noTime, true);
  assert.equal(formFromRound(round(1, 9)).noDate, true);
  const legacy = formFromApplicationDate(app(3, { interview_date: "Dec 17, 2026 at 10:00 AM" }));
  assert.deepEqual([legacy.date, legacy.time, legacy.noTime], ["2026-12-17", "10:00", false]);
  assert.equal(formFromApplicationDate(app(3, { interview_date: "2026-12-17" })).noTime, true);

  const change = rescheduleSummary(round(1, 9, { scheduled_at: "2026-12-22 09:00:00" }), { ...form, date: "2026-12-23", time: "10:00", timeZone: "" }, { now: NOW, zone: "" });
  assert.deepEqual(change, { before: "Tue, Dec 22, 9:00 AM", after: "Wed, Dec 23, 10:00 AM", changed: true });
});

test("only submitted applications can be scheduled; status changes are explained", () => {
  const options = schedulableOptions([app(1, { status: "Applied" }), app(2, { status: "Saved" }), app(3, { status: "Preparing" }), app(4, { status: "Interview" })]);
  assert.deepEqual(options.map((option) => option.id), [1, 4]);
  assert.match(statusChangeNotice(app(1, { status: "Applied" })), /from Applied to Interview\. Nothing is sent/);
  assert.equal(statusChangeNotice(app(1)), "");
});

test("reminder information comes from the reminder log only", () => {
  const item = sample().find((entry) => entry.key === "r12");
  assert.equal(reminderInfo({ ...item, reminders: [] }, false).tone, "neutral");
  assert.match(reminderInfo({ ...item, reminders: [{ interview_date: `${key(1)} 09:00:00`, reminder_type: "24_hour", sent_at: "2026-12-16 09:00:00" }] }, true).text, /was sent/);
  assert.match(reminderInfo({ ...item, reminders: [] }, true).text, /about 24 hours before/); assert.doesNotMatch(reminderInfo({ ...item, reminders: [] }, false).text, /ENABLE_|\.env|scheduler/);
});

test("a type already named by the round is not repeated", () => {
  assert.equal(extraTypeLabel({ round_label: "Technical interview", interview_type: "technical" }), "");
  assert.equal(extraTypeLabel({ round_label: "Recruiter call", interview_type: "phone" }), typeLabel("phone"));
  assert.equal(extraTypeLabel({ round_label: "", interview_type: "other" }), "");
  assert.equal(extraTypeLabel(null), "");
});
