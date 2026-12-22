# Matching evaluation (Phase 3A, extended in Phases 3B, 3C, 3C.1, 3D and 3E)

A small, reusable, fully synthetic dataset for measuring how well AI Job
Agent understands resumes and job postings and ranks jobs. Nothing in it
describes a real person, school or employer, and every link uses
example.com.

```text
dataset/        what the app would see
  candidates.json    9 synthetic candidates: resume text (by section) + confirmed profile
  jobs.json          44 synthetic postings, including the difficult cases
  ai_replies.json    20 mocked AI replies to the job-analysis prompt
  ai_replies_phase3b.json  14 independent regression replies (Phase 3B)
  jobs_phase3c.json  12 postings from Phase 3C (hashes pinned - do not
                     edit). Held-out in 3C; since 3C.1 a REGRESSION set,
                     because they influenced a 3C rule
  jobs_phase3c1_{dev,heldout}.json         20 + 20 postings (Phase 3C.1)
  skill_cases_phase3c1_{dev,heldout}.json  75 + 75 skill-name cases
  requirement_cases_phase3c1_{dev,heldout}.json  50 + 50 snippets
ground_truth/   what a careful person expects, written by hand
  candidate_evidence.json      skills, education, roles (with kind), projects...
  job_requirements.json        required / preferred skills, years, degree,
                               employment type, arrangement, salary, and the
                               posting's own eligibility statements
  relevance.json               0-3 grade for every candidate x job pair
  skill_alias_cases.json       32 alias and false-friend snippets
  preference_expectations.json what each candidate's preferences should flag
  ai_reply_expectations.json   how each mocked reply should be handled
  ai_reply_expectations_phase3b.json  the same for the Phase 3B replies
  reply_groups.json            which replies test which safeguard
  job_requirements_phase3c.json   requirements for the held-out postings (pinned)
  skill_alias_cases_phase3c.json  14 held-out skill-name snippets (pinned)
  job_requirements_phase3c1_{dev,heldout}.json  labels for the 3C.1 postings
  phase3c1_label_guide.md        how the 3C.1 labels were written (pinned)
results/
  baseline_results.json        Phase 3A results - FROZEN (hash pinned in a test)
  phase3b_results.json         Phase 3B results - FROZEN (hash pinned in a test)
  phase3c_results.json         Phase 3C results - FROZEN (hash pinned in a test)
  phase3c1_results.json        output of run_baseline.py for the current code
  phase3c1_before_changes.json the unchanged 3C code on the 3C.1 data - FROZEN
  phase3c1_heldout_first_run.json  first 3C.1 held-out run, before fixes - FROZEN
  phase3c1_evaluation.json     output of phase3c1.py for the current code
  phase3c1_benchmark.json      output of benchmark_phase3c1.py (timings)
dataset.py, metrics.py, run_baseline.py, phase3c1.py, benchmark_phase3c1.py
```

Rules:

- **Inputs and answers are separate.** No app code reads `ground_truth/`,
  and nothing in it was produced by matching code
  (`test_matching_baseline.py` checks both).
- **Unknown stays unknown.** A fact the posting does not state is `null`,
  `[]` or `not_stated`.
- **Eligibility is about the posting, never the person.** Sponsorship,
  citizenship and clearance fields record what the posting says. The data
  holds no immigration status for any candidate.

## Running it

```bash
cd backend
venv/bin/python -m evaluation.run_baseline          # print a summary and rewrite results/
venv/bin/python -m evaluation.run_baseline --check  # exit 1 if the results would change
venv/bin/python -m pytest test_matching_baseline.py
```

The script blocks network access, replaces the OpenAI client with a fake
and runs in a new temporary folder with `JOB_AGENT_TESTING=1`, so the real
database cannot be opened. It cannot measure the real AI model's accuracy:
see `docs/PHASE3_MATCHING_BASELINE.md`.

The script writes `results/phase3c1_results.json` and never touches the
frozen Phase 3A, 3B and 3C files. When matching behaviour changes,
`test_current_results_are_reproduced_exactly` fails. Rerun the script,
review the difference and record it in `docs/PHASE3_MATCHING_BASELINE.md`.
Never change `ground_truth/` or the expected answers to improve a number.

The `phase3b` section runs the mocked replies through the full analysis
path (not-enough-information check, validation, evidence checks, status
policy). It also checks the posting checks against the existing job
ground truth, and stale-status scenarios in a temporary database.

The `phase3c` section measures `services/job_requirements.py` against the
hand-written requirements. It is measured twice: on the 44 development
postings, which were visible while the rules were written (optimistic),
and on the 12 held-out postings. Report the two separately, and never add
rules or catalog entries just because a held-out posting needs them.

## Phase 3C.1 (`phase3c1.py`)

```bash
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3c1          # writes phase3c1_evaluation.json
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3c1 --check  # compares only
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3c1 dev      # one split, summary only
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase3c1
```

- Raw counts and P/R/F1 per skill class. Stated facts ("positive") and
  facts the posting does not state ("absent") are counted separately.
- Exact-evidence checks: every quote must be the posting's exact text at
  its offsets.
- The held-out split was frozen before the 3C.1 rules existed. Its first
  run is kept as recorded.
- The data and the rules have the same author, so the held-out figures
  are optimistic and are not an independent evaluation. See
  `docs/PHASE3C1_JOB_UNDERSTANDING.md`.

## Phase 3D (`phase3d.py`, `phase3d_ranking.py`, `benchmark_phase3d.py`)

Resume understanding and candidate evidence, measured on synthetic
resumes:

- `dataset/resumes_phase3d_{dev,heldout}.json`: 20 dev and 12 held-out
  resumes.
- `ground_truth/resume_labels_phase3d_*.json` and
  `resume_cases_phase3d_*.json`: the labels and the focused cases.
- `ground_truth/phase3d_label_guide.md`: the label rules.
- `dataset/pdfs_phase3d/`: 18 PDFs, made by `make_resume_pdfs.py`.

```bash
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3d baseline dev   # the pre-3D extractors
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3d current        # both splits -> results/phase3d_current.json
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3d_ranking --check
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase3d
```

- The old extractors and the new reading are scored the same way, per
  area, for plain text and PDFs separately.
- The held-out split was frozen before any 3D rule. Its first run is
  kept as recorded (`results/phase3d_heldout_first_run.json`).
- `phase3d_ranking.py` runs the unchanged ranking formulas with three
  skill inputs. It is an experiment: the app's matching is unchanged.
- Same author for the data and the rules, so this is not an independent
  evaluation. See `docs/PHASE3D_EVALUATION.md`.

## Phase 3E (`phase3e.py`, `benchmark_phase3e.py`)

The local matching engine and ranking, measured on synthetic data:

- `dataset/candidates_phase3e_{dev,heldout}.json`: 14 dev and 6 held-out
  candidates.
- `dataset/jobs_phase3e_{dev,heldout}.json`: 56 and 24 jobs. Each set of
  candidates is ranked against all 80 jobs.
- `ground_truth/relevance_phase3e.json`: grades written before any 3E
  rule (`ground_truth/phase3e_relevance_guide.md`).
- `ground_truth/preference_expectations_phase3e.json`: 42 clear
  preference cases.

```bash
venv/bin/python -m evaluation.phase3e            # dev + 3A set -> results/phase3e_dev.json, phase3e_set3a.json
venv/bin/python -m evaluation.phase3e --check    # reproduces them exactly
venv/bin/python -m evaluation.benchmark_phase3e  # results/phase3e_benchmark.json
```

- Systems A–E, from the legacy keyword matcher to the full engine in the
  app's order, plus two alternative orders. Fixed and tie-aware metrics,
  by group.
- The first held-out run is recorded once
  (`results/phase3e_heldout_first_run.json`), pinned by SHA-256 in
  `test_phase3e_evaluation.py`. `--heldout-first-run` refuses to write
  it again.
- The development runs also ranked the 24 held-out jobs for the
  development candidates. Only the held-out candidates and their grades
  were unseen.
- Same author for the data and the rules, so this is not an independent
  evaluation. See `docs/PHASE3E_EVALUATION.md`.

## Phase 4D (`phase4d_reliability.py`, `phase4d_salary.py`, `benchmark_phase4d.py`)

Source facts and hidden sources, and a separate, versioned salary
evaluation. Synthetic data only, run from an empty temporary folder with
`JOB_AGENT_TESTING=1 PYTHONPATH=<backend>`.

- **Source reliability matrix:**
  - `ground_truth/phase4d_reliability_policy.md` (rules 4d.1) and `dataset/reliability_phase4d.json` (33 scenarios, from `make_reliability_phase4d.py`) were frozen before any rule;
  - `-m evaluation.phase4d_reliability` drives the app through its API with fake providers and checks every fact, the hidden-source effects and the acceptance counts (no broken-link claims, no lost rows, no requests on read, no changed applications or ranks, no hidden leaks) -> `results/phase4d_reliability.json`; `--check` reproduces it, `--only R15,R17` runs a few scenarios without writing.
- **Salary (labels 4d.1):**
  - `ground_truth/phase4d_salary_label_guide.md` and `dataset/salary_phase4d_{dev,heldout}.json` (35 cases each, from `make_salary_phase4d.py`) were frozen before any run;
  - `-m evaluation.phase4d_salary` scores the unchanged 4c.1 reader: amount, currency and period apart, unsupported inferences counted separately, every disagreement listed -> `results/phase4d_salary.json`. The Phase 3C.1 labels are unchanged.
- **Benchmarks:**
  - `venv/bin/python -m evaluation.benchmark_phase4d OUT.json [--backend <c3bc26c copy>] [--dump DIR]` (from backend/, `JOB_AGENT_TESTING=1`);
  - from frontend/, `node --expose-gc ../backend/evaluation/benchmark_phase4d_frontend.mjs DIR OUT.json [runs]` measures the page's own list code (parse, cards, filters, sorts, render) on the dumped full and compact lists;
  - both, with the 4C.1 comparison, are in `results/phase4d_benchmark.json`.
- Same author for the policy, the labels and the code, so this is not an independent evaluation. See `docs/PHASE4D_SOURCE_RELIABILITY.md`.
