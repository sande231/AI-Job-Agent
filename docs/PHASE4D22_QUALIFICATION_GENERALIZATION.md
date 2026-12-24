# Phase 4D.2.2: qualification generalisation and conservative requirement attribution

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`
(local commits only). **Held-out acceptance not met** (section 6): clear
alternatives reached the target (0.95), but required-years precision (0.882
against 0.98), preferred-made-mandatory (2 against 0), invented years (4
against 0) and unsupported claims (3 against 0) did not. As the brief asks,
this is documented here and work stopped: no correction was started after the
held-out run. Nothing was pushed or merged. Phase 4E has not started.

Rules version **4d21.2** (posting reader, experience reader and matching). The
pay reader stays 4d1.2. The ranking policy stays D4 (`flexible_steps`, 3f.1),
with the same weights, formulas, penalties and filters.

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized` at `99ef84b` (end of Phase 4D.2.1). `origin/phase2-ui-redesign` = `2a64a9c`, `main` = `55ef9ab`. Clean tree.
- Real database: never opened; only its sha256 was compared, before and after (unchanged: `ef8938cc…`).
- Backup `AI-Job-Agent-all-branches.20261223-230948.before-phase4d22.bundle` (sha256 `1636b207…`): `git bundle verify` "is okay", 8 refs. Restore-tested in a separate clone: `fsck --full --strict` clean, every branch and tag tip identical.

## 2. The owner's decisions (recorded)

From the Phase 4D.2.1 review, option (b):
1. **Rules 4d21.2** for this step, measured on a **new** held-out set (the 4D.2.1 held-out set was exposed and is used only as a development regression set here).
2. **Saved AI insights** stay marked outdated when the rules change. They are never regenerated automatically.
3. **Strong** requires alternatives to be resolved. An education item still at "alternative" (needs information) blocks Strong.
4. **An unresolved alternative needs information**. It is never an unsupported gap and never counted as met.
5. **The 4D.2.1 performance overhead is accepted.**
6. **The department-manager exception and D4's unknown-level handling stay.**
7. **The D4 formulas and weights stay.**

## 3. The failures, classified first

The 20 exposed misses of the 4D.2.1 held-out run were classified before any rule was written (policy section 1). The families:
- **Relations the old reader did not know:**
  - substitution in the passive or bare form ("can replace the degree requirement");
  - conditions ("Applicants who lack a degree need …", "those without one …");
  - question conditions ("No degree? …");
  - a lead "Alternatively," / "Or";
  - parenthesised paths;
  - lists of paths after "any one of the following".
- **Structure:** nested A AND (B OR C) ("Three years of SQL, plus a bachelor's degree or equivalent experience") lost either the required years or the alternative.
- **Strength:** preferred cues outside the old list ("Bonus points for", "We'd love to see", "would be beneficial"); "Training is provided" alone wrongly read as waiving stated years.
- **Ownership:** the organisation's or other people's years read as the applicant's ("With 50 years in business", "veterans with 15 years", "a combined 30 years").
- **Numbers:** "two (2)", "Six-plus", "N or M years", "a year of", "N-year" only before experience words.

The policy was then written and frozen with the sets (section 4) before any rule changed.

## 4. The evaluation came first (frozen in `48e09ca`)

- **Policy:** `backend/evaluation/ground_truth/phase4d22_qualification_policy.md` (labels 4d22.1). It holds:
  - the taxonomy;
  - structures (alternative, nested, cumulative, unclear, plain, conditional);
  - reading rules G1-G12;
  - matching rules M1-M5;
  - explanations;
  - the protocol;
  - acceptance criteria A1-A7.
- **Development sets** (generator `evaluation/make_qualification_phase4d22.py`):
  - 109 dev postings (57 clear alternatives, 3 nested, 12 cumulative, 6 unclear, 34 plain, 22 conditional);
  - 75 regression postings: the 4D.2.1 regression set, the owner's Phase 4D.2.2 examples word for word, and the 20 exposed 4D.2.1 misses;
  - 30 end-to-end dev structures × 10 candidate kinds = 300 cases, read from raw text.
- **Held-out sets** (a separate generator, `evaluation/make_qualification_phase4d22_heldout.py`):
  - 117 fresh postings, 60 of them clear alternatives;
  - 30 end-to-end structures × 10 kinds = 300 cases.
  - They share no 8-word sequence with any development text (checked by test).
- **Runner:** `evaluation/phase4d22_qualification.py`. It refuses the held-out files except with `--heldout-once` / `--heldout-original`, each once.
- **Baseline:** the 4d21.1 code was recorded first (`results/phase4d22_qualification_before.json`):
  - dev clear alternatives 0.474, regression 0.393;
  - the exposed set reproduced the 4D.2.1 held-out figures exactly;
  - e2e dev 0.703, with 3 unsupported claims, 90 false experience requirements and 40 false gaps.

## 5. What changed

### Reading (`services/qualification_reader.py`, new; `job_understanding.py`, `experience_reader.py`)

A compositional, deterministic reader. No large regular expression, no AI, no cloud NLP, no new dependency, and no hardcoded IDs, names or whole sentences. It works in stages:
1. **Normalisation.** Curly quotes, dashes and non-breaking spaces are replaced character for character, so evidence offsets stay exact.
2. **Units.** Sentences are split into clauses at ";" (except enumerations), before "however / but / though / although / whereas", and at ", alternatively,". Each clause keeps its lead word.
3. **Entities.**
   - Degrees: levels, "a degree", "a relevant degree", fields.
   - Years: one validated reader (`years_in`) for qualifiers, ranges, word numbers, "two (2)", "Six-plus", "a year of", hyphenated "N-year" only before experience words, and years of study excluded.
   - Owners: `experience_reader.years_owner` with more framings of other people and of the organisation.
4. **Relations.**
   - "or" paths inside a clause, with conjuncts split first (", plus", ", along with", "in addition to", "as well as") so that **A AND (B OR C)** keeps A as required.
   - Substitution: object, bare and passive forms. The replaced degree is resolved from the same or the next sentence, else from a definite reference anywhere in the posting, else "any degree".
   - Conditions, including pronouns ("those without one") and questions ("No degree? …").
   - A lead "Or" / "Alternatively", and a bullet that ends in "or".
   - Acceptance pointers, and bullet lists of paths after a lead line.
5. **Validation.**
   - Education-only paths collapse to the lowest level.
   - "and/or", year-for-year and ungrouped "X in A or B and N years" are **unclear**: no years, and they need confirmation.
   - **Conservative fallback:** a statement with a degree, years and a substitution or condition word whose relation was not read is kept **unresolved**. It never gives unconditional years, and its posting text is quoted.
   - Years that a path consumed are never read again as unconditional years.

Strength cue families were widened: "bonus points", "would love", "love to see", "a strong / big / real plus" are preferred; "training (is) provided", "experience (is) optional" and "zero prior experience" mean no experience is required. "Training is provided" never waives years the posting states elsewhere.

### Matching (`job_matching.py`, `job_explanation.py`, rules 4d21.2)

- **One explanation.** When the years are part of a degree-or-experience requirement, the experience result says "Experience is an alternative to the degree. There is no separate mandatory experience requirement." (`covered_by_alternative: true`), or "needs confirmation" for unclear wording. It no longer says "The posting does not ask for a number of years." next to "Degree in IT or 3 years".
- **M1.** A degree in progress meets a degree path only for an internship that does not ask for a completed degree, or where the posting accepts current enrolment in its own words. An internship alone never turns an unfinished degree into a completed one.
- **Unresolved statements** read: "The posting says: “…” This app could not interpret this requirement reliably; it needs confirmation from the employer. It is neither counted as met nor as a gap."
- **Strong** needs every alternative resolved.
- **The summary sentence** never adds "It asks for no number of years." beside an alternative.

### Display (`requirements.js`, `localMatch.js`)

- The requirement row is named **"Education or experience"** (was "Degree or experience"), the same on every screen: Discover match details, "What the posting asks for", application preparation.
- No separate Experience row is shown when the years belong to that requirement.
- An unresolved statement says "Education or experience: this app could not interpret this requirement reliably; it needs confirmation from the employer", with the posting's own words quoted under it.

## 6. Results

### Development (frozen in `cdc5acd`, before the held-out run)

| Set | Clear alternatives | Required years precision / recall | Invented | Preferred → required | Kept years lost |
|---|---|---|---|---|---|
| Dev (109) | 57/57 | 27/27, 27/27 | 0 | 0 | 0/27 |
| Regression (75) | 28/28 | 14/14, 14/14 | 0 (targeted 0/58) | 0 | 0/13 |
| 4D.2.1 dev (64) | 25/25 | 18/18, 18/18 | 0 | 0 | 0/10 |
| Exposed 4D.2.1 held-out (64, reported only) | 25/25 | 18/18, 18/18 | 0 | 0 | 0/10 |

Also on every dev posting set: nested, cumulative, plain, unclear-recognised and conditional coverage 100%, unknown rate 0, preferred-years and optional recall 100%. Phase 4D.2's experience and seniority sets are unchanged (all targets met, no case changed).

End-to-end dev (300):
- decision accuracy **0.917** (275; before 0.703);
- met 78/90, not met 103/115, needs information 94/95;
- 0 false gaps (before 40), 0 false experience requirements (before 90), posting structure 30/30 (before 17/30);
- **1 unsupported claim** and 1 unsupported Strong, so A5 is recorded as failed on dev;
- explanation consistency 266/280.

The 25 dev misses:
- **11:** "experience, no degree" gets "needs information" instead of met. Matching verifies years only in a recognised career area (3G.2), and these postings' areas are not recognised. Conservative.
- **11 (ED15 ×6, ED24 ×5):** the years are named by a skill ("payroll", "account management"). Matching never computes skill years (3G.2), so the status is unknown. ED15-10 also gets Strong (pre-existing 3G.2 behaviour, no longer hidden by the old unclear reading). ED15's label also uses the field "accounting", which the posting does not name.
- **2 (ED21-04, ED21-07):** label disagreement. The label says "not met" for a *preferred* alternative, but policy M3 says a preferred alternative is never a gap.
- **1 (ED29-09):** label disagreement, counted as the unsupported claim. The candidate's Warehouse Clerk role is in operations, the job's own career area, so matching counts it. The label treats it as only transferable.

The labels were frozen and were **not** changed. The 3G.2 rules were not changed either (ranking scope).

### Held-out (run once, `e8b77e5`)

| Measure | Target | 4D.2.2 (4d21.2) | 4D.2.1 code (4d21.1) |
|---|---|---|---|
| Clear alternative accuracy (A1) | ≥ 0.95 | **0.95** (57/60) | 0.417 (25/60) |
| Required-years precision (A2) | ≥ 0.98 | **0.882** (30/34) ✗ | 0.397 (23/58) |
| Required-years recall (A2) | ≥ 0.90 | 1.0 (30/30) | 0.767 (23/30) |
| Preferred read as mandatory (A3) | 0 | **2** ✗ | 3 |
| Invented unconditional years (targeted) | 0 | **4/84** ✗ (brief section 14) | 33/84 |
| Kept years lost (A6) | 0 | 0/30 | 7/30 |
| E2E unsupported claims (A5) | 0 | **3** ✗ | 4 |
| E2E decision accuracy | (reported) | 0.887 (266/300) | 0.703 |
| E2E false gaps / false experience requirements | (reported) | 0 / 0 | 42 / 110 |
| Posting structure (e2e) | (reported) | 29/30 | 15/30 |

Secondary measures (4D.2.2 on held-out):
- nested 4/4, cumulative 12/12, plain 34/37, unclear recognised 7/8;
- conditional coverage 22/23;
- unknown rate 1/117;
- preferred-years recall 7/9, optional recall 0/3;
- e2e: met 67/90, not met 108/119, needs information 91/91, unsupported Strong 0, explanation consistency 250/280.

**The held-out misses, with their causes** (recorded as run, nothing tuned after it):
- **QX033** "an associate degree in Accounting (alternatively, three years of payroll experience)": "alternatively" inside parentheses is not a known lead, so 3 years are invented.
- **QX084** "We'd be thrilled if you had four years …" and **QX088** "Applicants with two years … will stand out": preferred cues outside the families, so the years are read as required.
- **QX102** "Supervisors here average nine years of tenure": "average … of tenure" with the people *before* the verb is not an ownership framing the reader knows, so 9 years are invented.
- **QX091-QX093** "You don't need any previous experience", "Experience is not a requirement", "Prior retail experience isn't necessary": no-experience wordings not in the family. No years are invented; "optional" is missed.
- **QX053** "An associate's or bachelor's degree, or three years spent working in childcare": "years spent working in" is not read as experience, so the years path is lost (no years invented).
- **QX016** "We accept 4 years … instead of the B.S. requirement": read as unresolved by the conservative fallback (needs confirmation, no years). Counted as a miss.
- **QX077** "A degree with experience or four years of experience": labelled unclear, read as an alternative.
- **E2E:**
  - 31 of the 34 decision misses are conservative ("needs information" where the label says met or not met): 16 "experience, no degree" for the same 3G.2 career-area reason as in dev, and EH11 ×7, the unresolved substitution.
  - The **3 unsupported claims** are real reader defects:
    - EH14-08 and EH14-10: "Degree holders in Accounting or candidates with two years …" loses the field, so a degree in another discipline counts.
    - EH22-02: "A degree in Finance as well as four years …" is not read as a degree requirement, so a candidate without a degree is shown as meeting the experience.

**Acceptance: not met.** A1, A6 and A7 pass. A2 (precision), A3, A5 and the brief's zero-invented-years target fail on the held-out set. Per the brief, no further correction was started.

### Disclosures

- The policy, labels, generators, held-out sets and rules have **one author** (the assistant). There was no independent labelling, so these results are not independent validation.
- The held-out generator was written before any rule, but by the same author, who cannot fully unsee it. While writing rules, the author avoided any rule motivated only by a held-out wording, and checked fresh wordings with a separate probe list instead.
- Two e2e label disagreements (ED21-04/07, ED29-09) were found on dev after the freeze and were left as labelled.
- The post-hoc internal explanation-consistency diagnostic (section 10) is not a frozen measure. It was written after the held-out run and is reported separately.

## 7. Ranking impact

`evaluation/phase4d22_ranking.py` compares every ranking set (3A, 3E, 3F, 3G, 3G.1, 3G.2 dev and held-out, and the 4D.2 set; 112 candidates, D4 unchanged) with the Phase 4D.2.1 after-record. Results: `results/phase4d22_ranking_comparison.json`.
- **No nDCG@10 drop above 0.100.** Nothing to investigate (A7).
- 5 orders changed, 1 top-5 / top-10 changed, 1 label changed, 4 gaps changed. All come from one set-3A posting, **J40** "Required: React, TypeScript, CSS, 2+ years.": the "2+ years" is now read (the old reader missed it), so the job is judged mid level. C3's D4 nDCG@10 moves 0.888 → 0.881; the C3/J40 label goes strong → review.
- 28 education findings changed, from JE40 / JE41 ("Bachelor/Master of Science in Nursing preferred"), now read as preferred degrees. No gap was added.
- 30 experience texts changed on HJ087: they are the single alternative explanation (section 5), replacing "The posting does not ask for a number of years.".
- **Named candidates unchanged:** K01, K02, K08, RC07, HC15, CE20, RC15, HC08, RC11 and **CE17** (identical order, nDCG@10 and MRR).

Historical evaluations (`evaluation/phase4d22_history.py` → `results/phase4d22_current/`, every difference listed against the 4D.2.1 record, which is kept byte for byte):
- 3E dev, freshness and freshness variants: version strings only.
- Set 3A in 3E, 3F, 3G, 3G.1 and 3G.2: only J40.
- 3C.1: snippet G04 "Training is provided. No prior Kubernetes experience is necessary." now quotes both statements (evidence 26/26 → 27/27).
- 4D salary: the reader version string only. Every pay reading is the same, so salary behaviour is unchanged.

## 8. How it is shown

Before (4D.2.1), the match details for "A degree in IT, or 3 years of comparable work experience." showed two rows that contradict each other:
- Experience: The posting does not ask for a number of years.
- Degree or experience: Degree in IT or 3 years of comparable experience. Met through your qualifying degree.

After (4D.2.2), there is one row:
- Education or experience: Degree in IT or 3 years of comparable experience. Met through your qualifying degree.

The same holds in "What the posting asks for", application preparation and the summary sentence. The screenshots are in section 10.

## 9. Performance

`evaluation/benchmark_phase4d22.py` ran Phase 4D.2.1 (a `git archive` of `99ef84b`) and Phase 4D.2.2 one after the other on the same machine (Apple M4, 16 GB), with the same synthetic inputs at 100 to 20,000 saved postings. It used development inputs only. Records: `results/phase4d22_benchmark.json`. (A screenshot trial overlapped the first Phase 4D.2.1 measurement at 1,000 and 5,000 postings, so those two sizes were measured again alone. The two measurements agreed within 1%.)

| Measure | 100 to 20,000 postings | At 20,000 |
|---|---|---|
| Find & Save (new postings) | +4% to +5% | 126.0 s → 132.0 s |
| Lists, full and compact (first load) | +11% to +15% | compact 15.8 s → 17.9 s |
| Dashboard | +15% to +18% | 12.5 s → 14.7 s |
| Warm lists, details and trends | −1% to +4% up to 5,000; +14% to +22% from 10,000 | details 11.0 s → 13.1 s |
| Posting reader (qualification texts) | +45% to +47% | 0.27 → 0.40 ms a posting |
| Posting reader (pay and experience texts) | +29% to +38% | experience 0.36 → 0.50 ms a posting |
| Matching (qualification postings) | +31% to +32% | 0.46 → 0.60 ms a job |
| Matching (experience postings) | +24% to +28% | 0.49 → 0.63 ms a job |
| Duplicate review, grouping, sources, hide and restore | −2% to +5% | unchanged |
| Response sizes and peak memory | 0% | unchanged |

**This is a larger overhead than 4D.2.1's**, which the owner accepted. Most of it is the qualification reader. It builds a clause unit, with its years and degree scans, for every sentence of a posting, including sentences that mention no degree, education or years: `_units` was about 16% of reading time in a profile over 2,000 dev postings. A cheap pre-check (skip sentences with none of those words) would likely remove most of the cost without changing any reading. It was **not** made, because the rules were frozen and the held-out run had happened. It is recommended for the owner's decision.

## 10. Verification

Full log: `verification.log` in the review folder.

**Suites**
- Backend: 2,484 passed. One earlier full run crossed local midnight and 5 application-date tests failed ("today" changed during the run). They pass on rerun; this is a pre-existing midnight sensitivity of those tests, not a change of this phase.
- Frontend: 589 passed in six time zones (UTC, New York, Los Angeles, Kathmandu, Pago Pago, Kiritimati).
- Lint: clean (oxlint, 0 findings). Production build: fine (main chunk 416.74 kB).

**Evaluations**
- `phase4d22_qualification`, `phase4d22_ranking` and `phase4d22_history --check` reproduce exactly.
- With the 99ef84b code:
  - `phase4d21_qualification`, `phase4d21_ranking` and `phase4d21_history --check` reproduce;
  - the 4D.2.2 "before" and "held-out original" records reproduce;
  - `phase4d2_history` reproduces with the a199e85 code.
- Phase 4D.1 salary, dev and regression (183 cases): identical apart from the posting reader's version string, with 0 false claims remaining. Salary extraction is unchanged.
- The historical evaluations whose original files predate 4D.2.1 report "CHANGED" against those originals, as in 4D.2.1. Their current state is recorded and reproduced by the history runner.

**Post-hoc internal explanation-consistency diagnostic** (written after the held-out run; not a frozen measure). It checks that each shown explanation agrees with itself, independent of the labels:
- no "no number of years" text beside a degree-or-experience requirement;
- the row text is its requirement plus its outcome;
- the outcome fits the status;
- no years are shown both as required and as an alternative path;
- the summary agrees with the row.

Results:
- 4D.2.2: **600/600** consistent (300 dev, 300 held-out e2e cases).
- The 4D.2.1 code: 270/600. The 330 failures are all the contradiction this phase removes.

**Browser** (headless Chrome over CDP, synthetic data, one fixed time, before = 99ef84b with the same data and steps):
- 5 sizes (desktop 1440, tablet 820, phone 390, small phone 320, 200% zoom) × 4 profiles × before / after = 40 runs and 532 screenshots.
- **529 checks passed, 0 failed.** They cover:
  - the contradiction fix on the match details and in application preparation for every profile;
  - nested, condition, question, unresolved, ownership, preferred, cumulative, M1 and training;
  - the cards (no overflow, nothing under 11 px), keyboard focus and Enter;
  - no page errors.
- The contradiction is present in all 20 "before" runs, both on the job and in the application. It is absent in all 20 "after" runs.
- Accessibility and layout audit on every screenshot: 532/532 clean (no horizontal overflow, unnamed control, unlabelled field, duplicate id or low contrast).
- Network: 0 outside requests, 0 AI requests, 0 provider requests and 0 blocked outbound connections in all 40 runs.
- Not covered: Safari, real devices and screen readers.

**Privacy** (all 32 outgoing commits, `2a64a9c..HEAD`):
- author and committer are the GitHub noreply address only;
- 0 email addresses, 0 home-folder paths and 0 key-like strings added;
- no sensitive file in any commit;
- no tracked env, credential, token or database file;
- the real database's sha256 is unchanged.

**Rollback:** demonstrated (section 12).

## 11. Tests and changed assertions

New tests:
- `test_phase4d22_evaluation.py` (11):
  - the frozen design;
  - the generators reproduce the sets;
  - sizes and coverage;
  - the regression contents;
  - no shared 8-word sequence;
  - the e2e labels follow the rule;
  - the held-out refusal;
  - raw text only;
  - the before baseline;
  - the frozen dev record;
  - the held-out records as run, misses included.
- `test_phase4d22_qualification.py` (53):
  - the owner's examples word for word;
  - strength and ownership;
  - structures and the fallback;
  - offsets and determinism;
  - the single explanation, M1, unresolved statements;
  - the frontend fixture.
- `frontend/src/phase4d22.test.js` (7): on the backend's real fixture.

Every changed assertion is explained in place with "Phase 4D.2.2 (changed assertion)":
- **Rules versions 4d21.1 → 4d21.2:**
  - backend: `test_job_analysis`, `test_job_understanding`, `test_phase3g_ranking`, `test_phase4d1_salary` (the pay reader stays 4d1.2), `test_phase4d2_experience`, `test_phase4d21_qualification`, `test_populated_migrations`;
  - frontend fixtures in `phase4d1`, `phase4d2` and `phase4d21`, plus `phase3f` (technical details).
- **Reproduction tests** (3C.1, 3E dev and set 3A, 3F, 3G, 3G.1, 3G.2, 4D salary): the Phase 4D.2.1 record is now pinned by hash. The current results are compared with `phase4d22_current/`, and each difference is named in the comment.
- **"Degree or experience" → "Education or experience"** (frontend `phase4d21.test.js`, two assertions).

The frontend fixtures were regenerated. Besides version strings, only the 4D.2.1 qualification fixture changed: the F072-style experience text, and one substitution's option details. No test was skipped or weakened.

## 12. Rollback and deployment safety

**Rollback:** `git revert 7d7d0f1 6b12367 9b23fd2 6566561 1512231 d2ca507` (newest first: the references, the display, the history and changed assertions, the behaviour tests, matching, the reader). Demonstrated in a temporary clone at `20b3ea9`:
- the six reverts apply without conflicts;
- the services, the frontend sources and the fixtures are then identical to `99ef84b`;
- the backend suite passes (2,431) and so does the frontend suite (582);
- `phase4d21_qualification`, `phase4d21_ranking` and `phase4d21_history --check` reproduce the Phase 4D.2.1 records, and `phase4d22_qualification --check` reproduces the 4d21.1 held-out-original record.

The evaluation design, the frozen records, the ranking comparison, the benchmark and the documents stay as a record. No schema change is involved, and saved insights are only marked outdated, so nothing in a database needs undoing.

**Feature flag or fallback (assessed, not built):**
- A **runtime flag** that switched between the 4d21.1 and 4d21.2 readers would need the removed 4D.2.1 alternative code restored beside the new reader, with two code paths to test. It would also need both rules versions kept in matching caches and in the outdated-insight check. That doubles the surface the evaluations cover, and nothing was built for it.
- The reader is **already conservative where it is unsure:** an unread relation is unresolved (needs confirmation, no years), and unclear wording gives no years. The remaining held-out errors are the opposite kind: confident readings of wordings outside the families (section 6).
- **Recommendation:** deploy only after the owner accepts the documented limitations, and roll back by `git revert` if needed (demonstrated above, no data migration). If a gradual path is wanted, the smallest safe one is to keep the 4d21.2 reader but show any years whose cue is not in a known family as "needs confirmation" rather than required. That would be a rules change (4d21.3), measured on a new held-out set, and was not started.

## 13. Database, privacy and network

- No schema change and no migration. Saved local matches carry the rules version (now 4d21.2), so they are recomputed. Saved AI insights are only marked outdated.
- The real database was not opened; its sha256 is unchanged.
- Synthetic data only, in temporary folders with `JOB_AGENT_TESTING=1`.
- No credentials, resume or `.env` were read.
- No provider, AI, email or job link was contacted. Salary extraction is unchanged.

## 14. Limitations

- **The held-out acceptance failure (section 6).** The reader is rule-based and compositional. Real postings phrase strength, ownership and negation in more ways than its families know. When a cue is missed, years can still become a requirement (4 of 84 targeted held-out cases, against 33 for the 4D.2.1 code).
- **Career-area verification (3G.2).** "Experience, no degree" applicants are often "needs information" rather than met, because years are verified only in a recognised career area, and skill-named years are never computed.
- **"Completed" is not shown in the requirement sentence.** For "A completed degree in IT or 1 year of help desk experience", the row says "Degree in IT or 1 year of experience. Your profile does not show either qualification path." M1 is applied, but the word "completed" (the reason a degree in progress does not count) is not in the shown sentence; the posting's own words are quoted in "What the posting asks for".
- **Unrelated degrees in plain requirements.** A plain "Bachelor's degree in Accounting" requirement still says "meets" for any bachelor's degree, with a separate "different field" row, as before.
- **Same-author data** (section 6, disclosures).

## 15. Push status

Not pushed and not merged. The 11 Phase 4D.2 commits, the Phase 4D.2.1 commits and the Phase 4D.2.2 commits remain local. Waiting for the owner's review.

**Later:** the owner accepted the improvements and asked for one bounded corrective phase. Phase 4D.2.3 (rules 4d21.3) was measured on new held-out sets; see `docs/PHASE4D23_QUALIFICATION_FINALIZATION.md`.
