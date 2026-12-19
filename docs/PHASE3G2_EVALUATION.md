# Phase 3G.2 evaluation

Synthetic data only. The rules, the evaluation data, the hand labels and
the decision rule were all written by the same author, so nothing here is
an independent judgment. The figures describe this synthetic set, not
real-world accuracy.

## 1. Frozen before any matching change

| Commit | What |
|---|---|
| 3554aa1 | A fresh regression set built for the three Phase 3G.1 held-out failures: 18 synthetic candidates (dev RC01-RC10, held-out RC11-RC18, split by whole candidate) x 40 postings. It has hand qualification grades, hand requirement labels per posting (area, level, required groups, preferred, years and what they are of) and hand candidate labels (skills, **ambiguous skills**, **months by career area**). Also committed: the label guide with the table of scheduling senses, the decision rule (8 checks, `evaluation/ground_truth/phase3g2_decision_rule.md`), `evaluation/phase3g2.py`, and **the Phase 3G.1 engine's dev results, recorded first** (`results/phase3g2_dev_engine_3g1.json`). Hashes are pinned in `test_phase3g2_evaluation.py`. |

The two engines were run on identical inputs (the same candidates, jobs,
reference date 2026-12-01 and D4 ranking): the Phase 3G.1 engine (matching
rules 3g.2) and the Phase 3G.2 engine (rules 3g.3). The 3G.1 engine's
held-out rows came from an untouched copy of commit 3554aa1 (`git archive`
into a scratch folder). That copy first reproduced the recorded dev
baseline byte for byte.

## 2. Development attempts (RC01-RC10)

All three attempts are logged in `results/phase3g2_dev_attempts.json`.

| # | Change | nDCG@10 | Rule |
|---|---|---|---|
| 1 | All three corrections first written (scheduling senses, vendor aliases, what the years are of, related-area work transferable not verified, Strong needs confirmed experience, thin profiles, unknowns in kinds) | 0.909 | all 8 pass; an existing unit test then failed (years of a named skill dropped for "3+ years of Machine Learning experience") |
| 2 | Named-skill years dropped only when the posting's years are of an area **and** same-area roles verify them | 0.905 | all 8 pass |
| 3 | A thin profile with no work history: stated years are "unknown", not "below" | 0.899 | all 8 pass - **kept** |

## 3. Decision on the development data (`results/phase3g2_decision.json`)

| Measure (D4, tie-aware) | Phase 3G.1 engine | Phase 3G.2 engine |
|---|---|---|
| False skill matches | 26 | **0** |
| Incorrect experience claims | 7 | **1** |
| Missed verified experience | 12 | **0** |
| Skill precision | 0.883 | **1.000** |
| Skill recall | 0.850 | **0.963** |
| Missed requirements | 7 / 107 | 6 / 107 |
| nDCG@10 | 0.855 | **0.899** |
| P@5 (attainable ceiling 0.48) | 0.40 | 0.43 |
| MRR | 0.843 | 0.828 (lower) |
| Recall@10 | 0.90 | 1.00 |
| Empty top-5 slots | 9 | 8 |
| Strict violations in the main list | 0 | 0 |
| Incomplete profiles: Strong labels | 0 | 0 |
| Incomplete profiles: relevant postings in the main list | 2 / 4 | 4 / 4 |
| Incomplete profiles: relevant postings without "what to add" | 4 | 0 |

Per candidate (nDCG@10): RC05 0.478 -> 0.694 and RC06 0.697 -> 0.919 (the
two thin profiles), RC02 +0.006. The other seven are unchanged, and no
candidate is lower.

Regression sets (mean nDCG@10 change; the labels are unchanged):

| Set | Change |
|---|---|
| Phase 3G.1 dev | -0.005 |
| Phase 3G.1 held-out | +0.054 |
| Phase 3G dev | -0.003 |
| Phase 3F dev | 0.000 |
| Phase 3E dev | -0.003 |
| Phase 3A | 0.000 |

C2 and C9 are unchanged. False skill matches and missed requirements on the
Phase 3G.1 data are the same: dev 10 / 49 and held-out 16 / 49.

**All 8 checks pass. The decision, recorded before the held-out run, was
to keep the Phase 3G.2 engine. D4 stays the default, with its keys
unchanged.**

Costs that are not decision criteria, reported:
- MRR on RC01-RC10 fell from 0.843 to 0.828.
- **Phase 3G.1 dev HC08** (a thin profile) is lower:
  - nDCG@10 0.668 -> 0.580, MRR 1.000 -> 0.361;
  - irrelevant postings in its top 5 fell from 2 to 1;
  - the cause: skills a thin profile does not show are no longer counted
    as missing, so a grade-2 receptionist posting ties with grade-1 office
    postings and comes third.
- Phase 3E dev CE09 0.314 -> 0.269 and Phase 3G dev GC02 0.981 -> 0.962.

## 4. Held-out run, once (`results/phase3g2_heldout_first_run.json`)

Run once, after the decision, for both engines. The script refuses a
second run.

| Measure | Phase 3G.1 engine | Phase 3G.2 engine |
|---|---|---|
| False skill matches | 13 | **0** |
| Incorrect experience claims | 2 | **0** |
| Missed verified experience | 4 | 1 |
| Skill precision | 0.943 | **1.000** |
| Skill recall | 0.892 | **0.919** |
| Missed requirements | 7 / 107 | 6 / 107 |
| nDCG@10 | 0.875 | 0.873 |
| P@5 (ceiling 0.475) | 0.40 | 0.45 |
| MRR | 0.854 | 0.885 |
| Empty top-5 slots / strict violations | 7 / 0 | 7 / 0 |
| Incomplete profiles: relevant postings without "what to add" | 3 | 0 |

Per candidate (nDCG@10 change): RC14 +0.183, RC17 +0.029, RC18 +0.008, and
four are unchanged.

**One held-out failure, reported and not tuned: RC15 (an incomplete
profile) -0.232.** That is more than the 0.100 per-candidate limit used on
the development data.
- Its grade-2 posting is still first.
- A grade-1 posting left its top 5, and two grade-0 postings asking for
  years entered it.
- The cause: with no work history, the stated years are now "unknown"
  instead of "below", so those postings are no longer pushed down. This is
  the cost of "do not treat missing information as lacking a
  qualification".
- Whether to keep this behaviour for thin profiles is left to the reviewer
  (decision rule: "Whether to keep or revert a correction that fails there
  is left to the reviewer").

**A new held-out miss: RC11 / RJ40.**
- RC11 worked as a front-desk receptionist at a medical clinic. The label
  counts those 57 months as healthcare administration.
- The engine reads career areas from job titles only: "Front Desk
  Receptionist" is administrative, which is related to healthcare
  administration. So it shows "related area, needs confirmation" instead
  of "verified".
- This is a cautious miss, not a wrong claim. The 3G.1 engine got this one
  "right" only because it counted every related area as verified, which
  was the HC28 bug.

## 5. Label disagreements (labels left unchanged)

### 5.1 Phase 3G.1 held-out HC20: "Scheduled candidate interviews"

- **The case.** HC20 is a human resources intern ("Scheduled candidate
  interviews and posted openings in Workday"). The engine credits
  Scheduling on 13 postings. The frozen Phase 3G.1 labels do not list
  Scheduling for HC20, so they count as 13 false matches.
- **Diagnosis: a combination.**
  - **Ambiguous definition.** The Phase 3G.1 label guide never said which
    senses of "scheduling" count.
  - **Incomplete label.** Under the Phase 3G.2 sense table (written and
    frozen before any change), arranging interviews between candidates and
    hiring managers is interview scheduling as a recruiting duty. That is
    the skill.
  - **Incorrect inference** was a separate problem. The Phase 3G.1 engine
    also credited automated software scheduling ("Scheduled nightly
    backups with cron", "Scheduled posts in Hootsuite"): RC02 and RC10
    account for 26 false matches on the fresh dev set. That was fixed.
- **Kept as is.** The Phase 3G.2 engine keeps the HC20 matches on purpose.
  The frozen Phase 3G.1 labels are not changed, so its false-match count
  stays at 16:
  - 13 for HC20;
  - 3 that were already there and are unchanged: HC28 SIEM, and HC29 Data
    Analysis twice.

Senses, as the engine now treats them (`services/skill_catalog.py`; tests
in `test_phase3g2_matching.py`):

| Sense | Example | Scheduling? |
|---|---|---|
| Interview scheduling as a recruiting duty | Scheduled candidate interviews across five hiring managers' calendars | yes |
| Coordinating other people's calendars | Scheduled client meetings and managed the partners' calendars | yes |
| Managing appointments (professionally) | Scheduled patient appointments for three dentists | yes |
| Workforce scheduling | Scheduled shifts for a team of 18 associates | yes (Staff Scheduling for "workforce/shift scheduling") |
| Personally scheduling one's own interview | Scheduled informational interviews with alumni for my own job search | no |
| Participating in an interview | Attended / participated in scheduled interviews | no |
| Automated software scheduling | Scheduled nightly database backups with cron; scheduled posts in Hootsuite | no (other skills on the line still count) |
| Project scheduling | Scheduled project milestones in Smartsheet | ambiguous: not credited, and left out of the counts |

### 5.2 Phase 3G.2 dev RC01 / RJ29: 35 or 36 months

- The label says RC01 has 35 months of human resources work, below the
  posting's 3 years. The engine counts 36 months: Jan 2024 to the Dec
  2026 reference month, both counted.
- This is the one remaining "incorrect experience claim" on dev. It is a
  counting convention, not a matching error.
- The label was frozen and is not changed.

## 6. Experience: what is compared

| Kind | Example in a posting | How it is compared |
|---|---|---|
| General professional | "2+ years of professional / work experience" | every non-volunteer role counts |
| Relevant (domain-specific) | "3+ years in information security" | only roles in that career area count as verified |
| Transferable | IT support for a security posting; office administration for healthcare administration | shown as related, never verified: "whether it counts is the employer's call" |
| Named technology | "5+ years of Python" | never worked out from how long a job lasted; years are shown only when the resume states them |
| Coursework vs certification | "CompTIA Security+ prep course (in progress)" | never meets the certification (Phase 3G.1 rule kept) |

Pairs tested in `test_phase3g2_matching.py`:
- marketing with Excel vs data analysis;
- IT support vs cybersecurity;
- teaching programming vs software engineering;
- office administration vs accounting, and vs healthcare administration;
- coursework vs certification.

When the years cannot be verified, no duration is invented: the posting's
years and the role's own dates are shown, with "needs confirmation".

## 7. What these results cannot show

- The same author wrote the rules, data, labels and decision rule.
- The postings share vocabulary across the dev and held-out splits (the
  split is by candidate).
- Mocked AI only. No real model was called; the real-model plan remains a
  proposal.
