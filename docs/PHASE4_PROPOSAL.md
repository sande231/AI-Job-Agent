# Phase 4 proposal: advanced job discovery

**Status (2026-12-22):**

| Step | State |
|---|---|
| 4A | **Implemented and approved**; pushed to `origin/phase2-ui-redesign` with 4B. See `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`, `docs/PROVIDER_INTEGRATION_GUIDE.md` and `docs/PHASE4_FUTURE_PROVIDERS.md`. |
| 4B | **Implemented and accepted** (2026-12-20), pushed (`c6ae6de`). Held-out precision 0.992, recall 0.760: the recall target of 0.85 was not met; automatic grouping stays enabled by the owner's decision. Merging only groups postings, never hides or deletes them. Decisions: `docs/PHASE4B_DUPLICATE_DETECTION.md`, section 14. |
| 4C | **Implemented and accepted** (2026-12-21) with the 4C.1 corrections, pushed (`c3bc26c`): freshness from the source's stated dates, availability (closed only on explicit evidence; "may be closed" only after repeated complete searches), per-source stated salary. See `docs/PHASE4C_FRESHNESS_AND_SALARY.md`. A link check was not built: nothing visits job links. |
| 4D | **Accepted with corrections** (2026-12-22): facts about each source with units and no score, hide and restore a source (display only, nothing deleted, applications never hidden), a compact list for Discover, narrow-card layout, one shared "today", a versioned salary evaluation. See `docs/PHASE4D_SOURCE_RELIABILITY.md`. |
| 4D.1 | **Accepted and pushed** (2026-12-22, `origin/phase2-ui-redesign` at `2a64a9c`): the corrections. A salary reader that tells this job's pay from supplementary compensation and from other jobs' pay (the four 4D false claims gone), stated formats read as written, "Link availability: Not checked", drawers that survive a failed load, and the 320 px sort fix. Owner decisions: compact-1 is the default list (full-1 kept); source visibility stays separate from searching; pagination, pruning and caching stay in 4F; push only if every criterion passes. See `docs/PHASE4D1_SALARY_AND_RESILIENCE.md`. |
| 4D.2 | **Accepted subject to one correction (4D.2.1)** (2026-12-23; local commits, not pushed): experience-level and years attribution. Whose level and whose years a sentence states, the title before the description, required and preferred years apart, conflicts recorded. Matching rules 4d2.1, with the ranking engine unchanged; every ranking change measured. Held-out (run once): level accuracy 0.972, required years precision 0.985 and recall 1.0, 0 false seniority, 1 invented requirement (target 0, missed). See `docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md`. |
| 4D.2.1 | **Implemented, not pushed: held-out acceptance missed** (2026-12-23): degree-or-experience alternatives read, matched (either path, counted once; a gap only when every path is clearly not met) and shown ("Degree in IT or 3 years of comparable experience."); student positions said as such. Dev and regression 1.0, applicants 60/60 on dev and held-out with 0 unsupported claims; held-out postings 0.56 clear-alternative accuracy (target 0.95) and 14 invented years, so the authorized push was stopped. The owner's nine decisions are recorded. See `docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`. |
| 4D.2.2 | **Implemented, not pushed: held-out acceptance missed** (2026-12-24): rules 4d21.2, a compositional qualification reader (nested A AND (B OR C), substitution, conditions, questions, lists, conservative fallback), one "Education or experience" explanation, M1. Dev, regression and the exposed 4D.2.1 set 1.0; fresh held-out: clear alternatives 0.95 (target met), but required-years precision 0.882, 2 preferred made mandatory, 4 invented years and 3 unsupported e2e claims (targets missed); documented and stopped. See `docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md`. |
| 4D.2.3 | **Implemented, not pushed: held-out and performance targets partly missed** (2026-12-24): rules 4d21.3 (years required only with positive evidence, other people's years, parenthetical and hedged alternatives, named fields M6, comparable occupation M7, completed degree shown, the same rows in the AI insight input), and performance with identical output. Dev targets met; fresh held-out: invented years 18 -> 2, false gaps 41 -> 8, preferred made mandatory 9 -> 0 (met), but clear alternatives 0.936, required-years precision 0.923, 5 unsupported claims. Reader +33%, matching +34%, dashboard +6% against 4D.2.1. See `docs/PHASE4D23_QUALIFICATION_FINALIZATION.md`. |
| 4E-4F | **Not started.** Each step needs the owner's approval first. |

The scope, the sources and every outside connection still need approval.

Phase 3 closure decisions, still in force:
- unknown experience stays unknown;
- the historical evaluation labels stay frozen;
- the retired endpoints keep returning 410;
- paid AI evaluation is not approved.

## 1. Where discovery stood after Phase 3

(Phase 4A has since moved Adzuna and the sample jobs behind a provider
interface, added request budgets, partial results and safe handling of
malformed answers. The points below on duplicates, freshness and scale
still hold.)

- **One live source.** The Adzuna search API (`services/job_discovery_service.py`) is
  called only when the person starts a search, with their own keys. Up to
  `MAX_SEARCHES` keyword searches run per discovery, plus a built-in set of
  sample internships for trying the app without keys.
- **Duplicates within one discovery run** are removed by a normalized URL
  (query and fragment dropped, lower case) and a title/company/location
  identity (`job_identity`). Before a job is saved, the app checks whether
  the same title, company and location are already saved
  (`discovered_job_exists`); the database has no unique constraint on the
  URL.
- **Freshness** is whatever the source reports (`search_details.created`).
  Nothing checks later whether a saved posting is still open.
- **Matching and ranking** (Phase 3) are local and need no AI: requirement
  extraction, evidence-based matching, D4 ranking and flexible or strict
  preferences.
- **Scale.** The Discover list at 5,000 jobs is a 16 MB payload and takes
  about 1 s warm, with no pagination (Phase 3G.1 measurement).

## 2. Goals

1. **Multiple authorized sources.** Only official APIs or feeds whose
   terms allow this use, each turned on by the person with their own
   credentials. No scraping of sites that forbid it. No logging in as the
   person anywhere.
2. **Duplicate detection across sources.** The same posting from two
   sources, or reposted with a new URL, is shown once, with every source
   listed.
3. **Freshness.** How old a posting is, when it was last seen, and a
   cautious "may be closed" state. Never a claim that a job is open.
4. **Source reliability.** A per-source record of what was observed:
   missing descriptions, broken links, reposting, and the warning signs
   already checked locally (Phase 3B posting checks). Shown as facts, not
   as a trust score.
5. **Search improvements.** Searches built from the person's career areas
   and evidence (not only keywords), saved searches, and a paged Discover
   list.

## 3. Proposed steps (each with its own tests and review)

| Step | What | Notes |
|---|---|---|
| 4A | **Source adapter interface** and a fake source for tests; Adzuna moved behind it unchanged | **Done.** No new outside connection. Frozen fixtures of source responses |
| 4B | **Duplicate detection**: normalized URL, canonical company names, title normalization, description similarity (local shingles / MinHash), and a frozen hand-labelled duplicate set with a written decision rule | Measured precision and recall of "same posting"; merging never deletes a saved job or a person's notes or status |
| 4C | **Freshness**: first seen, last seen, the source's own date, "may be closed" after N days unseen or a link check the person starts | No background crawling without consent; a link check is one request per posting, on request |
| 4D | **Source reliability facts**: per-source counts of incomplete postings, broken links, reposts and posting-check warnings | **Done** (accepted with the 4D.1 corrections). Facts with counts and units, no opaque score; the person can hide a source. No link is visited, so link availability is "Not checked" (a link check was not built) |
| 4E | **Additional sources**, one at a time, each with its terms reviewed and approved by the user first: for example official job-board APIs or employers' public applicant-tracking feeds that permit it | Each source is off until the person adds its credentials or turns it on |
| 4F | **Search and scale**: searches from career areas and evidence, saved searches, a paged Discover list (server-side order and filters), and a 5,000-job budget | The ranking order (D4) is unchanged unless a frozen evaluation shows otherwise |

## 4. Rules carried over from Phase 3

- Synthetic data and fake sources in every test; outbound network blocked
  in tests.
- No automatic outside requests on page load. Every search or link check
  is started by the person.
- No AI call is needed for discovery, duplicates, freshness or
  reliability.
- The user's statuses, notes and documents are never changed by a merge or
  a source change.
- The evaluation is frozen before rules are written, judged on development
  data, and given one held-out run. The same-author caveat is stated.
- Never present a freshness or reliability fact as a guarantee. Never
  infer eligibility or personal circumstances.

## 5. Decisions needed before Phase 4

1. Which sources, if any beyond Adzuna, and who reviews their terms.
2. Whether a person-started link check (one request per posting) is
   acceptable.
3. Whether duplicate merging may hide a posting by default, or only group
   it.
4. The scale target (for example 5,000 or 20,000 saved jobs) and the
   acceptable response time.
5. ~~Whether the Phase 3G.2 open items come first~~: decided at the
   Phase 3 closure. Unknown experience stays unknown (RC15/HC08 remain
   known limitations), and the 410 stubs stay. Career areas from titles
   only remains a known limitation.

## 6. Out of scope for Phase 4 (unless asked)

- Submitting applications, contacting employers or recruiters, or sending
  email.
- Scraping sites whose terms forbid it, or using the person's accounts on
  job sites.
- Paid AI evaluation (a separate, approved plan:
  `docs/PHASE3G1_REAL_MODEL_PLAN.md`).
