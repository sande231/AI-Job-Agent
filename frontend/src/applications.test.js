// Applications workspace logic (Phase 2C): summary, search, filters,
// sorting, next actions and status-change rules. Synthetic data only.
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  DEFAULT_FILTERS,
  DEFAULT_SORT,
  activeChips,
  appliedDateError,
  boardColumns,
  boardDropState,
  filterPrefsToStore,
  sanitizeFilterPrefs,
  submittedBreakdown,
  daysUntil,
  filterApplications,
  filtersForLink,
  findDuplicate,
  formatDateTime,
  keyDate,
  interviewInputValue,
  interviewValue,
  isSummaryActive,
  moveOptions,
  newApplicationErrors,
  nextActions,
  nextSort,
  paginate,
  parseDateTime,
  parseDay,
  planStatusChange,
  presetFor,
  sanitizeViewPrefs,
  sortApplications,
  statusFilterOptions,
  summaryItems,
} from "./applications.js";
import { STATUSES } from "./lifecycle.js";

const NOW = new Date(2026, 11, 15, 10, 0); // Dec 15, 2026 10:00 local

const APPS = [
  { id: 1, title: "Backend Platform Intern", company: "Example Cloud", location: "Baltimore, MD", status: "Saved", match_score: 84, deadline: "2026-12-20" },
  { id: 2, title: "Platform Support Intern", company: "Demo Networks", location: null, status: "Saved", match_score: null },
  { id: 3, title: "Data Pipeline Intern", company: "Sample Health Data", location: "Remote", status: "Preparing", match_score: 92, deadline: "2026-12-17" },
  { id: 4, title: "QA Automation Intern", company: "Test Works", location: "Baltimore, MD", status: "Applied", match_score: 61, date_applied: "2026-12-09" },
  { id: 5, title: "Cloud Intern", company: "Northwind Labs", location: "Towson, MD", status: "Applied", match_score: 72, date_applied: null },
  { id: 6, title: "Security Analyst Intern", company: "Contoso Clinics", location: "Baltimore, MD", status: "Assessment", match_score: 70, date_applied: "2026-12-03", deadline: "2026-12-16" },
  { id: 7, title: "Software Engineer Intern", company: "Example Systems", location: "Columbia, MD", status: "Interview", match_score: 68, date_applied: "2026-11-30", interview_date: "2026-12-18 14:00:00" },
  { id: 8, title: "Frontend Intern", company: "Fabrikam Data", location: "Remote", status: "Interview", match_score: 81, date_applied: "2026-11-27", interview_date: null },
  { id: 9, title: "API Intern", company: "Adatum Health", location: "Baltimore, MD", status: "Interview", match_score: 77, date_applied: "2026-11-15", interview_date: "2026-12-11 14:00:00" },
  { id: 10, title: "Data Engineering Intern", company: "Tailspin Analytics", location: "Remote", status: "Offer", match_score: 88, date_applied: "2026-11-05" },
  { id: 11, title: "Mobile Intern", company: "Example Apps", location: "New York, NY", status: "Rejected", match_score: 58, date_applied: "2026-11-25" },
  { id: 12, title: "DevOps Intern", company: "Contoso Cloud", location: "Boston, MA", status: "Withdrawn", match_score: 64, date_applied: "2026-11-20" },
  { id: 13, title: "Research Intern", company: "Example University Lab", location: "", status: "Withdrawn", match_score: null, date_applied: null },
  { id: 14, title: "Legacy Tracker Intern", company: "Old Records Inc", location: "Remote", status: "Pending Review", match_score: 55 },
];

const ids = (list) => list.map((application) => application.id);
const filter = (filters, extra) => ids(filterApplications(APPS, { ...DEFAULT_FILTERS, ...filters }, { now: NOW, ...extra }));

// ---------------------------------------------------------------- summary

test("summary counts each application once per stage; Submitted is a separate total", () => {
  const items = Object.fromEntries(summaryItems(APPS).map((item) => [item.key, item.count]));

  assert.deepEqual(items, { Saved: 2, Preparing: 1, submitted: 9, Assessment: 1, Interview: 3, Offer: 1, Rejected: 1, Withdrawn: 2, legacy: 1 });
  // Submitted = Applied 2 + Assessment 1 + Interview 3 + Offer 1 + Rejected 1 + Withdrawn with a date 1.
  const stages = items.Saved + items.Preparing + 2 + items.Assessment + items.Interview + items.Offer + items.Rejected + items.Withdrawn + items.legacy;
  assert.equal(stages, APPS.length, "stage counts add up to every record exactly once");
  assert.match(summaryItems(APPS).find((item) => item.key === "submitted").hint, /2 currently Applied/);
});

test("summary items filter the list; the active one is recognised", () => {
  const submitted = summaryItems(APPS).find((item) => item.key === "submitted");
  assert.deepEqual(filter(submitted.patch), [4, 5, 6, 7, 8, 9, 10, 11, 12]);
  assert.ok(isSummaryActive(submitted, { ...DEFAULT_FILTERS, ...submitted.patch }));

  const interviews = summaryItems(APPS).find((item) => item.key === "Interview");
  assert.deepEqual(filter(interviews.patch), [7, 8, 9]);
  assert.ok(isSummaryActive(interviews, { ...DEFAULT_FILTERS, statuses: ["Interview"] }));
  assert.ok(!isSummaryActive(interviews, DEFAULT_FILTERS));

  const legacy = summaryItems(APPS).find((item) => item.key === "legacy");
  assert.deepEqual(filter(legacy.patch), [14]);
  assert.equal(summaryItems([]).find((item) => item.key === "legacy"), undefined, "no older-status item without older statuses");
});

// ---------------------------------------------------------------- filters

test("search covers company, position and location; every word must match", () => {
  assert.deepEqual(filter({ query: "contoso" }), [6, 12]);
  assert.deepEqual(filter({ query: "intern baltimore" }), [1, 4, 6, 9]);
  assert.deepEqual(filter({ query: "remote data" }), [3, 8, 10]);
  assert.deepEqual(filter({ query: "nothing like this" }), []);
});

test("match filter: minimum score, or only applications without one", () => {
  assert.deepEqual(filter({ match: "80" }), [1, 3, 8, 10]);
  assert.deepEqual(filter({ match: "none" }), [2, 13]);
});

test("applied-date range leaves out records without a date", () => {
  assert.deepEqual(filter({ appliedFrom: "2026-11-25", appliedTo: "2026-12-05" }), [6, 7, 8, 11]);
  assert.deepEqual(filter({ appliedFrom: "2026-12-01" }), [4, 6]);
  assert.ok(!filter({ appliedTo: "2026-12-31" }).includes(5));
});

test("deadline and interview filters use the stored dates only", () => {
  assert.deepEqual(filter({ deadline: "next7" }), [1, 3, 6]);
  assert.deepEqual(filter({ deadline: "none" }).length, APPS.length - 3);
  assert.deepEqual(filter({ deadline: "overdue" }), []);
  assert.deepEqual(filter({ interview: "upcoming" }), [7]);
  assert.deepEqual(filter({ interview: "scheduled" }), [7, 9]);
  assert.deepEqual(filter({ interview: "missing" }), [8]);
});

test("missing applied date and needs-review filters", () => {
  assert.deepEqual(filter({ missingDate: true }), [5], "Withdrawn without a date was never submitted, so it is not 'missing'");
  assert.deepEqual(filter({ needsReview: true }, { reviewIds: new Set([5, 9, 14]) }), [5, 9, 14]);
  assert.deepEqual(filter({ needsReview: true }), []);
});

test("filters combine (AND) and chips clear one filter each", () => {
  const filters = { ...DEFAULT_FILTERS, query: "intern", statuses: ["Interview", "Offer"], match: "70", interview: "scheduled" };
  assert.deepEqual(filter(filters), [7, 9].filter((id) => APPS.find((a) => a.id === id).match_score >= 70));

  const chips = activeChips(filters);
  assert.deepEqual(chips.map((chip) => chip.label), ["“intern”", "Interview", "Offer", "70%+ match", "Interview date set"]);
  assert.deepEqual(chips[1].clear(filters).statuses, ["Offer"]);
  assert.equal(chips[4].clear(filters).interview, "any");
  assert.deepEqual(activeChips(DEFAULT_FILTERS), []);
});

test("status filter options include older statuses in use", () => {
  assert.deepEqual(statusFilterOptions(APPS), [...STATUSES, "Pending Review"]);
  assert.deepEqual(statusFilterOptions([]), STATUSES);
});

// ---------------------------------------------------------------- sorting

test("newest / oldest application keep records without a date last", () => {
  const newest = ids(sortApplications(APPS, { key: "applied", dir: "desc" }, NOW));
  assert.deepEqual(newest.slice(0, 3), [4, 6, 7]);
  const oldest = ids(sortApplications(APPS, { key: "applied", dir: "asc" }, NOW));
  assert.deepEqual(oldest.slice(0, 2), [10, 9]);
  assert.ok([1, 2, 3, 5, 13, 14].every((id) => newest.indexOf(id) >= 8 && oldest.indexOf(id) >= 8));
});

test("highest match keeps unscored last; company sorts A-Z", () => {
  const byMatch = ids(sortApplications(APPS, { key: "match", dir: "desc" }, NOW));
  assert.deepEqual(byMatch.slice(0, 3), [3, 10, 1]);
  assert.deepEqual(byMatch.slice(-2).sort(), [13, 2].sort());
  const byCompany = sortApplications(APPS, { key: "company", dir: "asc" }, NOW).map((a) => a.company);
  assert.deepEqual(byCompany, [...byCompany].sort((a, b) => a.localeCompare(b)));
});

test("upcoming deadline / interview: soonest first, past dates after, none last", () => {
  assert.deepEqual(ids(sortApplications(APPS, { key: "deadline", dir: "asc" }, NOW)).slice(0, 3), [6, 3, 1]);
  const interviews = ids(sortApplications(APPS, { key: "interview", dir: "asc" }, NOW));
  assert.deepEqual(interviews.slice(0, 2), [7, 9], "upcoming (Dec 18) before passed (Dec 11)");
});

test("status column follows the lifecycle; older statuses last", () => {
  const statuses = sortApplications(APPS, { key: "status", dir: "asc" }, NOW).map((a) => a.status);
  assert.equal(statuses[0], "Saved");
  assert.equal(statuses.at(-1), "Pending Review");
});

test("sorting never changes the input", () => {
  const copy = [...APPS];
  sortApplications(APPS, { key: "company", dir: "asc" }, NOW);
  assert.deepEqual(APPS, copy);
});

test("column headers toggle direction; presets are recognised", () => {
  assert.deepEqual(nextSort({ key: "company", dir: "asc" }, "company"), { key: "company", dir: "desc" });
  assert.deepEqual(nextSort({ key: "company", dir: "asc" }, "match"), { key: "match", dir: "desc" });
  assert.deepEqual(nextSort(DEFAULT_SORT, "deadline"), { key: "deadline", dir: "asc" });
  assert.equal(presetFor({ key: "match", dir: "desc" }), "match");
  assert.equal(presetFor({ key: "title", dir: "asc" }), "");
});

test("100+ applications filter, sort and page quickly", () => {
  const many = Array.from({ length: 150 }, (_, i) => ({
    id: i + 1, title: `Role ${i}`, company: `Company ${i % 9}`, status: STATUSES[i % 8], match_score: i % 5 ? (i * 7) % 100 : null,
    date_applied: i % 8 > 1 ? `2026-11-${String((i % 28) + 1).padStart(2, "0")}` : null,
  }));
  const started = performance.now();
  const list = sortApplications(filterApplications(many, { ...DEFAULT_FILTERS, match: "50" }, { now: NOW }), { key: "match", dir: "desc" }, NOW);
  const page = paginate(list, 2, 50);
  assert.ok(performance.now() - started < 50);
  assert.ok(list.every((a, i) => i === 0 || list[i - 1].match_score >= a.match_score));
  assert.equal(page.page, 2);
  assert.equal(page.start, 51);
  assert.equal(paginate([], 3).pages, 1);
  assert.equal(paginate(list, 99).page, page.pages, "an out-of-range page falls back to the last one");
});

test("board columns follow the lifecycle, with older statuses apart", () => {
  const columns = boardColumns(APPS);
  assert.deepEqual(columns.map((column) => column.status), [...STATUSES, "Older status"]);
  assert.deepEqual(ids(columns.find((column) => column.status === "Interview").applications), [7, 8, 9]);
  assert.equal(boardColumns(APPS.slice(0, 3)).length, STATUSES.length);
});

// ---------------------------------------------------------------- status changes

test("Saved/Preparing -> Applied always goes through Mark as Applied", () => {
  assert.equal(planStatusChange(APPS[0], "Applied").type, "mark-applied");
  assert.equal(planStatusChange(APPS[2], "Applied").type, "mark-applied");
});

test("Saved/Preparing cannot skip to later stages (the backend would refuse)", () => {
  for (const target of ["Assessment", "Interview", "Offer", "Rejected"]) {
    const plan = planStatusChange(APPS[0], target);
    assert.equal(plan.type, "blocked", target);
    assert.match(plan.message, /Mark as Applied first/);
  }
});

test("moving back to Saved/Preparing explains that the applied date is cleared", () => {
  const plan = planStatusChange(APPS[3], "Saved");
  assert.equal(plan.type, "confirm");
  assert.equal(plan.tone, "danger");
  assert.match(plan.message, /Dec 9, 2026\) will be cleared/);
  assert.equal(planStatusChange(APPS[4], "Preparing").type, "direct", "no date to clear");
});

test("Withdrawn keeps the applied date and asks first", () => {
  const plan = planStatusChange(APPS[3], "Withdrawn");
  assert.equal(plan.type, "confirm");
  assert.match(plan.message, /is kept/);
  assert.match(planStatusChange(APPS[0], "Withdrawn").message, /not count as submitted/);
});

test("ordinary moves between submitted stages go straight through", () => {
  assert.equal(planStatusChange(APPS[3], "Interview").type, "direct");
  assert.equal(planStatusChange(APPS[6], "Offer").type, "direct");
  assert.equal(planStatusChange(APPS[0], "Preparing").type, "direct");
  assert.equal(planStatusChange(APPS[0], "Saved").type, "none", "same status changes nothing");
});

test("older statuses and undated withdrawals ask before changing", () => {
  assert.equal(planStatusChange(APPS[13], "Applied").type, "confirm");
  assert.match(planStatusChange(APPS[13], "Applied").message, /older version/);
  assert.equal(planStatusChange(APPS[12], "Applied").type, "confirm");
  assert.match(planStatusChange(APPS[12], "Applied").message, /No applied date/);
  assert.equal(planStatusChange(APPS[0], "Hired").type, "blocked");
});

test("move menus list refused moves as disabled with the reason", () => {
  const options = moveOptions(APPS[0]);
  assert.deepEqual(options.map((o) => o.status), STATUSES.filter((s) => s !== "Saved"));
  const interview = options.find((o) => o.status === "Interview");
  assert.equal(interview.disabled, true);
  assert.match(interview.reason, /Mark as Applied first/);
  assert.equal(options.find((o) => o.status === "Applied").needsDialog, true);
});

// ---------------------------------------------------------------- dates

test("applied dates follow the server's rules", () => {
  assert.equal(appliedDateError("2026-12-15", NOW), "");
  assert.equal(appliedDateError("2026-12-09", NOW), "");
  assert.match(appliedDateError("2026-12-16", NOW), /future/);
  assert.match(appliedDateError("1999-05-01", NOW), /year/);
  assert.match(appliedDateError("2026-02-30", NOW), /YYYY-MM-DD/);
  assert.match(appliedDateError("12/09/2026", NOW), /YYYY-MM-DD/);
  assert.match(appliedDateError("", NOW), /YYYY-MM-DD/);
});

test("date helpers parse only real dates", () => {
  assert.equal(parseDay("2026-02-30"), null);
  assert.equal(parseDay("soon"), null);
  assert.equal(parseDateTime("2026-12-18 14:00:00").getHours(), 14);
  assert.equal(daysUntil("2026-12-20", NOW), 5);
  assert.equal(daysUntil(null, NOW), null);
  assert.equal(interviewValue("2026-12-18T14:30"), "2026-12-18 14:30:00");
  assert.equal(interviewValue("2026-13-18T14:30"), "");
  assert.equal(interviewInputValue("2026-12-18 14:30:00"), "2026-12-18T14:30");
  assert.match(formatDateTime("2026-12-18 14:00:00", NOW), /Fri, Dec 18, 2:00/);
});

// ---------------------------------------------------------------- next actions

test("next actions come from the status and stored dates only", () => {
  const first = (app) => nextActions(app, NOW)[0];
  assert.deepEqual([first(APPS[0]).label, first(APPS[0]).detail], ["Prepare application", "Due Dec 20"]);
  assert.equal(first(APPS[1]).detail, "", "no deadline is invented");
  assert.deepEqual(nextActions(APPS[2], NOW).map((a) => a.label), ["Continue preparation", "Mark as Applied"]);
  assert.equal(first(APPS[2]).tone, "warning", "due in 2 days");
  assert.equal(first(APPS[3]).label, "Add follow-up note");
  assert.equal(first(APPS[4]).label, "Add the date you applied");
  assert.equal(first(APPS[5]).label, "Review assessment details");
  assert.equal(first(APPS[5]).detail, "Due tomorrow");
  assert.equal(first(APPS[6]).label, "Prepare for interview");
  assert.match(first(APPS[6]).detail, /Dec 18/);
  assert.equal(first(APPS[7]).label, "Add interview date");
  assert.equal(first(APPS[8]).label, "Interview date passed - update");
  assert.equal(first(APPS[9]).label, "Review offer");
  assert.equal(first(APPS[10]).label, "Review notes");
  assert.equal(first(APPS[11]).label, "Review application record");
  assert.equal(first(APPS[13]).label, "Review status");
});

// ---------------------------------------------------------------- adding + links + prefs

test("duplicates are found by link or by title + company + location", () => {
  assert.equal(findDuplicate(APPS, { title: "backend platform intern", company: "EXAMPLE CLOUD", location: "Baltimore, MD" })?.id, 1);
  assert.equal(findDuplicate([{ id: 9, job_url: "https://example.org/a" }], { title: "x", company: "y", job_url: "https://example.org/a#top" })?.id, 9);
  assert.equal(findDuplicate(APPS, { title: "New Role", company: "Example Cloud", location: "Remote" }), null);
});

test("adding an application checks the required fields", () => {
  assert.deepEqual(Object.keys(newApplicationErrors({})).sort(), ["company", "title"]);
  assert.ok(newApplicationErrors({ title: "A", company: "B", job_url: "example.org" }).job_url);
  assert.ok(newApplicationErrors({ title: "A", company: "B", deadline: "2026-13-01" }).deadline);
  assert.deepEqual(newApplicationErrors({ title: "A", company: "B", job_url: "https://example.org/x", deadline: "2026-12-30" }), {});
});

test("links from other pages open matching filters", () => {
  assert.equal(filtersForLink("submitted").submitted, true);
  assert.deepEqual(filtersForLink("not-applied").statuses, ["Saved", "Preparing"]);
  assert.deepEqual(filtersForLink("Offer").statuses, ["Offer"]);
  assert.equal(filtersForLink("upcoming-interviews").interview, "upcoming");
  assert.equal(filtersForLink("nonsense"), null);
});

test("saved view preferences are checked when read", () => {
  const fallback = { view: "table", sort: DEFAULT_SORT };
  assert.deepEqual(sanitizeViewPrefs({ view: "board", sort: { key: "match", dir: "desc" } }, fallback), { view: "board", sort: { key: "match", dir: "desc" } });
  assert.deepEqual(sanitizeViewPrefs({ view: "spreadsheet", sort: { key: "salary", dir: "up" } }, fallback), fallback);
  assert.deepEqual(sanitizeViewPrefs(null, fallback), fallback);
});

test("the card's key date comes from stored data, in order of urgency", () => {
  assert.equal(keyDate(APPS[6], NOW).kind, "interview");
  assert.equal(keyDate(APPS[0], NOW).text, "Due Dec 20");
  assert.equal(keyDate(APPS[2], NOW).tone, "warning", "due in 2 days");
  assert.equal(keyDate(APPS[5], NOW).text, "Applied Dec 3", "after applying the deadline is not the key date");
  assert.deepEqual([keyDate(APPS[4], NOW).text, keyDate(APPS[4], NOW).tone], ["Applied date not recorded", "warning"]);
  assert.equal(keyDate(APPS[1], NOW), null, "nothing stored, nothing shown");
  assert.equal(keyDate(APPS[8], NOW).text, "Applied Nov 15", "a past interview is not upcoming");
});

test("board drops follow the same rules as the menus", () => {
  const column = (status, legacy = false) => ({ status, legacy });
  assert.equal(boardDropState(APPS[0], column("Interview")), "blocked", "Saved cannot skip Mark as Applied");
  assert.equal(boardDropState(APPS[0], column("Applied")), "confirm", "Mark as Applied dialog");
  assert.equal(boardDropState(APPS[0], column("Preparing")), "allowed");
  assert.equal(boardDropState(APPS[0], column("Saved")), "same");
  assert.equal(boardDropState(APPS[3], column("Saved")), "confirm", "clearing the date asks first");
  assert.equal(boardDropState(APPS[3], column("Withdrawn")), "confirm");
  assert.equal(boardDropState(APPS[3], column("Interview")), "allowed");
  assert.equal(boardDropState(APPS[3], column("Older status", true)), "blocked", "never into older statuses");
  assert.equal(boardDropState(APPS[13], column("Saved")), "confirm", "older statuses can move, after asking");
  assert.equal(boardDropState(null, column("Saved")), null);
});

test("Submitted breakdown: each sent application once, under its current stage", () => {
  const apps = [
    { id: 1, status: "Saved" },
    { id: 2, status: "Preparing" },
    { id: 3, status: "Applied", date_applied: "2026-12-01" },
    { id: 4, status: "Interview" },
    { id: 5, status: "Interview" },
    { id: 6, status: "Withdrawn", date_applied: "2026-11-01" },
    { id: 7, status: "Withdrawn" },
  ];
  const result = submittedBreakdown(apps);
  assert.equal(result.total, 4);
  assert.deepEqual(result.parts.map((part) => `${part.label}:${part.count}`), ["Applied:1", "Interview:2", "Withdrawn after applying:1"]);
  assert.equal(result.parts.reduce((sum, part) => sum + part.count, 0), result.total, "no double counting");
  assert.deepEqual(submittedBreakdown(null), { total: 0, parts: [] });
});

test("stored filter choices: known values only, and never the search text", () => {
  const stored = filterPrefsToStore({ query: "Contoso", statuses: ["Saved", 4, "x".repeat(50)], match: "70", deadline: "bogus", appliedFrom: "2026-01-02", appliedTo: "not a date", missingDate: true, needsReview: "yes" });
  assert.equal("query" in stored, false);
  assert.deepEqual(stored.statuses, ["Saved"]);
  assert.equal(stored.match, "70");
  assert.equal(stored.deadline, "any");
  assert.equal(stored.appliedFrom, "2026-01-02");
  assert.equal(stored.appliedTo, "");
  assert.equal(stored.missingDate, true);
  assert.equal(stored.needsReview, false);
  assert.equal(sanitizeFilterPrefs(null).query, "");
  assert.equal(sanitizeFilterPrefs({ query: "Secret Corp" }).query, "", "an old entry with text is ignored");
});
