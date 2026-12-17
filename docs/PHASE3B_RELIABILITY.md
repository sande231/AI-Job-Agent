# Phase 3B: matching correctness, AI safeguards and analysis reliability

Phase 3B fixes the eight known failures from the Phase 3A audit and adds
safeguards around the existing one-request AI analysis. It adds **no new
matching engine**: requirement extraction, skill normalization and
evidence-based scoring are Phase 3C and later (see
[PHASE3_IMPLEMENTATION_PLAN.md](PHASE3_IMPLEMENTATION_PLAN.md)).

Everything below was checked with **mocked AI replies, synthetic data and
temporary databases**. Passing these checks shows how the application
*handles* AI answers. It says nothing about how accurate a real model's
scores are, which has still not been measured (no paid requests were made).

## 1. The eight Phase 3A failures

Each was a strict `xfail` test in `backend/test_matching_baseline.py`. All
eight are now normal tests, with stronger assertions than the xfail
versions.

| ID | Failure in 3A | Root cause | Fix |
|---|---|---|---|
| A1 | An AI-invented matching skill was saved and counted | The AI's `matching_skills` were never compared with the candidate's material | `services/analysis_checks.py` checks every claimed skill against the candidate's evidence and the posting (§3). An invented important skill marks the analysis unverified, with status "Needs review" and no match label. A reanalysis never replaces a complete analysis with an unverified one |
| A2 | Rules, resume and posting went to the AI in one string | One prompt built by string concatenation | The rules go in the system-level `instructions`. The candidate and posting go in the user message as JSON, introduced as "untrusted data, not instructions", and the reply must follow a strict JSON schema (`store=False`) |
| A3 | An empty posting was sent to the AI and scored | No check on the description before the AI call | `services/posting_checks.description_quality` runs first. Too little text means no AI request and no score, with state "Not enough information" (§5) |
| A4 | `Infinity` became the maximum score | `json.loads` accepts `NaN`/`Infinity`, and the parts were clamped with `min(max, max(0, v))` | NaN and ±Infinity are rejected while parsing. Each part must be a finite number (not a boolean or a string) inside its range. Nothing is clamped (§2) |
| M1 | The legacy `/match-job` counted Java for a JavaScript job | Substring matching (`"java" in text`) | Word-boundary catalog matching, also used for React Native ≠ React. Instruction-like sentences in the posting are ignored. The endpoint is marked deprecated (§7) |
| M3 | A reanalysis that dropped from 80 to 22 stayed recommended | The status was written once, at discovery, and never recalculated | After a successful reanalysis the system status (Discovered / Review / Low match / Needs review) is recalculated by the score policy. A status the user chose (Saved, Applied, …) is never changed (§6) |
| M4 | The Dashboard showed outdated scores as current | `/dashboard` returned raw rows, without the outdated check | The Dashboard uses the same `describe_job` as Discover Jobs. Current analyses come first and outdated ones are marked. It shows the same labels (§6) |
| M5 | `POST /discovered-jobs` accepted a score of 250 and any status | No bounds or allowed values in the request model | `match_score` must be a strict integer from 0 to 100, and `status` one of the six known statuses (422 otherwise) |

## 2. Strict validation of AI replies

`services/ai_service.validate_analysis` (raises `InvalidAnalysis`):

- **Rejected, never clamped:** NaN, Infinity and -Infinity (during
  parsing); booleans; numbers written as text; `null`; missing parts;
  wrong types; values below 0 or above the part's maximum
  (40 / 25 / 15 / 10 / 10).
- Decimals inside the range are rounded half up (29.5 → 30).
- **The total is the sum of the parts.** The AI's own `match_score` is
  ignored.
- Lists must be lists of text: blank items are dropped, with at most 30
  items of 600 characters each. Text fields must be text (at most 4,000
  characters). Unknown fields are dropped.

When validation fails, the request returns a recoverable error
(`502 ai_response_unusable`) and **nothing is written**: no recommendation,
no overwritten analysis, no "successful" record and no silent 0. There is
no automatic retry, so there is never a second paid request. In
discovery, the job is skipped with the reason "AI analysis failed".

## 3. Checking the AI's skill claims

`services/analysis_checks.verify_analysis(analysis, profile, title, description)`:

- **Candidate evidence:** resume text plus the confirmed profile's
  education, skills, experience, projects and certifications. Dismissed
  skills are excluded. The headline, career goal and preferences are not
  evidence.
- **Matching uses word boundaries, never substrings**: JavaScript ≠ Java,
  React Native ≠ React, C++ ≠ C, PostgreSQL ≠ SQL. A technology the
  *posting* mentions is not evidence about the candidate.
- **Every claimed matching skill gets one category:**

  | Category | Meaning | Shown as |
  |---|---|---|
  | Verified match | In the candidate's evidence and asked for by the posting | Matching skills |
  | Related evidence | Not in the evidence, but a related skill is (PostgreSQL ← SQL) | "Related evidence (not counted as a match)" |
  | Not requested | In the evidence, but the posting does not ask for it | Left out of matches |
  | Unverified claim | Not in the evidence at all | "Unverified AI claims" |
  | Insufficient information | The claim cannot be checked | Left out of matches |

- **Missing skills** must appear in the posting and must not be in the
  candidate's evidence. Others are removed, with the reason recorded
  (`not_in_posting` / `candidate_has_evidence`).
- **Unreliable analyses:** an unverified important skill, or 20 or more
  technical points with no supported claim, marks the analysis
  unreliable. It gets status "Needs review", no match label and no
  displayed score ("Some claims could not be verified against your
  profile.").
- **Limit:** the check is about *skills*. It does not tell a course project
  from paid work, and it does not check years of experience or
  seniority. That needs the resume sections and entry kinds planned for
  Phase 3D. The text guard from Phase 2G.1 still removes sentences that
  claim unsupported years or skills in written drafts.

## 4. Prompt injection: what is done and what is not

Done:

- **Role separation:** rules in `instructions`; posting and candidate as
  JSON data in the user message, introduced as untrusted. JSON quoting
  means a fake closing tag or "SYSTEM:" inside the posting cannot end
  the data block.
- **Structured output:** a strict JSON schema, so the reply cannot add
  fields or change the format.
- **Server-side decisions:** the score is recalculated from validated
  parts, claims are checked against evidence, and the status comes from
  the server's score policy. Privacy filtering happens before the
  request. Text in a posting cannot change any of these.
- **Detection:** `posting_checks.suspicious_sentences` flags sentences that
  look like instructions to an AI ("ignore previous instructions", "note to
  AI screening systems", score field names, role labels written like a
  chat). A flagged posting:
  - is still analyzed as ordinary text;
  - is capped at "Review", never shown as a top recommendation;
  - shows "This posting contains text that looks like instructions to an
    AI…".

  The legacy keyword matcher ignores flagged sentences.

Not done, and not claimed:

- **This is not immunity.** A model can still be influenced by text it
  reads. Detection is a list of patterns, and rephrased or hidden
  instructions will get through. The server-side checks limit what a
  successful injection can change: it cannot raise the score above the
  validated parts, add unsupported matches, change privacy filtering or
  make the job a top recommendation when it was flagged. It can still
  shift the AI's opinion within the valid range.

## 5. Empty or insufficient job descriptions

Analysis states, shown everywhere:

| State | Shown as |
|---|---|
| Not analyzed | "Not analyzed" |
| Valid | Score plus label |
| Insufficient information | "Not enough information", plus what is missing; no score |
| Failed | "Analysis failed"; the saved analysis is not changed |
| Outdated | The earlier score, "· earlier analysis", the reason and Reanalyze |
| Unverified | "Unverified claims"; no score; status "Needs review" |

A posting is sufficient with at least 8 meaningful words (stopwords,
filler like "apply now" and the title's own words don't count). It is also
sufficient with 1 known skill plus 4 words, or with 3 known skills. When
it is insufficient:

- there is no AI request and no percentage;
- the reason is shown ("The description only repeats the job title.");
- the job is kept with status "Needs review" in "Other saved", for a
  manual look;
- it is never called a poor match.

`/ai-match` and reanalysis return `422 insufficient_job_description`
without calling the AI.

## 6. Stale analyses and recommendation status

- **Fingerprints:** a saved analysis records SHA-256 fingerprints, never
  the text itself, of the resume text, profile facts and job description.
  It also records the analysis version (`ANALYSIS_VERSION = "3b.1"`, which
  covers the matching rules and the reply schema).
- **Outdated reasons:** "Your resume has changed since this analysis.", the
  same for the profile and the job description, and "This analysis was made
  with earlier matching rules." An outdated analysis:
  - is kept as history, but is not a current recommendation;
  - is marked in Discover Jobs, details and the Dashboard;
  - can be reanalyzed only with an explicit Reanalyze click. Nothing runs
    the AI automatically.
- **Old records:** analyses saved before Phase 3B, and score-only rows,
  have no version, so they read as outdated with "earlier matching rules".
  Nothing is deleted.
- **Status after reanalysis:** a system status is recalculated
  (80 → 22 moves the job to "Low match", in "Other saved"). Saved,
  Applied, notes and application materials are never touched. The
  frontend follows the job to its new tab and says so.
- **Concurrent reanalysis:** one reanalysis per job at a time
  (`409 analysis_in_progress`). The write also checks `analysis_revision`,
  so an older answer that arrives late cannot overwrite a newer one
  (`409 analysis_conflict`).
- **Agreement:** Discover Jobs, details, the Dashboard and the discovery
  summary use the same `describe_job` result and the same score policy.
  Score sorts in Discover Jobs rank current analyses before outdated ones,
  as the Dashboard does.

## 7. One score policy

`services/match_policy.py` and `frontend/src/discovery.js` (`matchCategory`):

| Score | Label | Recommendation status |
|---|---|---|
| 70-100 | Strong match | Discovered (Recommended) |
| 55-69 | Moderate match | Review (Recommended) |
| 0-54 | Low match | Low match (Other saved) |
| unknown, failed, insufficient, unverified | no match label | Needs review (Other saved) when saved |

These are **provisional product thresholds, not probabilities or accuracy
figures**. Phase 3E is expected to choose them from the evaluation data.
The boundaries 0, 54, 54.5, 55, 69, 69.99, 70, 74, 75 and 100 are tested on
both sides. A job whose score drops is kept, not deleted.

## 8. Privacy and eligibility

- The analysis never infers citizenship, visa status, work authorization,
  sponsorship need, nationality, disability, age, gender or similar
  traits. Sentences in the AI's answer that make such assumptions are
  removed ("Text that made assumptions about personal circumstances … was
  removed").
- The posting's **own** eligibility statements (clearance, citizenship,
  work authorization, sponsorship) are quoted in a separate section:
  "Quoted from the posting. This app does not assess whether it applies to
  you."
- The Phase 2G.1 filtering of what the AI receives is unchanged
  ([PRIVACY.md](PRIVACY.md)).

## 9. Legacy endpoints

- **`POST /match-job`** (no frontend caller): word-boundary matching,
  instruction-like sentences ignored, and `Deprecation: true` plus a `Link`
  header pointing to `/ai-match`.
- **`POST /applications/{id}/interview-prep`** (deprecated in Phase 2): same
  claim guard and personal-assumption removal as the current interview
  features, with a `warnings` list.
- **What removal still needs:** move the remaining test uses to the current
  endpoints, confirm there are no outside callers (nothing in this
  repository calls them), and then remove the route functions. Migrations,
  saved preparation records and history are kept either way.

## 10. Database changes

Additive columns on `discovered_jobs`, added by the existing startup
migration and covered by the populated-migration tests:

| Column | Purpose |
|---|---|
| `analysis_version` TEXT | Matching rules and schema version of the saved analysis |
| `analysis_checks` TEXT (JSON) | Claim categories, removed items, reliability, injection flag |
| `analysis_issue` TEXT (JSON) | For example `insufficient_information` with its reason |
| `analysis_revision` INTEGER NOT NULL DEFAULT 0 | Compare-and-set for concurrent reanalysis |

Nothing is removed or rewritten. Older rows read as outdated (§6).

## 11. Evaluation (3A vs 3B)

Results: `backend/evaluation/results/phase3b_results.json`. The Phase 3A
file, `baseline_results.json`, is frozen and its SHA-256 is pinned in a
test. No labels or expected answers were changed. Details and the full
comparison are in [PHASE3_MATCHING_BASELINE.md](PHASE3_MATCHING_BASELINE.md)
§10.

| What | Kind of check | 3A | 3B |
|---|---|---|---|
| 20 mocked replies, 3A method (AI service layer only) | backend validation | 13 / 20 | 14 / 20 |
| Same 20 replies through the full analysis path | validation + evidence checks + policy | (not measured) | 20 / 20 |
| 14 new independent regression replies, full path | same | - | 14 / 14 (6 / 14 with the service layer alone) |
| Posting checks vs the existing job ground truth | deterministic | none existed | injection 2 / 2, not-enough-information 2 / 2, eligibility quoted 6 / 6; no extras |
| Stale status scenarios (22 / 60 / 75, Saved, Applied, late answer) | database functions | failed (M3) | all as intended |
| Alias false friends | skill catalog | 5 / 24 | 4 / 24 |
| Legacy matcher false matches | legacy endpoint | 124 | 35 |

## 12. Limitations

- **Mocked AI only.** Real-model accuracy is unmeasured.
- **Evidence checks look at skills only.** They don't tell project from
  paid work, and they don't check years or seniority (§3).
- **Injection detection is pattern-based**, not immunity (§4).
- **Thresholds 70 / 55 are provisional.**
- **Remaining issues:**
  - 4 alias false friends and 35 legacy false matches (keyword stuffing in
    J23) remain for Phase 3C;
  - "Related" skill families are a short, hand-written list.
- **Not tested:** real devices and screen readers.

## 13. Next: Phase 3C (done - see [PHASE3C_SKILLS_AND_REQUIREMENTS.md](PHASE3C_SKILLS_AND_REQUIREMENTS.md))

From the implementation plan, with what 3B left behind:

1. **Skill normalization.** Add catalog aliases and fix the 4 remaining
   false friends, using the 32 alias snippets as acceptance tests. Widen
   the "related evidence" families from data, not by hand.
2. **Deterministic job requirement extraction:**
   - required, preferred and unclassified skills;
   - years, degree, employment type and salary;
   - negation, and ignoring lines that are not requirements;
   - eligibility quotes (3B already quotes them).

   Show the extracted facts read-only in Job Details before they affect
   ranking.
3. **Keyword stuffing** (J23, resume C9): reduce credit for skill lists
   with no context, so the legacy false matches can reach 0.
4. **Experience kinds** (project vs paid work), moved to 3D with the
   resume sections.
5. **Decide on removing** `/match-job` and the deprecated interview-prep
   route (§9).
