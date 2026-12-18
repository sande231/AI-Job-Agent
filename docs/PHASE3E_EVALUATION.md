# Phase 3E: evaluation

Offline comparison of five ways of ordering the same saved jobs, on
synthetic data, with tie-aware metrics. Run with
`venv/bin/python -m evaluation.phase3e` (writes the dev and 3A-set
results; `--check` reproduces them exactly; the tests do the same).
The engine and policy are described in
[PHASE3E_MATCHING_ENGINE.md](PHASE3E_MATCHING_ENGINE.md) and
[PHASE3E_RANKING_POLICY.md](PHASE3E_RANKING_POLICY.md).

**What these numbers are not.**

- The candidates, jobs, grades and rules were all written by one
  author. This is not an independent evaluation.
- The postings are synthetic, so nothing here is a real-world accuracy
  figure.
- No real AI model was called. The AI analysis is not part of the
  comparison.

## 1. Data

| Set | Candidates | Jobs | Graded pairs | Notes |
|---|---|---|---|---|
| Phase 3E development | 14 (CE01–CE14) | 80 | 1,120 | groups: student 4, experienced 3, career changer 3, recent graduate 1, keyword-heavy 1, nontechnical 1, incomplete 1 |
| Phase 3E held-out | 6 (CE15–CE20) | 80 | 480 | experienced 2, student 2, career changer 1, nontechnical 1 |
| Phase 3A set (unchanged) | 9 (C1–C9) | 44 | 396 | C9 kept in every mean |

- **Phase 3E grades.** 1,600 pairs: 33 grade 3, 25 grade 2, 85 grade 1
  and 1,457 grade 0 (ungraded means 0).
  - The grades were written before any Phase 3E rule
    (`evaluation/ground_truth/phase3e_relevance_guide.md`). They were
    frozen in commit be3fd50 and are checked by hash in the tests.
  - Grades leave out preferences and legal eligibility by design.
    Preferences are checked separately, against 42 hand-written
    expectations (34 dev, 8 held-out), for clear cases only.
- **Jobs.** 56 development jobs (JE01–JE56) and 24 held-out jobs
  (JE57–JE80). Each set of candidates is ranked against all 80 jobs.
- **Disclosure.** Because of that, the development runs also ranked the
  24 held-out jobs for the development candidates. What was truly
  unseen during rule writing:
  - the six held-out candidates;
  - their grades;
  - every held-out result.

  Before the held-out run, the 3C.1 readings and the 3D evidence of the
  held-out inputs were printed to check that they loaded. No ranking,
  label or metric of a held-out candidate was looked at before the run.
- The original Phase 3A dataset and its grades are unchanged.

## 2. The five systems

| | System | What it uses |
|---|---|---|
| A | legacy keyword | `job_matcher.analyze_job`: share of the candidate's skills the description names (the old `/match-job`) |
| B | basic coverage | share of the job's catalog skills the candidate lists (the Phase 3A probe) |
| C | requirements | Phase 3E requirement units (groups count once, required before preferred), every listed skill counted alike |
| D | evidence | C with Phase 3D evidence: keyword-list-only skills need review and do not count; verified evidence breaks ties |
| E | full | D plus career area, level, experience, education, all nine preferences and the labels, in the app's order (policy `default`) |

- **The app's previous order is not among A–E.** Before 3E the app
  ordered jobs by the saved AI score. That needs a real model, and no
  paid AI request was made. A is the legacy keyword matcher, the only
  earlier order that can be run offline. The 3A baseline's mocked AI
  replies measure reply handling, not ranking quality, so they are not
  used here.
- **Fixed vs tie-aware metrics.**
  - *Fixed*: each system's own stable order.
  - *Tie-aware*: jobs a system cannot tell apart are treated as a random
    order, and the expected value is exact
    (`evaluation/metrics.tie_aware_metrics`).
- **Relevant** means grade 2 or 3. nDCG uses the gain 2^grade − 1.
- **Recommendations.**
  - "Recommended" means a score above 0 (A, B), at least one covered
    requirement (C, D), or a label of Strong, Good or Worth reviewing,
    not excluded (E).
  - Top-5 places that only non-recommendations could fill are
    **unfilled**.
- **Best possible P@5**, given how few relevant jobs some candidates
  have: dev 0.529, held-out 0.633, 3A set 0.667.

## 3. Development set (rules tuned on this set)

| System | P@5 | nDCG@5 | nDCG@10 | MRR | R@10 | P@5 fixed | nDCG@10 fixed | irrelevant in top 5 | conflicts in top 5 | unfilled top 5 | coverage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_legacy_keyword | 0.340 | 0.631 | 0.661 | 0.719 | 0.719 | 0.314 | 0.662 | 34 | 36 | 3 | 0.974 |
| B_basic_coverage | 0.241 | 0.421 | 0.500 | 0.464 | 0.769 | 0.243 | 0.514 | 42 | 48 | 3 | 0.974 |
| C_requirements | 0.320 | 0.616 | 0.638 | 0.707 | 0.685 | 0.300 | 0.635 | 33 | 39 | 4 | 0.947 |
| D_evidence | 0.341 | 0.671 | 0.702 | 0.776 | 0.756 | 0.329 | 0.701 | 31 | 38 | 8 | 0.947 |
| E_full | 0.443 | 0.858 | 0.863 | 0.935 | 0.923 | 0.443 | 0.868 | 21 | 15 | 18 | 0.711 |
| E_alt_career_first | 0.414 | 0.853 | 0.862 | 0.935 | 0.869 | 0.414 | 0.866 | 24 | 15 | 18 | 0.711 |
| E_alt_preferences_last | 0.457 | 0.865 | 0.863 | 0.935 | 0.899 | 0.457 | 0.868 | 24 | 28 | 31 | 0.711 |

Unsupported skill claims in the top 5: A 11, B 5, C 10, D 1, E 0

Preference expectations: 33 / 34 agree; disagreements: [{"candidate": "CE03", "job": "JE04", "field": "employment_type", "expected": "aligned", "engine": "unknown", "text": "The posting does not say full-time or part-time."}]

By group, nDCG@10 (tie-aware) A -> E:

| Group | A | D | E | E career_first | E preferences_last |
|---|---|---|---|---|---|
| student | 0.770 | 0.710 | 0.876 | 0.849 | 0.897 |
| recent_graduate | 0.903 | 0.889 | 0.953 | 0.963 | 0.963 |
| experienced | 0.901 | 0.777 | 0.907 | 0.916 | 0.891 |
| career_changer | 0.750 | 0.838 | 0.915 | 0.911 | 0.879 |
| keyword_heavy | 0.000 | 0.958 | 0.934 | 1.000 | 1.000 |
| nontechnical | 0.041 | 0.000 | 0.939 | 0.939 | 0.939 |
| incomplete | 0.269 | 0.288 | 0.288 | 0.288 | 0.288 |

Per candidate (tie-aware), A -> E:

| Candidate | A P@5 | E P@5 | A nDCG@10 | E nDCG@10 | A MRR | E MRR | change |
|---|---|---|---|---|---|---|---|
| CE01 | 0.500 | 1.000 | 0.692 | 0.973 | 1.000 | 1.000 | better (+0.281) |
| CE02 | 0.700 | 0.800 | 0.924 | 0.877 | 1.000 | 1.000 | REGRESSION (-0.047) |
| CE03 | 0.600 | 0.400 | 0.903 | 0.953 | 1.000 | 1.000 | better (+0.050) |
| CE04 | 0.400 | 0.600 | 0.838 | 0.834 | 1.000 | 1.000 | same (-0.004) |
| CE05 | 0.200 | 0.400 | 0.495 | 0.870 | 0.457 | 1.000 | better (+0.375) |
| CE06 | 0.400 | 0.400 | 0.908 | 0.937 | 1.000 | 1.000 | better (+0.029) |
| CE07 | 0.000 | 0.400 | 0.000 | 0.934 | 0.027 | 1.000 | better (+0.934) |
| CE08 | 0.008 | 0.200 | 0.041 | 0.939 | 0.044 | 1.000 | better (+0.898) |
| CE09 | 0.000 | 0.000 | 0.269 | 0.288 | 0.043 | 0.096 | better (+0.019) |
| CE10 | 0.400 | 0.400 | 0.848 | 0.938 | 1.000 | 1.000 | better (+0.090) |
| CE11 | 0.450 | 0.400 | 0.758 | 0.952 | 0.750 | 1.000 | better (+0.194) |
| CE12 | 0.200 | 0.200 | 0.986 | 0.983 | 1.000 | 1.000 | same (-0.003) |
| CE13 | 0.300 | 0.400 | 0.880 | 0.905 | 1.000 | 1.000 | better (+0.025) |
| CE14 | 0.600 | 0.600 | 0.707 | 0.701 | 0.750 | 1.000 | REGRESSION (-0.006) |

### Rules added or changed on the development data

Each change was made after reading a development result. Each one is a
general rule with its own unit test, never a per-candidate exception:

- **Not enough information.** A posting is labelled this only when
  nothing at all was read from it: either it is under 12 words, or no
  area is named.
- **Related career area.** A related area gives "Good" only at the
  candidate's level.
- **Single skill.** A posting naming one skill gives "Good" only with an
  aligned area and a fitting level.
- **Years in another field.** Years of work in a different area are
  "uncertain", not "meets", and they block Strong and Good.
- **Contradictory postings** (entry level with 5+ years) are capped at
  Worth reviewing.
- **Strong** requires settled experience.
- **Remote limited to a place** gets a note shown whatever the
  preferences (`location_note`).

No relevance grade or preference expectation was changed.

## 4. Held-out first run (rules 3e.1, frozen)

- Recorded once, in commit 931f450:
  `evaluation/results/phase3e_heldout_first_run.json`.
- SHA-256 `2f0b41ac…c5ecc` is pinned in `test_phase3e_evaluation.py`.
  `--heldout-first-run` refuses to write it again.
- Every later engine change was re-run against the held-out data, and
  each run gave the identical first-run result. This includes the
  ignored-evidence fix, evidence dedupe and the text fixes; it was
  checked again for this report.

| System | P@5 | nDCG@5 | nDCG@10 | MRR | R@10 | P@5 fixed | nDCG@10 fixed | irrelevant in top 5 | conflicts in top 5 | unfilled top 5 | coverage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_legacy_keyword | 0.472 | 0.622 | 0.693 | 0.810 | 0.939 | 0.467 | 0.652 | 11 | 12 | 0 | 1.000 |
| B_basic_coverage | 0.274 | 0.381 | 0.479 | 0.480 | 0.615 | 0.233 | 0.383 | 18 | 20 | 0 | 0.850 |
| C_requirements | 0.393 | 0.559 | 0.612 | 0.683 | 0.799 | 0.400 | 0.601 | 13 | 19 | 0 | 0.850 |
| D_evidence | 0.427 | 0.589 | 0.625 | 0.683 | 0.805 | 0.467 | 0.621 | 12 | 18 | 0 | 0.850 |
| E_full | 0.533 | 0.857 | 0.901 | 1.000 | 0.972 | 0.533 | 0.898 | 7 | 4 | 4 | 0.700 |
| E_alt_career_first | 0.533 | 0.857 | 0.904 | 1.000 | 1.000 | 0.533 | 0.901 | 7 | 4 | 4 | 0.700 |
| E_alt_preferences_last | 0.567 | 0.834 | 0.898 | 1.000 | 1.000 | 0.567 | 0.895 | 8 | 11 | 11 | 0.700 |

Unsupported skill claims in the top 5: A 0, B 0, C 0, D 0, E 0

Preference expectations: 8 / 8 agree; disagreements: []

By group, nDCG@10 (tie-aware) A -> E:

| Group | A | D | E | E career_first | E preferences_last |
|---|---|---|---|---|---|
| career_changer | 0.744 | 0.781 | 0.900 | 0.880 | 0.903 |
| experienced | 0.732 | 0.695 | 0.799 | 0.819 | 0.782 |
| student | 0.611 | 0.789 | 0.962 | 0.962 | 0.968 |
| nontechnical | 0.730 | 0.000 | 0.984 | 0.984 | 0.984 |

Per candidate (tie-aware), A -> E:

| Candidate | A P@5 | E P@5 | A nDCG@10 | E nDCG@10 | A MRR | E MRR | change |
|---|---|---|---|---|---|---|---|
| CE15 | 0.400 | 0.600 | 0.744 | 0.900 | 1.000 | 1.000 | better (+0.156) |
| CE16 | 0.629 | 0.600 | 0.812 | 0.906 | 0.833 | 1.000 | better (+0.094) |
| CE17 | 0.400 | 0.600 | 0.741 | 0.988 | 0.722 | 1.000 | better (+0.247) |
| CE18 | 0.400 | 0.400 | 0.482 | 0.936 | 0.306 | 1.000 | better (+0.454) |
| CE19 | 0.400 | 0.400 | 0.652 | 0.692 | 1.000 | 1.000 | better (+0.040) |
| CE20 | 0.600 | 0.600 | 0.730 | 0.984 | 1.000 | 1.000 | better (+0.254) |

- E beats A on every held-out candidate (nDCG@10 +0.04 to +0.45).
- E is the only system whose first job is relevant for every held-out
  candidate (MRR 1.0).
- Preference expectations: 8 / 8.

## 5. Phase 3A set (reproduces earlier phases)

The A fixed-order figures match the legacy values reported in 3C.1
(P@5 0.444, nDCG@5 0.753, nDCG@10 0.836 fixed; 0.766 tie-aware).

| System | P@5 | nDCG@5 | nDCG@10 | MRR | R@10 | P@5 fixed | nDCG@10 fixed | irrelevant in top 5 | conflicts in top 5 | unfilled top 5 | coverage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_legacy_keyword | 0.467 | 0.728 | 0.766 | 0.836 | 0.803 | 0.444 | 0.753 | 13 | 28 | 0 | 0.968 |
| B_basic_coverage | 0.488 | 0.690 | 0.736 | 0.707 | 0.939 | 0.489 | 0.835 | 10 | 25 | 0 | 1.000 |
| C_requirements | 0.522 | 0.750 | 0.785 | 0.836 | 0.862 | 0.533 | 0.792 | 14 | 22 | 1 | 0.968 |
| D_evidence | 0.500 | 0.686 | 0.755 | 0.771 | 0.867 | 0.511 | 0.755 | 15 | 26 | 6 | 0.968 |
| E_full | 0.578 | 0.940 | 0.963 | 1.000 | 1.000 | 0.578 | 0.963 | 9 | 13 | 13 | 0.742 |
| E_alt_career_first | 0.556 | 0.938 | 0.962 | 1.000 | 1.000 | 0.556 | 0.962 | 9 | 13 | 13 | 0.742 |
| E_alt_preferences_last | 0.578 | 0.912 | 0.935 | 1.000 | 0.978 | 0.578 | 0.935 | 7 | 22 | 22 | 0.742 |

Unsupported skill claims in the top 5: A 7, B 8, C 13, D 2, E 0

By group, nDCG@10 (tie-aware) A -> E:

| Group | A | D | E | E career_first | E preferences_last |
|---|---|---|---|---|---|
| set3a | 0.766 | 0.755 | 0.963 | 0.962 | 0.935 |

Per candidate (tie-aware), A -> E:

| Candidate | A P@5 | E P@5 | A nDCG@10 | E nDCG@10 | A MRR | E MRR | change |
|---|---|---|---|---|---|---|---|
| C1 | 0.836 | 1.000 | 0.906 | 1.000 | 1.000 | 1.000 | better (+0.094) |
| C2 | 0.500 | 0.600 | 0.810 | 0.959 | 0.750 | 1.000 | better (+0.149) |
| C3 | 0.667 | 0.800 | 0.830 | 0.901 | 1.000 | 1.000 | better (+0.071) |
| C4 | 0.533 | 0.600 | 0.955 | 0.969 | 1.000 | 1.000 | better (+0.014) |
| C5 | 0.467 | 0.800 | 0.723 | 0.942 | 1.000 | 1.000 | better (+0.219) |
| C6 | 0.400 | 0.400 | 0.983 | 0.970 | 1.000 | 1.000 | REGRESSION (-0.013) |
| C7 | 0.600 | 0.600 | 0.982 | 1.000 | 1.000 | 1.000 | better (+0.018) |
| C8 | 0.200 | 0.200 | 0.706 | 0.926 | 0.750 | 1.000 | better (+0.220) |
| C9 | 0.000 | 0.200 | 0.000 | 1.000 | 0.026 | 1.000 | better (+1.000) |

Without C9: A nDCG@10 0.862, D 0.850, E 0.958.

## 6. C2 and C9

**C9** is a marketing coordinator whose resume ends with a "Keywords"
list of technologies.

- **Before:** A and D put C9's only relevant job, J23 (Marketing
  Coordinator), far down the list, below technical jobs: nDCG@10 0.0,
  MRR 0.026 (A) and 0.024 (D).
- **Now:** E ranks J23 **first**: Worth reviewing, career area aligned,
  "The posting names no skills this app recognizes". Every technical job
  is Limited (different career area), and four empty postings are Not
  enough information.
  - nDCG@10 1.0, MRR 1.0.
  - Recommended list: J23 only.
- The plan's target ("Keyword-stuffed resume C9: technical jobs above
  0 - none in its recommended list") is **met**.
- The keyword list is not treated as dishonest. Those skills show
  "Needs review", and confirming them in Resume understanding counts
  them.

**C2** (student; preferred location set):

| System | P@5 | nDCG@10 | MRR |
|---|---|---|---|
| A | 0.500 | 0.810 | 0.750 |
| D | 0.800 | 0.981 | 1.000 |
| E | 0.600 | 0.959 | 1.000 |

- E improves on A, but is **below D for C2**.
- The cause: J11 and J43 (grade 2) are outside C2's preferred location.
  E labels them Preference conflict and lists them under Other saved,
  after the Good jobs J01 and J27 (grade 1).
- The grades ignore preferences by design, so this is the intended
  trade-off, reported rather than hidden: the user said where they want
  to work.

## 7. Per-candidate regressions (E vs A, tie-aware nDCG@10)

| Candidate | A | E | Change | Cause |
|---|---|---|---|---|
| CE02 (dev) | 0.924 | 0.877 | −0.047 | JE78 (grade 3) conflicts with the work arrangement and ranks below JE21 (Worth reviewing, grade 0): "Worth reviewing" comes before "Preference conflict" |
| CE14 (dev) | 0.707 | 0.701 | −0.006 | places 4–8 are aligned-area jobs with no matched skill (Worth reviewing), a mix of grade 1 and grade 0 |
| C6 (3A) | 0.983 | 0.970 | −0.013 | counts, not proportions: J39 "3 of 4" (grade 1) above J07 "2 of 2" (grade 2) |
| CE04, CE12 (dev) | 0.838, 0.986 | 0.834, 0.983 | −0.004, −0.003 | small; not investigated further |

- Every other candidate improves or is unchanged, including all six
  held-out candidates and C1–C9 apart from C6.
- **CE09** (incomplete profile: only the skills Python and SQL, no
  resume, areas or roles) stays weak: nDCG@10 0.288, MRR 0.096.
  - Without areas, every job with a matched skill is Worth reviewing.
  - The app asks for career areas instead of guessing.

## 8. Against the plan's targets (PHASE3_IMPLEMENTATION_PLAN.md §5)

| Target | Result |
|---|---|
| Mean P@5 ≥ 0.55 without any AI call (3A set; legacy 0.40 at the time) | **0.578** on the 3A set. On the new sets: dev 0.443 (best possible 0.529), held-out 0.533 (best possible 0.633) |
| C9: no technical job in its recommended list | met |
| Unused preferences (4 / 9) → 0 | met: all nine are used (§7 of the engine doc) |
| Unsupported skill claims in the top 5 | E 0 on every set (A: 11 dev, 7 on the 3A set) |
| Preference handling | 41 / 42 expectations. The one disagreement: CE03 / JE04, employment type. The engine says "unknown" because the posting does not say full-time or part-time; the expectation said aligned |

## 9. Performance

`venv/bin/python -m evaluation.benchmark_phase3e`
(`evaluation/results/phase3e_benchmark.json`). Synthetic data, one
machine, wall-clock milliseconds, order of magnitude only.

One candidate, matching and ranking only:

| Jobs | read postings | match | rank | serialize | cold total | warm total | response |
|---|---|---|---|---|---|---|---|
| 44 | 18.5 | 5.2 | 0.1 | 0.3 | 25.0 | 0.6 | 87 kB |
| 100 | 39.0 | 9.5 | 0.3 | 0.7 | 50.3 | 1.3 | 198 kB |
| 500 | 187.9 | 39.3 | 1.6 | 3.2 | 232.8 | 6.5 | 986 kB |
| 1,000 | 370.9 | 78.0 | 3.2 | 6.6 | 459.6 | 13.3 | 1,972 kB |

- Building the candidate takes about 1 ms. One job's full detail takes
  about 0.1 ms.
- Reading the postings (the 3C.1 reader) is about 80 % of a cold run.
  Parsed jobs are cached by content, so a warm run is 30–40 times
  faster.
- Stress cases at 500 jobs (cold):

  | Case | Time |
  |---|---|
  | long descriptions | 580 ms |
  | a large resume | 307 ms |
  | 120 skills | 234 ms |

  Peak memory for 1,000 jobs cold: 21.8 MB.

Through the API, on a temporary database:

| Jobs | list cold | list warm | dashboard warm | job details | list response |
|---|---|---|---|---|---|
| 44 | 33.2 | 9.5 | 3.8 | 4.0 | 136 kB |
| 100 | 64.4 | 19.0 | 4.1 | 4.2 | 307 kB |
| 500 | 310.6 | 87.7 | 8.7 | 8.3 | 1,526 kB |
| 1,000 | 594.9 | 192.8 | 14.7 | 13.9 | 3,051 kB |

- The list response is mostly descriptions. The compact match adds
  about 1.6 kB per job.
- In the browser (production build, 500 saved jobs, headless Chrome):
  opening Discover took about 1.1 s, including the API and rendering.
  Re-sorting 500 jobs took about 0.27 s.
- Frontend bundle: before 3E the main chunk was 511.9 kB, already over
  Vite's 500 kB warning. The 3E UI would have made it 534 kB.
  - Discover, the job details page and the preparation page are now
    loaded on demand. The main chunk is 390.8 kB, with no warning.
  - The warning threshold was not changed.

## 10. Reproducing

```
cd backend
venv/bin/python -m evaluation.phase3e --check       # dev + 3A set, exact
venv/bin/python -m evaluation.run_baseline --check  # Phase 3A baseline, unchanged
JOB_AGENT_TESTING=1 venv/bin/python -m pytest -q test_phase3e_evaluation.py
```
