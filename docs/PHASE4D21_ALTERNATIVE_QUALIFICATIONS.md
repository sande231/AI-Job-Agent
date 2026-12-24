# Phase 4D.2.1: alternative qualification accuracy and Phase 4D closure

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`
(local commits only). **Not pushed: the held-out acceptance criterion was
not met** (section 6). Waiting for the owner's decision. Phase 4E has not
started.

The Phase 4D.2 review accepted Phase 4D.2 subject to one correction: the
held-out posting F072, "A degree in IT, or 3 years of comparable work
experience.", was read as **3 years required**. The degree was the other way
to qualify. Phase 4D.2.1 reads, matches and shows degree-or-experience
alternatives as one requirement that either path meets.

The ranking engine is not changed. The D4 policy (`flexible_steps`), its
weights, formulas, preference penalties and filters are the same. Every
ranking change that follows from the corrected facts is measured and
explained in section 7.

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized` at `a199e85` (Phase 4D.2, 11 commits after `origin/phase2-ui-redesign` = `2a64a9c`; `main` = `55ef9ab`); clean tree.
- Real database: not opened; its sha256 was checked before and after (unchanged).
- Backup `AI-Job-Agent-all-branches.20261223-085041.before-phase4d21.bundle`: `git bundle verify` "is okay".
- The backup was restore-tested in a separate clone:
  - fsck clean;
  - every branch tip identical;
  - tracked files identical;
  - the restored `a199e85` had no changes.

## 2. The owner's decisions on the Phase 4D.2 review (recorded)

1. **Department-manager exception kept.** A department manager ("Office Manager") has no place on the matching scale. This is a post-freeze change to the 4D.2 policy and stays documented as one (`PHASE4D2_EXPERIENCE_ATTRIBUTION.md`, section 6).
2. **Degree-or-experience alternatives corrected.** That is this phase.
3. **Outdated-insight indicator accepted.** Saved AI insights are kept and marked outdated when the rules change. They are never regenerated automatically.
4. **D4's treatment of unknown levels kept.** The small entry-level drops in 4D.2 (K01 −0.025, K02 −0.007, K08 −0.026: postings no longer falsely senior are now of unknown level) are left for Phase 4F.
5. **The 4D.2 held-out results and their disclosure stay as they are.** A fresh validation set was created for 4D.2.1 (section 4).
6. **The taxonomy changes over the 3C.1 labels are accepted.** The original 3C.1 labels are kept; genuine misses are documented separately.
7. **The 4D.2 performance overhead is accepted.**
8. **A fresh salary evaluation is deferred.** The salary regression coverage stays.
9. **A conditional GitHub push is authorized,** only if every condition passes. Here the acceptance condition failed, so nothing was pushed (section 15).

## 3. The mistake, traced

`_alternatives` (Phase 3C.1) found an alternative only when one side named a degree **level** ("bachelor's", "master's"). "A degree in IT" names none. So no alternative was found, and the experience reader read "3 years of comparable work experience" as an unconditional requirement. The same happened to:
- substitution: "In lieu of a degree, four years of experience";
- "may substitute for the education requirement";
- "a degree in computer science or equivalent professional experience".

Matching had no notion of the years path. A posting that offered "bachelor's or 3 years" said "The posting asks for a bachelor's degree or equivalent experience. This app does not decide what counts as equivalent", even when the person clearly had the 3 years.

## 4. The evaluation came first (frozen in `e4e05f0`)

Committed before any reader or matching rule changed:
- **Policy** `backend/evaluation/ground_truth/phase4d21_qualification_policy.md` (labels 4d21.1):
  - definitions;
  - reading rules R1-R10 (alternatives, substitution, combined paths, cumulative, "a degree or equivalent education, together with three years", not every "or", unclear, preferred, other people's years, ordinary years);
  - the applicant rule (section 4);
  - acceptance criteria Q1-Q10.
- **Postings:**
  - dev: 64 (25 alternative, 10 cumulative, 5 unclear, 24 plain);
  - regression: 20 (F072, the brief's examples word for word, and the four exposed 4D.2 held-out cases F072, F045, F069, F106);
  - a fresh held-out set: 64, with the same mix and different sentence structures. No dev or regression posting shares an 8-word sequence with it; this is tested.
- **Applicants:** 60 dev and 60 held-out cases. Six postings each, times the ten kinds of candidate the brief lists:
  - qualifying degree, no experience;
  - comparable experience, no degree;
  - both;
  - neither (complete evidence);
  - incomplete education;
  - incomplete employment (years only);
  - degree in progress;
  - unrelated degree;
  - transferable experience;
  - insufficient duration.

  Labels follow the written rule from each case's declared facts; a test checks this.
- **Runners:**
  - `phase4d21_qualification`: the held-out files are read only by `--heldout-once` and `--heldout-original`, and the runner refuses to read them otherwise; tested.
  - `phase4d21_ranking`: every historical ranking set, before and after, with the qualification changes listed.
- **The Phase 4D.2 code's results, recorded first:**

  | Set | Clear-alternative accuracy | Invented unconditional years | Other |
  |---|---|---|---|
  | Dev | 0.48 | 12 | |
  | Regression | 0.333 | 5 | F072 = 3 years required |
  | Dev applicants | | | accuracy 0.633, 7 unsupported claims |

  Hashes are pinned in `test_phase4d21_evaluation.py`.

One held-out posting (QH018) shared an 8-word sequence with dev when first written. It was reworded to another structure before the commit, with the same label. The overlap test now passes.

## 5. What changed

### Reading (`job_understanding.py` and `experience_reader.py`, rules 4d21.1)

- **A degree with no level is an option:** "A degree in IT, or 3 years of comparable work experience" → paths `[degree any]` and `[3 years]`. Each path keeps its own words (`option_details`: the fields named, the kind of experience, the text).
- **Substitution** is an alternative (policy R2). The degree path is the degree the posting states elsewhere, or any degree. Wordings: "in lieu of", "in place of", "instead of", "without a degree", "may substitute for", "will be accepted instead of".
- **Combined paths:** "A master's degree with two years of experience, or a bachelor's degree with four years" → `[master + 2 years]` or `[bachelor + 4 years]`.
- **Equivalent and combination paths:** "or equivalent professional experience" and "or an equivalent combination of education and experience".
- **Cumulative requirements stay cumulative:**
  - "Bachelor's degree AND three years", "plus two years" and "Requires a degree and relevant experience" are not alternatives.
  - A cumulative tail ("…, together with three years of professional experience") stays required.
  - So does another clause of the same sentence ("5 years of Python required; a bachelor's degree or 3 years …").
- **"or a related field"** chooses a field, not a way to qualify. This also corrects JE64 in the 3E held-out set (section 7).
- **Unclear wording** ("and/or", or "X and Y or Z" with no comma to show the grouping) is recorded as unclear. It keeps the posting's words, needs confirmation, and gives no years.
- **Preferred years:** "A year of … experience would be a plus" is one preferred year. "helps" / "would help" counts as a preference for years (not for skills).
- **Other people's years:** "Mentors with 8 years of experience will guide you" are other people's. "Developers with 5+ years … are encouraged to apply" stays the applicant's.
- **A student position** ("Student Assistant", "Graduate Teaching Assistant", not an internship or co-op) keeps the intern level for matching and now says so (`level_kind: "student"`).

### Matching (`job_matching.py`, rules 4d21.1)

One requirement, met through either path and counted **once** (policy section 4):

| Path | Met | Not met (complete evidence) | Unknown |
|---|---|---|---|
| Degree | a completed degree at or above the level, in a named field or its family (`any` = associate or above) | a lower level, a degree in progress (except internships), a clearly unrelated field | no readable education record; a degree without a field when a field is named |
| Years | verified roles in the job's area add up (the Phase 3G.2 comparison of the years alone) | the work history is complete and adds up to less | related or transferable roles, unclear dates, a thin profile |
| Equivalent / combination | never | never | always: this app does not decide what counts as equivalent |

- **met**: "Met through your qualifying degree." (a degree-only path), then "Met through your comparable experience.", then "Met through your degree and experience together."
- **not met**: only when every path is clearly not met. This is a gap, as an unmet degree was before. A preferred alternative is never a gap.
- **otherwise**: "More information is needed to verify either qualification path." This is never a gap and never "Unable to verify". As for unverified years (3G.2), Strong needs it settled.
- The summary sentence and the preparation question name the open path. The question no longer says "the degree" is required.
- A student position is "a student position" in the employment preference ("partial", like a research assistantship), never "an internship".

### Display (`requirements.js`, `localMatch.js`)

- "Either / or": **"Degree in IT or 3 years of comparable experience."**, with the posting's sentence quoted under it. There is no Experience row for years the posting does not require.
- Unclear wording: "Degree or experience: the wording is unclear and needs confirmation from the employer", with the posting's own text quoted.
- Match details and application preparation: a **"Degree or experience"** row with the requirement and its outcome, using the brief's four texts.
- Level: **"Student position"** for a student assistant; a real internship stays "Internship".
- The design is unchanged and no section was added.

## 6. Results

**Dev and regression** (frozen rules, `315e3f5`):

| | Phase 4D.2 code | Phase 4D.2.1 |
|---|---|---|
| Dev clear-alternative accuracy (25) | 0.48 | **1.0** |
| Dev cumulative / unclear recognised / plain | 0.9 / 0 of 5 / 1.0 | 1.0 / 5 of 5 / 1.0 |
| Dev required years precision / recall | 0.586 / 0.944 | 1.0 / 1.0 |
| Dev invented unconditional years | 12 | **0** |
| Regression clear-alternative accuracy (9) | 0.333 | **1.0** |
| Regression invented years (targeted) | 5 | **0** |
| Regression preferred years recall | 0.2 | 1.0 |
| Dev applicants (60) | 0.633, 7 unsupported claims | **1.0, 0** |

**The Phase 4D.2 sets, rechecked:**
- dev and regression: unchanged at target;
- the exposed 4D.2 held-out set: F072 now has no required years, and F045, F069 and F106 now read their "a year of … would be a plus";
- required years precision 1.0 (it was 0.985), with 0 invented years.

**Held-out (run once, `626526f`), then the Phase 4D.2 code on the same sets (`17a4071`):**

| Held-out | Phase 4D.2 code | Phase 4D.2.1 | Target |
|---|---|---|---|
| Postings: clear-alternative accuracy (25) | 0.28 | **0.56** | ≥ 0.95: **missed** |
| Postings: required years precision / recall | 0.417 / 0.833 | 0.533 / 0.889 | ≥ 0.98 / ≥ 0.90: **missed** |
| Postings: invented unconditional years | 21 | **14** | 0 in the targeted regression cases (met there); not met here |
| Postings: preferred read as required | 2 | 1 | 0: **missed** |
| Postings: unclear recognised (5) | 0 | 3 | reported |
| Postings: cumulative / plain | 0.8 / 0.792 | 0.9 / 0.833 | reported |
| Applicants (60): accuracy, unsupported claims | 0.65, 4 | **1.0, 0** | 0 unsupported claims: met |

**The held-out postings show that the rules do not generalise to wordings they were not written for.** The 20 misses:
- Alternatives worded as:
  - "A doctorate; alternatively, a master's degree and four years";
  - "Three years of hands-on work can replace the degree";
  - "An MBA or 7 years";
  - "Possess a four-year degree; four years of related work may be substituted";
  - "Paths to qualify: master's degree + 1 year …; bachelor's degree + 3 years …; or 6 years";
  - "Applicants lacking a degree need 5 years";
  - "No degree? Two years … also qualifies";
  - "A relevant degree (or 3 years' comparable experience) is required";
  - "Graduates with a bachelor's degree or professionals with four years" (read as unclear);
  - "We require a degree in IT; however, 3 years … may be accepted".
- Unclear wording missed: "BS and/or 4 years" (the degree as "BS") and "on a year-for-year basis".
- Preferred and required years missed: "Bonus points for 2 years", "A year in a customer-facing role is a plus", "We'd love to see 2+ years", "A minimum of 6 years' experience", and a cumulative "with a minimum of 2 years".
- Other people's and the organisation's years: "With 50 years in business", "specialists who bring 20 years", "veterans with 15 years".

Not one rule was changed after the held-out run. The applicant matching held (60/60): when the reader finds the alternative, matching handles each kind of candidate correctly.

**Acceptance criteria (policy section 6):**

| | Criterion | Result |
|---|---|---|
| Q1 | F072 fixed | met (regression, the exposed 4D.2 case, and the app end to end) |
| Q2 | Clear alternatives ≥ 0.95 on dev, regression and held-out | dev 1.0, regression 1.0; **held-out 0.56: not met** |
| Q3 | 0 invented unconditional years in the targeted regression cases | met (0) |
| Q4 | Required years precision ≥ 0.98, recall ≥ 0.90, kept years lost 0 | dev and regression met; **held-out not met** |
| Q5 | Preferred read as required 0 | dev and regression met; **held-out 1** |
| Q6 | Unsupported qualification claims 0 | met (dev and held-out applicants) |
| Q7 | Applicant accuracy reported | 1.0 dev, 1.0 held-out |
| Q8 | Unclear wording reported | dev 5 of 5, held-out 3 of 5 |
| Q9 | 4D.2 sets at target, exposed held-out re-read | met |
| Q10 | Ranking comparison and the named candidates | met (section 7) |

## 7. Ranking impact

The comparison covers all 12 historical ranking sets, 112 candidates (`phase4d21_ranking_comparison.json`). No candidate's nDCG@10 dropped by more than 0.100.

| Set | Mean nDCG@10 before → after | Why it changed |
|---|---|---|
| 3A, 3E dev, 3F, 3G, 3G.2, 4D.2 ranking | unchanged | J04, JE09, JE52: see below (no nDCG change) |
| 3E held-out | 0.9402 → 0.9314 | JE64 "Ph.D. in Computer Science or a related field and 3+ years of industry experience" was read as "PhD or 3 years". It now asks for the 3 years. CE17: −0.053 (JE64 moves from 3rd to 24th; Worth reviewing → Limited) |
| 3G.1 held-out | 0.8845 → 0.8853 | HJ060 "At least a year of experience in a school …" now asks for 1 year. HC25: +0.010 |
| 3G.1 dev | unchanged | HJ060 (above), HJ022 ("A year of … experience helps" is now preferred) |

- **5 label changes:**
  - CE01 on JE09 and JE52: Limited → Worth reviewing;
  - CE17 on JE64: Worth reviewing → Limited;
  - HC18 on HJ087: Strong → Good;
  - HC25 on HJ060: Worth reviewing → Good.
- **18 gap changes** (candidate and job pairs), 9 each way:
  - 9 gaps removed: "Bachelor's degree in Computer Science or equivalent experience" (J04, JE09, JE52, HJ087) was a gap for a student whose degree is in progress. Under the frozen policy, the equivalent-experience path cannot be decided, so the requirement now needs information and is no longer a gap.
  - 9 gaps added: JE64 (6 candidates) and HJ060 (3) now ask for the years they state.
- HC18's Strong → Good is the new condition that Strong needs the qualification settled.
- **The named candidates are unchanged:** K01, K02, K08 (4D.2 set), RC07, HC15, CE20, RC15, HC08 and RC11. Their nDCG@10 is the same. CE20's top 10 changed (JE64 from 8th to 19th: it now asks for 3 years), with the same nDCG@10.
- Historical results files are kept byte for byte. The 4d21.1 results, with every difference against the Phase 4D.2 record, are in `results/phase4d21_current/` (`phase4d21_history.py`):
  - 3E dev: 179 leaf differences, from the two jobs' labels and gaps;
  - 3F dev: 136, through its embedded 3E results;
  - 3G dev: 44;
  - 3G.1 dev: 9;
  - 3G.2 dev: 6;
  - 3C.1, freshness and salary: version strings only.

## 8. How it is shown

See section 5 (Display) and the screenshots (section 10). The texts are the brief's own. Discover, the match details, the posting's requirements, application preparation and the summary sentence all use the same requirement text and outcome.

## 9. Performance

`evaluation/benchmark_phase4d21.py` ran Phase 4D.2 (a `git archive` of
`a199e85`) and Phase 4D.2.1 one after the other on the same machine (Apple
M4, 16 GB), with the same synthetic inputs at 100 to 20,000 saved postings.
It used development inputs only. Records: `results/phase4d21_benchmark.json`.

| Measure | 100 to 20,000 postings | At 20,000 |
|---|---|---|
| Find & Save (new postings) | −0% to +1% | 124.3 s → 123.8 s |
| Lists (full and compact), details, dashboard, trends | +0% to +4% (+4% only at 100) | dashboard 12.3 s → 12.6 s |
| Response sizes and peak memory | unchanged | |
| The posting reader on pay and experience texts | +2% to +4% | |
| The posting reader on qualification texts (84 texts a run) | +4% to +5% | 0.26 → 0.27 ms a posting |
| Matching on qualification postings | +9% to +11% | 0.40 → 0.44 ms a job |
| The duplicate review | +0% to +5%; +18% at 20,000 (one run) | 0.40 s → 0.47 s |

- The matching overhead comes from the years path, which compares the years on their own. It is small against a whole list: every list measure is within 4%.
- The duplicate review code did not change in this phase. Its 20,000 figure is a single run, which explains the spread.
- No pagination or other redesign was made.

## 10. Verification

At `d8e70dd` (the code is final; later commits are documents only):

**Test suites**
- Backend: 2,420 passed.
- Frontend: 582 passed in each of UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu, Pacific/Pago_Pago and Pacific/Kiritimati.
- oxlint prints nothing, and the production build works.

**Evaluations at the current code** (from empty temporary folders)
- `phase4d21_qualification`, `phase4d21_ranking` and `phase4d21_history --check` reproduce their records. The before and Phase 4D.2-code records say they were made with 4d2.1.
- The older evaluations that 4D.2.1 changes (3C.1, 3E, 3F, 3G, 3G.1, 3G.2, freshness, 4D salary) differ from their original files, as `phase4d21_current/` records.
- Everything else reproduces exactly: the baseline, 3D ranking, insights, claim probes, 4B duplicates, 4C salary changes and 4D source reliability.
- Phase 4D.1 salary, in memory: the 183 dev and regression cases are identical apart from the reader's version, with 0 false claims remaining.

**Historical results at their own code**
- A `git archive` of `a199e85` gives the same evaluation output as before this phase, and `phase4d2_experience`, `phase4d2_ranking` and `phase4d2_history --check` reproduce.
- A `git archive` of `0932d3d` reproduces `phase4d1_history`.

**Screenshots** (`~/AI-Job-Agent-review/phase4d21-review-…/screenshots/`)
- Coverage: 40 runs, after and before, in 4 sizes (desktop 1440 px, phone 390 px, 320 px, 200% zoom) × 5 profiles (qualifying degree; qualifying experience; both; incomplete; student). That makes 236 screenshots with identical data.
- Checks: 394, all passed, among them:
  - no horizontal scroll, no overflow and no text under 11 px;
  - F072 is one requirement, never 3 years, with each profile's outcome;
  - substitution, combined paths, cumulative, preferred, ambiguous and equivalent wording;
  - the genuine senior job, the intern alongside seniors and the student position;
  - keyboard focus;
  - the application summary;
  - no page errors.
- Network: 0 outside requests, 0 AI requests and 0 provider requests.

**Privacy**
- The real database's sha256 is unchanged.
- Outgoing commits `2a64a9c..HEAD` (the 11 of Phase 4D.2 and those of Phase 4D.2.1) were scanned:
  - author and committer are the GitHub noreply address only;
  - 0 email addresses, 0 home-folder paths and 0 key-like strings added;
  - no sensitive file in any commit;
  - no tracked env, credential, token or database file.

## 11. Tests and changed assertions

New tests:
- `test_phase4d21_evaluation.py` (9): the frozen design, the held-out separation, the recorded runs and their misses;
- `test_phase4d21_qualification.py` (52): reading, matching, display text, the fixture;
- `frontend/src/phase4d21.test.js` (9): on the backend's real fixture.

Every changed assertion is explained in place, with "Phase 4D.2.1 (changed assertion)":
- **Rules versions 4d2.1 → 4d21.1:** `test_job_analysis`, `test_job_understanding`, `test_phase3g_ranking`, `test_phase4d1_salary`, `test_phase4d2_experience`, `test_populated_migrations`, and the frontend `phase4d1` and `phase4d2` tests (fixture versions), plus `phase3f` (technical details).
- **Reproduction tests** (3C.1, 3E, 3F, 3G, 3G.1, 3G.2, 4D salary): the saved results and the Phase 4D.2 record are pinned byte for byte; the current results are compared with `phase4d21_current/`.
- **`test_job_understanding` logical groups:** the options are unchanged; each path also keeps its words (`option_details`).
- **Frontend `phase3c1`:** an alternative is one sentence with a full stop, and the degree is in lower case after the first path ("3 years of experience or master's degree.").

The frontend fixtures were regenerated; only version strings changed, and `phase4d21_qualification.json` was added. No test was skipped or weakened.

## 12. Rollback

`git revert d8e70dd 2fcfbec 5821e1a` (the references, then the display, then the reader and matching). This was demonstrated in a clone at `d8e70dd`:
- the revert applies without conflicts;
- the services, frontend sources and fixtures are then identical to `a199e85`;
- the backend suite passes (2,368) and so does the frontend suite (573);
- `phase4d2_experience`, `phase4d2_ranking` and `phase4d2_history --check` reproduce the Phase 4D.2 records;
- the historical evaluations give the same output as the Phase 4D.2 code.

The evaluation design, the frozen records and the benchmark stay as a record. No schema change is involved, and saved insights are only marked outdated, so nothing in a database needs undoing.

## 13. Database, privacy and network

- No schema change and no migration.
- The real database was not opened; its sha256 is unchanged.
- Synthetic data only, in temporary folders with `JOB_AGENT_TESTING=1`.
- No credentials, resume or `.env` were read.
- No provider, AI, email or job link was contacted.

## 14. Limitations and disclosures

- **The held-out acceptance failure (section 6).** The posting reader is rule-based. Real postings word alternatives in many more ways than the rules know. When an alternative is missed, the experience side can still turn its years into a requirement: the very mistake this phase addresses, at a lower rate (14 of 42 targeted held-out cases, against 21 for the 4D.2 code).
- **Unrelated degrees in plain requirements.** The field check applies inside alternatives. A plain "Bachelor's degree in Accounting" requirement still says "meets" for any bachelor's degree, with a separate "different field" row, as before.
- **Same-author data.** The policy, labels, sets and rules have one author, so the results are not independent validation.
- **Disclosures:**
  - The same author wrote the held-out sets and the generator file, before any rule was written; the generator file holds the held-out postings.
  - While writing the rules, the author read the generator's held-out applicant posting "Applicants without a degree may qualify with 3 years …".
  - The "without a degree" substitution rule follows the frozen policy's R2 list ("Without a degree, N years of …"), but it may have helped that held-out applicant posting.
  - A script that compared the 4D.2 and 4D.2.1 readers ran over the earlier phases' job sets (the 3C.1 and 3E held-out sets included), to explain historical differences. It did not read the 4D.2.1 held-out set.

## 15. Push status

Not pushed. The owner's push conditions include "Confirm acceptance criteria are met", and Q2, Q4 and Q5 fail on the held-out set. The push was stopped there. The 11 Phase 4D.2 commits and the Phase 4D.2.1 commits remain local. Options for the owner:
1. Accept Phase 4D.2.1 with the documented limitation, and authorize the push.
2. Authorize a generalisation step (rules 4d21.2). It would have to be measured on a **new** validation set, because the current held-out set has been seen.
3. Something else.

**Later:** the owner chose option 2. Phase 4D.2.2 (rules 4d21.2) was measured on a new held-out set; see `docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md`.
