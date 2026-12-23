# Phase 4D.2: experience-level accuracy, requirement attribution and matching verification

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`
(local commits only: nothing pushed or merged). Waiting for the owner's
review. Phase 4E has not started.

The Phase 4D.1 review found that a sentence about **other people** could set
**this opening's** experience level: "Our senior engineers earn $150,000 a
year" gave *Level: Senior* for a Data Analyst Intern posting. Phase 4D.2
corrects the facts the posting reader gives matching:

- **whose level** a sentence states (this opening's, or someone else's);
- **whose years** a sentence states (the applicant's, other people's, or the
  organisation's);
- **required, preferred or none** for the applicant's years.

The ranking engine is not changed: the D4 policy (`flexible_steps`), its
weights, formulas, preference penalties, strict filters, skill evidence,
transferable experience, the salary exclusion and the privacy exclusions are
the same. Every ranking change that follows from the corrected facts is
measured and explained below.

## 1. Start state and backups

- Start: `2a64a9c` on `phase2-ui-redesign-sanitized` (upstream
  `origin/phase2-ui-redesign` at `2a64a9c`, `main` at `55ef9ab`), clean.
- Backup before any change:
  `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261222-230443.before-phase4d2.bundle`
  (sha256 `89eca9c7…6406b`, 8 refs).
  - `git bundle verify`: ok.
  - Restore-tested separately: `git fsck --full --strict` clean; the 4 branch tips identical; tracked files identical on every branch (main 64, phase2-ui-redesign 570, phase2-ui-redesign-sanitized 710, safety-fixes 118); checked-out files identical to the live index.
- The real database was not opened. Only its sha256 was compared, and it is unchanged (section 11).

## 2. The bug, traced

The Phase 3C.1-4D.1 reader (`services/job_understanding.py`, `_LEVELS`)
looped over four levels (`new_grad`, `entry`, `junior`, `senior`). For each
level it searched the title and then **every sentence** of the posting. It
returned the first level whose word appeared anywhere. Three faults follow
from that:

1. **Anyone's level counted.** "senior engineers", "a senior mentor", "senior leadership" and "grow into a senior role" all set *senior*.
2. **The title was not first across levels.** "Senior Software Engineer … you will mentor junior engineers" gave *junior*, because *junior* was checked before *senior*.
3. **Every number of years was the applicant's.** "Our analysts average 12 years of experience", "Learn from professionals with 8+ years" and "founded 25 years ago" became required years.

**Where the bug reached ranking.** Matching (`job_matching._job_level`) reads
the job title's own level first. The reader's level is used only when the
title states none. So:

- **D18 (Data Analyst Intern):** the explanation was wrong (*Level: Senior* in "What the posting asks for"), but the ranking was not. Matching took level 0 from "Intern" in the title.
- **H017, H018, H065, H091 ("Graduate Software Engineer … pair with senior engineers") and H037 ("Game QA Tester … Our senior producers make …"):** both were wrong. The title had no level word, so matching used the reader's *senior* (level 3). It ranked these postings as senior roles and showed "Senior - well above your level".

Baseline audit (old reader, 1,028 distinct postings of the evaluation
datasets):

- the level came from the title in 109 postings and from a sentence in 6;
- matching's level came from the title for 376, from the years for 79, from the reader's level for 5, and was absent for 568.

## 3. The evaluation came first (frozen in `0932d3d`)

Written and committed before any experience rule changed. Hashes are pinned
in `backend/test_phase4d2_evaluation.py`.

**Policy and labelling guide:**
`backend/evaluation/ground_truth/phase4d2_experience_policy.md`. It covers:
- the level taxonomy and how it maps onto matching's scale;
- what is not a level;
- the evidence hierarchy;
- conflicts;
- required, preferred and other people's years;
- the label schema;
- acceptance criteria A1-A9;
- the ranking grade rule.

**Sets** (generator: `backend/evaluation/make_experience_phase4d2.py`):
- **dev:** 111 postings (E001-E111);
- **fresh held-out:** 111 postings (F001-F111). They come from **different sentence banks**: 0 eight-word sequences are shared with dev (checked by a test);
- **regression:** 29 cases:
  - the observed postings D18, H017, H018, H037, H065 and H091;
  - the owner's report text word for word (R-4D2-BUG);
  - the owner's 22 examples (R-OWN01-22);
- **ranking set:** 8 synthetic candidates × 36 postings, with grades from the written rule (policy section 8).

**Runners:**
- `evaluation/phase4d2_experience.py`. Modes:
  - `--before`;
  - (none) for dev and regression;
  - `--heldout-once`;
  - `--heldout-original`;
  - `--check`.
- `evaluation/phase4d2_ranking.py` (`--record before|after`, `--compare`, `--check`).

**Before results** (Phase 4D.1 reader 4d1.2), recorded first:
`results/phase4d2_experience_before.json` and
`results/phase4d2_ranking_before.json`.

**Protocol:**
1. Change the reader.
2. Tune on dev and regression only.
3. Freeze the reader and record its dev results (`7de84a2`).
4. Run the held-out set once (`66f45c3`).
5. Run the original reader on the held-out set afterwards, for comparison.

**Not independent validation.** The same author (Claude) wrote the policy,
the labels, both sets and the reader. The held-out set uses different
wording, but it is the same author's idea of how postings are written.

## 4. What the reader does now

### Levels (`backend/services/experience_reader.py`, used by the reader and by matching)

| Reader value | Shown as | Matching level |
|---|---|---|
| `intern` | Internship | 0 Internship or student |
| `apprentice` | Apprenticeship | 0 |
| `new_grad` | New graduates | 1 Entry |
| `entry` | Entry level | 1 |
| `junior` | Junior | 1 |
| `mid` | Mid level | 2 Mid |
| `senior` | Senior | 3 Senior |
| `staff` | Staff or principal | 4 Lead or staff |
| `lead` | Lead | 4 |
| `manager` | Manager | 5 (engineering, software, security or data managers); **none** for a manager of another department (see section 6) |
| `director` | Director or executive | 5 Manager or director |

**Evidence hierarchy** (strongest first):

1. **The job title.**
   - "Senior Data Analyst", "Data Analyst Intern", "Graduate Software Engineer".
   - A range ("Software Engineer (Junior to Senior)") is **no level** (`level_status: "ambiguous"`).
   - These words are not levels: "Senior Care/Living/Services", "Lead Generation", "Staff Accountant/Auditor/Nurse/Writer", "Product/Project/Program/Account/Case/Property Manager", "Executive Assistant", "Supervisor".
2. **A statement about the opening itself:**
   - "This is a senior role", "The position is entry level";
   - "We are seeking a junior developer", "As a senior engineer, you will …";
   - "Ideal for new graduates", "New graduates welcome";
   - a fragment that is only the level ("Entry-level position.", "Remote, junior-friendly.").
3. **The employment type:** Internship or Co-op gives `intern`; Apprenticeship gives `apprentice`.

**Never a level:** other people ("senior engineers", "a senior mentor", "the Director of Analytics", "senior leadership"), future roles ("grow into a senior role"), academic standing ("Seniors and juniors in college may apply"), and responsibilities.

**Conflicts are recorded, not resolved.** The title keeps its level, and the
posting's conflicts list says "The job title says Junior, but the posting
says Senior." A conflict is also recorded for:
- an intern, apprentice, new-grad or entry title asking for 3 or more years;
- a junior title asking for 5 or more years.

Employment type and seniority stay separate fields.

### Years

- **Whose years** (`experience_reader.years_owner`):
  - the applicant's ("3+ years of Python experience required", "you need 2+ years");
  - other people's ("Our analysts average 12 years", "professionals with 8+ years", "engineers who have 10 years", "40 years of combined experience");
  - the organisation's ("founded 25 years ago", "a 30-year history").

  Only the applicant's years are requirements. The others are kept apart, with their quote, in `experience.not_applicant`.
- **Required, preferred and none:**
  - `min_years` / `max_years` are required years only;
  - `preferred_min_years` / `preferred_max_years` are years the posting prefers;
  - `no_experience_required` is true when the posting says no experience is needed.

  `optional` keeps its Phase 3C.1 meaning (true when experience is not required), so older clients read the same.
- **Unchanged:**
  - alternative qualifications ("Bachelor's degree or 4 years of equivalent experience" is an alternative, never years required on their own);
  - the career-change protections (transferable experience, "experience needs confirmation");
  - the Phase 3 decision that **no work history means unknown experience**.
- The Phase 3C `min_years` field (`job_requirements._min_years`) applies the same ownership check.

New fields in `experience`:
- `level_source` (`title`, `posting` or null);
- `level_status` (`stated`, `not_stated` or `ambiguous`);
- `preferred_min_years` and `preferred_max_years`;
- `no_experience_required`;
- `not_applicant`.

Version: posting reader rules **4d2.1** (was 4d1.2). The pay reader is
unchanged and stays **4d1.2**.

## 5. Results

The **acceptance targets** are A2-A7 (policy section 7). The held-out set was
run **once**, with the frozen reader.

| Measure | Dev before (4d1.2) | Dev after (4d2.1) | Regression before | Regression after | Held-out, original reader | **Held-out, frozen reader** | Target |
|---|---|---|---|---|---|---|---|
| Level accuracy, clear cases | 0.444 | 1.000 | 0.621 | 1.000 | 0.491 | **0.972** (105/108) | ≥ 0.95 |
| Level accuracy, stated levels | 0.246 | 1.000 | 0.222 | 1.000 | 0.277 | **0.954** (62/65) | reported |
| Coverage of stated levels | 0.508 | 1.000 | 0.889 | 1.000 | 0.446 | **0.954** | reported |
| Required years precision | 0.753 | 1.000 | 0.333 | 1.000 | 0.747 | **0.985** (65/66) | ≥ 0.98 |
| Required years recall | 0.859 | 1.000 | 1.000 | 1.000 | 0.862 | **1.000** (65/65) | ≥ 0.90 |
| Preferred years recall | 0.000 | 1.000 | 0.000 | 1.000 | 0.000 | **0.625** (5/8) | reported |
| "No experience" recall | 0.667 | 1.000 | 1.000 | 1.000 | 0.857 | **1.000** | reported |
| False seniority (targeted negatives) | 22 | 0 | 9 | 0 | 16 | **0** | 0 |
| … of it reaching matching | 16 | 0 | 7 | 0 | 11 | **0** | 0 |
| Invented required years | 9 | 0 | 6 | 0 | 10 | **1** | 0 (**missed**) |
| Senior/staff/lead/manager/director openings lost | 23 | 0 | 0 | 0 | 20 | **0** | 0 |
| Other people's years used | 18 | 0 | 6 | 0 | 18 | **0** | reported |
| Matching level agreement (frozen mapping) | 0.662 | 0.877 | 0.385 | 1.000 | 0.707 | **0.846** | reported |
| Cases with problems | 79 | 0 | 19 | 0 | 73 | **7** | |

**D18 (A1):** level `intern` from the title, never senior; matching level 0. Met.

**Held-out misses** (as recorded; nothing was changed after the run):

| Case | Posting | Result | Original reader |
|---|---|---|---|
| F072 | "A degree in IT, or 3 years of comparable work experience." | 3 years read as **required** (an alternative to a degree): the one invented requirement, so A6 is missed | the same error |
| F025, F082 | "We are hiring at the mid level for this opening." | level unknown (expected mid) | unknown |
| F080 | "Designed for new grads who want to start in customer-facing work." | level unknown (expected new_grad) | **right**, because it read "new grads" anywhere |
| F045, F069, F106 | "A year of … experience would be a plus." | preferred years not read | not read |

Every miss but F072 leaves a fact **unknown** rather than wrong. F072 is a
wrong requirement, and the original reader made the same error. The
alternative-qualification rule reads "Bachelor's degree or N years of
equivalent experience", but not "A degree in IT, or N years of comparable
work experience". These phrasings appear only in the held-out set, so no
rule was added for them.

**Matching level agreement** is scored against the policy's frozen mapping,
which puts every `manager` at 5. On dev the 8 disagreements are exactly the 8
department managers (Accounting, Office, Billing, Operations, Marketing, IT,
General and Clinic Manager). Matching keeps these off the scale (section 6).
The held-out disagreements are those managers plus the misses above.

## 6. Ranking impact (A9)

The matching facts changed (whose level, whose years), so
`MATCHING_RULES_VERSION` moves from **3g.3 to 4d2.1**. The ranking policy
(3f.1, D4 `flexible_steps`) and every weight and formula are unchanged.

`evaluation/phase4d2_ranking.py` measures 112 candidates in every ranking
set: 3A, 3E dev and held-out, 3F dev and held-out, 3G dev and held-out, 3G.1
dev and held-out, 3G.2 dev and held-out, and the 4D.2 set. For each
candidate it records the D4 order, nDCG@10, MRR and top-5/top-10. For each
job it records the label, conflicts, gaps, level, level source, level text,
experience status and text, and required years.

**The investigation that changed the plan.** In the first full measurement,
department managers ("Office Manager", "Marketing Manager", "Operations
Manager") were level 5, "Manager or director", as the policy's taxonomy
says. Three candidates fell by more than 0.100 nDCG@10:

| Candidate | Set | nDCG@10 | Why |
|---|---|---|---|
| RC07 (office administrator, 7 years) | 3G.2 dev | 0.995 → 0.605 | "Office Manager" (grade 3) moved from 1st to 14th: "Manager or director - well above your level" |
| HC15 (office manager, 7 years) | 3G.1 dev | 0.875 → 0.674 | "Office Manager" (grade 3) moved from 1st to 28th |
| CE20 (marketing manager, 6 years) | 3E held-out | 0.843 → 0.675 | "Marketing Manager" (grade 3) moved from 2nd to 5th |

The 4D.1 engine never ranked these titles as level 5. Only engineering,
software, security and data managers were 5. Mapping every department manager
to 5 would have **changed matching** in a way the owner's grades contradict.
After the change, a department manager is **shown** as a manager, but has no
place on the matching scale, and matching judges it from the rest of the
title or from the years asked for, as before. This is a deviation from the
frozen policy made after the freeze (policy section 2 says "every new value
maps to a matching level the engine already had", which was not true of
department managers). The deviation is disclosed here and in the commit.

Three more corrections of the same kind were made at that point. Each
restored a 4D.1 behaviour that the first version had changed:
- a research assistantship (an employment type) is no longer `intern`;
- a level that is only a fragment ("Entry-level position.", "Remote, junior-friendly.") is read as this opening's;
- "New graduates welcome" is read as this opening's.

**After (frozen reader):**

| Set | Candidates | Orders changed | Mean nDCG@10 before → after | Mean MRR before → after |
|---|---|---|---|---|
| 3A | 9 | 0 | 0.964 → 0.964 | 1.0 → 1.0 |
| 3E dev / held-out | 14 / 6 | 0 / 0 | 0.896 / 0.940 unchanged | 0.933 / 1.0 unchanged |
| 3F dev / held-out | 10 / 5 | 0 / 0 | 0.955 / 0.936 unchanged | 1.0 / 1.0 unchanged |
| 3G dev / held-out | 7 / 5 | 0 / 0 | 0.962 / 0.865 unchanged | 1.0 / 1.0 unchanged |
| 3G.1 dev / held-out | 18 / 12 | 0 / 0 | 0.882 / 0.885 unchanged | 0.963 / 0.917 unchanged |
| 3G.2 dev / held-out | 10 / 8 | 0 / 0 | 0.891 / 0.890 unchanged | 0.8 / 0.917 unchanged |
| **4D.2 ranking set** | 8 | 7 (K07, no work history, unchanged) | **0.819 → 0.871** | **0.875 → 1.0** |

No candidate fell by more than 0.100. The changes are all in the 4D.2 set.
Each one is the correction the set was built to show:
- **KS11/KD11/KI11** ("You will work alongside senior engineers … Our company has 25 years of industry experience"): no longer senior (it was level 3 from "senior engineers") and no longer 25 years required; the level is now unknown;
- **KS12/KD12/KI12** ("Our senior engineers earn …"): no longer senior; the level is now unknown;
- **KS06/KD06/KI06** ("Learn from professionals with 8+ years … 3+ years of professional experience"): 3 years required, not 8, so mid level rather than lead.

The labels, conflicts and gaps change only for those postings (13 labels,
33 conflict lists).

Per candidate (nDCG@10 before → after):
- K04, K05 and K06 (mid and senior) gain 0.134, 0.169 and 0.158. K05 and K06's MRR goes from 0.5 to 1.0: the false "senior" postings no longer come first for them.
- K03 gains 0.013.
- K01, K02 and K08 (intern and entry) lose 0.025, 0.007 and 0.026. The same six postings, now of unknown level, are no longer pushed down as senior. D4, unchanged, does not penalise an unknown level, so they now rank above openings at a stated entry level, which the frozen grades rate higher. This is the cost of a correct "unknown" in place of a wrong "senior". It is within the 0.100 limit, and the grades and D4 were not changed for it.

**RC15, HC08 and RC11** keep the same order, nDCG@10 (0.826, 0.574, 0.854)
and MRR. No job fact changed; only the level wording did ("Experience level
not clearly stated."). No work history still means unknown experience (the code is
unchanged; `test_phase3g2_matching.py::test_a_thin_profile_without_work_history_shows_no_experience_gap`
passes).

**Wording changes (no ranking effect).** The match level now says where the
level comes from:
- "Stated in the job title.";
- "Stated in the posting.";
- "Judged from the years of experience asked for.";
- "Experience level not clearly stated." (was "The posting does not make its level clear."), with ": the job title gives a range" when that is why.

A level conflict the posting reader recorded is said after it, as the
posting says it, and never resolved (commit `e2be15d`):
- "Entry level - one step above your level. Stated in the job title. The job title says junior, but the posting says senior.";
- "Internship - matches your level. Stated in the job title. The posting is an internship but asks for 5+ years of experience.".

The status, the label and the ranking are unchanged: the match already listed
"The posting contradicts itself" under "Unable to verify". The ranking record
after was re-recorded, and only the level texts of the 23 postings with a
recorded conflict changed.

When experience is not required, the experience text says which kind:
- "2 years of experience preferred, not required.";
- "The posting says no experience is required.".

The status is unchanged (`not_required`).

## 7. How it is shown

The design is unchanged. The texts come from the backend, so every view that
shows a match shows the same words: the Discover card and details, the match
details, "What the posting asks for", application preparation (the Job match
section) and the dashboard trends.

**"What the posting asks for"** (`frontend/src/requirements.js`):
- *Level: Internship* — from the job title;
- *Level: Senior* — with the posting's words quoted when the posting states it;
- *Level: Not clearly stated (the job title gives a range)*;
- *Experience: At least 3 years*;
- *Experience: 2 years preferred, not required*;
- *Experience: No experience needed*.

A conflict between the title and a statement, or between the level and the
years, is listed under "Unclear or contradictory", and the match details say
it too (section 6).

Compatibility:
- A level value the page does not know shows nothing, as an unknown level did before.
- An older response without the new fields reads as before.

**Cache and saved work:**
- Matching results are cached in memory by `MATCHING_RULES_VERSION`, so the new version recomputes them. There is no database cache, and there is no schema change.
- Saved AI insights made with 3g.3 are shown as outdated ("matching rules changed"), never regenerated or overwritten.
- AI analyses and saved application materials are not touched. Materials use their own fingerprint (title, company, description).

## 8. Salary regression (A8)

- **Pay readings identical** to the Phase 4D.1 reader on **935** synthetic postings: every evaluation dataset except the 4D.2 held-out set, which is checked by its runner's per-case salary hash.
  - The comparison covers `salary`, `compensation`, `supplementary_compensation` and `compensation_not_pay`.
  - The old tree was `git archive 0932d3d`.
- **Phase 4D.1 salary evaluation:** dev (113 cases) and regression (70 cases) evaluated in memory are identical to `results/phase4d1_salary_after_freeze.json` apart from the posting reader's version.
  - False claims remaining: 0. The four Phase 4D false claims stay corrected.
  - The 4D.1 runner's `--after-freeze` mode was **not** run, because it would rewrite that frozen file.
- **The 4D salary labels** (results/phase4d2_current/phase4d_salary.json) differ from the Phase 4D.1 record only in the reader version named in `reader`. The test checks this.
- No fresh salary sample was made (optional in the brief). No salary rule changed.

## 9. Performance

`backend/evaluation/benchmark_phase4d2.py` measures everything the Phase 4D.1
benchmark measures, plus:
- `experience_text_ms`: the posting reader on experience-heavy texts;
- `experience_match_ms`: the job side of matching (`build_job`).

Phase 4D.1 (a git archive of `0932d3d`) and Phase 4D.2 (`d6e9b1a`) ran on the
same synthetic inputs, on the same machine, one after the other. Results are
in `results/phase4d2_benchmark.json`.

| Measure | 1,000 saved | 10,000 saved | 20,000 saved |
|---|---|---|---|
| Find & Save (`save_new_ms`) | 6,182 → 6,076 ms (-2%) | 61,844 → 60,701 ms (-2%) | 123,781 → 121,727 ms (-2%) |
| Discover list, full (`list_ms`) | 828 → 846 ms (+2%) | 8,305 → 8,499 ms (+2%) | 16,884 → 17,244 ms (+2%) |
| Discover list, compact | 749 → 769 ms (+3%) | 7,547 → 7,766 ms (+3%) | 15,116 → 15,521 ms (+3%) |
| Details of one job | 50 → 50 ms | 5,169 → 5,361 ms (+4%) | 10,326 → 10,720 ms (+4%) |
| Dashboard | 582 → 602 ms (+3%) | 5,974 → 6,164 ms (+3%) | 11,953 → 12,329 ms (+3%) |
| Trends | 51 → 51 ms | 9,165 → 9,551 ms (+4%) | 18,353 → 19,093 ms (+4%) |
| Duplicate review, grouping, sources | within ±2% | within ±2% | within ±2% |
| Salary of every saved posting | 322 → 337 ms (+5%) | 3,202 → 3,378 ms (+5%) | 6,437 → 6,747 ms (+5%) |
| Posting reader, pay-heavy texts | 366 → 380 ms (+4%) | 3,636 → 3,778 ms (+4%) | 7,294 → 7,575 ms (+4%) |
| Posting reader, experience-heavy texts | 324 → 352 ms (+9%) | 3,225 → 3,506 ms (+9%) | 6,496 → 7,078 ms (+9%) |
| Job side of matching | 452 → 483 ms (+7%) | 4,506 → 4,813 ms (+7%) | 9,085 → 9,680 ms (+7%) |

Sizes and memory:
- Response sizes are unchanged (+0.02%: longer level texts).
- Peak memory is within 2%.
- The compact-1/full-1 responses and their fields are unchanged.

Notes:
- The reader costs about 0.03 ms more per posting (0.32 → 0.35 ms on experience-heavy texts).
- A first run, before the speed change in `d6e9b1a`, measured the reader 21% slower. The change skips the statement patterns for sentences with no level word, and gives the same answers.
- Find & Save is slightly faster: it is dominated by the database, and the difference is within run-to-run variation.
- Each size below 10,000 is the median of three runs; 10,000 and 20,000 are one run each.
- No caching or pagination was added (Phase 4F).

## 10. Verification

At the final commit (the log is in the review folder, `verification.log`):
- backend: 2,359 tests pass;
- frontend: 573 tests pass in each of six time zones (UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu, Pacific/Pago_Pago, Pacific/Kiritimati);
- lint: clean; the production build succeeds;
- historical evaluations: see section 11. Three print DIFFERENT or CHANGED (3C.1, 4C freshness and its variants, 4D salary). They do so at `2a64a9c` too: these are the original files 4D.1 kept, and the current behaviour is recorded in `phase4d1_current/` and `phase4d2_current/`, which reproduce exactly;
- the 4B duplicates, the 4C salary changes, the 4D reliability and the 4D.1 salary checks reproduce exactly;
- the Phase 4D.2 runners (`phase4d2_experience`, `phase4d2_ranking`, `phase4d2_history`) reproduce with `--check`. The held-out set is re-read, never re-recorded.

## 11. Tests, history and changed assertions

**New tests:**
- `backend/test_phase4d2_experience.py` (30): the bug; mentions that are not this opening's level; genuine senior and management roles; title ranges; title-versus-statement conflicts; department managers; whose years; required, preferred and none; alternative qualifications; the match texts, conflicts included; the frontend fixture;
- `backend/test_phase4d2_evaluation.py` (8): the frozen files and results pinned; the held-out set run once; its numbers as recorded, misses included;
- `frontend/src/phase4d2.test.js` (9): reads the backend's fixture `phase4d2_experience.json`.

**Changed assertions** (each explained in place). Version strings only:
- matching 3g.3 → 4d2.1: `test_job_analysis.py`, `test_populated_migrations.py`, `test_phase3g_ranking.py`, `phase3f.test.js`;
- posting reader 4d1.2 → 4d2.1: `test_job_understanding.py`, `test_phase4d1_salary.py`, `phase4d1.test.js`. The pay reader's own 4d1.2 is now asserted separately.

**Historical results.** No original file was rewritten. The current results
are recorded separately in `results/phase4d2_current/` by
`evaluation/phase4d2_history.py`, which lists every difference.

| File | Difference with rules 4d2.1 |
|---|---|
| 3E dev, 3E 3A set, 3F dev, 3G dev | none |
| 3G.1 dev, 3G.2 dev | the recorded matching version only (pinned byte for byte; the test checks that nothing else differs) |
| 4C freshness and its variants | none |
| 4D salary labels | the reader version named in `reader` |
| 3C.1 job understanding | 20 leaves, all in `experience.level`. Every one is a difference of taxonomy or hierarchy between the 3C.1 labels and the 4D.2 policy: <ul><li>intern titles (D02, D09, D10, D11 and others) now give `intern` where 3C.1 labelled no level;</li><li>K06 "Electrical Apprentice" gives `apprentice`;</li><li>K02 "Junior Data Analyst … recent graduates encouraged", E10 "Associate … Recent graduates welcome" and E20 "Software Engineer I … Entry-level role for new graduates" give the title's level (`junior`, `entry`) where 3C.1 labelled `new_grad`, the same matching level 1;</li><li>K08 "2027 Technology Analyst Program (new graduates)" is a miss: the title states no level the reader knows, and the heading line "(new graduates)" is not read.</li></ul> |

The pre-4D.2 files reproduce exactly at their own version. In a clone with
the four code commits reverted:
- every Phase 3-4D.1 evaluation gives the same output as at `2a64a9c`;
- the Phase 4D.1 history record reproduces exactly;
- the backend suite passes (2,329 tests), and the frontend suite passes (564 tests: the 9 Phase 4D.2 tests went with the revert).

## 12. Rollback

The change is four focused code commits:
- `4bc1766`: reader and matching, with their tests and fixtures;
- `60f0e09`: the requirements display;
- `d6e9b1a`: the reader speed change (no behaviour change);
- `e2be15d`: the conflict said in the match details.

`git revert e2be15d d6e9b1a 60f0e09 4bc1766` restores the Phase 4D.1
behaviour. This was demonstrated at the final commit in a temporary clone:
- the four reverts applied without conflicts;
- reader 4d1.2 and matching 3g.3 came back, and `experience_reader.py` was gone;
- `phase4d2_experience --check` reproduced the before results and the held-out original results byte for byte;
- `phase4d2_ranking --check` reproduced the before ranking;
- every Phase 3-4D.1 evaluation gave the same output as at `2a64a9c`, and the Phase 4D.1 history record reproduced exactly;
- the backend suite passed (2,329), and the frontend suite passed (564).

The results files stay: they record what each version did.

## 13. Database, privacy and network

- No schema change and no migration.
- The real database was not opened. Its sha256 is unchanged (checked before and after).
- Every evaluation, test and screenshot ran on synthetic data in temporary folders with `JOB_AGENT_TESTING=1`.
- No credentials, resume or `.env` were read.
- No provider, AI, email or job link was contacted.
- The screenshot backends refuse and log every outside connection: 0 were attempted.

## 14. Limitations

- **One invented requirement on the held-out set (F072).** An alternative to a degree written as "A degree in IT, or 3 years of comparable work experience" is read as years required. The original reader did the same.
- **Phrasings the rules do not know leave the level or the preferred years unknown:**
  - "hiring at the mid level", "Designed for new grads", "A year of … experience would be a plus";
  - "Required: React, TypeScript, CSS, 2+ years." (the years at the end of a skill list, not read before either);
  - a heading such as "Technology Analyst Program (new graduates)".
- **Same-author data.** The policy, labels, sets and reader are by the same author, so the results are not independent validation. Real postings will contain wording that none of these sets has.
- **A post-freeze deviation:** department managers have no matching level. This keeps 4D.1's matching, against the frozen policy's mapping (section 6).
- **A disclosure:** before the held-out run, a script that compared the reader's two years fields was run over every dataset file, the held-out file included. It printed the new reader's years values for about 28 held-out cases (values only, no scores or labels). No rule was changed because of it, and the held-out run itself was made once.

## Phase 4D.2.1

The owner accepted Phase 4D.2 subject to one correction: F072, the
invented requirement above. Phase 4D.2.1 reads, matches and shows
degree-or-experience alternatives (rules 4d21.1) and records the owner's
nine decisions on this phase. This document and its results are unchanged.
See `docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`.
