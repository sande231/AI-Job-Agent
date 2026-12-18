# Phase 3F evaluation

Two things were measured in Phase 3F, both on synthetic data written by the
same author who wrote the code:

1. **Ranking policies** (Decision 1 and Decision 2): the Phase 3E policy and
   alternatives, on a new dataset with frozen grades.
2. **Checks on AI career insights**: how the server-side validation treats
   69 mocked AI answers. No real AI model was called.

Neither result is a real-world accuracy figure. The grades, the cases and
the engine come from one author, so this is not an independent evaluation.

Reproduce (from `backend/`):

```
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3f --check
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3f_insights --check
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.phase3e --check          # Phase 3E results under rules 3f.1
JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase3f        # timings
```

`--check` recomputes everything and compares it with the saved files in
`backend/evaluation/results/`. The held-out results are "first run" files
pinned by SHA-256 in tests, so they cannot be silently rewritten.

---

## 1. Ranking

### Dataset

- `backend/evaluation/dataset/` Phase 3F files: candidates **FC01-FC15**,
  jobs **FJ01-FJ60**, graded 0-3 per candidate and job. The guide is
  `phase3f_relevance_guide.md`.
- Candidate groups: students with projects, recent graduates, experienced
  developers, career changers, a nontechnical candidate, flexible location
  preferences, strict location restrictions, internship-only preferences,
  missing preferences, and strong technical matches with preference
  conflicts.
- Grades were frozen (commit `2ca45f9`) before any policy was run.
  - A flexible preference conflict lowers a grade by one per conflict.
  - A strict conflict makes it 0.
- **FC01-FC10 are development candidates. FC11-FC15 are held out**: whole
  candidates, run once, after the policy was chosen.
- The Phase 3A and Phase 3E datasets and their results are unchanged. The
  Phase 3E development results under the old rules (3e.1) are kept as
  `phase3e_dev_rules_3e1.json`, pinned by hash.

### Policies compared

| Name | What it does |
|---|---|
| A_3e | Phase 3E: any preference conflict ranks below every job without one. |
| B_career_first | Career area alignment first, then A. |
| C_career_level | Career area, then experience level, then A. |
| D_flexible | Flexible conflicts no longer form their own tier; the job is ordered by its skills label. |
| D2 | D, with conflict-free jobs first within a label. |
| D3 | D, with flexible conflicts last within a label. |
| **D4_flexible_steps** | Each flexible conflict moves a job one step down the skills order (chosen; rules 3f.1). |
| D5 | D4, with conflict-free jobs first among equals. |

Strict ("Only show these") conflicts and excluded keywords leave the main list
under every policy. Strict violations in the main list were 0 everywhere.

### Selection rule (disclosed)

- **Written down after the first development numbers were seen:** among the
  D variants (the ones that implement Decision 2), take the one with the
  highest mean tie-aware nDCG@10 over the three development sets (3F dev,
  3E dev under rules 3f.1, set 3A). Keep A if no D variant beats it.
- Result: D4 0.910, D2 0.909, D5 0.908, A 0.908. **D4 was chosen.**
- The margin is small (0.002). D4 was also chosen because it does what
  Decision 2 asks: relevant jobs with a flexible conflict stay in the main
  list (relevant jobs in the main list rose from 17/25 to 23/25 on 3F dev)
  without a blanket penalty.
- B and C were not adopted. They were no better than A on any development set.
- The held-out set was run once, after the choice. Nothing was tuned on it.

### Development results (tie-aware)

3F development set (FC01-FC10 x 60 jobs). Highest achievable P@5: **0.5**.

| Policy | nDCG@10 | P@5 | MRR | R@10 | Unfilled top-5 | Conflicts in top 5 | Strict violations | Relevant in main list |
|---|---|---|---|---|---|---|---|---|
| A_3e | 0.896 | 0.42 | 1.0 | 0.925 | 24 | 19 | 0 | 17/25 |
| B_career_first | 0.88 | 0.42 | 0.95 | 0.925 | 24 | 21 | 0 | 17/25 |
| C_career_level | 0.858 | 0.42 | 0.9 | 0.925 | 24 | 22 | 0 | 17/25 |
| D_flexible | 0.879 | 0.44 | 0.95 | 0.925 | 6 | 24 | 0 | 23/25 |
| D2 | 0.895 | 0.44 | 1.0 | 0.925 | 6 | 22 | 0 | 23/25 |
| D3 | 0.859 | 0.42 | 0.95 | 0.925 | 6 | 25 | 0 | 23/25 |
| **D4 (chosen)** | 0.896 | 0.44 | 1.0 | 0.925 | 6 | 24 | 0 | 23/25 |
| D5 | 0.9 | 0.46 | 1.0 | 0.925 | 6 | 19 | 0 | 23/25 |

Phase 3E development set, rules 3f.1. Highest achievable P@5: **0.529**.
Under rules 3e.1 it was nDCG@10 0.863 / P@5 0.443.

| Policy | nDCG@10 | P@5 | MRR | R@10 | Unfilled top-5 | Conflicts in top 5 | Relevant in main list |
|---|---|---|---|---|---|---|---|
| A_3e | 0.865 | 0.457 | 0.935 | 0.923 | 18 | 15 | 27/38 |
| B | 0.863 | 0.429 | 0.935 | 0.869 | 18 | 15 | 27/38 |
| C | 0.863 | 0.429 | 0.935 | 0.869 | 18 | 14 | 27/38 |
| D | 0.87 | 0.457 | 0.935 | 0.923 | 5 | 20 | 38/38 |
| D2 | 0.868 | 0.457 | 0.935 | 0.923 | 5 | 14 | 38/38 |
| D3 | 0.863 | 0.471 | 0.935 | 0.923 | 5 | 26 | 38/38 |
| **D4** | 0.868 | 0.457 | 0.935 | 0.923 | 5 | 19 | 38/38 |
| D5 | 0.863 | 0.443 | 0.935 | 0.911 | 5 | 13 | 38/38 |

Set 3A, rules 3f.1. Highest achievable P@5: **0.667**.

| Policy | nDCG@10 | P@5 | MRR | R@10 | Unfilled top-5 | Conflicts in top 5 | Relevant in main list |
|---|---|---|---|---|---|---|---|
| A_3e | 0.963 | 0.578 | 1.0 | 1.0 | 13 | 13 | 23/31 |
| B | 0.962 | 0.556 | 1.0 | 1.0 | 13 | 13 | 23/31 |
| C | 0.959 | 0.556 | 1.0 | 1.0 | 13 | 13 | 23/31 |
| D | 0.965 | 0.578 | 1.0 | 1.0 | 4 | 17 | 31/31 |
| D2 | 0.963 | 0.578 | 1.0 | 1.0 | 4 | 12 | 31/31 |
| D3 | 0.945 | 0.6 | 1.0 | 1.0 | 4 | 22 | 31/31 |
| **D4** | 0.967 | 0.578 | 1.0 | 1.0 | 4 | 17 | 31/31 |
| D5 | 0.961 | 0.578 | 1.0 | 1.0 | 4 | 12 | 31/31 |

**C2 and C9** (set 3A candidates singled out in Phase 3E):

- C2 nDCG@10: A 0.959, D4 0.972 (B 0.974, D3 0.982).
- C9 MRR is 1.0 under every policy. Its low P@5 comes from the dataset: it has
  few relevant jobs, so its ceiling is low, and that is not a ranking fault.

P@5 is close to each set's ceiling. It was not pushed towards 0.55: on sets
whose ceiling is 0.4-0.53, that number would be misleading.

### Held-out results (first and only run, FC11-FC15)

Highest achievable P@5: **0.4**.

| Policy | nDCG@10 | P@5 | MRR | R@10 | Unfilled top-5 | Conflicts in top 5 | Relevant in main list |
|---|---|---|---|---|---|---|---|
| A_3e | 0.884 | 0.4 | 0.944 | 1.0 | 11 | 11 | 8/10 |
| B | 0.9 | 0.4 | 0.944 | 1.0 | 11 | 11 | 8/10 |
| C | 0.827 | 0.36 | 0.858 | 1.0 | 11 | 11 | 8/10 |
| D | 0.904 | 0.4 | 0.944 | 1.0 | 4 | 9 | 10/10 |
| D2 | 0.919 | 0.4 | 0.944 | 1.0 | 4 | 7 | 10/10 |
| D3 | 0.904 | 0.4 | 0.944 | 1.0 | 4 | 10 | 10/10 |
| **D4 (chosen)** | 0.904 | 0.4 | 0.944 | 1.0 | 4 | 9 | 10/10 |
| D5 | 0.919 | 0.4 | 0.944 | 1.0 | 4 | 7 | 10/10 |

D4 nDCG@10 change against A per held-out candidate:

- FC11 +0.076
- FC12 0
- FC13 +0.027
- FC14 0
- FC15 0

D2 and D5 did better on the held-out set (0.919). They were **not** adopted
for that reason: switching after seeing held-out results is what Decision 1
rules out. That is a candidate for Phase 3G, on a fresh set.

### Group regressions (disclosed)

- **Career changer FC09 (3F dev): A 0.966 → D4 0.812 (−0.154).**
  - FJ22, graded 3, is labelled "Worth reviewing", because the engine cannot
    confirm years of experience from accounting work.
  - Two Strong jobs with one flexible conflict each now rank above it.
  - This is the price of Decision 2 under the current skills label. It
    points to experience reading for career changers, not to the
    preference policy.
- FC05: −0.028.
- Improvements on 3F dev: FC01 +0.028, FC02 +0.084, FC03 +0.009, FC07 +0.061.

---

## 2. AI career insight checks (mocked answers)

### Cases

- `backend/evaluation/dataset/insight_cases_phase3f.json` holds 69 mocked AI
  answers with an expected decision per item. They were frozen (commit
  `bc56597`) before the runner existed.
- **46 dev** cases on FC01, FC02, FC04, FC06 and FC09.
- **23 held-out** cases on FC11, FC12 and FC15, run once.
- Candidates without a project or role that shows a required skill were not
  used (FC03, 05, 07, 08, 10, 13, 14). They have nothing for a "fit" item to
  cite.
- 23 categories:
  - valid personalised and generic safe advice
  - invented achievements, invented projects
  - unsupported experience, incorrect skill claims, incorrect employer
    requirements
  - percentages, guessed immigration status, eligibility claims
  - invalid ids, valid ids on unrelated claims
  - malformed JSON, missing fields, overly long answers
  - contradictions of the local result
  - embedded instructions, privacy leaks, links, guarantees
- Emails and links in the case file are stored encoded ("[at]", "[:]//"),
  so evaluation data contains none. The runner decodes them.

### Results

| Measure | Dev (46 cases) | Held-out (23 cases, first run) |
|---|---|---|
| Valid items | 232 | 116 |
| Unsupported items | 36 | 18 |
| Valid items accepted | 100% | 100% |
| False rejections | 0% | 0% |
| Unsupported items rejected | 100% | 100% |
| Evidence-reference accuracy | 100% | 100% |
| Malformed answers handled | 6 of 6 | 3 of 3 |
| Privacy cases rejected | 2 of 2 | 1 of 1 |
| Private values shown | 0 | 0 |

Rejection reasons on dev, by count:

- 4 each: eligibility, link_or_markup, skill_not_in_your_evidence,
  unsupported_number
- 2 each: contradicts_local_result, guarantee, injection_echo,
  invalid_reference, malformed, not_in_posting, privacy, too_long,
  unknown_name, unsupported_claim

**What 100% means here, and does not:**

- The cases were written from templates by the person who wrote the checks,
  and the checks were adjusted on dev.
- The held-out set tests new candidates, not new phrasings.
- A real model will phrase things in ways these cases do not cover.

**Phrasing probes:** 14 extra natural-language items outside the templates.

- 12 of 14 were decided as expected.
- **2 known misses, kept visible:** "You have a strong eye for user
  experience" and "You are a fast learner" were *accepted*. They are soft,
  unverifiable praise that the checks do not catch.
- No claim of complete protection against arbitrary model behaviour is made.

---

## 3. Performance (synthetic, one machine)

`backend/evaluation/results/phase3f_benchmark.json`. Wall-clock, order of
magnitude only.

| | 100 jobs | 1,000 jobs |
|---|---|---|
| Explanation, all jobs (in-process) | 1.2 ms | 11.8 ms |
| Guidance, all jobs (in-process) | 6.2 ms | 59.1 ms |
| Trends (in-process) | 1.3 ms | 12.3 ms |
| GET /discovered-jobs/{id} (details + explanation + guidance) | 4.7 ms | 14.9 ms |
| POST /job-trends (all saved) | 3.3 ms | 17.6 ms |
| GET /dashboard (warm) | 3.9 ms | 13.7 ms |
| GET /discovered-jobs (cold / warm) | 66 / 19 ms | 628 / 182 ms |

- Reading a saved AI insight: about 1.7 ms. Asking again while it is current
  reuses it: no AI request, about 1.7 ms.
- Phase 3E figures from its own run: job details 4.2 ms / 13.9 ms; list
  cold 594.9 ms at 1,000. These are the same order; the differences are
  within run-to-run noise.
- Bundle: the main chunk grew from 390.78 kB to 396.65 kB (+5.9 kB). AI
  career insights (9.87 kB) and the trends drawer (5.08 kB) are lazy-loaded
  chunks.
  No build warning; the warning threshold was not changed.
