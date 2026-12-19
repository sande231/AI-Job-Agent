# Phase 3E: labels and ranking policy

Rules version `3e.1` (`services/job_matching.py`). Policy version `3e.1`
(`services/job_ranking.py`). This document gives the exact conditions.
The code says "exact conditions in docs/PHASE3E_RANKING_POLICY.md"; when
one changes, the other changes with it, and the version is bumped.

- **No weights, no totals, no percentages.**
  - A label comes from a fixed sequence of conditions.
  - The order is lexicographic: each key decides only between jobs that
    are equal on every key before it.
- **Labels are not probabilities.** They are never a chance of an
  interview or an offer. The app says so under every explanation.
- **Old AI scores are kept but never reused.** They stay as the AI's own
  number, in a separate "AI analysis (optional)" section. They are never
  read as a local label or used in the order. The old score filter is
  now called "AI score 70+", and the old sort is "Highest AI score".

## 1. Inputs to a label

For the requirement basis (required skills; or, when the posting has no
required section, the skills it names):

- `n`: the number of requirement units;
- `covered`: units that are Verified match or Listed skill;
- `verified`: units that are Verified match (work, projects, research,
  teaching, coursework, certification).

Related skill, Partly supported, Needs review, No evidence found and
Excluded are not covered.

Other inputs:

- **gaps**: requirements the profile clearly does not meet:
  - experience "below" (stated years in the job's area under the
    asked minimum);
  - a degree or graduation window that is "gap" or "in_progress" (an
    expected degree where a completed one is required, except for
    internships);
  - a level well above the candidate's ("This is a senior role; your
    level is lower"), unless experience is already a gap.

  Missing information is never a gap.
- **career**: aligned / related / background / unknown / different
  (PHASE3E_MATCHING_ENGINE.md §6).
- **settled**: experience is not "uncertain" (for example, years only in
  another field, or unclear dates).
- **contradictory**: the posting contradicts itself (for example "entry
  level" with "5+ years").
- **level fits**: the job's level is aligned with the candidate's, or
  unknown.

## 2. The technical label (before preferences)

Checked in this order; the first that applies wins:

1. **Not enough information** when either:
   - the posting has too little text (under 12 words) and nothing was
     read from it; or
   - nothing was read and the title names no known area; or
   - the profile is empty (no skills, no resume, no career areas).
2. **Limited alignment** when either:
   - the job is in a **different** career area; or
   - there are **two or more gaps**.
3. **Strong alignment** when all of these hold:
   - the career area is aligned;
   - `n ≥ 2`, and every unit is covered;
   - at least half of them are verified;
   - there are no gaps;
   - experience is settled, and the posting is not contradictory.
4. **Good alignment** when all of these hold:
   - the career area is aligned or related;
   - there are no gaps;
   - the job is at the candidate's level, unless the area is aligned;
   - experience is settled, and the posting is not contradictory;
   - and one of these skill conditions:
     - `n ≥ 2` and at least half covered;
     - `n = 1`, covered, with an aligned area and a fitting level;
     - `n = 0`, with an aligned area and another check met (education,
       experience or level).
5. **Worth reviewing** when there is at most one gap, and at least one
   of these holds:
   - at least one unit covered;
   - no skills named, but the career area is known;
   - the area is aligned and the posting names three or fewer skills.
6. Otherwise **Limited alignment**.

Then preferences:

- A **Strong**, **Good** or **Worth reviewing** job with a conflict in a
  *hard* preference becomes **Preference conflict**. The hard
  preferences are work arrangement, location, employment type and
  experience level.
- The technical label is kept and shown: "Good alignment on skills and
  experience, but it conflicts with your work arrangement."
- A Limited job stays Limited.

Excluded keywords:

- they do not change the label; they set `excluded`, and the job goes
  last under Other saved;
- the job is marked "Contains a keyword you excluded";
- it is never deleted.

## 3. What each label means (shown in the app)

| Label | Shown text | Where |
|---|---|---|
| Strong alignment | Every required skill the posting names is matched, at least half of them shown in your work, projects or studies, in one of your career areas, with no gap found. | Recommended |
| Good alignment | Most of what the posting asks for is matched, in one of your career areas or a related one, with no gap found. | Recommended |
| Worth reviewing | Some of what the posting asks for is matched. Worth a look - read the details before deciding. | Recommended |
| Preference conflict | Your skills align, but the job conflicts with a preference you set (work arrangement, location, employment type or level). Shown, never hidden. | Other saved |
| Limited alignment | Little of what the posting asks for is matched, it is in a different career area, or the posting asks for more than your profile shows. | Other saved |
| Not enough information | The posting, or your profile, says too little to compare. | Other saved |

- The coverage text is factual: "3 of 4 required skills matched", "1
  requirement needs review", "0 of 2 preferred skills matched".
- Nothing is hidden. "Other saved" is a tab, and every filter shows its
  counts and can be cleared.

## 4. The order (policy `default`)

| # | Key | Direction |
|---|---|---|
| 1 | has an excluded keyword | no before yes |
| 2 | label | Strong, Good, Worth reviewing, Preference conflict, Limited, Not enough information |
| 3 | gaps | fewer first |
| 4 | required units not covered (no evidence, needs review, excluded) | fewer first |
| 5 | required units covered | more first |
| 6 | of them verified | more first |
| 7 | career area | aligned, related, background, unknown, different |
| 8 | preferred skills covered | more first |
| 9 | preference mismatches (hard and soft) | fewer first |
| 10 | preferences aligned | more first |
| 11 | posting date | newer first |
| 12 | job id | stable |

- Jobs equal on keys 1–10 are **tied**.
  - The details say "equal to the next job on every check; ordered by
    posting date, then by when it was saved".
  - The evaluation reports tie-aware metrics: the expected value over
    every order of the tied jobs.
- `rank` and `tied_with_next` come with every result, so Discover, the
  details panel and the Dashboard show the same position.

### Why this order

- **Label first.** The label already contains the decisive facts: area,
  gaps, coverage and preference conflicts. A user who sees "Good" above
  "Strong" would rightly distrust the list.
- **Gaps before coverage.** A clearly unmet requirement (a degree the
  person does not have yet, a senior level) matters more than one more
  matched skill.
- **Missing before covered.** Between two jobs, the one with fewer
  unmatched requirements is closer. This is the only place where
  posting length matters, and it is a known weakness (C6 below).
- **Verified after covered.** Shown use counts more than a listed skill,
  but a student's listed skills are real. They still count as covered
  (Decision 2).
- **Career after skills.** Within one label, skills separate jobs better
  on the development data (see the alternatives below).
- **Soft preferences last.** They change the order among similar jobs
  only, as the Profile page says.
- **Posting date, then id.** A newer posting is more likely to be open.
  The id makes the order identical on every request.

### Alternatives measured (development set only, before the held-out run)

| Policy | Difference | Dev P@5 | Dev nDCG@10 | Dev R@10 | Conflicts in top 5 | Decision |
|---|---|---|---|---|---|---|
| **default** | as above | **0.443** | 0.863 | **0.923** | **15** | chosen |
| career_first | career area right after the label | 0.414 | 0.862 | 0.869 | 15 | lower P@5 and recall |
| preferences_last | preference conflicts are not a label, only a late key | 0.457 | 0.863 | 0.899 | 28 | nearly twice the conflicts in the top 5; jobs the user said they do not want rise |

**Held-out first run** (rules frozen; results seen once):

| Policy | P@5 | nDCG@10 | R@10 |
|---|---|---|---|
| default | 0.533 | 0.901 | 0.972 |
| career_first | 0.533 | 0.904 | 1.000 |
| preferences_last | 0.567 | 0.898 | 1.000 (11 conflicts in the top 5) |

- career_first is slightly better on the held-out set: nDCG@10 +0.003,
  and recall 1.0. It was not adopted. The choice was made on the
  development set before the held-out run. Switching after seeing
  held-out results would tune on the test.
- The difference is spread over five candidates and goes both ways:
  - CE16: nDCG@10 0.906 → 0.938, recall 0.833 → 1.0;
  - CE19: 0.692 → 0.700; CE17: 0.988 → 0.990;
  - CE15: 0.900 → 0.880; CE18: 0.936 → 0.933.

  The next dataset should decide.
- Both alternatives stay in `job_ranking.POLICIES` for that comparison.
  The app always uses `default`.

## 5. Known weaknesses

- **Counts, not proportions (key 5).** C6 (3A set): J39 ("3 of 4", one
  partly supported, grade 1) ranks above J07 ("2 of 2", grade 2),
  because the partly supported unit counts as neither covered nor
  missing. nDCG@10 0.983 → 0.970.
- **"Worth reviewing" above "Preference conflict".**
  - CE02: JE21 (Worth reviewing, 0 of 2 skills, grade 0) ranks above
    JE78 (grade 3, conflicts with the work arrangement).
  - This is by design: the user said they do not want onsite work. But
    it is the largest single regression (−0.047 nDCG@10).
- **Incomplete profiles** (CE09):
  - with no career areas, titles or roles, the area is "unknown", and
    every job with any matched skill is "Worth reviewing";
  - the order then depends on skills alone (nDCG@10 0.288);
  - the app says "Add career areas or preferred job titles to compare
    areas of work." rather than guessing.
- **Nontechnical postings** have few catalog skills. Their labels rest
  on career area, level and education.

## 6. Phase 3F: flexible and strict preferences (rules 3f.1)

Decision 2 in Phase 3F changed one part of the policy. Full numbers are in
[PHASE3F_EVALUATION.md](PHASE3F_EVALUATION.md).

**What changed:**

- **Flexible preferences ("Prefer", the default).**
  - A conflict no longer puts a job in its own tier below every
    conflict-free job.
  - Each flexible conflict moves the job **one step down** the skills
    order (policy `D4_flexible_steps`).
  - A Strong job with one conflict sits with Good jobs, not below every
    "Worth reviewing" job. This fixes the CE02 weakness in §5.
- **Strict preferences ("Only show these").**
  - The user chooses them per preference in Profile.
  - A conflicting job leaves Recommended and appears under "Other saved
    → filtered out", with the reason.
  - Existing profiles stay flexible: nothing was converted.
- **Excluded keywords.**
  - "Exclude", the default and the same as 3E, moves the job out of
    Recommended.
  - "Warn only" keeps it in Recommended with a warning.
- **Never deleted, never filtered for unknowns.** Filtered jobs are kept
  and one click away. Unknown details never filter or penalise a job.
- **Labels are unchanged.** The skills label (Strong / Good / Worth
  reviewing / …) never includes preferences. Preferences are shown as a
  second, separate dimension.

**What did not change:**

- The ordered comparison keys within a step: label, required coverage,
  career area, level, recency.
- Career-area-first (B) and career-then-level (C) were evaluated and
  **not** adopted. Neither beat A on any development set, and C regressed
  on two held-out candidates.

**How D4 was chosen (disclosed):**

- It had the highest mean nDCG@10 over the three development sets among
  the variants that implement Decision 2: D4 0.910, A 0.908.
- The rule was written down after the first development numbers were
  seen. The held-out set (FC11-FC15) was run once, after the choice.
- On the held-out set, D4 scored 0.904 against A's 0.884. D2 and D5 scored
  0.919 but were not switched to.

## 7. Phase 3G: D4 against D2 and D5 on a fresh set

- The selection rule was committed before any comparison
  (`ground_truth/phase3g_selection_rule.md`).
- On 3G dev, D2 gained +0.006 nDCG@10 and D5 +0.005, below the +0.010
  limit. Both also changed C2 on the 3A set. **D4 stays; nothing is
  proposed** (`results/phase3g_decision.json`).
- The held-out set was run once, after the decision: D4 0.847, D2 0.796,
  D5 0.795, A 0.753.
- See [PHASE3G_EVALUATION.md](PHASE3G_EVALUATION.md).

**Known regression:**

- Career changer FC09: nDCG@10 0.966 → 0.812.
- Its best job is labelled "Worth reviewing", because years of experience
  cannot be confirmed from non-technical work, so two Strong jobs with a
  conflict now rank above it.
- The fix belongs in experience reading, not in the preference policy.

Rules versions: matching `3f.1`, insight `3f.1`. Phase 3E results under
`3e.1` are preserved (`phase3e_dev_rules_3e1.json`, hash-pinned).
