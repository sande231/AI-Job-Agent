import { formatInterviewDate } from "./interviewDates.js";

// One-line summaries shown when a panel is collapsed on a phone.
export function interviewSummary(application, pickedDate) {
  if (pickedDate) {
    return "New date picked - not saved yet";
  }

  return application.interview_date
    ? formatInterviewDate(application.interview_date)
    : "Not scheduled";
}

export function notesSummary(application, draft) {
  const saved = application.notes || "";

  if (draft !== undefined && draft !== saved) {
    return "Unsaved changes";
  }

  const text = saved.trim().replace(/\s+/g, " ");

  if (!text) {
    return "No notes";
  }

  return text.length > 40 ? `${text.slice(0, 40)}...` : text;
}
