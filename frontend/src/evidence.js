// Phase 3D: helpers for the "Resume understanding" profile section.
// The backend (GET /profile/evidence) reads the saved resume on this
// computer; these functions only arrange its answer for display. No
// scores, percentages or skill levels are made here.

import { countLabel } from "./text.js";

export const EVIDENCE_TABS = [
  { id: "skills", label: "Skill evidence" },
  { id: "experience", label: "Experience timeline" },
  { id: "projects", label: "Projects" },
  { id: "education", label: "Education" },
  { id: "certifications", label: "Certifications" },
  { id: "review", label: "Needs a look" },
];

export const OVERVIEW_ITEMS = [
  { key: "skills_recognized", label: "Skills found in your resume" },
  { key: "supported_by_work", label: "Supported by work" },
  { key: "supported_by_projects", label: "Supported by projects" },
  { key: "listed_only", label: "Listed only" },
  { key: "work_records", label: "Work records" },
  { key: "projects", label: "Projects" },
  { key: "education", label: "Education" },
  { key: "certifications", label: "Certifications & courses" },
  { key: "needs_review", label: "Need a look" },
];

export function overviewItems(evidence) {
  const counts = evidence?.overview || {};
  return OVERVIEW_ITEMS.map((item) => ({ ...item, value: Number.isFinite(counts[item.key]) ? counts[item.key] : 0 }));
}

// ---------------------------------------------------------------- skills

export const SKILL_FILTERS = [
  { id: "all", label: "All" },
  { id: "demonstrated", label: "Projects or work" },
  { id: "studied", label: "Courses or certifications" },
  { id: "listed_only", label: "Listed only" },
  { id: "keyword_only", label: "Keyword list only" },
  { id: "none", label: "No evidence found" },
];

const SKILL_FILTER_IDS = new Set(SKILL_FILTERS.map((item) => item.id));

export function sanitizeSkillFilter(id) {
  return SKILL_FILTER_IDS.has(id) ? id : "all";
}

export function skillFilterCounts(skills = []) {
  const counts = Object.fromEntries(SKILL_FILTERS.map((item) => [item.id, 0]));
  for (const skill of skills) {
    counts.all += 1;
    if (skill.support in counts) counts[skill.support] += 1;
  }
  return counts;
}

export function filterEvidenceSkills(skills = [], filter = "all", query = "") {
  const wanted = sanitizeSkillFilter(filter);
  const text = String(query || "").trim().toLowerCase();
  return skills.filter((skill) => (wanted === "all" || skill.support === wanted) && (!text || skill.name.toLowerCase().includes(text)));
}

// The lines beside a skill's badge, without repeating the badge itself.
export function skillSummaryText(skill) {
  return (skill?.summary || []).filter((line) => line !== skill.support_label).join(" · ");
}

// "Appears 20 times; counted once" - never a judgement about the person.
export function repeatedText(skill) {
  return skill?.repeated > 1 ? `Appears ${skill.repeated} times in the resume; counted once.` : "";
}

export function skillSourceText(skill) {
  if (!skill?.in_profile) return "Not in your profile's skills";
  if (skill.profile_source === "manual") return "In your profile (added by you)";
  if (skill.profile_source === "resume") return "In your profile (from your resume)";
  return "In your profile";
}

// ---------------------------------------------------------------- timeline

export const TIMELINE_FILTERS = [
  { id: "all", label: "All", kinds: null },
  { id: "employment", label: "Jobs", kinds: ["employment", "contract", "freelance"] },
  { id: "internship", label: "Internships", kinds: ["internship"] },
  { id: "research", label: "Research & teaching", kinds: ["research", "teaching"] },
  { id: "other", label: "Volunteer & other", kinds: ["volunteer", "training", "unknown"] },
];

export function filterTimeline(rows = [], filter = "all") {
  const chosen = TIMELINE_FILTERS.find((item) => item.id === filter) || TIMELINE_FILTERS[0];
  return chosen.kinds ? rows.filter((row) => chosen.kinds.includes(row.kind)) : rows;
}

export function timelineFilterCounts(rows = []) {
  return Object.fromEntries(TIMELINE_FILTERS.map((item) => [item.id, filterTimeline(rows, item.id).length]));
}

export function rowTitle(row) {
  return [row?.title, row?.organization].filter(Boolean).join(", ") || row?.quote || "Untitled record";
}

export function rowKindText(row) {
  const parts = [row?.kind_label || "Work"];
  if (row?.part_time) parts.push("part-time (as written)");
  return parts.join(", ");
}

export function rowDatesText(row) {
  if (!row?.dates_text) return "No dates found";
  return row.dates_text;
}

export function overlapText(row) {
  const others = row?.overlaps_with || [];
  if (!others.length) return "";
  return `Overlaps with ${others.join("; ")}`;
}

export const TOTAL_ORDER = ["professional", "internship", "research", "teaching", "total_work"];

export function totalRows(totals = {}) {
  return TOTAL_ORDER.filter((key) => totals[key]).map((key) => {
    const total = totals[key];
    const notes = [];
    if (total.uncertain_records) notes.push(`${countLabel(total.uncertain_records, "record")} with unclear or approximate dates not added`);
    if (total.sum_months > total.months) notes.push(`overlapping months counted once (${total.sum_months} months if added up role by role)`);
    return {
      key,
      label: total.label,
      text: total.text,
      records: countLabel(total.records, "record"),
      note: notes.join("; "),
    };
  });
}

// ---------------------------------------------------------------- projects

export const PROJECT_FILTERS = [
  { id: "all", label: "All", categories: null },
  { id: "academic", label: "Academic", categories: ["academic"] },
  { id: "personal", label: "Personal", categories: ["personal"] },
  { id: "hackathon", label: "Hackathons", categories: ["hackathon"] },
  { id: "other", label: "Other", categories: ["research", "open_source", "work", "volunteer", "unknown", null] },
];

export function filterProjects(projects = [], filter = "all") {
  const chosen = PROJECT_FILTERS.find((item) => item.id === filter) || PROJECT_FILTERS[0];
  return chosen.categories ? projects.filter((project) => chosen.categories.includes(project.category ?? null)) : projects;
}

export function teamText(team) {
  if (team === "individual") return "On your own";
  if (team === "team") return "Team project";
  return "Team size not stated";
}

// ---------------------------------------------------------------- records

// Wording of the add button for one resume record.
export function addState(item) {
  if (item?.can_add) {
    return { canAdd: true, label: item.in_profile === "exact" ? "Fill in details in profile" : "Add to profile" };
  }
  if (item?.in_profile === "exact") return { canAdd: false, label: "In your profile" };
  if (item?.in_profile === "possible") return { canAdd: false, label: "A similar record is in your profile" };
  return { canAdd: false, label: "" };
}

export const CERTIFICATION_TONES = {
  earned: "success",
  expired: "neutral",
  in_progress: "info",
  course: "neutral",
  exam_prep: "info",
  planned: "neutral",
};

export function certificationTone(status) {
  return CERTIFICATION_TONES[status] || "neutral";
}

export function educationTitle(item) {
  const degree = [item?.degree_text || item?.level_label, item?.major].filter(Boolean).join(" ");
  return degree || item?.institution || item?.quote || "Education";
}

// ---------------------------------------------------------------- review

export const REVIEW_KIND_LABELS = {
  reading_order: "Reading order",
  no_headings: "Sections",
  dates: "Dates",
  keyword_only: "Keyword list",
  not_credited: "Skill in your profile",
  unrecognized: "Not recognized",
  unknown_section: "Section not read",
};

export function reviewKindLabel(kind) {
  return REVIEW_KIND_LABELS[kind] || "Check";
}

export function reviewBody(item, decision) {
  if (!["confirmed", "ignored", "undo"].includes(decision)) throw new Error("Unknown decision");
  return { item: String(item || ""), decision };
}

export function evidenceStatusMessage(evidence) {
  if (!evidence) return "";
  if (evidence.status === "no_resume") return "No resume text is saved. Upload a PDF resume in the Resume section to see what it shows.";
  if (evidence.status === "little_text") {
    return `Only ${countLabel(evidence.word_count, "word")} could be read from the saved resume. If it is a scanned image, `
      + "the app cannot read it (no text recognition is used): export it from a word processor, or enter your details by hand in the sections on the left.";
  }
  return "";
}

// ---------------------------------------------------------------- import review

// What the resume reading found about one record (Phase 3D): type,
// dates as written and duration - never a level or a score.
export function itemDetailText(details) {
  if (!details) return "";
  const parts = [details.kind_label, details.part_time ? "part-time" : "", details.dates_text, details.duration_text,
    details.level_label, details.status_label, details.category_label];
  if (details.technologies?.length) parts.push(details.technologies.join(", "));
  return parts.filter(Boolean).join(" · ");
}
