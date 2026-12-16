// Logic for the Application Preparation workspace (Phase 2D). Pure
// functions, unit-tested; no requests, no storage.
//
// Rules kept here:
// - Preparing is only possible while an application is Saved or
//   Preparing (the backend enforces the same). Submitted applications
//   open read-only: their saved documents stay viewable.
// - Opening the workspace never changes the status and never calls the AI.
// - Nothing is invented: rows come from the saved profile, the saved
//   analysis or what the user typed in this session.

import { NOT_SUBMITTED } from "./lifecycle.js";
import { monthLabel } from "./profileWorkspace.js";

export const PREP_SECTIONS = [
  { id: "overview", label: "Overview" },
  { id: "personal", label: "Personal information", editableOnly: true },
  { id: "resume", label: "Resume review" },
  { id: "cover-letter", label: "Cover letter" },
  { id: "answers", label: "AI application answers" },
  { id: "private", label: "Private questions", editableOnly: true },
  { id: "documents", label: "Documents" },
  { id: "final", label: "Final review" },
];

export function canPrepare(application) {
  return NOT_SUBMITTED.includes(application?.status);
}

// The sections this application can open. Historical (submitted)
// applications only get the read-only ones.
export function sectionsFor(application, sections = PREP_SECTIONS) {
  const editable = canPrepare(application);
  return sections.filter((section) => editable || !section.editableOnly);
}

export function sectionIndex(sections, id) {
  const index = sections.findIndex((section) => section.id === id);
  return index === -1 ? 0 : index;
}

// ---------------------------------------------------------------- personal information

export const PERSONAL_INFO_FIELDS = [
  { key: "name", label: "Full name" },
  { key: "email", label: "Email", type: "email" },
  { key: "phone", label: "Phone", type: "tel" },
  { key: "location", label: "Location" },
  { key: "linkedin_url", label: "LinkedIn", type: "url" },
  { key: "github_url", label: "GitHub", type: "url" },
  { key: "portfolio_url", label: "Portfolio", type: "url" },
  { key: "education", label: "Education" },
  // Stored as YYYY-MM; shown and copied as "May 2027". Only set for
  // studies still in progress, so it is an expected date.
  { key: "expected_graduation", label: "Expected graduation", format: (value) => monthLabel(value) || value },
];

const text = (value) => (typeof value === "string" ? value.trim() : "");

// One row per field: the value to use for this application and where it
// comes from - "profile" (saved profile), "edited" (changed for this
// application only, in memory) or "missing".
export function personalRows(profile, overrides = {}) {
  return PERSONAL_INFO_FIELDS.map((field) => {
    const raw = text(profile?.[field.key]);
    const profileValue = raw && field.format ? field.format(raw) : raw;
    const hasOverride = Object.prototype.hasOwnProperty.call(overrides || {}, field.key);
    const override = hasOverride ? text(overrides[field.key]) : "";
    const edited = hasOverride && override !== profileValue;
    const value = edited ? override : profileValue;

    return {
      ...field,
      value,
      profileValue,
      source: edited ? (value ? "edited" : "missing") : profileValue ? "profile" : "missing",
      edited,
    };
  });
}

export function missingPersonal(rows) {
  return rows.filter((row) => row.source === "missing").map((row) => row.label);
}

// ---------------------------------------------------------------- resume review

const escape = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

// Which of the given skills an experience or project line mentions
// (whole words, case-insensitive). Only what is written there.
export function mentionedSkills(line, skills) {
  const source = typeof line === "string" ? line : line && typeof line === "object" ? Object.values(line).join(" ") : "";
  return (Array.isArray(skills) ? skills : []).filter((skill) => {
    if (typeof skill !== "string" || !skill.trim()) return false;
    return new RegExp(`(^|[^A-Za-z0-9+#])${escape(skill.trim())}($|[^A-Za-z0-9+#])`, "i").test(source);
  });
}

// Profile experience or projects, each with the matching skills it
// mentions; lines that mention one come first, order otherwise kept.
export function relevantItems(items, matchingSkills) {
  const list = (Array.isArray(items) ? items : [])
    .map((item, index) => ({
      text: typeof item === "string" ? item.replace(/^(Experience|Projects?):\s*/i, "").trim() : Object.values(item || {}).filter(Boolean).join(" - "),
      mentions: mentionedSkills(item, matchingSkills),
      index,
    }))
    .filter((item) => item.text);

  return list.sort((a, b) => (b.mentions.length > 0) - (a.mentions.length > 0) || a.index - b.index);
}

// Is the saved job description likely incomplete? From what is known
// only: the job board said it was an excerpt, or it is very short.
export const SHORT_DESCRIPTION = 400;

export function descriptionNotice(application, job) {
  const description = text(job?.description) || text(application?.description);

  if (job?.posting_facts?.description_is_partial) {
    return {
      partial: true,
      text: "The job board only provided an excerpt of this posting. Read the full description on the employer's site before you rely on this review.",
    };
  }

  if (description.length < SHORT_DESCRIPTION) {
    return {
      partial: true,
      text: `The saved job description is short (${description.length} characters), so it may leave out requirements. Check the original posting.`,
    };
  }

  return { partial: false, text: "" };
}

export function analysisLists(job) {
  const list = (value) => (Array.isArray(value) ? value.filter((item) => typeof item === "string" && item.trim()) : []);
  const complete = job?.analysis_status === "complete";

  return {
    complete,
    matching: list(job?.matching_skills),
    missing: list(job?.missing_skills),
    strengths: list(job?.strengths),
    gaps: list(job?.gaps),
    suggestions: list(job?.improvement_suggestions),
    recommendation: text(job?.recommendation),
  };
}

// ---------------------------------------------------------------- checklist
// The items come from the backend (GET /applications/{id}/preparation);
// states are "done" or "not_applicable" (absent = to do). Only item
// states are stored - never the content of an answer.

// Which section each checklist item belongs to (for the section marks).
export const CHECKLIST_SECTION = {
  profile_reviewed: "personal",
  resume_reviewed: "resume",
  requirements_reviewed: "resume",
  cover_letter: "cover-letter",
  answers_reviewed: "answers",
  private_reviewed: "private",
  documents_reviewed: "documents",
  final_review: "final",
};

// Same rule as the backend: not-applicable items are left out, so
// skipping an optional item never lowers the progress.
export function checklistProgress(items, values) {
  const counted = (items || []).filter((item) => values?.[item.id] !== "not_applicable");
  const done = counted.filter((item) => values?.[item.id] === "done").length;
  const total = counted.length;
  return { done, total, percent: total ? Math.round((done * 100) / total) : 0 };
}

// A copy of the values with one item changed ("todo" removes it).
export function withItemState(values, id, state) {
  const next = { ...(values || {}) };
  if (state === "todo") delete next[id];
  else next[id] = state;
  return next;
}

// "Done" marks for the section navigation: a section is marked when every
// checklist item that belongs to it is done or not applicable.
export function sectionMarks(items, values, sections) {
  const marks = {};
  for (const section of sections || []) {
    const own = (items || []).filter((item) => CHECKLIST_SECTION[item.id] === section.id);
    if (own.length === 0) continue;
    const settled = own.every((item) => values?.[item.id] === "done" || values?.[item.id] === "not_applicable");
    if (settled) marks[section.id] = { tone: "success", label: "Reviewed" };
  }
  return marks;
}

// ---------------------------------------------------------------- final review
// What still needs attention before the user applies on the employer's
// site. Facts only; nothing is decided for the user.
// unsavedSections: [{ id, label }] of the sections with unsaved edits,
// so the review can link straight to them. documentsStatus: "ready",
// "loading" or "error" - while documents are not loaded, nothing is said
// about them except that they could not be checked.
export function finalReviewIssues({ application, checklistItems, checklistValues, documents, missing, answerWarnings = 0, unsaved = false, unsavedSections = [], documentsStatus = "ready", analysisJob = null, now = new Date() }) {
  const issues = [];
  const sections = Array.isArray(unsavedSections) ? unsavedSections.filter((section) => section?.id) : [];

  if (sections.length) {
    issues.push({
      tone: "warning",
      kind: "unsaved",
      text: `Unsaved changes in ${sections.map((section) => section.label).join(" and ")}. Save or discard them first.`,
      links: sections.map((section) => ({ section: section.id, label: `Go to ${section.label}` })),
    });
  } else if (unsaved) {
    issues.push({ tone: "warning", kind: "unsaved", text: "You have unsaved changes in this workspace. Save or discard them first." });
  }

  if (documentsStatus === "error") {
    issues.push({ tone: "warning", kind: "documents-unavailable", section: "documents", text: "Saved documents could not be loaded, so they were not checked. Open Documents to try again." });
  }

  const todo = (checklistItems || []).filter((item) => !checklistValues?.[item.id]);
  if (todo.length) {
    issues.push({ tone: "info", kind: "checklist", text: `Checklist items not done yet: ${todo.map((item) => item.label).join(", ")}.` });
  }

  if (missing?.length) {
    issues.push({ tone: "info", kind: "missing", section: "personal", text: `Missing from your profile: ${missing.join(", ")}. Fill them in on the employer's form if it asks.` });
  }

  const drafts = (documents || []).filter((doc) => doc.review_state !== "reviewed");
  if (drafts.length) {
    issues.push({ tone: "info", kind: "drafts", section: "documents", text: `${drafts.length} saved ${drafts.length === 1 ? "document is" : "documents are"} still marked as a draft: ${drafts.map((doc) => doc.title).join(", ")}.` });
  }

  const outdated = (documents || []).filter((doc) => doc.current?.outdated_reasons?.length);
  if (outdated.length) {
    issues.push({ tone: "warning", kind: "outdated", section: "documents", text: `Your profile or this job changed after ${outdated.map((doc) => doc.title).join(", ")} ${outdated.length === 1 ? "was" : "were"} written. Review before using.` });
  }

  if (answerWarnings > 0) {
    issues.push({ tone: "warning", kind: "answer-warnings", section: "answers", text: `${answerWarnings} AI ${answerWarnings === 1 ? "draft mentions" : "drafts mention"} a private topic.` });
  }

  const notice = descriptionNotice(application, analysisJob);
  if (notice.partial) {
    issues.push({ tone: "info", kind: "description", section: "resume", text: notice.text });
  }

  if (application?.deadline) {
    const deadline = new Date(`${application.deadline}T23:59:59`);
    if (!Number.isNaN(deadline.getTime()) && deadline < now) {
      issues.push({ tone: "warning", kind: "deadline", text: "The saved deadline has passed. Check the posting before applying." });
    }
  }

  return issues;
}
