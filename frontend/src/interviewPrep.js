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

export const LIMITS = { question: 300, answer: 8000, star_part: 2000, notes: 5000, questions_asked: 5000, topics_to_improve: 5000, next_steps: 2000, thank_you_draft: 5000 };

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

export function questionStats(questions) {
  const list = questions || [];
  return {
    total: list.length,
    answered: list.filter(hasAnswer).length,
    practiced: list.filter((question) => question.practiced).length,
    fromAi: list.filter((question) => question.source === "ai").length,
  };
}

// A draft differs from what is saved (text or STAR).
export function draftChanged(question, draft) {
  if (!draft) return false;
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

export function placeholders(text) {
  return [...new Set(String(text || "").match(/\[[^\]\n]{2,60}\]/g) || [])];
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
  { id: "all", label: "All questions" },
  { id: "unpracticed", label: "Not practiced yet" },
  { id: "behavioral", label: "Behavioral" },
  { id: "technical", label: "Technical & role-specific" },
  { id: "ask", label: "Questions to ask" },
];

export const TIMER_CHOICES = [
  { id: 0, label: "No timer" },
  { id: 60, label: "1 minute" },
  { id: 120, label: "2 minutes" },
  { id: 180, label: "3 minutes" },
];

export function practiceQuestions(questions, set) {
  const list = questions || [];
  if (set === "unpracticed") return list.filter((question) => !question.practiced);
  if (SECTION_CATEGORIES[set]) return questionsFor(list, SECTION_CATEGORIES[set]);
  return list;
}

// A practice session lives in memory only. Each entry: {id, seconds,
// outcome: "practiced" | "skipped"}.
export function startSession(questions, set, timer = 0, startedAt = Date.now()) {
  return { set, timer, order: practiceQuestions(questions, set).map((question) => question.id), index: 0, entries: [], startedAt, questionStartedAt: startedAt, finished: false };
}

export function recordAnswer(session, outcome, at = Date.now()) {
  if (session.finished || session.index >= session.order.length) return session;
  const seconds = Math.max(0, Math.round((at - session.questionStartedAt) / 1000));
  const entries = [...session.entries, { id: session.order[session.index], seconds, outcome }];
  const index = session.index + 1;
  return { ...session, entries, index, questionStartedAt: at, finished: index >= session.order.length };
}

export function finishSession(session) {
  return { ...session, finished: true };
}

// Facts only: counts and time. No score.
export function sessionSummary(session) {
  const practiced = session.entries.filter((entry) => entry.outcome === "practiced");
  const totalSeconds = session.entries.reduce((sum, entry) => sum + entry.seconds, 0);
  const overTime = session.timer ? practiced.filter((entry) => entry.seconds > session.timer).length : 0;
  return {
    inSet: session.order.length,
    seen: session.entries.length,
    practiced: practiced.length,
    skipped: session.entries.filter((entry) => entry.outcome === "skipped").length,
    notReached: session.order.length - session.entries.length,
    totalSeconds,
    averageSeconds: practiced.length ? Math.round(practiced.reduce((sum, entry) => sum + entry.seconds, 0) / practiced.length) : 0,
    overTime,
    practicedIds: practiced.map((entry) => entry.id),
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
  else if (stats.answered < stats.total) steps.push({ section: "behavioral", text: `Write answers for ${stats.total - stats.answered} of ${stats.total} practice questions.` });
  if (stats.total > 0 && stats.practiced < stats.total) steps.push({ section: "practice", text: `Practice out loud: ${stats.total - stats.practiced} questions not practiced yet.` });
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
