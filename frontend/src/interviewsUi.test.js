// Phase 2E.1-2E.3 and 2E.9: Interviews page components (rendered with
// synthetic data) and the safety rules in their source.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { buildItems, dayKey, monthStart, EMPTY_FORM } from "./interviews.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};
const NOW = new Date(2026, 11, 16, 15, 0);

const app = (id, extra = {}) => ({ id, title: `Data Intern ${id}`, company: `Example Co ${id}`, status: "Interview", interview_date: null, ...extra });
const round = (id, applicationId, extra = {}) => ({
  id, application_id: applicationId, round_number: 1, round_label: "", interview_type: "video", scheduled_at: null, time_zone: null, state: "scheduled", outcome: null,
  location: "", meeting_link: "", interviewer_details: "", notes: "", follow_up_date: null, next_steps: "", schedule_history: [], revision: 1, ...extra,
});

function sample() {
  return buildItems(
    {
      applications: [app(1), app(2), app(3), app(4), app(5, { interview_date: "2026-12-18" })],
      rounds: [
        round(11, 1, { scheduled_at: "2026-12-20 09:00:00", meeting_link: "https://meet.example.org/room" }),
        round(12, 2, { scheduled_at: "2026-12-20 11:00:00" }),
        round(13, 3, { scheduled_at: "2026-12-20 15:30:00" }),
        round(14, 4, { scheduled_at: "2026-12-10 10:00:00" }),
      ],
      preparation: { 1: { done: 4, total: 9, percent: 44 } },
    },
    { zone: "" }
  );
}

test("calendar: month grid, today, '+N more', date-only says Time not set, full details on focus, legend", async () => {
  const Calendar = await compileComponent(here("components/interviews/InterviewCalendar.jsx"));
  const html = renderToHtml(Calendar, { items: sample(), month: monthStart(NOW), onMonthChange: noop, selected: "2026-12-20", onSelect: noop, now: NOW, onOpen: noop, onAction: noop, isBusy: () => false, phone: false });
  assert.match(html, /role="grid"/);
  assert.match(html, /December 2026/);
  assert.equal((html.match(/role="gridcell"/g) || []).length, 42);
  assert.match(html, /aria-current="date"/, "today is marked");
  assert.match(html, /\+1 more/, "three interviews on one day: two shown, then +1 more");
  assert.match(html, /is-untimed" title="Time not set - Example Co 5[^"]*"><span class="iv-chip-time">Time not set<\/span><span class="iv-chip-name">Example Co 5<\/span>/, "a date without a time is never given one");
  assert.doesNotMatch(html, /All day|all day/i, "never shown as an all-day interview");
  assert.match(html, /class="iv-day-popover" aria-hidden="true">/, "hover or focus shows the day in full");
  assert.match(html, /aria-label="What the calendar colors mean"/);
  for (const label of ["Scheduled", "Completed", "Cancelled \\(crossed out\\)", "Time not set \\(dashed\\)"]) assert.match(html, new RegExp(label));
  assert.equal((html.match(/tabindex="0"/g) || []).length, 1, "one focusable day (roving focus)");
  assert.match(html, /aria-label="Sunday, December 20, 2026, 3 interviews: 9:00 AM - Example Co 1 \(Data Intern 1\); 11:00 AM - Example Co 2 \(Data Intern 2\); 3:30 PM - Example Co 3 \(Data Intern 3\)"/, "the day's label names every interview");
  assert.match(html, /aria-label="[^"]*: Time not set - Example Co 5/, "and says when a time is not set");
  assert.match(html, /Previous month/);
  assert.match(html, /Today/);
  // The agenda of the selected day lists all three.
  const agenda = html.slice(html.indexOf("iv-agenda"));
  assert.equal((agenda.match(/class="iv-card /g) || []).length, 3);

  const phone = renderToHtml(Calendar, { items: sample(), month: monthStart(NOW), onMonthChange: noop, selected: "2026-12-20", onSelect: noop, now: NOW, onOpen: noop, onAction: noop, isBusy: () => false, phone: true });
  assert.match(phone, /iv-day-dots/, "phones show dots, not text");
  assert.doesNotMatch(phone, /iv-chip"/);
  // The phone legend shows the same dots as the grid, and a touch hint.
  assert.match(phone, /aria-label="What the calendar dots mean"/);
  assert.match(phone, /<span class="iv-dot is-untimed" aria-hidden="true"><\/span>Time not set \(hollow\)/);
  assert.doesNotMatch(phone, /iv-legend-swatch/);
  assert.match(phone, /Tap a date to view your interviews\./);
  assert.doesNotMatch(phone, /arrow keys/);
  assert.match(html, /Use the arrow keys to move between days/, "desktop keeps the keyboard hint");
});

test("list: groups in order, a past interview asks for its outcome (never 'completed')", async () => {
  const List = await compileComponent(here("components/interviews/InterviewList.jsx"));
  const html = renderToHtml(List, { items: sample(), sort: "soonest", now: NOW, onOpen: noop, onAction: noop, isBusy: () => false });
  const order = ["Upcoming", "Past"].map((label) => html.indexOf(`>${label}<`));
  assert.ok(order.every((index) => index > 0) && order[0] < order[1]);
  assert.match(html, /Outcome not recorded/);
  assert.match(html, /Record outcome/);
  assert.doesNotMatch(html, />Completed</);
  assert.match(html, /Meeting link \(meet\.example\.org\)/, "only the host is shown on the card");
  assert.doesNotMatch(html, /meet\.example\.org\/room/);
  assert.match(html, /4 of 9 prep tasks/);
  assert.match(html, /Fri, Dec 18 · Time not set/);
});

test("summary cards explain how each number is counted", async () => {
  const Summary = await compileComponent(here("components/interviews/InterviewSummary.jsx"));
  const html = renderToHtml(Summary, { items: sample(), active: "", now: NOW, onSelect: noop });
  for (const label of ["Upcoming", "Today", "Next 7 days", "Past", "Needs attention"]) assert.match(html, new RegExp(`>${label}<`));
  assert.match(html, /How are these counted\?/);
  assert.match(html, /Not counted.*Cancelled interviews/s);
  assert.equal((html.match(/aria-pressed="false"/g) || []).length, 5);
});

test("details drawer: facts, reminder info, confirmed actions, no automatic links", async () => {
  const Drawer = await compileComponent(here("components/interviews/InterviewDrawer.jsx"));
  const items = sample();
  const props = { allItems: items, emailEnabled: false, now: NOW, busy: false, onClose: noop, onEdit: noop, onAddDetails: noop, onAddRound: noop, onPrepare: noop, onUpdate: noop, onCancelRound: noop, onDeleteRound: noop, onSyncDate: noop, onOpenItem: noop };

  const upcoming = renderToHtml(Drawer, { ...props, item: items.find((item) => item.key === "r11") });
  assert.match(upcoming, /role="dialog"/);
  assert.match(upcoming, /rel="noopener noreferrer"/, "the user's own link opens only on click, in a new tab");
  assert.match(upcoming, /Email reminders are turned off/);
  assert.doesNotMatch(upcoming, /ENABLE_EMAIL_SCHEDULER|backend\/\.env/, "no developer settings in user messages");
  assert.match(upcoming, /You can record the outcome once the interview time has passed/);
  assert.doesNotMatch(upcoming, /Record outcome</, "no outcome before the interview");
  assert.match(upcoming, /Cancel interview/);

  const past = renderToHtml(Drawer, { ...props, item: items.find((item) => item.key === "r14") });
  assert.match(past, /Record outcome/);
  assert.match(past, /The interview date has passed/);

  const legacy = renderToHtml(Drawer, { ...props, item: items.find((item) => item.key === "a5") });
  assert.match(legacy, /Add interview details/);
  assert.doesNotMatch(legacy, /Delete</, "nothing to delete without a round");

  const source = code("components/interviews/InterviewDrawer.jsx");
  for (const title of ["Cancel this interview?", "Delete this interview?", "Restore this interview?", "Mark as not completed?", "Remove the date saved on the application?"]) {
    assert.ok(source.includes(title), title);
  }
  assert.match(source, /The application status stays/);
  assert.match(source, /Nobody is contacted/);
});

test("schedule form: explains the status change, never sends anything, keeps text on failure", async () => {
  const Dialog = await compileComponent(here("components/interviews/ScheduleDialog.jsx"));
  const schedulable = [
    { id: 1, title: "Analyst", company: "Applied Co", status: "Applied", interview_date: null },
    { id: 2, title: "Intern", company: "Saved Co", status: "Saved", interview_date: null },
  ];
  const html = renderToHtml(Dialog, { mode: "create", initial: { ...EMPTY_FORM, applicationId: "1" }, schedulable, now: NOW, onSubmit: noop, onClose: noop });
  assert.match(html, /No email, invitation or calendar event is sent or created/);
  assert.match(html, /Saving moves this application from Applied to Interview\. Nothing is sent to the employer\./);
  assert.doesNotMatch(html, /Saved Co/, "Saved/Preparing applications are not offered");
  assert.match(html, /Time not known yet \(no time is shown or guessed\)/);
  assert.match(html, /Date not scheduled yet/);
  assert.match(html, /Links are never created or opened automatically/);

  const source = code("components/interviews/ScheduleDialog.jsx");
  assert.match(source, /title=\{`Move to Interview\?`\}/);
  assert.match(source, /Reschedule this interview\?/);
  assert.match(source, /Discard your changes\?/);
  assert.match(source, /Your entries are still here/);
  assert.match(source, /registerUnsaved\("interview-schedule"/);
});

test("the Interviews page uses no browser storage for interview details and no AI", () => {
  const page = code("pages/InterviewsPage.jsx");
  assert.match(page, /writePref\(FILTERS_KEY, \{ types, states, prep, showCancelled \}\)/, "only filter choices are kept - never search text");
  for (const file of ["pages/InterviewsPage.jsx", "useInterviews.js", "interviews.js", ...["InterviewCalendar", "InterviewCard", "InterviewDrawer", "InterviewFilters", "InterviewList", "InterviewSummary", "InterviewsToolbar", "ScheduleDialog", "InterviewBits"].map((name) => `components/interviews/${name}.jsx`)]) {
    const source = code(file);
    assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB/, file);
    assert.doesNotMatch(source, /generate|\/send|mailto:|\.ics/i, file);
  }
});

test("pages load lazily and the routes exist", () => {
  const app = code("App.jsx");
  assert.match(app, /lazy\(\(\) => import\("\.\/pages\/InterviewsPage"\)\)/);
  assert.match(app, /lazy\(\(\) => import\("\.\/pages\/InterviewPrepPage"\)\)/);
  assert.match(app, /<Suspense/);
  assert.match(app, /case "interview-prep":/);
  assert.equal(dayKey(new Date(2026, 0, 5)), "2026-01-05");
});

test("phone summary labels can wrap inside their three-column pills", () => {
  const css = code("./styles/interviews.css");
  assert.match(css, /\.iv-summary \.app-summary-label \{[^}]*white-space: normal/);
});
