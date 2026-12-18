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

Results at the end of Phase 3E (2026-12-18): backend 1495 passed and 0
xfailed; frontend 459 passed; lint has no warnings; the build succeeds
with no size warning. (End of Phase 3D: 1414 passed, 444 passed. End of Phase 3C.1: 1320 passed, 428 passed. End of Phase 3C: 1159 passed, 417 passed. End of Phase 3B: 1032 passed, 406 passed. End of Phase 3A: 875 passed and 8 xfailed, 390 passed.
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

Not done: testing on real phones or tablets, and with screen readers.
