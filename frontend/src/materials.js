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
export function outdatedText(reasons) {
  const list = reasons || [];
  if (list.length === 0) return "";
  const what =
    list.includes("profile") && list.includes("job")
      ? "your profile and this job's details have"
      : list.includes("profile")
        ? "your profile has"
        : "this job's details have";
  return `Since this version was written, ${what} changed. Review it before using it; nothing was changed automatically.`;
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
