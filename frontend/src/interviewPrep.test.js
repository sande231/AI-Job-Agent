// Phase 2E.4-2E.7: interview preparation workspace (logic, rendering and
// the safety rules in the source). Synthetic data only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  AI_NOT_SENT,
  PREP_SECTIONS,
  answerSaveBlock,
  checklistProgress,
  cleanStar,
  draftChanged,
  focusRound,
  formatDuration,
  hasAnswer,
  notesChanged,
  notesForm,
  placeholders,
  practiceQuestions,
  prepNextSteps,
  questionStats,
  recordAnswer,
  askStats,
  sortAskQuestions,
  answerAndNext,
  currentQuestionId,
  goTo,
  pauseSession,
  previousQuestion,
  questionSeconds,
  resumeSession,
  setPracticeText,
  skipAndNext,
  requirementLines,
  sessionSummary,
  skillsInDescription,
  starToText,
  startSession,
  finishSession,
  withChecklistState,
} from "./interviewPrep.js";
import { unresolvedPlaceholders } from "./text.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};
const q = (id, extra = {}) => ({ id, category: "behavioral", question: `Question ${id}?`, source: "starter", hint: "", ai_suggestion: "", ai_warnings: [], answer: "", star: {}, practiced: false, revision: 1, ...extra });

test("eight sections in the requested order", () => {
  assert.deepEqual(PREP_SECTIONS.map((section) => section.label), [
    "Overview", "Job & company research", "Resume & skills review", "Behavioral questions", "Technical & role-specific", "Questions to ask", "Interview checklist", "Notes & follow-up",
  ]);
});

test("STAR answers and drafts", () => {
  const star = { situation: " Class project ", task: "", action: "I planned it", result: "[real result]" };
  assert.deepEqual(cleanStar(star), { situation: "Class project", action: "I planned it", result: "[real result]" });
  assert.equal(starToText(star), "Class project\n\nI planned it\n\n[real result]");
  assert.equal(hasAnswer(q(1, { star: { task: "x" } })), true);
  assert.equal(hasAnswer(q(1)), false);
  assert.equal(draftChanged(q(1, { answer: "a" }), { answer: "a", star: {} }), false);
  assert.equal(draftChanged(q(1, { answer: "a" }), { answer: "a", star: { result: "r" } }), true);
  assert.equal(draftChanged(q(1), null), false);
  assert.deepEqual(placeholders("Hi [Interviewer name], thanks [Interviewer name] and [x]"), ["[Interviewer name]"]);
});

test("private topics are stopped before saving; ordinary answers are not", () => {
  assert.match(answerSaveBlock("I need visa sponsorship"), /mentions visa sponsorship.*Nothing was sent/);
  assert.equal(answerSaveBlock("I debugged a Python service."), "");
});

test("practice sessions record facts only - no score", () => {
  const questions = [q(1), q(2, { practiced: true }), q(3, { category: "technical" }), q(4, { category: "ask" })];
  assert.deepEqual(practiceQuestions(questions, "unpracticed").map((item) => item.id), [1, 3], "questions you ask are not answered");
  assert.deepEqual(practiceQuestions(questions, "all").map((item) => item.id), [1, 2, 3]);
  assert.deepEqual(practiceQuestions(questions, "ask").map((item) => item.id), [4], "rehearsed in their own set");
  assert.deepEqual(practiceQuestions(questions, "technical").map((item) => item.id), [3]);
  let session = startSession(questions, "all", 60, 0);
  session = recordAnswer(session, "practiced", 30_000);
  session = recordAnswer(session, "skipped", 35_000);
  session = recordAnswer(session, "practiced", 125_000);
  const summary = sessionSummary(finishSession(session, 125_000));
  assert.deepEqual(summary, { inSet: 3, practiced: 2, skipped: 1, notReached: 0, totalSeconds: 125, averageSeconds: 60, overTime: 1, practicedIds: [1, 3], newlyPracticedIds: [1, 3], skippedIds: [2], practicedBefore: 1 });
  assert.ok(!Object.keys(summary).some((key) => /score|rating|grade|percent/i.test(key)));
  assert.equal(formatDuration(125), "2 min 05 s");
  const done = recordAnswer(recordAnswer(startSession([q(1)], "all", 0, 0), "practiced", 1000), "practiced", 2000);
  assert.equal(done.finished, true);
  assert.equal(done.entries[1].seconds, 1, "nothing recorded after the last question");
});

test("practice: previous / next / skip keep typed answers; pause stops the clock; skipped questions again", () => {
  const questions = [q(1), q(2), q(3, { practiced: true })];
  let session = startSession(questions, "all", 60, 0);
  session = setPracticeText(session, 1, "My first try.");
  session = skipAndNext(session, 10_000);
  session = setPracticeText(session, 2, "Second.");
  session = previousQuestion(session, 15_000);
  assert.equal(currentQuestionId(session), 1);
  assert.equal(session.entries[1].text, "My first try.", "going back keeps what was typed");
  assert.equal(session.entries[2].text, "Second.");
  assert.equal(session.entries[1].outcome, "skipped", "Previous does not change an outcome");
  session = pauseSession(session, 20_000);
  assert.equal(questionSeconds(session, 90_000), 15, "paused time is not counted");
  session = resumeSession(session, 90_000);
  assert.equal(questionSeconds(session, 95_000), 20);
  session = answerAndNext(session, 95_000);
  assert.equal(session.entries[1].outcome, "practiced", "a skipped question can be answered later");
  session = goTo(session, 2, 100_000);
  session = finishSession(session, 400_000);
  assert.equal(session.entries[3].seconds, 300);
  assert.equal(session.entries[1].text, "My first try.", "running over the time never clears text");
  const summary = sessionSummary(session);
  assert.deepEqual([summary.practiced, summary.skipped, summary.notReached, summary.practicedBefore], [1, 0, 2, 1]);
  const again = startSession(questions, "all", 0, 0, { ids: [2], texts: { 2: "Second." } });
  assert.deepEqual(again.order, [2]);
  assert.equal(again.entries[2].text, "Second.", "practising skipped questions again keeps their text");
});

test("research: requirement lines quoted, skills matched as whole words, nothing invented", () => {
  const description = "About us: we build tools.\n- Experience with Python and SQL required\n- Strong communication skills\n- Familiar with React is a plus\nWe offer snacks.";
  assert.deepEqual(requirementLines(description), ["Experience with Python and SQL required", "Strong communication skills", "Familiar with React is a plus"]);
  assert.deepEqual(requirementLines(""), []);
  assert.deepEqual(skillsInDescription(["Python", "Java", "SQL", "C++", "R"], "Python, SQL, JavaScript and C++ for reporting"), ["Python", "SQL", "C++"]);
  assert.deepEqual(skillsInDescription(null, "Python"), []);
});

test("checklist, next steps, the focused round and notes", () => {
  const items = [{ id: "a", section: "research" }, { id: "b", section: "overview", optional: true }, { id: "c", section: "ask" }];
  assert.deepEqual(checklistProgress(items, { a: "done", b: "not_applicable" }), { done: 1, total: 2, percent: 50 });
  assert.deepEqual(withChecklistState({ a: "done" }, "a", "todo"), {});
  const steps = prepNextSteps({ checklist: { items, checklist: { a: "done" } }, questions: [q(1, { answer: "x" }), q(2)], round: null });
  assert.deepEqual(steps.map((step) => step.section), ["behavioral", "practice", "checklist", "ask"]);
  const rounds = [{ id: 1, state: "completed" }, { id: 2, state: "cancelled" }, { id: 3, state: "scheduled" }];
  assert.equal(focusRound(rounds).id, 3);
  assert.equal(focusRound(rounds, 2).id, 2, "the round asked for");
  assert.equal(focusRound([]), null);
  const round = { notes: "a", questions_asked: "", topics_to_improve: "", follow_up_date: null, next_steps: "", thank_you_draft: "", outcome: null };
  assert.equal(notesChanged(round, notesForm(round)), false);
  assert.equal(notesChanged(round, { ...notesForm(round), notes: "b" }), true);
  assert.deepEqual(questionStats([q(1, { answer: "x", practiced: true }), q(2, { source: "ai" })]), { total: 2, answered: 1, practiced: 1, fromAi: 1 });
});

test("question card: AI suggestion apart from the answer, STAR helper, warnings", async () => {
  const Card = await compileComponent(here("components/interviewPrep/QuestionCard.jsx"));
  const question = q(7, { source: "ai", answer: "My own words.", ai_suggestion: "I improved speed by 40% [check this].", ai_warnings: [{ kind: "unverified_number", message: "Check 40% - it is not in your resume." }], star: { situation: "Club website" } });
  const html = renderToHtml(Card, { question, draft: null, onDraft: noop, expanded: true, onToggle: noop, editable: true, onSave: noop, onPracticed: noop, onDelete: noop, busy: false });
  assert.match(html, /AI suggestion - an example to adapt, not your answer/);
  assert.match(html, /Check 40% - it is not in your resume\./);
  assert.match(html, /Add to my answer/, "copied in only when asked, below the existing text");
  assert.match(html, />My own words\.<\/textarea>/);
  assert.match(html, /never sent to the AI/);
  assert.match(html, /Situation/);
  assert.match(html, /aria-expanded="true"/);
  const collapsed = renderToHtml(Card, { question, draft: null, onDraft: noop, expanded: false, onToggle: noop, editable: false, onSave: noop, onPracticed: noop, onDelete: noop, busy: false });
  assert.match(collapsed, /class="iq-preview">My own words\./);
  assert.doesNotMatch(collapsed, /Save answer/, "read-only when not editable");
  const source = code("components/interviewPrep/QuestionCard.jsx");
  assert.match(source, /answer\.trim\(\) \? `\$\{answer\.trim\(\)\}\\n\\n\$\{text\}` : text/, "never replaces the user's text");
  assert.match(source, /Your text is still here/);
});

test("practice mode renders setup with an optional timer and no microphone", async () => {
  const Practice = await compileComponent(here("components/interviewPrep/PracticeMode.jsx"));
  const html = renderToHtml(Practice, { questions: [q(1), q(2, { category: "ask" })], initialSet: "all", editable: true, onSavePracticed: noop, onClose: noop });
  assert.match(html, /Practice mode/);
  assert.match(html, /No timer/);
  assert.match(html, /there is no microphone and no score/);
  assert.match(html, /Start practice \(1 question\)/, "questions you ask are left out of the answered set");
  assert.match(html, /Questions to ask \(rehearse asking them\) \(1\)/);
  const source = code("components/interviewPrep/PracticeMode.jsx");
  assert.doesNotMatch(source, /getUserMedia|SpeechRecognition|MediaRecorder|api\(|fetch\(/);
});

test("AI runs only from a confirmation that says what is sent", async () => {
  const Confirm = await compileComponent(here("components/interviewPrep/AiConfirmDialog.jsx"));
  // Phase 3G.1: the lists come from the server's preview; until it has
  // loaded the confirm button is disabled, so nothing can be sent unseen.
  const loading = renderToHtml(Confirm, { open: true, title: "Suggest?", purpose: "p", preview: { feature: "practice_questions", application_id: 1 }, result: "r", confirmLabel: "Go", busy: false, error: "", onConfirm: noop, onCancel: noop });
  assert.match(loading, /role="alertdialog"/);
  assert.match(loading, /Uses AI credits: one request, only when you confirm\./);
  assert.match(loading, /<button type="button" class="btn btn-primary btn-md" disabled="">/);
  const request = { feature: "practice_questions", consent_key: "k1", sent: ["This job's title, company and description"], never_sent: AI_NOT_SENT,
    privacy: { skills_left_out: 1, items_ignored: 0, text: "Taken out before sending: 1 skill you left out. The AI is not told what was taken out." },
    storage: "Added to your practice questions." };
  const html = renderToHtml(Confirm, { open: true, title: "Suggest?", purpose: "p", preview: { feature: "practice_questions", application_id: 1 }, errorRequest: request, result: "r", confirmLabel: "Go", busy: false, error: "", onConfirm: noop, onCancel: noop });
  assert.match(html, /Not retried automatically\. Cancel sends nothing\./);
  assert.match(html, /Taken out before sending: 1 skill you left out/);
  assert.match(html, /Added to your practice questions\./);
  assert.match(html, /<details class="ai-request-details"><summary>Details: what is sent and never sent<\/summary>/);
  assert.match(html, /Never sent/);
  assert.match(html, /Interview notes, round names, locations and meeting links/);
  assert.doesNotMatch(html, /disabled=""/);

  const questions = code("components/interviewPrep/QuestionsSection.jsx");
  assert.equal((questions.match(/prep\.generate\(/g) || []).length, 1);
  assert.match(questions, /const generate = async[\s\S]*prep\.generate\(/);
  assert.match(questions, /onConfirm=\{generate\}/, "generate runs only from the confirmation");
  const notes = code("components/interviewPrep/NotesSection.jsx");
  assert.equal((notes.match(/prep\.draftThankYou\(/g) || []).length, 1);
  assert.match(notes, /onConfirm=\{generate\}/);
  assert.match(notes, /This app never sends email/);
  assert.match(notes, /Add below my note/, "an existing note is never silently replaced");
});

test("notes section: outcome only after the interview, follow-up never automatic", async () => {
  const Notes = await compileComponent(here("components/interviewPrep/NotesSection.jsx"));
  const future = { id: 1, round_number: 1, round_label: "", state: "scheduled", scheduled_at: "2030-01-10 10:00:00", time_zone: null, ...notesForm({}) };
  const prep = { isPending: () => false, updateRound: noop, draftThankYou: noop };
  const html = renderToHtml(Notes, { round: future, form: notesForm(future), onFormChange: noop, editable: true, prep, now: new Date(2026, 11, 16) });
  assert.match(html, /Available once the interview time has passed/);
  assert.match(html, /<select[^>]*disabled=""/);
  assert.match(html, /Nothing is sent automatically/);
  assert.match(html, /never sent to the AI/);
  const none = renderToHtml(Notes, { round: null, form: null, onFormChange: noop, editable: true, prep, now: new Date() });
  assert.match(none, /Add the interview details on the Interviews page first/);
});

test("the workspace keeps unsaved text in memory only and asks before leaving", () => {
  for (const file of ["pages/InterviewPrepPage.jsx", "useInterviewPrep.js", "interviewPrep.js", ...["QuestionCard", "QuestionsSection", "PracticeMode", "NotesSection", "PrepSections", "AiConfirmDialog"].map((name) => `components/interviewPrep/${name}.jsx`)]) {
    const source = code(file);
    assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB|writePref/, file);
    assert.doesNotMatch(source, /mailto:|\/send|console\.(log|info)/, file);
  }
  const page = code("pages/InterviewPrepPage.jsx");
  assert.match(page, /registerUnsaved\(`interview-prep-\$\{applicationId\}`/);
  assert.match(page, /Leave without saving\?/);
  const hook = code("useInterviewPrep.js");
  assert.match(hook, /expected_revision/);
  assert.doesNotMatch(code("pages/InterviewPrepPage.jsx"), /prep\.generate|draftThankYou/, "opening the page never calls the AI");
});

test("questions to ask: save for interview, priority, asked and the interviewer's response - no answer box", async () => {
  const Ask = await compileComponent(here("components/interviewPrep/AskQuestionCard.jsx"));
  const question = q(9, { category: "ask", saved_for_interview: true, priority: true, asked: false, interviewer_response: "", answer: "Notes from before." });
  const html = renderToHtml(Ask, { question, draft: null, onDraft: noop, expanded: true, onToggle: noop, editable: true, onUpdate: noop, onDelete: noop, busy: false });
  for (const text of ["Save for interview", "Priority", "Asked", "The interviewer&#x27;s response", "Your earlier notes", "Notes from before."]) assert.ok(html.includes(text), text);
  assert.match(html, /aria-pressed="true"[^>]*>.*?Save for interview/s);
  assert.doesNotMatch(html, /My answer|STAR/, "nothing to answer for a question you ask");
  assert.deepEqual(askStats([question, q(10, { category: "ask" }), q(11)]), { total: 2, saved: 1, priority: 1, asked: 0 });
  assert.deepEqual(sortAskQuestions([q(1, { category: "ask" }), q(2, { category: "ask", saved_for_interview: true }), q(3, { category: "ask", priority: true })]).map((item) => item.id), [3, 2, 1]);
  assert.deepEqual(questionStats([question, q(11, { answer: "x" })]).total, 1, "progress counts only questions you answer");
  assert.equal(draftChanged(question, { interviewer_response: "They said yes." }), true, "an unsaved response counts as unsaved");
});

test("placeholders follow the shared rule (same as the server)", () => {
  assert.deepEqual(unresolvedPlaceholders("Dear [Hiring Manager], I cut costs by [your real result]."), ["[Hiring Manager]", "[your real result]"]);
  assert.deepEqual(unresolvedPlaceholders("See [my site](https://example.org), arr[0] and [x]."), []);
  // Each placeholder is listed once, however often it appears; no text is no placeholders.
  assert.deepEqual(unresolvedPlaceholders("[Company Name] is great. I love [Company Name]."), ["[Company Name]"]);
  assert.deepEqual(unresolvedPlaceholders(null), []);
});

test("practice counts and wording: one rule everywhere, correct plurals", async () => {
  const { practiceProgressText, practicedBeforeText, plural, questionStats } = await import("./interviewPrep.js");
  const questions = [
    { id: 1, category: "behavioral", answer: "Mine", practiced: true },
    { id: 2, category: "technical", answer: "" },
    { id: 3, category: "ask", answer: "Noted", practiced: true },
  ];
  assert.deepEqual(questionStats(questions), { total: 2, answered: 1, practiced: 1, fromAi: 0 });
  assert.equal(practiceProgressText({ total: 2, answered: 1, practiced: 1 }), "1 of 2 practice questions answered, 1 practiced.");
  assert.equal(practiceProgressText({ total: 1, answered: 0, practiced: 0 }), "0 of 1 practice question answered, 0 practiced.");
  assert.equal(practiceProgressText(null), "No practice questions saved yet.");
  assert.match(practicedBeforeText(1), /^1 question was already marked as practiced/);
  assert.match(practicedBeforeText(1), /marking it again/);
  assert.match(practicedBeforeText(3), /^3 questions were already marked as practiced/);
  assert.equal(practicedBeforeText(0), "");
  assert.equal(plural(1, "question"), "1 question");
  assert.equal(plural(0, "question"), "0 questions");
});

test("question card shows at most three badges and one state", async () => {
  const Card = await compileComponent(here("components/interviewPrep/QuestionCard.jsx"));
  const base = { draft: null, onDraft: noop, expanded: false, onToggle: noop, editable: true, onSave: noop, onPracticed: noop, onDelete: noop, busy: false };
  const badges = (html) => html.slice(html.indexOf('class="iq-badges"'), html.indexOf("</div>", html.indexOf('class="iq-badges"'))).match(/class="status-badge/g) || [];

  const starter = renderToHtml(Card, { ...base, question: q(1, { source: "starter", answer: "Mine", practiced: true }), showCategory: false });
  assert.equal(badges(starter).length, 1, "one state only; category and plain source left out");
  assert.match(starter, /Answered · practiced/);
  assert.doesNotMatch(starter, /Answer saved|No answer yet/);
  assert.match(starter, /class="iq-origin">Common question/, "the source is still named inside the card");

  const ai = renderToHtml(Card, { ...base, question: q(2, { source: "ai", answer: "" }), showCategory: true });
  assert.equal(badges(ai).length, 3);
  assert.match(ai, /AI suggestion/);
  assert.match(ai, /No answer yet/);
});
