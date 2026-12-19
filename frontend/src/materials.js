// Application materials (Phase 2D): pure helpers for saved documents and
// their versions. No requests, no storage.

export const DOC_TYPE_LABELS = {
  cover_letter: "Cover letter",
  resume_suggestions: "Resume improvement suggestions",
  answer: "Application answer",
};

export function wordCount(text) {
  const value = String(text ?? "").trim();
  return value ? value.split(/\s+/).length : 0;
}

export function countsText(text) {
  const words = wordCount(text);
  const characters = String(text ?? "").length;
  return `${words} ${words === 1 ? "word" : "words"} · ${characters} ${characters === 1 ? "character" : "characters"}`;
}

export function findDocument(documents, docType, slot = "") {
  return (documents || []).find((doc) => doc.doc_type === docType && (doc.slot || "") === slot) || null;
}

export function versionSourceLabel(version) {
  if (!version) return "";
  if (version.source === "ai") return "AI draft";
  if (version.source === "restored") return version.restored_from ? `Restored from version ${version.restored_from}` : "Restored";
  return "Your edit";
}

// Why a saved version may need another look. Nothing is ever changed
// automatically when the profile or the job changes.
// Phase 3G.1: "privacy" - an AI version written before the candidate
// changed which skills are left out or which evidence is ignored.
const OUTDATED_PARTS = {
  profile: "your profile",
  job: "this job's details",
  privacy: "the skills you leave out or the evidence you ignore",
};

export function outdatedText(reasons) {
  const known = (reasons || []).filter((reason) => OUTDATED_PARTS[reason]);
  if (known.length === 0) return "";
  const parts = known.map((reason) => OUTDATED_PARTS[reason]);
  const what = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
  const verb = known.length === 1 && known[0] === "profile" ? "has" : "have";
  return `Since this version was written, ${what} ${verb} changed. Review it before using it; nothing was changed automatically.`;
}

// Phase 3G.1: saved text that names a skill the candidate has since left
// out (their own skill names, shown only to them). Nothing is changed or
// deleted automatically; it is never sent to the AI again.
export function leftOutSkillsText(skills) {
  const list = (skills || []).filter(Boolean);
  if (list.length === 0) return "";
  const names = list.length === 1 ? list[0] : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
  return `This text names ${names} - ${list.length === 1 ? "a skill" : "skills"} you have since left out of matching. Review or remove it before using it; nothing was changed automatically.`;
}

// Phase 3G.2: one actionable warning instead of two (the change since the
// version was written, then the specific skill it names). The user's edits
// and earlier versions are kept; nothing is changed automatically.
export function materialWarningText(reasons, skills) {
  const known = (reasons || []).filter((reason) => OUTDATED_PARTS[reason]);
  const list = (skills || []).filter(Boolean);
  if (known.length === 0 && list.length === 0) return "";
  const sentences = [];
  if (known.length) {
    const parts = known.map((reason) => OUTDATED_PARTS[reason]);
    const what = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
    const verb = known.length === 1 && known[0] === "profile" ? "has" : "have";
    sentences.push(`Since this version was written, ${what} ${verb} changed.`);
  }
  if (list.length) {
    const names = list.length === 1 ? list[0] : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
    sentences.push(`It names ${names} - ${list.length === 1 ? "a skill" : "skills"} you have since left out of matching.`);
  }
  sentences.push(list.length ? "Review or remove it before using it." : "Review it before using it.");
  sentences.push("Your edits and earlier versions are kept; nothing was changed automatically.");
  return sentences.join(" ");
}

// Phase 3G.1: the state of a piece of written material, as short chips -
// temporary (in the editor, not saved), saved, outdated, affected by
// privacy changes. Each has its explanation beside it on the page.
export function materialStates({ saved = false, dirty = false, version = null, outdatedReasons = [], leftOutSkills = [] } = {}) {
  const reasons = (outdatedReasons || []).filter((reason) => OUTDATED_PARTS[reason]);
  const states = [];
  if (!saved || dirty) states.push({ key: "temporary", tone: "neutral", text: saved ? "Unsaved edits - temporary" : "Temporary - not saved" });
  if (saved) states.push({ key: "saved", tone: "success", text: version ? `Saved · version ${version}` : "Saved" });
  if (reasons.some((reason) => reason !== "privacy")) states.push({ key: "outdated", tone: "warning", text: "Outdated" });
  if (reasons.includes("privacy") || (leftOutSkills || []).some(Boolean)) {
    states.push({ key: "privacy", tone: "warning", text: "Affected by privacy changes" });
  }
  return states;
}

export function formatTimestamp(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}

// A draft in the editor differs from what is saved.
export function isDirty(draft, savedText) {
  return Boolean(draft) && draft.text !== (savedText ?? "");
}
