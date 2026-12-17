# Matching evaluation (Phase 3A, extended in Phases 3B and 3C)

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
  jobs_phase3c.json  12 HELD-OUT postings (Phase 3C), written before the
                     3C code; hashes pinned - do not edit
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
results/
  baseline_results.json        Phase 3A results - FROZEN (hash pinned in a test)
  phase3b_results.json         Phase 3B results - FROZEN (hash pinned in a test)
  phase3c_results.json         output of run_baseline.py for the current code
dataset.py, metrics.py, run_baseline.py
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

The script writes `results/phase3c_results.json` and never touches the
frozen Phase 3A and 3B files. When matching behaviour changes,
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
