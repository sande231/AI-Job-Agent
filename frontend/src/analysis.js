// Helpers for showing a job's saved AI analysis.

// One sentence per reason (backend services/job_analysis.py).
const OUTDATED_REASON_TEXT = {
  resume_changed: "Your resume has changed since this analysis.",
  job_description_changed: "The job description has changed since this analysis.",
  profile_changed: "Your profile (skills, experience or other details) has changed since this analysis.",
  analysis_rules_changed: "This analysis was made with earlier matching rules.",
};

// True when the job has a saved score breakdown to show.
export function hasBreakdown(job) {
  const breakdown = job?.score_breakdown;

  return (
    Boolean(breakdown) &&
    typeof breakdown === "object" &&
    Object.keys(breakdown).length > 0
  );
}

// The main notice about the saved analysis, or null when it is valid and
// up to date. kind: "insufficient" | "unverified" | "score-only" | "none"
// | "outdated" | "unknown-age". Only one is shown - never a pile of badges.
export function analysisNotice(job) {
  if (!job) {
    return null;
  }

  const state = job.analysis_state;

  if (state === "insufficient_information") {
    const reason = typeof job.analysis_issue?.reason === "string" ? ` ${job.analysis_issue.reason}` : "";

    return {
      kind: "insufficient",
      text:
        "This job description does not contain enough information for a reliable match." +
        reason +
        " No AI request was made and no score is shown. The original posting is below - review it yourself.",
    };
  }

  if (state === "unverified") {
    return {
      kind: "unverified",
      text:
        "Some claims could not be verified against your profile, so this analysis has no match label and " +
        "is not recommended. Review the posting yourself; the local match above does not depend on it.",
    };
  }

  const status =
    job.analysis_status || (hasBreakdown(job) ? "complete" : "none");

  if (status === "score_only") {
    return {
      kind: "score-only",
      text:
        "Only a match score was saved for this job (it was found " +
        "before full analyses were stored). It is kept as it was; " +
        "the local match does not use it.",
    };
  }

  if (status === "none") {
    return {
      kind: "none",
      text:
        "No AI analysis has been saved for this job. The local match " +
        "needs none; optional AI career insights ask before any request.",
    };
  }

  const reasons = Array.isArray(job.outdated_reasons)
    ? job.outdated_reasons
    : [];

  if (job.analysis_outdated && reasons.length > 0) {
    const why = reasons.map((reason) => OUTDATED_REASON_TEXT[reason] || "Something it was based on has changed.");

    return {
      kind: "outdated",
      text:
        `${[...new Set(why)].join(" ")} The earlier result is kept for reference and is not a current ` +
        "recommendation. It is no longer updated (Phase 3F); the local match is current.",
    };
  }

  if (job.analysis_outdated === null && !job.analyzed_at) {
    return {
      kind: "unknown-age",
      text:
        "This analysis was saved before analysis dates were " +
        "tracked, so it may not reflect your current resume.",
    };
  }

  return null;
}

// Extra notes from the server's checks of the AI's answer (in addition
// to the main notice). Each: { kind, tone, text }.
export function checkNotes(job) {
  const checks = job?.analysis_checks;
  const notes = [];

  if (!checks || typeof checks !== "object") {
    return notes;
  }

  if (checks.injection_suspected) {
    notes.push({
      kind: "injection",
      tone: "warning",
      text:
        "This posting contains text that looks like instructions to an AI. It was analyzed as ordinary text " +
        "and is never shown as a top recommendation - check the posting yourself.",
    });
  }

  if (Array.isArray(checks.removed_sentences) && checks.removed_sentences.length > 0) {
    notes.push({
      kind: "assumptions",
      tone: "info",
      text:
        "Text that made assumptions about personal circumstances (such as visa or citizenship) was removed " +
        "from the AI's answer. Only what the posting itself states is shown.",
    });
  }

  return notes;
}

const ELIGIBILITY_TOPICS = {
  sponsorship: "Visa sponsorship",
  work_authorization: "Work authorization",
  citizenship: "Citizenship",
  clearance: "Security clearance",
};

export function eligibilityTopic(topic) {
  return ELIGIBILITY_TOPICS[topic] || "Eligibility";
}

// "Analyzed Dec 15, 2026, 10:30 AM with gpt-5" (local time), or "".
export function analysisCaption(job, locale) {
  if (!job?.analyzed_at) {
    return "";
  }

  const date = new Date(job.analyzed_at);

  if (Number.isNaN(date.getTime())) {
    return "";
  }

  const when = date.toLocaleString(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  return job.analysis_model
    ? `Analyzed ${when} with ${job.analysis_model}`
    : `Analyzed ${when}`;
}
