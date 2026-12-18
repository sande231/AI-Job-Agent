import assert from "node:assert/strict";
import test from "node:test";

import { analysisCaption, analysisNotice, hasBreakdown } from "./analysis.js";

const complete = {
  analysis_status: "complete",
  score_breakdown: { technical_skills: 30 },
  analysis_outdated: false,
  outdated_reasons: [],
  analyzed_at: "2026-12-15T10:30:00+00:00",
  analysis_model: "gpt-5",
};

test("hasBreakdown ignores the empty breakdown of older jobs", () => {
  assert.equal(hasBreakdown({ score_breakdown: {} }), false);
  assert.equal(hasBreakdown({ score_breakdown: null }), false);
  assert.equal(hasBreakdown({}), false);
  assert.equal(hasBreakdown(complete), true);
});

test("no notice for a complete, current analysis", () => {
  assert.equal(analysisNotice(complete), null);
  assert.equal(analysisNotice(null), null);
});

// Phase 3F (Decision 3): the notices no longer offer reanalysis (so they
// no longer quote its cost); they say the earlier result is kept as it was.
test("score-only and missing analyses say so, without offering reanalysis", () => {
  const scoreOnly = analysisNotice({ analysis_status: "score_only", match_score: 60 });
  assert.equal(scoreOnly.kind, "score-only");
  assert.match(scoreOnly.text, /Only a match score was saved/);
  assert.doesNotMatch(scoreOnly.text, /Reanalyze/);
  assert.match(analysisNotice({ analysis_status: "none" }).text, /ask before any request/);

  assert.equal(analysisNotice({ analysis_status: "none" }).kind, "none");
});

test("outdated analysis names every reason", () => {
  const notice = analysisNotice({
    ...complete,
    analysis_outdated: true,
    outdated_reasons: ["resume_changed", "job_description_changed"],
  });

  assert.equal(notice.kind, "outdated");
  // Phase 3B wording: one plain sentence per reason (until then "your
  // resume has changed and the job description has changed").
  assert.match(notice.text, /Your resume has changed since this analysis\. The job description has changed since this analysis\./);
  assert.match(notice.text, /earlier result is kept for reference and is not a current recommendation/);
});

test("a profile edit marks the analysis as possibly outdated", () => {
  const notice = analysisNotice({
    ...complete,
    analysis_outdated: true,
    outdated_reasons: ["profile_changed"],
  });

  assert.equal(notice.kind, "outdated");
  assert.match(notice.text, /Your profile \(skills, experience or other details\) has changed since this analysis/);
  // Phase 3F (Decision 3): kept for reference, no longer offered for reanalysis.
  assert.match(notice.text, /no longer updated/);
  assert.doesNotMatch(notice.text, /Reanalyze/);
});

test("older complete analysis without a date has an unknown age", () => {
  const notice = analysisNotice({
    analysis_status: "complete",
    score_breakdown: { technical_skills: 30 },
    analysis_outdated: null,
    outdated_reasons: null,
    analyzed_at: null,
  });

  assert.equal(notice.kind, "unknown-age");
});

test("analysisCaption shows date and model, or nothing", () => {
  const caption = analysisCaption(complete, "en-US");

  assert.match(caption, /^Analyzed .*2026.* with gpt-5$/);
  assert.equal(analysisCaption({ analyzed_at: null }), "");
  assert.equal(analysisCaption({ analyzed_at: "not a date" }), "");
  assert.match(
    analysisCaption({ analyzed_at: complete.analyzed_at }, "en-US"),
    /^Analyzed [^w]*$/,
  );
});
