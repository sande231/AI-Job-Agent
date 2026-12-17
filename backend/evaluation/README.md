# Matching evaluation (Phase 3A)

A small, reusable, fully synthetic dataset for measuring how well AI Job
Agent understands resumes and job postings and ranks jobs. Nothing in it
describes a real person, school or employer, and every link uses
example.com.

```text
dataset/        what the app would see
  candidates.json    9 synthetic candidates: resume text (by section) + confirmed profile
  jobs.json          44 synthetic postings, including the difficult cases
  ai_replies.json    20 mocked AI replies to the job-analysis prompt
ground_truth/   what a careful person expects, written by hand
  candidate_evidence.json      skills, education, roles (with kind), projects...
  job_requirements.json        required / preferred skills, years, degree,
                               employment type, arrangement, salary, and the
                               posting's own eligibility statements
  relevance.json               0-3 grade for every candidate x job pair
  skill_alias_cases.json       32 alias and false-friend snippets
  preference_expectations.json what each candidate's preferences should flag
  ai_reply_expectations.json   how each mocked reply should be handled
results/
  baseline_results.json        output of run_baseline.py for the current code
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

When Phase 3B changes matching behaviour, `test_baseline_results_are_reproduced_exactly`
fails. Rerun the script, review the difference in `results/baseline_results.json`
and record it in the baseline document.
