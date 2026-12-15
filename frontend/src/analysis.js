// Helpers for showing a job's saved AI analysis.

const OUTDATED_REASON_TEXT = {
  resume_changed: "your resume has changed",
  job_description_changed: "the job description has changed",
  profile_changed: "your profile (skills, experience or other details) has changed",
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

// A notice about the saved analysis, or null when it is complete and
// up to date. kind: "outdated" | "score-only" | "none" | "unknown-age"
export function analysisNotice(job) {
  if (!job) {
    return null;
  }

  const status =
    job.analysis_status || (hasBreakdown(job) ? "complete" : "none");

  if (status === "score_only") {
    return {
      kind: "score-only",
      text:
        "Only a match score was saved for this job (it was found " +
        "before full analyses were stored). Reanalyze to get the " +
        "full breakdown - this uses one OpenAI request.",
    };
  }

  if (status === "none") {
    return {
      kind: "none",
      text:
        "No AI analysis has been saved for this job yet. Reanalyze " +
        "to create one - this uses one OpenAI request.",
    };
  }

  const reasons = Array.isArray(job.outdated_reasons)
    ? job.outdated_reasons
    : [];

  if (job.analysis_outdated && reasons.length > 0) {
    const why = reasons
      .map((reason) => OUTDATED_REASON_TEXT[reason] || reason)
      .join(" and ");

    return {
      kind: "outdated",
      text:
        `This analysis may be outdated: ${why} since it was made. ` +
        "Reanalyze to update it.",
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
