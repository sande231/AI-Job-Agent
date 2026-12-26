# Testing

## Commands

```bash
# Backend (from backend/, with the venv active)
python -m pytest -q

# Frontend (from frontend/)
npm test          # node --test, no browser needed
npm run lint      # oxlint
npm run build     # also catches import and syntax errors
```

Results at the end of Phase 4A (2026-12-20): backend 2065 passed and 0
xfailed; frontend 514 passed; lint has no warnings; the build succeeds
with no size warning. All 11 Phase 3 evaluations reproduce exactly. (End
of Phase 3G.2: 1963 passed, 505 passed. End of Phase 3G.1: 1854 passed, 498 passed. End of Phase 3G: 1713 passed and 0
xfailed; frontend 487 passed; lint has no warnings; the build succeeds
with no size warning. (End of Phase 3F: 1564 passed, 475 passed. End of Phase 3E: 1495 passed, 459 passed. End of Phase 3D: 1414 passed, 444 passed. End of Phase 3C.1: 1320 passed, 428 passed. End of Phase 3C: 1159 passed, 417 passed. End of Phase 3B: 1032 passed, 406 passed. End of Phase 3A: 875 passed and 8 xfailed, 390 passed.
End of Phase 2G.1: 866 passed, 390 passed.)

Phase 3A added `backend/test_matching_baseline.py` and the offline
evaluation in `backend/evaluation/` (see
[PHASE3_MATCHING_BASELINE.md](PHASE3_MATCHING_BASELINE.md)):

```bash
cd backend
venv/bin/python -m evaluation.run_baseline --check   # "baseline unchanged"
```

In Phase 3A, 8 known gaps were written as strict xfail tests. Phase 3B
fixed all eight and made them normal tests, so none remain. A future
known gap should use the same pattern: `xfail(strict=True)`, with the
behaviour we want as the assertion.

Phase 3B added:

- `backend/test_phase3b_reliability.py`:
  - score policy boundaries;
  - strict reply validation;
  - evidence checks;
  - injection flags;
  - not-enough-information postings;
  - removal of personal assumptions and quoting of eligibility statements;
  - stale analyses and the recommendation status (user statuses and notes
    kept);
  - the analysis version;
  - Dashboard agreement;
  - concurrent reanalysis (409);
  - the legacy endpoints.
- `frontend/src/phase3b.test.js`:
  - the analysis states on screen;
  - the "Other saved" tab;
  - the unverified and related claims;
  - quoted eligibility;
  - the outdated marker on the Dashboard;
  - current-first sorting;
  - the mobile notice when a job moves.
- The evaluation writes `results/phase3b_results.json`. The Phase 3A
  `baseline_results.json` is frozen, and its hash is pinned in a test.

The browser screenshots for Phase 3B used a separate seeded backend (a
temporary database, a fake AI with scripted answers per job, and outbound
connections blocked). They are kept outside the repository, in
`~/AI-Job-Agent-review/phase3b-screenshots-2026-12-17/`, which has its own
README.

Phase 3C.1 added:

- `backend/test_skill_catalog_phase3c1.py`: catalog counts, categories,
  directional relationships, longest match, versions and the ambiguous
  pairs (Java/JavaScript, Go the verb, R&D, Rust Belt, "excel at"...).
- `backend/test_job_understanding.py`: the posting reader. It covers
  classes, groups, experience, education, employment, location, pay,
  eligibility, conflicts and exact evidence. It also checks that lists
  never run the reader and that opening a job makes no AI call.
- `backend/test_phase3c1_evaluation.py`: the 3C.1 data files and the
  recorded runs are hash-pinned, and the results file is reproduced
  exactly.
- `frontend/src/phase3c1.test.js`: the fuller "What the posting asks for".
  Its input is the backend's real output for a synthetic posting
  (`src/testing/fixtures/requirements_3c1.json`).
- `evaluation/phase3c1.py` and `evaluation/benchmark_phase3c1.py`; see
  `backend/evaluation/README.md`.
- Screenshots: `~/AI-Job-Agent-review/phase3c1-screenshots-2026-12-17/`
  (temporary backend, fake AI, outbound connections blocked).

Phase 3D added:

- `backend/test_resume_understanding.py` (57): dates and durations with an
  injected reference month, headings, records, experience kinds, own
  versus team work, evidence that is not credited, stuffing, education
  and certification statuses, exact quotes at their offsets, two-column
  and multi-page PDFs, scanned and broken PDFs, and the rules added after
  the first held-out run.
- `backend/test_candidate_evidence.py` (23): the evidence view and its
  endpoints, review choices, adding records (never replacing the user's
  records, never twice), first upload and re-upload, one reading per
  upload and per view, and no resume text in logs. It also checks that
  the frontend fixture `frontend/src/testing/fixtures/evidence_3d.json`
  is the backend's real response. After an intended change, regenerate
  it with:

  ```bash
  UPDATE_FIXTURES=1 JOB_AGENT_TESTING=1 venv/bin/python -m pytest -q test_candidate_evidence.py
  ```
- `backend/test_phase3d_evaluation.py` (12): the held-out files and the
  first-run results are hash-pinned; the headline figures and the
  ranking experiment are asserted.
- `test_populated_migrations.py` covers schema 09, and every schema opens
  `/profile/evidence`. `test_ai_privacy_matrix.py` opens
  `/profile/evidence` and checks that no AI request is made.
- `frontend/src/phase3d.test.js` (16): the Resume understanding section,
  its helpers, the lazy loading and the import review details.
- Evaluations (from `backend/`, with `JOB_AGENT_TESTING=1`):

  ```bash
  venv/bin/python -m evaluation.phase3d current            # rewrites results/phase3d_current.json (compare with git diff)
  venv/bin/python -m evaluation.phase3d_ranking --check    # "phase3d ranking reproduced exactly"
  venv/bin/python -m evaluation.phase3c1 --check           # "unchanged"
  venv/bin/python -m evaluation.benchmark_phase3d          # timings vary by machine
  ```

Screenshots for Phase 3D:

- Folder: `~/AI-Job-Agent-review/phase3d-screenshots-2026-12-17-2137/`
  (outside the repository). It has `gallery.html`, `top10/`, `shots/`
  and the harness.
- Setup: temporary databases, a fake AI that only records, and outbound
  connections blocked.

Phase 3G.2 added:

- `backend/test_phase3g2_matching.py` (53): the senses of scheduling
  (positive, negative and ambiguous lines; other skills on a negative line
  still count), vendor aliases ("Microsoft Excel"), what stated years are of
  (general / area / named skill), related-area work transferable and never
  verified (IT support vs security, marketing with Excel vs data analysis,
  teaching vs software engineering, office administration vs accounting
  and healthcare administration), coursework never a certification, thin
  profiles (review label, unshown skills not missing, years unknown not
  below, hints), unknowns in kinds, the guidance sentence, and an AI next
  step that repeats a requirement's learning advice.
- `backend/test_phase3g2_ai_limits.py` (48): the installed SDK on a mock
  transport - `max_output_tokens` in every feature's serialized request,
  server-only configuration within a range, and truncated
  (`max_output_tokens`), filtered, failed and half-JSON answers: never
  used, nothing saved, never retried; an earlier insight kept.
- `backend/test_phase3g2_evaluation.py` (now 8): the frozen data, the
  decision, the attempts and the held-out run hash-pinned; the dev results
  reproduced; results made with rules 3g.2 kept as `*_rules_3g2.json`.
- `frontend/src/phase3g2.test.js` (6) and one test in `phase3g1.test.js`:
  the guidance sentence, unknown groups (with the fallback for an older
  backend), the one combined material warning, required/optional AI items,
  profile hints, and the output-limit error text.
- Changed assertions (each marked "Phase 3G.2 (changed assertion)" in the
  code; nothing was removed):
  - FC09's technical label `strong` -> `good`;
  - the insight's accepted count 7 -> 6 (the repeated Docker step);
  - the rules version `3g.2` -> `3g.3`, in three files;
  - three frontend source checks now look for `materialWarningText` and
    `item.kind.text`.
- Browser checks: `~/AI-Job-Agent-review/phase3g2-screenshots-2026-12-19-1504/`.

Phase 3G.1 added:

- `backend/test_phase3g1_privacy.py` (56): one privacy preparation for
  every AI feature on the serialized request (left-out skills with their
  aliases, ignored evidence per sentence, whole-phrase unknown skills,
  nothing sent when it cannot be verified), previews that cost nothing,
  consent keys (400 without, 409 after a change), late answers not saved,
  timeouts never called free, saved AI text flagged after a privacy change,
  and the retired endpoints.
- `backend/test_ai_privacy_matrix.py` (now 38): the retired features send
  nothing; writing features apply exclusions.
- `backend/test_phase3g1_matching.py` (88): catalogue skills without
  ordinary-word matches, credentials never from coursework (4 credentials x
  5 wordings), tool relations as hints, career areas and inference
  confidence, transferable alignment, years from unrelated roles,
  "Experience needs confirmation".
- `backend/test_phase3g1_insights.py` (16): insight checks 3g.2 (hiring
  promises, certifications, adoption, awards, presumed use) and the
  required-first order.
- `backend/test_phase3g1_evaluation.py` (9): the frozen data, probes and
  decision rule hash-pinned; the dev comparison and the claim probes
  reproduced exactly; results made with rules 3g.1 kept unchanged.
- `frontend/src/phase3g1.test.js` (11): the consent key on the request,
  the one preview-driven dialog for every AI writing feature (short, counts
  what was taken out, never names it), saved AI content after privacy
  changes, the scope text, "Experience needs confirmation", insight order,
  shorter preference notes, the mobile changes and material state chips.
- The removed and replaced tests of the retired endpoints are listed in
  `docs/proposed/phase3g1_tests_removed_and_added.txt`.
- Browser checks: `~/AI-Job-Agent-review/phase3g1-screenshots-2026-12-19-1118/`
  (README there).

Phase 3G added:

- `backend/test_phase3g_ai_spending.py`: every AI feature with the
  installed SDK through a mock HTTP transport:
  - no sends on cancel or cache reuse;
  - one send per confirmed action on timeout, 429, quota, 5xx, a
    malformed reply, a double click and concurrent duplicates;
  - timeouts are 504 and say billing may be unknown;
  - `confirm=true` is required, and the insights consent key is checked;
  - late replies are not saved after a removal or change.
- `backend/test_phase3g_payload.py`: the serialized HTTP body of each
  feature, with synthetic markers in free text and structured fields. It
  also checks logs, errors, stored output and deletion (file bytes, with
  `secure_delete`). Documented limit: exclusions apply to insights only.
- `backend/test_phase3g_display.py`: the Northwind example through the API
  (2 of 3 through Python and Flask; 3 required, 5 technologies,
  2 preferred). It also covers any-of, at-least-N, aliases and duplicates,
  preferred labels, the experience sentence, the ranking note, trends, and
  the Northwind insight. It regenerates `display_3g.json`.
- `backend/test_phase3g_evaluation.py`: hash pins of the 3G ranking set,
  the selection rule and both claim-probe sets.
- `backend/test_phase3g_ranking.py`:
  - transferable experience (FC09), with ignored, excluded, listed-only
    and named-skill cases;
  - the eight catalog skills in and out of a skill context;
  - the 3G comparison reproduced;
  - the decision and the first held-out run pinned and never rewritten;
  - the rules 3f.1 results kept.
- `frontend/src/phase3g.test.js`: matched skills on cards, qualification
  counts, guidance names, mode-aware preference notes, trend wording,
  credit notes, the consent dialog and evidence lines.
- Intentional updates to earlier assertions, each for a behaviour change:
  - rules version `3g.1` in `test_job_analysis.py`,
    `test_populated_migrations.py` and `phase3f.test.js`;
  - the 3C.1, 3E and 3F wording tests;
  - `test_job_trends` (an option is not mandatory);
  - `test_career_insights` and `test_phase3f_evaluation` (templates and
    the 3f.1 file kept).
- From `backend/`, run each with `venv/bin/python -m` (see
  [PHASE3G_EVALUATION.md](PHASE3G_EVALUATION.md)):
  - `evaluation.phase3g --check`
  - `evaluation.phase3g_claims --check`
  - `evaluation.benchmark_phase3g`

Phase 3F added:

- `backend/test_job_explanation.py`: the plain-language explanation
  (counts, two dimensions, wording) and the local guidance (gaps,
  projects, resume emphasis, interview topics, excluded skills left out).
- `backend/test_job_trends.py`: trend counts per scope, with no AI.
- `backend/test_phase3f_preferences.py`: flexible and strict modes,
  excluded keyword warn/exclude, unknown details never filtered, filtered
  jobs kept, old profiles stay flexible, and the application link.
- `backend/test_career_insights.py`, using a fake AI that records:
  - nothing is sent without confirmation;
  - one request, never retried, and reuse is free;
  - a double click gets 409;
  - excluded skills, ignored evidence, preferences and eligibility
    sentences are never sent, and the key never reaches a response;
  - unsupported items are left out and listed;
  - an unusable answer saves nothing;
  - outdated insights are never regenerated by themselves;
  - insights are removed with the resume and the job;
  - no payload is stored;
  - the deprecated endpoint still works;
  - it also regenerates `insights_3f.json`.
- `backend/test_phase3f_evaluation.py`: the dataset, the grades, the
  insight cases and both first held-out runs are hash-pinned, and the
  dev results are reproduced.
- In `backend/test_ai_privacy_matrix.py`, AI career insights were added to
  every privacy check. `backend/test_populated_migrations.py` now covers
  11 schemas.
- `frontend/src/phase3f.test.js`: explanation, guidance, preferences,
  insights states, consent lists, trends, job rows, filtered-out note,
  historical analysis. Several 3B/3E tests were updated to the 3F
  behaviour, each with a comment.
- From `backend/`, run each with `venv/bin/python -m` (see
  [PHASE3F_EVALUATION.md](PHASE3F_EVALUATION.md)):
  - `evaluation.phase3f --check`
  - `evaluation.phase3f_insights --check`
  - `evaluation.benchmark_phase3f`

Phase 3E added:

- `backend/test_job_matching.py`: the matching rules on short synthetic
  profiles and postings. Covers requirement groups, evidence kinds, the
  ignored-item and excluded-skill rules, years, level, education,
  graduation windows, career areas, all nine preferences, location,
  eligibility quotes, labels and the order.
- `backend/test_phase3e_api.py`, through the API on temporary databases:
  - matching works with no AI key, and no page opening calls the AI;
  - discovery saves jobs without AI;
  - ignoring an item and excluding a skill work, are reversible, and
    survive resume removal;
  - stale versions are refused (409), and the views agree;
  - statuses never change, and an old AI score is never read as a match;
  - no evidence appears in lists, nothing lingers after resume removal,
    and logs hold no private text;
  - it also regenerates the frontend fixture.
- `backend/test_phase3e_evaluation.py`:
  - the dataset and grades are hash-pinned;
  - the first held-out run is pinned by SHA-256 and can never be
    rewritten;
  - the dev and 3A-set results are reproduced exactly.
- `frontend/src/phase3e.test.js`: labels, tabs, order, filters,
  requirement rows, preferences, the AI consent dialog, list rows, job
  details, Dashboard, Resume understanding, and lazy loading. It runs on
  real API responses (`src/testing/fixtures/matching_3e.json`;
  regenerate with `UPDATE_FIXTURES=1` and the backend test).
- `venv/bin/python -m evaluation.phase3e --check` reproduces the
  offline comparison. `venv/bin/python -m evaluation.benchmark_phase3e`
  runs the benchmark (see [PHASE3E_EVALUATION.md](PHASE3E_EVALUATION.md)).

Phase 3C added:

- `backend/test_phase3c_skills.py`: aliases, the context rules for short
  names (C, R, Go, Spark, Excel, Rust, Node) and ordinary-word negatives.
- `backend/test_phase3c_requirements.py`: the requirement extractor (rules
  on short synthetic phrases) and the API fields (details, application
  analysis, `/ai-match`; lists stay without them; no score change).
- `frontend/src/phase3c.test.js`: "What the posting asks for" in Job
  Details.
- In `test_matching_baseline.py`:
  - the frozen 3B results and the held-out evaluation files are
    hash-pinned;
  - the 3C headline numbers are asserted.
- The evaluation writes `results/phase3c_results.json`. It measures the
  development set and the held-out set separately.

Screenshots for Phase 3C:

- Folder: `~/AI-Job-Agent-review/phase3c-screenshots-2026-12-17/` (outside
  the repository).
- Setup: a temporary database, a fake AI and outbound connections blocked.

Phase 2G.1 added:

- `backend/test_populated_migrations.py`: temporary databases built from
  all 8 historical schemas in `backend/test_data/legacy_schemas/`, filled
  with synthetic records and upgraded three times (see
  [MIGRATIONS.md](MIGRATIONS.md)).
- `backend/test_ai_privacy_matrix.py`: each AI feature's exact request,
  recorded by a fake AI client and checked against its privacy contract,
  plus invented-claim removal for the six text features (see
  [PRIVACY.md](PRIVACY.md)).
- Lifespan tests in `backend/test_email_scheduler.py` and an app-wide
  "nothing can submit an application or contact anyone" check in
  `frontend/src/preparation.test.js`.

## Phase 4A tests (job discovery)

- **Frozen fixtures first** (`backend/test_data/discovery/`):
  - `make_fixtures.py` wrote 21 Adzuna-shaped scenarios to `adzuna_fixtures.json`: normal, empty, missing/null/invalid fields, unsafe links, duplicate ids, malformed bodies, HTTP 401/403/429/500/503, timeout, connection error, and a later search failing;
  - `record_legacy.py` recorded what the code before Phase 4A (commit e961229) did with each scenario (`legacy_behaviour.json`). It replays the fixtures through a fake `requests.get` (`replay.py`), with no network.
- **`backend/test_phase4a_legacy.py` (4 tests).**
  - Pins both files' hashes.
  - Replays every scenario on the current code: the requests sent, the jobs returned, the rows saved and the matches must equal the recording.
  - The exceptions are the listed, intentional changes (`CHANGED_ON_PURPOSE`). For those, the outcome must differ and the requests must stay the same.
- **`backend/test_phase4a_discovery.py` (98 tests):**
  - the provider contract (every provider), the standard record, and validation (links, dates, amounts, text limits);
  - the Adzuna adapter (same parameters, timeout, no retry, error translation, size limits);
  - the sample and fake providers (the fake one refuses to exist outside tests, and is never registered);
  - the orchestrator: budgets, pages, time, cancellation, partial results, independent providers, deterministic order, duplicates within a run;
  - the endpoints: partial results kept, 409 for a second live search, no sample substitution, and no provider request on page load, dashboard, job details, profile edits or trends;
  - privacy: only search preferences sent, and fake keys absent from answers, logs, saved rows, outcomes and exceptions;
  - the same posting from two providers gets the same match;
  - test processes never read `.env` (a subprocess probe);
  - the frontend fixture `discovery_4a.json` is this backend's real answer (`UPDATE_FIXTURES=1` rewrites it);
  - sockets are blocked for the whole file.
- **`frontend/src/phase4a.test.js` (9 tests):**
  - the incomplete-run notes, the unusable-results note, sample/live/saved source lines, and the sample row mark;
  - the "Discovery incomplete" summary, rendered from the backend's real answers;
  - no control for any provider that is not implemented.
- **Benchmark:** `backend/evaluation/benchmark_phase4a.py` (old vs new; see `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`, section 10).

Assertions changed in Phase 4A (none weakened):

- `test_job_preferences.test_duplicates_across_searches_are_removed`:
  - `search_details` now also holds `source_record`;
  - the legacy keys are still compared exactly;
  - the record itself is asserted exactly.
- `frontend/src/discover.test.js`: the run summary has two new fields (`incomplete: false`, `providerNotes: []`); the rest is unchanged.
- `test_career_insights` and `test_phase3g_payload`: no assertion changed. Their setup now sets a fake OpenAI key, because they had relied on the machine's `.env` being loaded.

## Phase 4B tests (duplicate detection)

- **Frozen first** (commit 12fe83e, before any rule):
  - the Phase 4A duplicate behaviour (`test_data/duplicates/legacy_duplicates.json`);
  - the synthetic duplicate set and its labels (`evaluation/make_duplicates_phase4b.py`, seed 4242);
  - the label guide, and the decision policy with its thresholds and acceptance gate.
- **`backend/test_phase4b_evaluation.py` (9 tests):**
  - pinned hashes of the data, the labels, the policy above its amendments, the decision and the held-out first run;
  - size and variety checks; splits disjoint by employer; no truth fields in the inputs; example domains only;
  - the evaluation reproduces dev and the held-out run exactly; the gate as recorded.
- **`backend/test_phase4b_engine.py` (21 tests):**
  - normalization of employers, titles, locations, links and identifiers;
  - legacy keys equal to SQLite's `LOWER(TRIM())`;
  - description content without HTML or boilerplate;
  - identifiers versus contradictions; text or identity alone never confirms;
  - transitive conflicts; groups that do not depend on input order;
  - the person's decisions; sample never joined; automatic grouping off; malformed input.
- **`backend/test_phase4b_integration.py` (34 tests):**
  - the upgrade: populated, repeated, interrupted, concurrent;
  - indexed lookups: `EXPLAIN QUERY PLAN` shows an index, and the answers equal the old full-scan SQL on random data;
  - saving: two providers keep both sources as one opportunity; found again saves nothing; a pre-4B row is still found;
  - decisions persist across a new client, and each can be undone;
  - refusals: invalid requests (422), unknown ids (404), sample with live, two applications;
  - simultaneous decisions;
  - applications:
    - one per opportunity, with the existing one shown;
    - grouping never changes an application;
    - removing a source or deleting an application keeps the rest;
  - matching identical with grouping on or off;
  - trends and dashboard count an opportunity once; no AI;
  - the grouping cache: reused only for identical inputs, computed again after every kind of change (decision, undo, new or edited posting, application, removed source, switch), and always equal to a fresh computation;
  - one lookup connection for a Find & Save run sees postings saved during the run.
- **`backend/test_phase4b_legacy.py` (1 test):** replays the Phase 4A recording on today's code. Each intended difference is listed with its reason.
- **`backend/test_phase4b_corrections.py` (17 tests):**
  - Retry-After parsing, waiting without sending, and no invented wait;
  - Find & Save keeping results with the partial message;
  - the run summary counts;
  - salary terms shown only when stated, with the Phase 3 values marked `assumed`.
- **`frontend/src/phase4b.test.js` (9 tests):**
  - one card per opportunity; wording without figures; only http(s) links;
  - list rows; the sources section (accessible toggle, reasons, no `javascript:` link);
  - the review drawer's labels; lazy loading; the run summary and its headline (new jobs, not saved postings);
  - a decision's message and Undo grouping survive the reload after it; no "Shown for this job" badge on a possible duplicate.
- **Evaluation:** `JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase4b_duplicates --check`. `--decide` and `--heldout-first-run` were run once and must not be run again.
- **Benchmark:** `backend/evaluation/benchmark_phase4b.py`, comparing a `git archive` copy of 4ed9540 with the current code at 100 to 20,000 postings (results: `backend/evaluation/results/phase4b_benchmark.json`; see `docs/PHASE4B_DUPLICATE_DETECTION.md`, section 12).

Assertions changed in Phase 4B (none weakened; each change is an intended behaviour change, commented in place):

- `test_phase4a_discovery`:
  - two providers with the same posting now keep both (as sources), and a repeat within one provider is still dropped;
  - the provider record may hold `source_type` and `requisition_id`.
- `test_job_preferences`: the provider record holds `source_type: "aggregator"`.
- `test_job_analysis`: the details carry `duplicates` (the list carries its short form); the comparisons leave it out the way they leave out `local_match`, and assert it separately.
- `test_phase4a_legacy`: shown salaries no longer say `USD` (correction C). The amounts still match the recording.
- `test_matching_baseline`: the host check accepts reserved example domains (RFC 2606/6761) only in the Phase 4B files. Every other file keeps `jobs.example.com` only.
- `test_populated_migrations`: 12 historical schemas (the Phase 4A one added).
- `frontend/src/discover.test.js`: `formatSalary` says what is not stated; the run summary has `run` and `newJobs`.
- `frontend/src/phase3c.test.js`: `salaryText` without a currency shows the plain amount and says so.
- Fixtures regenerated with `UPDATE_FIXTURES=1` (only new keys): `matching_3e.json`, `display_3g.json`, `discovery_4a.json`.

## Phase 4C tests (freshness, availability, salary)

- **Frozen first** (commit 5137a3d, before any rule):
  - the policy `evaluation/ground_truth/phase4c_freshness_policy.md`;
  - the matrix (53 scenarios, 65 checks) and its 212 metamorphic variants, from `evaluation/make_freshness_phase4c.py`;
  - the API-level runner `evaluation/phase4c_freshness.py`;
  - the 3c1.2 copies of the Phase 3C.1 current results;
  - the Phase 4B schema.
- **`backend/test_phase4c_evaluation.py` (5 tests):**
  - pinned hashes; the generator reproduces the matrix; every required area is covered;
  - the recorded runs passed with zero unsafe outcomes;
  - the salary before/after report reproduces, and every changed reading is an unstated currency or period.
- **`backend/test_phase4c_freshness.py` (26 tests):**
  - stated dates keep their precision; non-dates are unknown;
  - closing dates in time zones; age by UTC calendar day; the card order;
  - a discovery date is never a posting date;
  - an opportunity is closed only when every source is;
  - search records:
    - complete, failed, not tried, limited, cut by the run limit;
    - waiting providers;
    - signature normalization;
    - two searches returning one posting;
  - the browser never sees the search records or `_observed_in`;
  - a run ending in an error records nothing; a preview changes nothing;
  - removing a posting removes its observations;
  - per-source salary and conflicts; currency and period never guessed;
  - the Phase 4B upgrade without invented observations.
- **`frontend/src/phase4c.test.js` (10 tests):**
  - reading freshness; stated dates never move a day; a time with its zone is shown in the reader's zone (the tests pass at UTC-11, -5, +5:30 and +14);
  - availability sentences (never "open", never a figure);
  - the source's dates and the app's dates labelled apart; the opportunity sentence;
  - filters off by default, with counts and chips;
  - card chips only for older, may-be-closed and closed jobs; the details markup;
  - salary statements and the named difference; a source's posting date said once.
- **Evaluation:**
  - `cd <temp folder> && JOB_AGENT_TESTING=1 PYTHONPATH=<backend> <backend>/venv/bin/python -m evaluation.phase4c_freshness --check`;
  - `--variants` was run once and should not be run again to tune anything;
  - `evaluation.phase4c_salary_changes --check` reproduces the before/after salary file.
- **Benchmark:** `backend/evaluation/benchmark_phase4c.py`, comparing a `git archive` copy of c6ae6de with the current code at 100 to 20,000 postings.

Assertions changed in Phase 4C: listed with their reasons in `docs/PHASE4C_FRESHNESS_AND_SALARY.md`, section 8, and commented in each test with the old value.

## Phase 4C.1 tests (date consistency and grouped posting accuracy)

- **`backend/test_phase4c1_dates.py` (2 tests):** an opportunity's earliest stated posting date keeps the date as its source wrote it (text and precision); a posting alone has no separate earliest date. The age rule is unchanged.
- **`frontend/src/phase4c1.test.js` (9 tests).** Every time-zone test loops over UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu, Pacific/Pago_Pago and Pacific/Kiritimati (Node applies a new `TZ` at once):
  - a grouped job's card, chip, filters and "Newest" sort use the same earliest date, naming its source; when the shown source has it, no source is named;
  - the details list the earliest date, the shown source's date, and this app's dates apart; the header says what the card says;
  - card and header agree for the same posting in every zone; the count equals the calendar days in that zone (computed in the test with `Intl`, apart from the code);
  - date-only values never move; the New York case from the review reads "Dec 6, 2026 · 14 days ago";
  - midnight, daylight saving, month, leap-year and year boundaries;
  - the 30-day line in both directions, and the 14-day line ("over 14 days ago" only when the reader's calendar agrees);
  - the first-found note: its exact wording, and when it is and is not shown.
- **Run the whole frontend suite in each zone:** `TZ=Pacific/Kiritimati npm test` (and so on). `documents.test.js` failed at UTC-11 and UTC+14 (known since Phase 4B; fixed in Phase 4D).
- Two earlier card checks (`discover.test.js` "list row shows the essentials", `phase4c.test.js` "a card shows one chip") now run with `TZ=UTC`, the zone their times were written for. No assertion changed.

## Phase 4D tests (source facts, hidden sources, the compact list, salary)

- **Frozen first** (commit 4afbe32, before any rule):
  - the policy `evaluation/ground_truth/phase4d_reliability_policy.md` (rules 4d.1);
  - the matrix (33 scenarios) from `evaluation/make_reliability_phase4d.py`, and the runner `evaluation/phase4d_reliability.py`;
  - the Phase 4C.1 schema `14_c3bc26c.sql`. Hashes in `test_phase4d_evaluation.py`.
- **Salary labels frozen before any run** (commit 55b8ca2):
  - the guide `ground_truth/phase4d_salary_label_guide.md` (labels 4d.1);
  - dev and held-out cases from `evaluation/make_salary_phase4d.py`. Hashes in `test_phase4d_salary_labels.py`.
- **`backend/test_phase4d_sources.py` (32 tests):**
  - links judged by their form and never called broken;
  - a posting found again is not new; unknown stays unknown;
  - a run ending in an error is a failed run (Phase 4C still records no search or observation);
  - run records hold no provider text; reading facts and evidence contacts no provider;
  - hiding changes only the setting, and restoring brings everything back;
  - nothing of a hidden source on cards, the Dashboard or details; ranks unchanged; applications whole;
  - every source hidden, and restore-all; the run summary's hidden count; unknown sources refused;
  - concurrent hides and restores; a restart; the Phase 4C.1 upgrade;
  - the compact list is the full list's cards with fewer fields;
  - six forbidden behaviours put in on purpose, each of which the frozen matrix must catch (found-again counted as new, a missing link called broken, hiding that deletes, a hidden source still shown, applications hidden, unknown shown as zero);
  - the frontend fixture `phase4d_lists.json` is this backend's own output.
- **`backend/test_phase4d_salary_labels.py` (5 tests):** frozen hashes; the generator reproduces both sets and covers every area; dev and held-out share no wording; no label takes a currency from "$"; the results file reproduces and lists every failed case.
- **`frontend/src/phase4d.test.js` (13 tests):**
  - the compact and full lists give the same cards, filter options and sort orders, and the same card HTML in six zones;
  - details wait for the full record of a compact row;
  - hidden sources: nothing on cards, the note, and the way back when every source is hidden;
  - facts as counts with units ("Not recorded" for unknown; no score words); the hide explanation;
  - the drawer offers no link, is a modal dialog with focus handling, and loads only when opened;
  - one shared today: the next local or UTC midnight in six zones (DST, leap day, year end); one timer for all readers; a page shown again checks the day; no timer while nothing reads it;
  - the folded availability explanation; narrow-card CSS, with the desktop grid unchanged.
- **`frontend/src/documents.test.js`:** the library's update time is now checked in all six zones, each with its own expected date and time. It failed before at UTC-11 and UTC+14 because the test expected the UTC day everywhere. The page was right.
- **Evaluations** (from an empty temporary folder, `JOB_AGENT_TESTING=1 PYTHONPATH=<backend>`): `-m evaluation.phase4d_reliability --check` and `-m evaluation.phase4d_salary --check`.
- **Benchmarks:**
  - `backend/evaluation/benchmark_phase4d.py` compares a `git archive` copy of c3bc26c with the current code at 100 to 20,000 postings;
  - `backend/evaluation/benchmark_phase4d_frontend.mjs` measures parsing, deriving, filtering, sorting and rendering of the full and compact lists in Node.
- **Run the frontend suite in each zone:** `TZ=Pacific/Kiritimati npm test` (and so on). All six pass with no failure since Phase 4D.

Assertions changed in Phase 4D are listed with their reasons in `docs/PHASE4D_SOURCE_RELIABILITY.md`.

## Phase 4D.1 tests (salary accuracy, offline drawers, interface corrections)

- **Frozen first** (commit e8d2ef2, before the reader changed): the policy
  `evaluation/ground_truth/phase4d1_salary_policy.md` (labels 4d1.1), the dev,
  held-out and regression sets from `evaluation/make_salary_phase4d1.py`, the
  runner `evaluation/phase4d1_salary.py` and the old reader's results. Hashes in
  `test_phase4d1_salary_evaluation.py` (5 tests).
- **`backend/test_phase4d1_salary.py` (81 tests):** pay, supplementary and
  not-this-job's amounts; the stated formats; no currency from "$", no period
  from size, nothing converted; the four Phase 4D false claims; commission
  only; ownership, including "on this team" (rules 4d1.2); evidence quotes the
  posting exactly; the sources' comparison and the older Pay fact use pay
  only; the frontend fixture `phase4d1_pay.json` is this backend's own output.
- **`backend/test_phase4d1_visibility.py` (6 tests):** hiding a source keeps
  applications, documents, interviews, grouping decisions, observations,
  source facts and matching evidence; removes it from the lists, dashboard
  summaries and trends; keeps a shared opportunity reachable; still searches
  it; "Show all" restores every view; full-1 and compact-1 agree.
- **`frontend/src/phase4d1.test.js` (9 tests):** the pay rows for ten
  backend-made examples; "up to", "at least", one-time and unknowns; "Link
  availability: Not checked" and separate link counts; a drawer whose code
  cannot load shows Close and Try again (all three drawers); the error
  boundary; lazy loading, no automatic retries, retries that only read,
  focus handling; stale answers ignored; the 320 px sort CSS.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d1_salary --check` (a file made with another reader
    version says so);
  - `--after-freeze` records dev and regression for a reader changed after
    the held-out run (the held-out set is never run twice);
  - `-m evaluation.phase4d1_history --check` reproduces the current behaviour
    of the four older evaluations that 4D.1 changes (results in
    `results/phase4d1_current/`). Their original files reproduce with their own
    code: `git archive 9a4c9a7`, then `--check`.
- **Benchmark:** `backend/evaluation/benchmark_phase4d1.py` compares a
  `git archive` copy of 9a4c9a7 with the current code at 100 to 20,000
  postings, including the salary reading.

Assertions changed in Phase 4D.1 are listed in
`docs/PHASE4D1_SALARY_AND_RESILIENCE.md`, section 10.

## Phase 4D.2 tests (experience-level and years attribution)

- **Frozen first** (commit 0932d3d, before any experience rule changed):
  - the policy `evaluation/ground_truth/phase4d2_experience_policy.md`;
  - the dev (111), held-out (111) and regression (29) sets, the ranking set (8 candidates × 36 postings) and its grades, from `evaluation/make_experience_phase4d2.py`;
  - the runners `evaluation/phase4d2_experience.py` and `evaluation/phase4d2_ranking.py`;
  - the 4D.1 reader's results.

  Hashes are pinned in `test_phase4d2_evaluation.py` (8 tests), which also checks that the held-out set was run once and records its numbers, misses included.
- **`backend/test_phase4d2_experience.py` (30 tests):**
  - the bug, and mentions that are not this opening's level;
  - genuine senior and management roles, words that are not levels, title ranges;
  - title-versus-statement conflicts, department managers;
  - whose years, required, preferred and none, alternative qualifications;
  - the match texts, a recorded conflict included;
  - the frontend fixture `phase4d2_experience.json` is this backend's own output.
- **`frontend/src/phase4d2.test.js` (9 tests):** the requirements rows and match rows for the backend-made examples. The intern posting is never senior, and older responses read as before.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d2_experience --check` (a file made with another reader version says so);
  - `-m evaluation.phase4d2_ranking --check`;
  - `-m evaluation.phase4d2_history --check` reproduces the current behaviour of the older evaluations that 4D.2 changes (results in `results/phase4d2_current/`, every difference listed).

  Their original files reproduce with their own code: `git archive 0932d3d`, then `--check`.
- **Never run** `evaluation.phase4d1_salary --after-freeze` again: it would rewrite a frozen file now that the posting reader's version has changed. The salary check is done in memory (see the Phase 4D.2 document, section 8).
- **Benchmark:** `backend/evaluation/benchmark_phase4d2.py` compares a `git archive` copy of 0932d3d with the current code at 100 to 20,000 postings, including experience reading.

Assertions changed in Phase 4D.2 (version strings only) are listed in
`docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md`, section 11.

## Safety built into the backend tests

`backend/conftest.py` makes every test safe to run on a machine that
holds real data:

- `JOB_AGENT_TESTING=1` is set before the database module loads. The
  database layer then refuses to open the real `backend/applications.db`,
  in the test process and in any subprocess.
- Each test runs in its own temporary folder, so `applications.db` is
  always a new, empty file.
- The real database file is fingerprinted at the start of the run and
  checked at the end. Any change fails the run.
- The OpenAI client, the Adzuna request function and the Gmail service
  are replaced with functions that fail the test if called. Tests that
  need AI output pass a fake response.
- Since Phase 4A, test processes never read `backend/.env`. With
  `JOB_AGENT_TESTING=1`, `config.py`, `ai_service.py` and
  `job_discovery_service.py` skip `load_dotenv`. A test that needs "AI
  configured" sets a fake key itself.
- `test_phase4a_discovery.py` also blocks sockets (`no_sockets`), so no
  connection can be opened whatever the code does.

Do not import `backend/main.py` outside pytest (for example in a quick
script): importing it creates and upgrades the database in the current
folder.

## Frontend tests

Tests live next to the code (`src/**/*.test.js`) and use `node:test`.
Components are compiled with `src/testing/compileComponent.js` and
rendered to HTML with React's server renderer, so no DOM or browser is
needed. Some tests read CSS files to check rules that matter for
accessibility (focus outlines, target sizes, contrast tokens).

## Browser checks

Layout, keyboard and privacy checks in Phases 2A-2G were done with a
headless Chrome driven over the DevTools protocol, against a temporary
backend with synthetic data, a fake AI and outbound network blocked.
That harness is not part of the repository. What was checked, and the
results, are recorded in `PROJECT_HANDOFF.md` under each phase.

Phase 3E screenshots and browser checks:

- Folder: `~/AI-Job-Agent-review/phase3e-screenshots-2026-12-17-2338/`
  (outside the repository). The harness is in its `harness/` folder.
- Setup:
  - five synthetic scenarios, each on its own temporary database: a
    student, an empty profile, a keyword-heavy profile, a career
    changer, and 500 saved jobs;
  - a fake AI that answers only a confirmed analysis;
  - outbound connections blocked, and a fresh headless Chrome profile
    per run;
  - widths of 1440, 1024, 390 and 320 px.

Phase 3G screenshots and browser checks:

- Folder: `~/AI-Job-Agent-review/phase3g-screenshots-2026-12-19-0055/`,
  with the same layout and harness as 3F, updated for 3G.
- Same six scenarios. The career changer has a posting met only through
  transferable experience.
- New checks:
  - matched skills on the card;
  - qualification counts and guidance names;
  - evidence lines;
  - no unstated posting detail;
  - mode-aware preference notes;
  - trend wording and scope;
  - free removal;
  - the cover-letter confirmation (Escape sends nothing);
  - the historical analysis collapsed;
  - 200% zoom, emulated as 720 x 450 CSS px at 2x.
- Chrome only: Safari automation needs "Allow remote automation", which
  was not changed.

Phase 3F screenshots and browser checks:

- Folder: `~/AI-Job-Agent-review/phase3f-screenshots-2026-12-18-0909/`
  (outside the repository), with `gallery.html`, `top10/`, `audit.log`,
  `network-and-ai.txt` and the harness in `harness/`.
- Setup:
  - six synthetic scenarios on temporary databases: a student (strict
    employment type, a historical AI analysis, an application with an
    interview), an empty profile, a career changer, a nontechnical
    candidate, no AI configured, and 500 saved jobs;
  - a fake AI whose mode is switched per step (ok / slow / unusable /
    unsupported claims);
  - outbound connections blocked;
  - desktop at 1440/1200 px and phone at 390/320 px.
- Phone layouts (section nav, sticky actions) can only be checked in the
  browser: the server-rendered tests always render the desktop layout.

Not done: testing on real phones or tablets, and with screen readers.

## Phase 4D.2.1 tests (alternative qualifications)

- **Frozen first** (commit e4e05f0, before any rule changed):
  - the policy `evaluation/ground_truth/phase4d21_qualification_policy.md`;
  - dev (64), regression (20) and held-out (64) postings, and 60 dev and 60 held-out applicant cases, from `evaluation/make_qualification_phase4d21.py`;
  - the runners `evaluation/phase4d21_qualification.py` (the held-out files only with `--heldout-once` / `--heldout-original`) and `evaluation/phase4d21_ranking.py`;
  - the Phase 4D.2 code's results.

  Hashes are pinned in `test_phase4d21_evaluation.py` (9 tests), which also checks the held-out separation and records the held-out run as it was, misses included.
- **`backend/test_phase4d21_qualification.py` (52 tests):**
  - the brief's alternative and cumulative wordings, unclear wording, and "not every or";
  - preferred years, mentors' years, student positions;
  - matching F072 for every kind of candidate, equivalent experience, combined paths, internships;
  - the preparation question and summary sentence;
  - the frontend fixture `phase4d21_qualification.json` is this backend's own output.
- **`frontend/src/phase4d21.test.js` (9 tests):** "Either / or", the match rows and the student label, on the backend's real fixture.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d21_qualification --check`;
  - `-m evaluation.phase4d21_ranking --check`;
  - `-m evaluation.phase4d21_history --check` reproduces the current behaviour of the older evaluations (results in `results/phase4d21_current/`, every difference against the 4D.2 record listed).

  The 4D.2 records reproduce with their own code: `git archive a199e85`, then `phase4d2_experience --check`, `phase4d2_ranking --check` and `phase4d2_history --check`.
- **Never run** `phase4d21_qualification --heldout-once` again (it refuses), nor `phase4d2_experience --heldout-once` or `phase4d1_salary --after-freeze`.
- **Benchmark:** `backend/evaluation/benchmark_phase4d21.py` compares a `git archive` copy of a199e85 with the current code at 100 to 20,000 postings, including qualification reading and matching.

Assertions changed in Phase 4D.2.1 are listed in
`docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`, section 11.

## Phase 4D.2.2 tests (qualification generalisation)

- **Frozen first** (commit 48e09ca, before any rule changed):
  - the policy `evaluation/ground_truth/phase4d22_qualification_policy.md`;
  - dev (109) and regression (75) postings and 300 end-to-end dev cases from `evaluation/make_qualification_phase4d22.py`;
  - held-out postings (117, 60 clear alternatives) and 300 end-to-end held-out cases from the separate `evaluation/make_qualification_phase4d22_heldout.py`;
  - the runner `evaluation/phase4d22_qualification.py` (held-out files only with `--heldout-once` / `--heldout-original`, each once);
  - the 4d21.1 code's results.

  Hashes are pinned in `test_phase4d22_evaluation.py` (11 tests). It also checks the 8-word separation, that the e2e runner reads raw text only, the frozen dev record and the held-out records as run, misses included.
- **`backend/test_phase4d22_qualification.py` (53 tests):**
  - the owner's examples word for word;
  - strength (training alone never waives years) and ownership;
  - nested, list, conditional and ungrouped structures, and the conservative fallback;
  - offsets and determinism;
  - the single "Education or experience" explanation, M1 and unresolved statements;
  - the frontend fixture `phase4d22_qualification.json` is this backend's own output.
- **`frontend/src/phase4d22.test.js` (7 tests):** no contradicting Experience row, nested / conditional / unresolved display and M1, on the backend's real fixture.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d22_qualification --check`;
  - `-m evaluation.phase4d22_ranking --check`;
  - `-m evaluation.phase4d22_history --check` (results in `results/phase4d22_current/`, every difference against the 4D.2.1 record listed).

  The 4D.2.1 records reproduce with their own code (`git archive 99ef84b`).
- **Never run** `phase4d22_qualification --heldout-once` or `--heldout-original` again (they refuse), nor the earlier held-out modes, nor `phase4d1_salary --after-freeze`.
- **Benchmark:** `backend/evaluation/benchmark_phase4d22.py` compares a `git archive` copy of 99ef84b with the current code at 100 to 20,000 postings.

Assertions changed in Phase 4D.2.2 are listed in
`docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md`, section 11.

## Phase 4D.2.3 tests (qualification finalisation)

- **Frozen first** (commit 80728df, before any rule changed):
  - the policy `evaluation/ground_truth/phase4d23_qualification_policy.md`;
  - 87 dev postings and 420 end-to-end dev cases from `evaluation/make_qualification_phase4d23.py`;
  - 139 held-out postings and 448 end-to-end held-out cases from the separate `evaluation/make_qualification_phase4d23_heldout.py`;
  - the runner `evaluation/phase4d23_qualification.py`;
  - the 4d21.2 code's results.

  Hashes and records are pinned in `test_phase4d23_evaluation.py` (11 tests).
- **`backend/test_phase4d23_qualification.py` (48 tests):**
  - R1-R10, M6, M7, the security-guard area and Strong;
  - the AI insight input;
  - property tests: the pre-checks are never narrower than the patterns (40,000 generated texts), and the years memo answers as reading afresh.
- **`backend/test_application_lifecycle.py`** runs on a fixed clock (2026-12-15), so a run across midnight no longer fails.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d23_qualification --check`;
  - `-m evaluation.phase4d23_ranking --check`;
  - `-m evaluation.phase4d23_history --check` (results in `results/phase4d23_current/`);
  - `-m evaluation.phase4d23_equivalence --base <git archive of 617653a>/backend`: the performance changes give identical output.

  The 4D.2.2 records reproduce with their own code (`git archive af499b9`).
- **Never run** `phase4d23_qualification --heldout-once` or `--heldout-original` again (they refuse), nor any earlier held-out mode, nor `phase4d1_salary --after-freeze`.
- **Benchmark:** `backend/evaluation/benchmark_phase4d23.py` (`--backend <git archive of 99ef84b>/backend` for Phase 4D.2.1).

Assertions changed in Phase 4D.2.3 are listed in
`docs/PHASE4D23_QUALIFICATION_FINALIZATION.md`, section 12.

## Phase 4D.2.4 tests (qualification safety)

- **Frozen first** (commit bdd5958, before any rule changed):
  - the policy `evaluation/ground_truth/phase4d24_qualification_policy.md`;
  - 69 dev postings and 576 end-to-end dev cases (five applicant categories) from `evaluation/make_qualification_phase4d24.py`;
  - 137 held-out postings and 612 end-to-end held-out cases from the separate `evaluation/make_qualification_phase4d24_heldout.py`;
  - the runner `evaluation/phase4d24_qualification.py` (every earlier set as regression; the exposed 4D.2.3 held-out sets reported apart);
  - the 4d21.3 code's results.

  Hashes and the frozen, held-out and held-out-original records as run are pinned in `test_phase4d24_evaluation.py`.
- **`backend/test_phase4d24_qualification.py` (39 tests):** R11-R17, the M7 examples (Pharmacy Cashier is not a Medical Assistant, Warehouse Clerk is not a Logistics Planner, IT Support is not a Cybersecurity Analyst, a Security Guard is never cybersecurity), M8, an unread work history, the field display, the unchanged evidence API, versions, and no changed service naming the evaluation.
- **`frontend/src/phase4d24.test.js` (3 tests):** "Degree in IT", acronyms per word, fields written with capitals kept.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4d24_qualification --check` (with a copy whose `services` come from `git archive 3c8dbd3`, it also reproduces the before and held-out-original records);
  - `-m evaluation.phase4d24_ranking --check`;
  - `-m evaluation.phase4d24_history --check` (results in `results/phase4d24_current/`).

  The 4D.2.3 records reproduce with their own code (`git archive 3c8dbd3`).
- **Never run** `phase4d24_qualification --heldout-once` or `--heldout-original` again (they refuse), nor any earlier held-out mode, nor `phase4d1_salary --after-freeze`.
- **Benchmark:** `backend/evaluation/benchmark_phase4d24.py` (`--backend <git archive>/backend` for Phase 4D.2.3 and 4D.2.1).

Assertions changed in Phase 4D.2.4 are listed in
`docs/PHASE4D24_QUALIFICATION_SAFETY.md`, section 12.

## Phase 4D FINAL tests (qualification safety containment)

- **Frozen first** (commit d5f6051, before any safeguard):
  - the policy `evaluation/ground_truth/phase4dfinal_containment_policy.md`;
  - the challenge sets from `evaluation/make_qualification_phase4dfinal_challenge.py` (36 postings, 252 end-to-end cases; same author, written before the code; no 8-word sequence shared with any other set);
  - the runner `evaluation/phase4dfinal_qualification.py` (every 4D.2.4 set; the exposed 4D.2.4 held-out sets as regression, reported only);
  - the 89a3a62 code's results (`results/phase4dfinal_qualification_before.json`).
- **`backend/test_phase4dfinal_containment.py` (40 tests):** safeguards A-E (screenshot 9 and the waiver, the reference guard, unread degrees, object-only duty lines, unplaced degree-and-years relations, descriptive years) and cross-screen consistency.
- **`backend/test_phase4dfinal_evaluation.py`:** pins of the policy, data and records (frozen, challenge as run with its missed targets, challenge with the 89a3a62 code, comparison, ranking), generator reproduction, freshness, and the refusals.
- **`frontend/src/phase4dfinal.test.js` (4 tests):** "Related experience — needs confirmation" said once; the unresolved degree's wording.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4dfinal_qualification --check` (with a copy whose `services` come from `git archive 89a3a62`, it also reproduces the before and challenge-original records);
  - `-m evaluation.phase4dfinal_ranking --check`;
  - `-m evaluation.phase4dfinal_history --check` (results in `results/phase4dfinal_current/`).

  The 4D.2.4 records reproduce with their own code (`git archive 89a3a62`).
- **Never run** `phase4dfinal_qualification --challenge-once` or `--challenge-original` again (they refuse), nor the default mode (it refuses now that the challenge ran), nor any earlier held-out mode, nor `phase4d1_salary --after-freeze`.
- **Benchmark:** `backend/evaluation/benchmark_phase4dfinal.py` (`--backend <git archive>/backend` for Phase 4D.2.4).

Assertions changed in Phase 4D FINAL are listed in
`docs/PHASE4D_FINAL_CONTAINMENT.md`, section 12.

## Phase 4D release preparation tests (F1 and temporary folders)

- **`backend/test_phase4drelease_fallback.py` (19 tests):** F1. Covers:
  - XE07-09 and three re-phrasings;
  - duties that name the work (related, needs confirmation);
  - a matching title (verified; too little time is "below");
  - an unrelated occupation and an occupation of unclear kind;
  - incomplete history, alternatives, and skill years never worked out from job time;
  - the insight input and guidance;
  - an API test that details, the full list and the compact list agree.
- **`backend/test_phase4drelease_evaluation.py` (10 tests):** pins of the F1 records. Covers:
  - XE07-09 contained, with no new claim, false gap, false experience requirement or Strong;
  - the 4D.2.4 claims and 30 false gaps stay fixed;
  - the 39 cases that now need confirmation;
  - ranking unchanged (6 experience texts);
  - reproduction.
- **`backend/test_phase4drelease_tempdirs.py` (14 tests):** temporary folders are removed after:
  - success, failure and `sys.exit`;
  - SIGINT, SIGTERM and SIGHUP;
  - a fork (the parent's folders are kept);
  - `scoped`.

  It also covers the SIGKILL limitation, the keep flag, the baseline and reliability runners, and that no unscoped `tempfile.mkdtemp` is left in the evaluations.
- **`frontend/src/phase4drelease.test.js` (2 tests):** the related-experience tag for a duty-only role.
- **Evaluations** (from an empty temporary folder):
  - `-m evaluation.phase4drelease_qualification --check`;
  - `-m evaluation.phase4drelease_ranking --check`;
  - `-m evaluation.phase4drelease_history --check` (results in `results/phase4drelease_current/`).

  The Phase 4D FINAL records reproduce with their own code (`git archive 65f5739`).
- **Temporary folders:** every evaluation, benchmark and legacy recorder now removes its own temporary folders at exit (`evaluation/tempdirs.py`). Set `JOB_AGENT_KEEP_TEMP=1` to keep them for debugging; their paths are printed at exit.
- **Benchmark:** `backend/evaluation/benchmark_phase4drelease.py` (`--backend <git archive of 65f5739>/backend`).

Changed assertions are listed in `docs/PHASE4D_RELEASE_PREPARATION.md`, section 13.
