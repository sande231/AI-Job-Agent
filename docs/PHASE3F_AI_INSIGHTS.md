# Phase 3F: job explanations, guidance and optional AI career insights

Phase 3F adds two layers on top of the Phase 3E local matching engine. The
engine stays the only thing that matches, labels and ranks jobs.

| Layer | Cost | When it runs | What it may change |
|---|---|---|---|
| **1. Local explanation and guidance** | Free, no AI | Every time job details open | Nothing; it reads the match |
| **2. AI career insights** | One AI request | Only after the person confirms, for one job | Nothing; it is saved beside the job |

Routine matching, ranking, Dashboard, trends, explanations and guidance make
**no AI calls**. AI text never changes a match label, the ranking, the
resume, the profile, preferences or an application status.

---

## 0. Audit of the AI paths before Phase 3F

| Path | What it did | Reached from | After 3F |
|---|---|---|---|
| One-step job analysis (`analyze_resume_and_job`, via `run_match_analysis`) | Redacted resume + posting → score, verdict, matching/missing skills. Strict validation (`validate_analysis`, `clean_analysis`) and claim checks (`analysis_checks`). Saved on the discovered job | `POST /discovered-jobs/{id}/reanalyze` ("Reanalyze" in job details); `POST /ai-match` (no page since 3E) | Off every page. Both endpoints `deprecated=True`, unchanged and still served. Saved results shown read-only as historical |
| Profile summary suggestion | Candidate text → one suggested summary | Profile, after confirm | Unchanged |
| Cover letter and resume suggestions | Application materials | Applications, after confirm | Unchanged |
| Form answers | Draft answers, sensitive questions left to the user | Applications, after confirm | Unchanged |
| Interview practice questions | Questions and suggested answers | Interview preparation, after confirm | Unchanged |
| Thank-you note | Note after an interview (no candidate material) | Interviews, after confirm | Unchanged |
| One-shot interview preparation | Older combined preparation | `POST /applications/{id}/interview-prep` (deprecated since 3B) | Unchanged |

**Shared pieces, reused by AI career insights rather than duplicated:**

- `_get_client`: the key stays on the server, and its absence is reported
  as `ai_service_not_configured`.
- `untrusted_data_message`: data kept apart from instructions.
- `private_values_for_ai`: the values to remove.
- `_parse_json_object` and a strict JSON schema.
- The consent-dialog pattern.
- The privacy matrix test.

There is no second architecture. Insights reuse these pieces and send
structured facts instead of resume text.

**Gaps found:**

1. Every AI call used the SDK's default retries, so one failed request
   could be paid for more than once. Insights now use `max_retries=0`;
   the other features are unchanged (left for 3G).
2. Timeouts were reported as 503. Insights now report 504; the others are
   unchanged.
3. `/ai-match` still served the old prompt without being marked: it is
   now `deprecated=True`.
4. The old analysis sent the redacted resume text, including evidence the
   user had excluded from matching (as its 3E dialog said). Insights never
   send excluded skills or ignored evidence.

---

## 1. Free local explanation (`services/job_explanation.py`)

`explain(match)` turns the engine's result into plain sentences:

- **Two dimensions, kept apart:**
  - "Skills and experience" (the engine label: Strong / Good alignment /
    Worth reviewing / Limited evidence / Not enough information).
  - "Your preferences" (no conflicts / N preference conflicts / filtered
    out). A preference conflict never changes the skills label.
- **Summary bullets** are written from the result itself:
  - "2 of 3 required qualifications are matched: Python (for Python or
    Java) and Flask (for Django or Flask) shown in your work, projects or
    studies."
  - "Docker has no evidence in your profile - that does not mean you lack
    it."
  - Career area.
  - Conflicts, and how far they moved the job ("ranked 2 steps lower than
    its qualifications alone would place it").
- **Counts are explained:** "3 required qualifications · 5 individual
  technologies mentioned (one of several options counts once)". This
  answers the 3E review point about "2 of 3" next to five technologies.
- **Wording:** no versions, scores or percentages. Rule versions are only
  under "Technical details".

`guidance(candidate, match, job)` → "Preparing for this job", also local:

- **Requirements to work on:** each required item without evidence, with
  "Preferred in this posting, not required - optional to learn" for
  preferred ones. Skills you excluded are left out (the 3E privacy point).
- **Your projects:** the projects or roles whose evidence covers a
  requirement, with the skills they show.
- **Make clear in your resume:** suggestions only. The resume is never
  changed by the app.
- **Interview preparation:** topics from the requirements and projects.
  - When the job was saved to Applications, topics already in that
    application's practice questions are marked "Already in your practice
    questions" (read-only).
  - Nothing is created automatically.
- **Next steps:** short and generic.
- No course links, certificates, prices or external resources are given.

---

## 2. Local trends (`services/job_trends.py`, `POST /job-trends`)

"What your saved jobs ask for": counts over jobs already saved on this
server. Scopes:

- the current list
- all discovered jobs
- jobs in Applications
- one career area

Shown: most requested required and preferred skills, career areas,
experience levels, work arrangements and employment types, and requirements
without evidence in your profile. Counts only: no market claims, no AI. The
drawer is lazy-loaded.

---

## 3. Flexible and strict preferences (Decision 2)

- Each of work arrangement, employment type and location has a mode:
  - **Prefer** (flexible, the default): a conflict moves the job one step
    down per conflict (policy D4, rules 3f.1).
  - **Only show these** (strict): a conflicting job leaves Recommended.
- Excluded keywords:
  - **Exclude** (the default, the same as before).
  - **Warn only.**
- Strict mode needs an explicit choice in Profile. Existing profiles were
  not changed (`preference_modes` is empty → defaults). Unknown details
  (for example a posting without a work arrangement) never filter a job.
- Filtered jobs are **never deleted**. Recommended shows "N saved jobs are
  filtered out … kept, not deleted", with two actions:
  - "View filtered-out jobs" (Other saved, filtered only)
  - "Change preferences"
- See `PHASE3E_RANKING_POLICY.md` (Phase 3F section) and
  `PHASE3F_EVALUATION.md` for the comparison behind D4.

---

## 4. Optional AI career insights

### Flow

1. Job details show "Optional AI career insights" with "Get AI career
   insights" and a "Uses AI credits" note. Nothing is sent on page load:
   the section loads lazily and reads only what is saved
   (`GET /discovered-jobs/{id}/career-insights`, free).
2. A confirmation dialog lists exactly **what is sent**, **what is never
   sent**, that it is one request, never retried, and that the request is
   not stored.
3. `POST /discovered-jobs/{id}/career-insights?confirm=true` makes **one**
   request (`max_retries=0`, 90 s timeout, `store=False`).
   - Without `confirm=true` it is refused.
   - A current saved insight is returned at no cost ("reused", 0 requests)
     unless `force=true`, which the page asks to confirm again
     ("Regenerate").
   - A second request for the same job while one is running is refused
     with 409 `insight_in_progress`, so a double click cannot pay twice.
4. The server checks every item against the request (see §5). Items it
   cannot check are left out and listed ("Left out: N suggestions that
   could not be checked against your information").
5. Only the checked content is saved, together with fingerprints of the
   candidate facts and of the job, the insight rules version, the matching
   rules version, the model name and the time.

### Seven sections

1. Role overview
2. Why your background may fit
3. Relevant skills and experience
4. Requirements to review
5. Resume emphasis suggestions
6. Interview preparation topics
7. Suggested next steps

Candidate-specific items (sections 2, 3 and 5) must cite candidate facts.
The page shows those facts itself under "From your profile", and the
posting requirement under "Posting".

### What the request contains (structured, request-scoped ids)

| Id | Content | Limit |
|---|---|---|
| R | Requirement text + this app's result for it (matched / not shown / …) | 20 |
| S | Skill name + how it is supported (shown in projects or work / studied / listed only) | 15 |
| P | Project: kind + skills it shows (no name, no description) | 6 |
| W | Role: kind + skills it shows (no employer, title or dates) | 6 |
| E | Education: level, field, status (no school, no dates) | 3 |

The job's title, company and description are included. Contact lines and
visa, eligibility and salary sentences are removed from the description,
which is cut at 6,000 characters. Ids exist only for this request.

### States

| State | Meaning |
|---|---|
| none | Nothing saved; the button is offered |
| pending | Request in progress (page only) |
| available | Saved and current |
| outdated | Saved, but the profile, the job description, the matching rules or the insight rules changed since. It is shown with the reason, kept until regenerated or removed |
| unavailable | No AI configured, profile empty, or description too short; the reason is shown |

Errors:

- No AI key → `ai_service_not_configured`.
- Provider out of credits (`insufficient_quota`) → `ai_credits_exhausted`. This mapping applies to every AI feature.
- Timeout → 504 `ai_service_timeout`.
- Unusable answer → `ai_response_unusable`.
- Nothing checkable → `ai_claims_unverified`.

None of them saves anything or replaces an earlier insight.

Removing: per job (`DELETE /discovered-jobs/{id}/career-insights`), all
(`DELETE /career-insights?confirm=true`), and automatically with the job
(ON DELETE CASCADE) or when the resume is removed.

---

## 5. Server checks on AI text (`career_insights.validate`)

Each item is dropped, with a listed reason, when it:

- **refers to information that was not sent:**
  - an id not in the request
  - a claim about the candidate without a cited fact
  - a cited fact that does not show the claimed skill
  - a skill not in the cited evidence
- **disagrees with the comparison:**
  - contradicts this app's per-requirement result
  - says the posting asks for something it does not mention
- **overstates:**
  - "expert" or "extensive" without support
  - promises or estimates an outcome
  - uses a percentage, score or rating
- **is unsafe text:**
  - comments on visa, work authorization or eligibility
  - contains contact details, a private value, a link or markup
  - echoes instructions found in the data
  - names a project, employer or school not in the data
- **is badly formed:** empty, too long (400 characters; 800 for the
  overview), or a duplicate.

A malformed answer as a whole is rejected and nothing is saved.

These checks **reduce** what unsupported text can reach the page. They do
not guarantee correctness: see `PHASE3F_EVALUATION.md` (100% on templated
mocked cases, 12 of 14 on free-phrasing probes, 2 soft-praise misses).

---

## 6. Decision 3: the old one-step AI analysis

- The old flow (`POST /discovered-jobs/{id}/reanalyze` and `POST /ai-match`:
  AI scoring of one job) is **removed from every page**. The "Reanalyze" buttons and notices
  are gone.
- Both endpoints are marked `deprecated=True` in the API and **still work
  unchanged**. Its consumers and any migration are to be checked before
  it is removed (not in 3F).
- **Saved AI analyses are kept and shown read-only:**
  - job details: "Earlier AI analysis (historical)", collapsed
  - Top jobs: "Outdated AI analysis - kept for reference"
  - Applications: "Optional AI career insights" / "Earlier AI analysis
    (historical)"
- The Applications drawer section was renamed "AI analysis" → "Job match".
- The six AI writing features (summaries, cover letters, etc.) are
  unchanged.
- **Known gap:** they still use the SDK's default retries, and their
  timeouts are not mapped to 504. Only insights have `max_retries=0` and
  the 504 mapping.

---

## 7. UI changes from the Phase 3E visual review (addendum)

| # | Point | Done |
|---|---|---|
| 1 | Tab overflow | Discover tabs scroll with arrows beside the row (never over a tab); the active tab is scrolled into view; arrows re-measure on resize and font load. Phone job details: section nav in a 2 × 2 grid, always fully visible |
| 2 | Contradictory text | Summary written from the result; ranking note hidden when it repeats the summary; "No evidence … does not mean you lack it" |
| 3 | Requirement counts | "N required qualifications · M individual technologies (one of several options counts once)" |
| 4 | Excluded-skill privacy | Excluded skills are never suggested or shown in guidance, and never sent to AI |
| 5 | Mobile | Phone section nav (Overview / Match details / Job description / AI insights), each section with its own scroll position; evidence collapsed with "Expand all evidence"; sticky actions with an opaque background |
| 6 | Compact preferences | "Your preferences: 5 aligned, 2 conflicts", conflicts listed first, "View all preferences" |
| 7 | Two dimensions | Skills and experience vs. Your preferences, side by side |
| 8 | Plain language | Versions only under Technical details |
| 9 | Fewer badges | Job rows: one label, "N of M required skills matched", up to 3 technologies, and one conflict or filter line |
| 10 | Sticky actions | Desktop: bar at the top of the details pane (`top: 0`); phone: bottom bar above the navigation, not covering content |
| 11 | Keep the design | Same tokens, components and layout |
| 12 | Tests and screenshots | `phase3f.test.js` + updated 3B/3E tests; before/after gallery |
