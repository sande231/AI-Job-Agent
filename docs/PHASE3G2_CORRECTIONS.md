# Phase 3G.2: final matching corrections

A small corrective phase after the Phase 3G.1 review. Synthetic data,
temporary databases and mocked AI only. Figures are in
`PHASE3G2_EVALUATION.md`.

## 1. Safety

- A backup came first:
  `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261219-142729.before-phase3g2.bundle`.
  - Mode 600; `git bundle verify` exits 0.
  - Heads: main `55ef9ab`, phase2-ui-redesign `d7905e5`, safety-fixes
    `164a787`.
- The real database's fingerprint (`ef8938cc34fe9533`) was checked before
  and after; it was never opened.
- Local commits only: nothing was pushed, merged or rewritten.

## 2. Decisions kept as given

- The new matching engine is preserved, and D4 stays the ranking default
  with its keys unchanged.
- The proposed SEO heading patch, which failed the frozen rule, was not
  applied (`docs/proposed/phase3g1_bullet_seo_heading_fix.patch` stays a
  proposal).
- No paid or real-model evaluation was run.
- The three retired endpoints still answer 410 (section 8).
- The UI design is unchanged: no change to navigation, dashboard, sidebar,
  job cards or layout. Only the text and notices named in section 7
  changed.

## 3. Scheduling (matching rules 3g.3)

`services/skill_catalog.py`. "Scheduled"/"Scheduling" in a work bullet
counts as the skill only when someone arranges other people's time:
interviews, meetings, appointments, shifts, sessions, calendars. It does
not count for:
- automated software scheduling (cron, scripts, backups, reports, posts,
  refreshes, jobs of a system);
- project scheduling (milestones, timelines, deliverables), which is
  treated as ambiguous;
- one's own interviews;
- attending a scheduled event.

A list item ("- Scheduling") and a skills line still count. New aliases:
"Interview scheduling" and "Appointment scheduling" (Scheduling);
"Workforce scheduling" and "Shift scheduling" (Staff Scheduling). The
diagnosis of the 13 HC20 matches is in `PHASE3G2_EVALUATION.md` 5.1:
legitimate recruiting duty, with the frozen label left unchanged.

## 4. Experience accuracy

`services/job_matching.py`:
- `_years_scope` reads what the posting's years are of, from its own
  words. The result is general ("of professional / work experience"),
  an area ("in information security"), or neither (a bare "experience",
  or years of a named skill: the job's own areas are used).
- Roles are split into four groups:
  - same area (verified);
  - no clear area;
  - related area (`career_areas.RELATED`);
  - other.
- **Related-area work is transferable, never verified.** It reads: "Your
  Help Desk Technician role (...) is in a related area. This app does not
  count it as verified Cybersecurity experience - whether it counts is the
  employer's call."
- Years of a named skill are never worked out from how long a job lasted.
  They are dropped only when the posting's years are of an area and
  same-area roles verify them.
- **Strong needs experience that needs no confirmation.** A posting whose
  years are met only by transferable work is at most "Good alignment".
- No duration is invented. The posting's years and the role's own dates
  are shown with "needs confirmation".

## 5. Incomplete profiles

- A profile is **thin** when it has no work history, no projects and at
  most two skills (`THIN_MAX_SKILLS`). HC23's main cause was an alias gap:
  the saved skill "Microsoft Excel" never matched "Excel". Fixed, with
  "MS Excel", "Microsoft Power BI" and "Microsoft Azure" as well.
- For a thin profile:
  - skills it does not show are **unknown, not missing**: they do not lower
    its place in the list;
  - in its own career area it is labelled "Worth reviewing" and never
    "Strong";
  - years asked for with no work history saved are "unknown", not
    "below".
- `profile_hints` lists what would improve the recommendation:
  - "Add the ones you have to your skills or resume: Scheduling, Vendor
    management and Project coordination. None is assumed missing.";
  - a project, course or role;
  - a career area;
  - work history when years are asked for.

### Wording fixes found in the screenshots

Found in the before/after screenshots and fixed (wording only; every
evaluation reproduces exactly):
- time in a role whose kind of work is unclear is named as such ("no role
  in this area was verified; roles whose kind of work is unclear add up
  to ..."), never as time "in this area" (`3429e51`);
- a single unshown skill is named in the singular (`e070666`).

## 6. Output-token limits (AI features)

`services/ai_service.py`: `AI_MAX_OUTPUT_TOKENS`, sent as
`max_output_tokens` on every Responses API request. That is the installed
SDK's parameter (openai 3.0.0), and the tests check it in the serialized
request body.

| Feature | Cap | Visible answer | Why this cap |
|---|---|---|---|
| Cover letter + resume tips (`application_materials`) | 8,000 | one-page letter and a few tips as JSON, about 600-1,000 tokens | the longest writing answer; room for reasoning tokens |
| Form answers (`form_answers`) | 8,000 | several short answers as JSON, about 800-1,500 tokens | as many answers as the form has |
| Practice questions (`interview_questions`) | 6,000 | a list of questions with hints, about 500-1,000 tokens | |
| Career insights (`career_insights`) | 6,000 | schema-bound sections, usually 2,000-4,000 characters (about 500-1,000 tokens) | the server rejects answers over 24,000 characters anyway |
| Thank-you note (`thank_you_note`) | 3,000 | one short note, about 200-300 tokens | |
| Profile summary (`profile_summary`) | 3,000 | two to four sentences | |
| One-step analysis (`match_analysis`) | 6,000 | retired endpoint; the frozen Phase 3A baseline only | |

- **Reasoning tokens.** For a reasoning model such as `gpt-5`, the cap
  counts reasoning tokens as well as the visible answer. That is why each
  cap is several times the expected answer. How many reasoning tokens a
  real answer uses is not known until measured, which needs an approved
  paid run.
- **Configuration.** The caps can be changed on the server only, with
  `AI_MAX_OUTPUT_TOKENS_<FEATURE>` (for example
  `AI_MAX_OUTPUT_TOKENS_CAREER_INSIGHTS=4000`), within 512-32,000. A value
  that is not a whole number, or is out of range, keeps the default and is
  logged.
- **An answer that did not finish** is never used, saves nothing and is
  never retried:
  - `status: incomplete` with reason `max_output_tokens` → 502
    `ai_output_limit` ("...reached this feature's output limit and was cut
    off...");
  - any other early stop, or `failed` / `cancelled` → 502
    `ai_response_incomplete`;
  - a "completed" answer whose JSON is cut off halfway is unusable, as
    before.
  - Each message says the provider may still count the request.
- Unchanged and tested next to the caps:
  - the confirmation and consent keys;
  - the privacy preparation;
  - duplicate-request protection;
  - `max_retries=0`;
  - the per-feature time limits.

## 7. Screenshot corrections

- **A. Supported skills next to unresolved experience.**
  - The guidance no longer says every requirement is shown when the years
    need confirmation. `guidance.requirements_status` gives one of:
    - `all_shown`: "Every required skill the posting names is shown in
      your work, projects or studies.";
    - `experience_to_confirm`: "Your required technical skills are
      supported. The employer may still need to confirm whether your
      previous experience meets the requirement.";
    - `experience_gap`;
    - `skills_to_work_on`.
  - With experience open, the first next step is "Be ready to explain how
    your earlier work meets the years of experience the posting asks for."
  - The same rule applies in the job explanation (the technical label: no
    Strong while experience needs confirmation).
  - AI insight statements about you were already app-written templates
    (Phase 3G); they cite facts and never claim years.
- **B. Unknowns in kinds.** `unknown_groups` has three kinds:
  - "Not stated in the posting";
  - "Unable to verify";
  - "Experience needs confirmation".

  The experience group is not repeated when the experience row already
  shows it. An older backend's single list is shown as "Unable to verify".
- **C. One warning for changed material.** One notice
  (`materialWarningText`) for a cover letter or document. It says what
  changed, then the left-out skill it names: "It names Splunk - a skill
  you have since left out of matching. Review or remove it before using
  it. Your edits and earlier versions are kept; nothing was changed
  automatically." The state chips and version history are unchanged.
- **D. AI insights.**
  - Required items carry a solid "Required" tag; optional (preferred)
    items carry a dashed "Optional" tag.
  - "learning opportunity" appears only where a requirement is not shown.
  - A next step that only repeats a requirement's learning advice ("Review
    the basics of Docker") is not shown twice. It is counted in
    `repeated_count`, not as a rejection.

## 8. Retired endpoints: remaining compatibility risk

- These answer **410 Gone**, read nothing, send nothing to the AI, and name
  their replacement:
  - `POST /discovered-jobs/{id}/reanalyze`;
  - `POST /ai-match`;
  - the one-step `POST /applications/{id}/interview-prep`.
- **External callers have not been ruled out.** This app's own frontend
  no longer calls them (tested), and no outside user is known. But the
  repository cannot show what other scripts, bookmarks or local tools
  someone may have written. Such a caller now gets an error instead of a
  result.
- What reduces the risk: the response is explicit (code
  `endpoint_retired`, header `Deprecation: true`, the replacement named),
  and nothing is charged.
- What would remove it: checking the server's access logs over a period
  before deleting the routes for good. That is not done here, and the
  routes stay as 410 stubs.

## 9. Assertions changed (none removed)

Each is marked "Phase 3G.2 (changed assertion)" in the code:

| Test | Was | Now | Why |
|---|---|---|---|
| `test_phase3g_ranking.py::test_fc09_...` | technical label `strong` | `good`, and `experience_needs_confirmation` is true | years met only by transferable work need the employer's confirmation (7A) |
| `test_career_insights.py::test_facts_are_assembled_locally...` | accepted count 7 | 6, `repeated_count` 1, no next steps | the Docker next step repeats the review item (7D) |
| `test_phase3g_ranking.py`, `test_job_analysis.py`, `test_populated_migrations.py` | rules `3g.2` | `3g.3` | the new matching rules |
| `phase3f.test.js` | "Matching rules 3g.2" | "3g.3" | the new matching rules |
| `phase3g1.test.js` (cover letter and documents source check) | `leftOutSkillsText(...)` | `materialWarningText(reasons, skills)` | one combined warning (7C) |
| `phase3g1.test.js` (insights source check) | the text in `CareerInsights.jsx` | the text in `careerInsights.js`, plus `item.kind.text` in the component | the kind is worked out per item (7D) |

Also regenerated from the backend's real responses (`UPDATE_FIXTURES=1`,
the existing procedure):
- `matching_3e.json`;
- `display_3g.json`;
- `insights_3f.json`.

Reproductions:
- The results made with rules 3g.2 are kept unchanged as
  `*_rules_3g2.json` (hash-pinned).
- The files without the suffix were rewritten with rules 3g.3:
  `phase3e_dev`, `phase3e_set3a`, `phase3f_dev`, `phase3g_dev`,
  `phase3g1_dev`.
- No first-run or decision file was rewritten.
- The claim and insight reproductions are unchanged.

## 10. Timing

Measured with the Phase 3G.1 benchmark: a copy that expects rules 3g.3 and
writes its output outside the repository, so the committed 3G.1 result is
unchanged. Synthetic data, one machine. 3G.1 figures are in brackets.

| Jobs | Discover list cold | List warm | Dashboard | Job details | Trends |
|---|---|---|---|---|---|
| 1,000 | 671 ms (647) | 183 ms (181) | 14 ms (14) | 14 ms (15) | 30 ms (29) |
| 5,000 | 3.36 s | 0.95 s (0.94) | 64 ms (68) | 62 ms (64) | 146 ms (145) |

All within run-to-run noise.

## 11. Known limitations after Phase 3G.2

- **Career areas from job titles only.** A front-desk role at a clinic is
  "administrative", not "healthcare administration" (RC11/RJ40: a
  cautious miss, not a wrong claim).
- **Thin profiles and years.** With no work history, postings asking for
  years are no longer pushed down. On held-out, RC15 fell by 0.232; on
  Phase 3G.1 dev, HC08's MRR fell from 1.000 to 0.361.
- **Project scheduling** is treated as ambiguous and not credited.
- **Months are counted inclusively**, which can differ by one from a hand
  count (RC01/RJ29).
- **Output caps** are reasoned estimates. Real reasoning-token use is
  unmeasured.
