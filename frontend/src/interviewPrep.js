// Interview preparation workspace (Phase 2E.4-2E.7): pure logic.
// Nothing here makes requests or stores anything in the browser.
//
// - Practice answers are the user's own words. AI suggestions are kept
//   apart and never replace a saved answer.
// - Practice statistics are facts (questions seen, time spent); there is
//   no score, rating or "readiness" percentage invented from answers.
// - Company research is a list of things to look up, not facts about the
//   company (none are fetched or generated).

import { findSensitiveTopics } from "./sensitiveTopics.js";
import { unresolvedPlaceholders } from "./text.js";

export const PREP_SECTIONS = [
  { id: "overview", label: "Overview" },
  { id: "research", label: "Job & company research" },
  { id: "resume", label: "Resume & skills review" },
  { id: "behavioral", label: "Behavioral questions" },
  { id: "technical", label: "Technical & role-specific" },
  { id: "ask", label: "Questions to ask" },
  { id: "checklist", label: "Interview checklist" },
  { id: "notes", label: "Notes & follow-up" },
];

export const CATEGORY_LABELS = {
  intro: "Introduction",
  behavioral: "Behavioral",
  situational: "Situational",
  technical: "Technical",
  role_specific: "Role-specific",
  resume: "Resume",
  project: "Projects",
  ask: "Questions to ask",
};

// Which question categories each section shows (and offers to generate).
export const SECTION_CATEGORIES = {
  behavioral: ["intro", "behavioral", "situational"],
  technical: ["technical", "role_specific", "project"],
  resume: ["resume"],
  ask: ["ask"],
};

export const STAR_PARTS = [
  { id: "situation", label: "Situation", hint: "Where and when? Set the scene in one or two sentences." },
  { id: "task", label: "Task", hint: "What were you responsible for?" },
  { id: "action", label: "Action", hint: "What did you do yourself? Use \"I\", not \"we\"." },
  { id: "result", label: "Result", hint: "What happened? Use only real results; leave a [placeholder] if you need to check a number." },
];

export const LIMITS = { question: 300, answer: 8000, interviewer_response: 5000, star_part: 2000, notes: 5000, questions_asked: 5000, topics_to_improve: 5000, next_steps: 2000, thank_you_draft: 5000 };

export function sectionIndex(id) {
  const index = PREP_SECTIONS.findIndex((section) => section.id === id);
  return index < 0 ? 0 : index;
}

export function sanitizeSection(id) {
  return PREP_SECTIONS[sectionIndex(id)].id;
}

// ---------------------------------------------------------------- checklist

export function checklistProgress(items, values) {
  const counted = (items || []).filter((item) => values?.[item.id] !== "not_applicable");
  const done = counted.filter((item) => values?.[item.id] === "done").length;
  return { done, total: counted.length, percent: counted.length ? Math.round((done / counted.length) * 100) : 0 };
}

export function withChecklistState(values, id, state) {
  const next = { ...(values || {}) };
  if (state === "todo") delete next[id];
  else next[id] = state;
  return next;
}

// ---------------------------------------------------------------- questions

export function questionsFor(questions, categories) {
  return (questions || []).filter((question) => categories.includes(question.category));
}

export function hasAnswer(question) {
  return Boolean(String(question?.answer || "").trim()) || starFilled(question?.star) > 0;
}

export function starFilled(star) {
  return STAR_PARTS.filter((part) => String(star?.[part.id] || "").trim()).length;
}

// The STAR parts as one answer to read aloud (only filled parts).
export function starToText(star) {
  return STAR_PARTS.map((part) => String(star?.[part.id] || "").trim())
    .filter(Boolean)
    .join("\n\n");
}

export function cleanStar(star) {
  const result = {};
  for (const part of STAR_PARTS) {
    const value = String(star?.[part.id] || "").trim();
    if (value) result[part.id] = value;
  }
  return result;
}

// Progress counts questions the candidate answers; questions to ask the
// interviewer have no answer and are counted by askStats instead.
export function questionStats(questions) {
  const list = (questions || []).filter((question) => question.category !== "ask");
  return {
    total: list.length,
    answered: list.filter(hasAnswer).length,
    practiced: list.filter((question) => question.practiced).length,
    fromAi: list.filter((question) => question.source === "ai").length,
  };
}

// "1 question" / "3 questions".
export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

// The practice progress line used on the Interviews page; the numbers
// come from the same rule as questionStats (questions for the
// interviewer are not counted).
export function practiceProgressText(practice) {
  if (!practice?.total) return "No practice questions saved yet.";
  return `${practice.answered} of ${plural(practice.total, "practice question")} answered, ${practice.practiced} practiced.`;
}

// "1 question was already ..." / "3 questions were already ...".
export function practicedBeforeText(count) {
  const n = Number(count) || 0;
  if (n <= 0) return "";
  return n === 1
    ? "1 question was already marked as practiced before this session; marking it again changes nothing."
    : `${n} questions were already marked as practiced before this session; marking them again changes nothing.`;
}

// A draft differs from what is saved (text or STAR).
export function askStats(questions) {
  const list = (questions || []).filter((question) => question.category === "ask");
  return {
    total: list.length,
    saved: list.filter((question) => question.saved_for_interview).length,
    priority: list.filter((question) => question.priority).length,
    asked: list.filter((question) => question.asked).length,
  };
}

// Priority first, then saved for the interview, then the rest (stable).
export function sortAskQuestions(questions) {
  const rank = (question) => (question.priority ? 0 : question.saved_for_interview ? 1 : 2);
  return [...(questions || [])].sort((a, b) => rank(a) - rank(b));
}

export function draftChanged(question, draft) {
  if (!draft) return false;
  if ((draft.interviewer_response ?? question.interviewer_response ?? "") !== (question.interviewer_response ?? "")) return true;
  if ((draft.answer ?? question.answer ?? "") !== (question.answer ?? "")) return true;
  return JSON.stringify(cleanStar(draft.star ?? question.star)) !== JSON.stringify(cleanStar(question.star));
}

// Blocks saving text that the backend would refuse (and must never be
// stored): private topics and unfilled AI placeholders are fine to keep
// as drafts, but private topics may not be saved.
export function answerSaveBlock(text) {
  const topics = findSensitiveTopics(text);
  if (topics.length) {
    return `This answer mentions ${topics.join(", ")}. Interview practice answers are kept professional, so it cannot be saved. Remove that part first. Nothing was sent.`;
  }
  return "";
}

// Placeholders left in an answer (shared rule: text.js).
export function placeholders(text) {
  return unresolvedPlaceholders(text);
}

// ---------------------------------------------------------------- research

// Things to look up before the interview. Prompts only: no company facts
// are fetched or generated.
export const RESEARCH_PROMPTS = [
  { id: "mission", label: "What the company does and who its customers are", hint: "Read the company's own website (About page) and the job posting." },
  { id: "team", label: "What this team works on", hint: "Look for the team or product named in the job description." },
  { id: "news", label: "Recent news or announcements", hint: "Search the company's newsroom or blog. Note the date of anything you mention." },
  { id: "values", label: "The company's stated values", hint: "Think of one real example from your experience that fits one of them." },
  { id: "interviewers", label: "Your interviewers' roles (if you know them)", hint: "Only use what they share publicly and professionally." },
];

const REQUIREMENT_HINT = /\b(require|must|should|experience|knowledge|familiar|proficien|ability|skills?|degree|you will|responsib|qualif|plus|preferred)\b/i;

// Lines of the job description that look like requirements or duties,
// quoted as written (never rewritten). At most `max`.
export function requirementLines(description, max = 12) {
  const lines = String(description || "")
    .split(/\n+|(?<=[.;])\s+(?=[A-Z•\-*])/)
    .map((line) => line.replace(/^[\s•\-*·\d.)]+/, "").trim())
    .filter((line) => line.length >= 12 && line.length <= 300);
  const seen = new Set();
  const picked = [];
  for (const line of lines) {
    const key = line.toLowerCase();
    if (seen.has(key) || !REQUIREMENT_HINT.test(line)) continue;
    seen.add(key);
    picked.push(line);
    if (picked.length >= max) break;
  }
  return picked;
}

// Skills from the profile that the job description mentions (case
// insensitive, whole words). A missing skill list gives an empty result.
export function skillsInDescription(skills, description) {
  const text = ` ${String(description || "").toLowerCase()} `;
  return (Array.isArray(skills) ? skills : [])
    .map((skill) => String(skill || "").trim())
    .filter(Boolean)
    .filter((skill) => {
      const escaped = skill.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      return new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`).test(text);
    });
}

// ---------------------------------------------------------------- practice

export const PRACTICE_SETS = [
  { id: "all", label: "All questions you answer" },
  { id: "unpracticed", label: "Not practiced yet" },
  { id: "behavioral", label: "Behavioral" },
  { id: "technical", label: "Technical & role-specific" },
  { id: "ask", label: "Questions to ask (rehearse asking them)" },
];

export const TIMER_CHOICES = [
  { id: 0, label: "No timer" },
  { id: 60, label: "1 minute" },
  { id: 120, label: "2 minutes" },
  { id: 180, label: "3 minutes" },
];

// Questions to ask the interviewer are not answered by the candidate, so
// they are only practiced in their own set.
export function practiceQuestions(questions, set) {
  const list = questions || [];
  const answered = list.filter((question) => question.category !== "ask");
  if (set === "unpracticed") return answered.filter((question) => !question.practiced);
  if (SECTION_CATEGORIES[set]) return questionsFor(list, SECTION_CATEGORIES[set]);
  return answered;
}

// A practice session lives in this page's memory only: it is never
// stored or sent. entries: {questionId: {outcome: null | "practiced" |
// "skipped", seconds, text}}. text is what the candidate typed while
// practising; moving between questions keeps it, and running out of
// time never clears it.
export function startSession(questions, set, timer = 0, startedAt = Date.now(), { ids, texts } = {}) {
  const known = new Set((questions || []).map((question) => question.id));
  const order = ids ? ids.filter((id) => known.has(id)) : practiceQuestions(questions, set).map((question) => question.id);
  const entries = Object.fromEntries(order.map((id) => [id, { outcome: null, seconds: 0, text: texts?.[id] || "" }]));
  const practicedBefore = (questions || []).filter((question) => question.practiced && order.includes(question.id)).map((question) => question.id);
  return { set, timer, order, index: 0, entries, startedAt, questionStartedAt: startedAt, paused: false, finished: order.length === 0, practicedBefore };
}

export function currentQuestionId(session) {
  return session.order[session.index];
}

// Seconds spent on the current question (all visits), paused time excluded.
export function questionSeconds(session, now = Date.now()) {
  const entry = session.entries[currentQuestionId(session)];
  const base = entry?.seconds || 0;
  if (session.paused || session.finished) return base;
  return base + Math.max(0, Math.floor((now - session.questionStartedAt) / 1000));
}

function commitTime(session, now) {
  const id = currentQuestionId(session);
  if (session.finished || session.paused || id === undefined) return { ...session, questionStartedAt: now };
  const add = Math.max(0, Math.round((now - session.questionStartedAt) / 1000));
  const entry = session.entries[id];
  return { ...session, entries: { ...session.entries, [id]: { ...entry, seconds: entry.seconds + add } }, questionStartedAt: now };
}

// Move to another question; outcome (optional) is recorded for the one
// being left. Going past the last question finishes the session.
export function goTo(session, index, now = Date.now(), outcome = null) {
  if (session.finished) return session;
  let next = commitTime(session, now);
  const id = currentQuestionId(next);
  if (outcome && id !== undefined) next = { ...next, entries: { ...next.entries, [id]: { ...next.entries[id], outcome } } };
  if (index >= next.order.length) return { ...next, finished: true, paused: false };
  return { ...next, index: Math.max(0, index), questionStartedAt: now };
}

export const answerAndNext = (session, now = Date.now()) => goTo(session, session.index + 1, now, "practiced");
export const skipAndNext = (session, now = Date.now()) => goTo(session, session.index + 1, now, "skipped");
export const previousQuestion = (session, now = Date.now()) => goTo(session, session.index - 1, now);

// Kept for older callers: answer or skip, then go on.
export function recordAnswer(session, outcome, at = Date.now()) {
  return goTo(session, session.index + 1, at, outcome);
}

export function pauseSession(session, now = Date.now()) {
  if (session.paused || session.finished) return session;
  return { ...commitTime(session, now), paused: true };
}

export function resumeSession(session, now = Date.now()) {
  return session.paused ? { ...session, paused: false, questionStartedAt: now } : session;
}

export function setPracticeText(session, id, text) {
  if (!session.entries[id]) return session;
  return { ...session, entries: { ...session.entries, [id]: { ...session.entries[id], text: String(text ?? "") } } };
}

export function finishSession(session, now = Date.now()) {
  if (session.finished) return session;
  return { ...commitTime(session, now), finished: true, paused: false };
}

// Facts only: counts and time for THIS session. No score. Questions
// already marked practiced before the session are reported separately
// and are not counted again.
export function sessionSummary(session) {
  const list = session.order.map((id) => ({ id, ...session.entries[id] }));
  const practiced = list.filter((entry) => entry.outcome === "practiced");
  const before = new Set(session.practicedBefore || []);
  return {
    inSet: list.length,
    practiced: practiced.length,
    skipped: list.filter((entry) => entry.outcome === "skipped").length,
    notReached: list.filter((entry) => !entry.outcome).length,
    totalSeconds: list.reduce((sum, entry) => sum + entry.seconds, 0),
    averageSeconds: practiced.length ? Math.round(practiced.reduce((sum, entry) => sum + entry.seconds, 0) / practiced.length) : 0,
    overTime: session.timer ? practiced.filter((entry) => entry.seconds > session.timer).length : 0,
    practicedIds: practiced.map((entry) => entry.id),
    newlyPracticedIds: practiced.filter((entry) => !before.has(entry.id)).map((entry) => entry.id),
    skippedIds: list.filter((entry) => entry.outcome === "skipped").map((entry) => entry.id),
    practicedBefore: before.size,
  };
}

export function formatDuration(seconds) {
  const value = Math.max(0, Math.round(seconds || 0));
  const minutes = Math.floor(value / 60);
  const rest = value % 60;
  return minutes ? `${minutes} min ${String(rest).padStart(2, "0")} s` : `${rest} s`;
}

export function clock(seconds) {
  const value = Math.max(0, Math.floor(seconds));
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`;
}

// ---------------------------------------------------------------- overview

// What is left to do, from stored data only.
export function prepNextSteps({ checklist, questions, round }) {
  const steps = [];
  const values = checklist?.checklist || {};
  const todo = (checklist?.items || []).filter((item) => !values[item.id]);
  const stats = questionStats(questions);
  if (stats.total === 0) steps.push({ section: "behavioral", text: "Add practice questions (free common questions, your own, or AI suggestions)." });
  else if (stats.answered < stats.total) steps.push({ section: "behavioral", text: `Write answers for ${stats.total - stats.answered} of ${plural(stats.total, "practice question")}.` });
  if (stats.total > 0 && stats.practiced < stats.total) steps.push({ section: "practice", text: `Practice out loud: ${plural(stats.total - stats.practiced, "question")} not practiced yet.` });
  for (const item of todo.slice(0, 3)) steps.push({ section: item.section === "overview" ? "checklist" : item.section, text: item.label });
  if (round && round.state === "completed" && !String(round.next_steps || "").trim()) steps.push({ section: "notes", text: "Write down the next steps from the interview." });
  return steps;
}

// The round the workspace is about: the one asked for, else the next
// scheduled one, else the most recent.
export function focusRound(rounds, roundId = null) {
  const list = (rounds || []).filter(Boolean);
  if (roundId) {
    const asked = list.find((round) => round.id === roundId);
    if (asked) return asked;
  }
  const active = list.filter((round) => round.state !== "cancelled");
  return active.find((round) => round.state === "scheduled") || active[active.length - 1] || list[list.length - 1] || null;
}

// ---------------------------------------------------------------- AI and notes

// Shown in the AI confirmation: what the backend sends, and what never.
export const AI_SENT = ["Job title, company and job description", "Your saved resume and skills, with your name, email, phone and links removed", "The interview type (for example: Technical)"];
export const AI_NOT_SENT = ["Your saved answers and drafts", "Interview notes, round names, locations and meeting links", "Interviewer names and details", "Private topics (salary, visa, health and similar)"];

export const NOTE_FIELDS = ["notes", "questions_asked", "topics_to_improve", "follow_up_date", "next_steps", "thank_you_draft", "outcome"];

export function notesForm(round) {
  return Object.fromEntries(NOTE_FIELDS.map((field) => [field, round?.[field] ?? ""]));
}

export function notesChanged(round, form) {
  return Boolean(round && form) && NOTE_FIELDS.some((field) => String(form[field] ?? "") !== String(round[field] ?? ""));
}
