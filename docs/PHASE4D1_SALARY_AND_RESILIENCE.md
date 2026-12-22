# Phase 4D.1: salary accuracy, offline resilience and final interface corrections

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`.
Waiting for the owner's review. Phase 4E has not started.

Phase 4D was accepted with corrections. Phase 4D.1 makes them:

- **Salary accuracy.** The posting reader now decides, for every amount of
  money, whether it is this opening's pay, supplementary compensation (a
  commission, bonus, allowance...) or not this job's pay at all (another
  role's, future pay, a comparison). The four false claims Phase 4D found
  are gone. Stated formats are read as written, and nothing missing is
  filled in.
- **Link wording.** "Confirmed broken: none" could be read as "every link
  works". It is now "Link availability: Not checked".
- **Offline resilience.** The Trends, Duplicate review and Manage sources
  drawers can no longer break Discover when their code or data cannot be
  loaded.
- **320 px Sort by.** The sort control no longer overhangs the list panel.

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized` at `9a4c9a7`; `origin/phase2-ui-redesign`
  at `c3bc26c`; `main` at `55ef9ab`; the working tree was clean.
- Before any change, an all-branches backup was made:
  `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261222-083539.before-phase4d1.bundle`.
  It was verified, cloned into a new folder and fscked. Every branch tip,
  tag and tree matched the repository. Every earlier backup is kept.
- Baseline: 2,229 backend tests passed, and all 16 historical evaluations
  (plus the 4C variants) reproduced.

## 2. The owner's Phase 4D decisions

| # | Decision | Where it is applied |
|---|---|---|
| 1 | `compact-1` is Discover's default list. `full-1` stays for compatibility. | Unchanged from 4D. Both contracts are tested (`test_phase4d1_visibility.py` checks they hide the same postings). |
| 2 | Correct the unsupported salary readings and read more stated formats. | Section 3 (reader 4d1.1, then 4d1.2) and section 4 (display). |
| 3 | Source visibility stays separate from provider searching. | Hiding never stops Find & Save searching a source (tested again in section 7). |
| 4 | Add offline failed-load protection to the Trends and Duplicate review drawers. | Section 5; Manage sources uses the same guard. |
| 5 | Pagination, observation pruning and broader caching stay in Phase 4F. | Nothing of the kind was built. |
| 6 | The GitHub push is authorized only if every acceptance criterion passes. | See the final report. |

## 3. The salary reader (rules 4d1.1, then 4d1.2)

### The evaluation came first

Before the reader was changed, a new evaluation was written and committed
(`e8d2ef2`):

- the policy `backend/evaluation/ground_truth/phase4d1_salary_policy.md`
  (labels 4d1.1);
- 107 development postings and 110 fresh held-out postings, plus 6
  multi-source cases in each set;
- the runner, and the old reader's results on dev and regression.

The 70 Phase 4D cases were relabelled under the new policy and are used
only as **regression examples**. They are not a held-out set, because the
reader was corrected with them in view.

The dev and held-out postings use different occupations, wording and
titles; a test checks that they share none. Hashes of the policy and of
every set are pinned in `test_phase4d1_salary_evaluation.py`.

### What the reader does now (`backend/services/pay_reader.py`)

Each amount is given one of three kinds:

- **This opening's pay:** `salary`, `stipend` or `one_time` (a lump sum
  or one-time payment).
- **Supplementary compensation**, kept apart and never shown as pay:
  - `commission`, `bonus`, `signing_bonus`, `incentive`;
  - `on_target` (on-target earnings);
  - `education_assistance` (tuition reimbursement, certification support);
  - `relocation`, `allowance`;
  - `premium` (a shift or overtime differential; see the disclosures).
- **Not this job's pay** (`compensation_not_pay`), with a reason:
  - `other_role`: another role's or other employees' pay;
  - `future_pay`: pay after a conversion, after graduation, or a raise;
  - `comparison`: a market average, or "more than most";
  - `tips`: an estimate of tips.

  Unrelated money is dropped without being listed: amounts billed to
  clients, sales quotas, budgets, loans and the like.

A posting that says the role is paid by commission only gets a
`commission_only` marker. No base pay is invented for it.

Ownership: when the sentence names who is paid, the reader compares that
role with the job title. If the role differs ("senior engineers", "full-time
analysts") the pay is not this job's. "Interns", "fellows" and "trainees"
count as one another. When it is not clear whose pay it is, the amount is
**not** attributed to this job.

### Formats

Read as written, never converted:

- "22 USD per hour", "24 USD" (a code after the number);
- "INR 25,000", "AUD 65,000" (a code before it);
- "₹40,000", "A$30", "€2,000" (a sign before or after);
- "19 to 23 dollars", "Between 15 and 18 dollars" (ranges in words);
- "€2,000 one-time payment", "$5,000 lump sum" (one-time payments);
- "up to", "at least" and "from" (one end stays empty);
- "lakh" and Indian digit grouping.

Things that are never done:

- no USD is assumed from "$" (a dollar sign is used by many currencies);
- no period is inferred from the size of an amount;
- "bi-weekly" and similar unlisted periods stay unknown;
- an ambiguous "60.000" is not guessed.

### Results

| Set | Before (reader 4c.1) | After (reader 4d1.1, frozen) | Target |
|---|---|---|---|
| Dev: cases fully correct | 51/113 (45.1%) | **112/113 (99.1%)** | ≥ 90% |
| Dev: statement precision | 70/84 (0.83) | **99/99 (1.0)** | ≥ 98% |
| Dev: statement recall | 70/100 (0.70) | **99/100 (0.99)** | ≥ 85% |
| Dev: invented currencies / periods | 0 / 1 | **0 / 0** | 0 |
| Regression (the 4D cases) | 53/70 | **70/70** | — |
| The four 4D false claims (D14, D18, H18, H29) | 4 | **0** | 0 |
| **Held-out** (run once): cases fully correct | — | **112/116 (96.6%)** | — |
| Held-out: precision / recall | — | **87/87 (1.0) / 87/89 (0.978)** | — |
| Held-out: invented currencies / periods; unsupported attributions | — | **0 / 0; 0** | — |

Commission-only was correct for all 107 dev and 110 held-out postings,
and multi-source for all 6 cases in each set.

**The dev miss (D098) is a label error.** The posting gives freelance
writers' pay; the case was labelled as the Marketing Coordinator's pay.
The reader is right, and the label was not changed, because the set is
frozen.

**The held-out disagreements** were recorded as they came out (`bc95e81`).
Nothing was changed to fix them:

- **H017:** a sentence starting with "€" was not split from the sentence
  before it, so "senior engineers" in that sentence looked like the owner
  of the pay. The pay was missed; nothing false was attributed.
- **H031 and H073:** "certification" near a wage made the reader call the
  wage education assistance.
- **H069:** a per-word rate in a sentence with no pay word was not read.

### 4d1.2: one change after the held-out run

While building the review examples (not from the held-out set), one more
false attribution appeared: "Senior engineers on this team earn $150,000 a
year" in a *Junior Software Developer* posting was read as this job's pay.
The word "team" counted as the person being paid. Under 4d1.2 a generic
word ("team", "staff") counts only as the subject of the sentence, not when
it sits inside a phrase about a role ("on this team", "with our staff").

- 6 tests cover it, including cases that must stay this job's pay
  ("Everyone on our team earns $20 per hour").
- Dev (112/113) and regression (70/70) are unchanged under 4d1.2
  (`results/phase4d1_salary_after_freeze.json`).
- **The held-out set was not run again.** Its recorded result belongs to
  the frozen 4d1.1 reader. 4d1.2 has no held-out figure of its own.

### Disclosures

- **Not independent validation.** The policy, the cases and the reader
  were all written by the same author, with synthetic postings. The
  held-out set guards against tuning on the cases, but it is not a
  measurement of real postings by a separate team.
- **The `premium` kind was added after the policy was frozen.** No case
  uses it; it stops a shift differential being read as a salary.
- **A 4C rule is reversed.** Phase 4C scenario S14 said "a stipend with no
  period is a total". Under 4d1.1 the period stays unknown. The original
  4C result still reproduces at `9a4c9a7`; the current behaviour scores
  52/53 there, with S14 failing by design.

## 4. How pay is shown

In a job's details:

- **Pay** rows are this opening's pay only.
- Supplementary compensation appears under its own label, for example
  "Commission: up to $2,000 commission per month (currency not stated)".
- **Not this job's pay** names the amount and why, for example
  "$85,000: future pay (after a conversion, graduation or raise)".
- Commission-only reads "Commission only: the posting states no base pay".

What the posting leaves out is said, never filled in: "(currency not
stated)", "(period not stated)", "up to", "at least". "Dollars" written
without a sign stays "dollars".

The sources' salary comparison uses pay only: a bonus is never compared
with a salary. Cards are unchanged; they show only the amounts the job
board's own fields give.

## 5. Offline resilience

The three Discover drawers load their code only when opened. Before 4D.1,
a failed load of the Trends or Duplicate review code (offline, or a
dropped connection) had nothing to catch it, so Discover itself could fail.

- **One guard for all three** (`DrawerLoader.jsx`, `drawerLoad.jsx`). A
  failed code load, or a failure while a drawer is showing, gives a small
  dialog: "*Trends* could not open. … Nothing was changed." It has
  **Close** and **Try again** buttons and the alert-dialog role.
- **Data errors inside a drawer** (offline, a server error, a dropped
  connection) give a message with **Try again**. Trying again only reads
  again: grouping, "different jobs", hiding or restoring is never sent a
  second time.
- **Slow answers** show "This is taking longer than usual…" after 8
  seconds. The drawer keeps waiting.
- **Nothing retries on its own.** There are no timers that send requests.
- **Stale answers:**
  - each drawer stops listening when it closes or when a newer request
    starts;
  - Trends keeps every answer with the request it answers.
- **Closing while loading and rapid reopening** are safe. Every close
  makes a fresh loader, so the next opening loads again, and an old answer
  is ignored.
- **Focus:** Escape and Close return focus to the button that opened the
  drawer (`useDialogFocus`).
- **The rest of the page is not touched:** the selected job, filters,
  scroll position and application data stay as they were.

## 6. Link wording and the 320 px sort

**Links.** The Manage sources links section now starts with
"Link availability: Not checked — This app does not automatically visit
job links, so it cannot say whether any link still works." The counts stay
separate:

- missing links;
- not a web address (invalid);
- unsafe;
- "Complete web address" (formerly "Web address given").

Nothing says or implies that a link works. The API's `confirmed_broken: 0`
field is kept, for compatibility.

**Sort.** The status row (job count, Sort by) used `flex-wrap: nowrap`, so
at 320 px the select overhung the list panel. The row now wraps, the sort
control can shrink, and below 480 px it takes its own full-width line under
the count. Text stays at 12 px or more.

The fix was checked at 320, 360, 375, 390, 430, 820, 1024 and 1440 px and
at 200% zoom, with long sort labels and titles, different counts and
active filters (see the review gallery). The 4D mobile cards are
unchanged.

## 7. Source visibility (regression)

`backend/test_phase4d1_visibility.py` sets up one source with a saved job,
an application, a cover letter, an interview, a grouping decision, search
observations and matching evidence. It then checks the following:

- **Hiding changes only the setting.** No other stored row changes.
  Applications, documents, interviews, grouping decisions and the source's
  own facts stay reachable while it is hidden.
- **The source leaves the visible views:**
  - both Discover lists;
  - the Dashboard's job summaries (its applications still name their
    source, by design);
  - trends.
- **Shared opportunities stay reachable.** An opportunity the hidden
  source shares with a visible one stays reachable through the visible
  source, and its details never name the hidden one.
- **Find & Save still searches the hidden source.** Its new postings are
  saved and counted.
- **"Show all" restores every view exactly.**
- **`full-1` and `compact-1` hide the same postings.**

## 8. Performance

`backend/evaluation/benchmark_phase4d1.py` compares a `git archive` copy of
Phase 4D (`9a4c9a7`) with Phase 4D.1. Both versions get the same synthetic
answers as the Phase 4D benchmark.

**Method:**
- the same machine (Apple M4, 16 GB) and the same Python 3.14.4;
- run one after the other (Phase 4D.1, then 4D), with no browser or test
  running at the same time;
- the median of 3 runs below 10,000 saved postings, and one run from
  10,000.

**What is measured:** everything the Phase 4D benchmark measures, plus
salary reading:
- "Salary of every saved posting": the pay statements each job's details
  show, read for every saved posting;
- "Posting reader, pay-heavy texts": the posting reader run on the 107
  Phase 4D.1 dev postings, repeated to the size.

Results are in `backend/evaluation/results/phase4d1_benchmark.json`.
Each cell reads Phase 4D → Phase 4D.1.

| Measure | 100 | 1,000 | 5,000 | 10,000 | 20,000 |
|---|---|---|---|---|---|
| Find & Save, all new (ms) | 614 → 611 (-1%) | 6,033 → 6,047 (+0%) | 30,128 → 30,279 (+1%) | 60,350 → 60,590 (+0%) | 121,216 → 121,400 (+0%) |
| Find & Save again (ms) | 23.3 → 22.6 (-3%) | 116 → 116 (+1%) | 534 → 532 (-0%) | 1,041 → 1,042 (+0%) | 2,062 → 2,083 (+1%) |
| Full list (full-1), cold (ms) | 93.2 → 94.3 (+1%) | 810 → 824 (+2%) | 4,052 → 4,140 (+2%) | 8,091 → 8,247 (+2%) | 16,423 → 16,736 (+2%) |
| Full list size (KB) | 486 → 486 | 4,858 → 4,858 | 24,314 → 24,314 | 48,642 → 48,642 | 97,374 → 97,374 |
| Compact list (compact-1), cold (ms) | 83.3 → 84.8 (+2%) | 731 → 744 (+2%) | 3,639 → 3,724 (+2%) | 7,365 → 7,505 (+2%) | 14,734 → 15,063 (+2%) |
| Compact list, warm (ms) | 30.7 → 30.0 (-2%) | 197 → 197 (+0%) | 954 → 961 (+1%) | 6,473 → 6,650 (+3%) | 13,255 → 13,604 (+3%) |
| Compact list size (KB) | 234 → 234 | 2,371 → 2,371 | 11,922 → 11,922 | 23,851 → 23,851 | 47,746 → 47,746 |
| Compact list peak memory (MB) | 4.61 → 4.62 | 42.1 → 42.3 | 202 → 203 | 341 → 342 | 578 → 579 |
| Details (ms) | 8.75 → 8.59 (-2%) | 49.5 → 49.0 (-1%) | 192 → 192 (-0%) | 4,974 → 5,130 (+3%) | 9,939 → 10,238 (+3%) |
| Dashboard (ms) | 69.4 → 70.7 (+2%) | 563 → 579 (+3%) | 2,846 → 2,927 (+3%) | 5,786 → 5,924 (+2%) | 11,538 → 11,891 (+3%) |
| Trends (ms) | 6.14 → 5.83 (-5%) | 50.7 → 50.1 (-1%) | 213 → 211 (-1%) | 8,824 → 9,108 (+3%) | 17,612 → 18,230 (+4%) |
| Duplicate review (ms) | 3.72 → 3.55 (-5%) | 32.9 → 33.0 (+0%) | 110 → 110 (+1%) | 219 → 221 (+1%) | 399 → 402 (+1%) |
| Source facts: GET /sources, cold (ms) | 24.1 → 27.3 (+13%) | 127 → 127 (-0%) | 567 → 567 (+0%) | 2,073 → 2,054 (-1%) | 4,156 → 4,134 (-1%) |
| Salary of every saved posting (ms) | 30.1 → 32.2 (+7%) | 298 → 318 (+7%) | 1,488 → 1,594 (+7%) | 2,969 → 3,182 (+7%) | 5,957 → 6,367 (+7%) |
| Posting reader, pay-heavy texts (ms) | 32.1 → 37.1 (+16%) | 318 → 365 (+15%) | 1,588 → 1,822 (+15%) | 3,178 → 3,639 (+15%) | 6,384 → 7,254 (+14%) |

**Reading the table:**
- **Salary reading is slower.** Deciding whose money an amount is costs
  about 7% more over all saved postings (about 0.32 ms a posting), and 15%
  more on texts full of amounts.
- **The views that read postings are 2-3% slower at 10,000 and more**
  (lists, details, dashboard, trends). That matches the reader's cost, but
  differences this small are close to run-to-run noise. The 100-posting
  GET /sources difference is noise (24 ms against 27 ms).
- **Nothing else changed:** response sizes are identical, peak memory is
  unchanged, and Find & Save takes the same time.
- **The number of pay statements found fell by 9%** (14,954 → 13,647 at
  20,000). That is the correction, not a speed effect: commissions,
  bonuses and other roles' pay are no longer counted as pay.

**What did not change:**
- `compact-1` is still Discover's list and `full-1` still answers.
- Discover makes one list request. A job's details load only when it is
  opened, with no request per posting (checked in the browser run; see
  section 9).
- Nothing from Phase 4F (pagination, pruning, caching) was added.

## 9. Verification

The full record is `~/AI-Job-Agent-review/phase4d1-review-2026-12-22-0925/verification.log`.

**Test suites:**
- **Backend:** 2,321 passed (it was 2,229 before 4D.1).
- **Frontend:** 564 passed in each of six time zones: UTC,
  America/New_York, America/Los_Angeles, Asia/Kathmandu, Pacific/Pago_Pago
  and Pacific/Kiritimati.
- **oxlint:** no warnings. **The Vite build** succeeds, and each drawer is
  still its own chunk.

**Evaluations:**
- **Unchanged:** every historical evaluation 4D.1 does not change
  reproduces exactly with the current code. That covers the run baseline,
  3D ranking, 3E, 3F (and insights), 3G (and claims), 3G.1 (and claims),
  3G.2, 4B duplicates, 4C salary changes and 4D reliability. So D4 ranking
  and matching are unchanged.
- **Changed by design** (3C.1, 4C freshness and its variants, 4D salary):
  each original file is unchanged and reproduces with its own code
  (`9a4c9a7`). The current behaviour reproduces from
  `results/phase4d1_current/`.
- **The 4D.1 salary records:** the before-results reproduce at `e8d2ef2`
  (reader 4c.1), the held-out record at `bc95e81` (reader 4d1.1), and the
  after-freeze record with the current code.
- **No original result file has changed since Phase 4D** (74 files).

**Browser** (headless Chrome, synthetic data, fake providers, network
blocked):
- **Totals:** 665 automated checks passed and 3 failed, across 9 widths,
  no data, two time zones and the 4D "before" runs. No check failed in
  a 4D.1 run.
- **The 3 failures are all in the 4D "before" runs.** There, opening Trends
  or Duplicate review offline blanked the whole page. In 4D.1 the same steps
  show the message with Close and Try again. Focus moves into it, and Escape
  returns focus to the opener. The selected job, the filter and the tab are
  kept.
- **Discover's requests:**
  - one `compact-1` list request;
  - one details request per job actually opened;
  - no request per posting.

**Network and privacy:**
- no outbound connection was attempted;
- the only provider requests came from the one Find & Save step that
  deliberately runs a search (against fake providers);
- no fake key appears in any saved file;
- no AI request and no link visit.

**The real database:** its hash is unchanged (`ef8938cc…`). It was never
opened.

**Migrations:** the populated-migration tests and the Phase 4D upgrade test
pass. There is no schema change.

## 10. Tests and changed assertions

New tests:

| File | Tests | What they cover |
|---|---|---|
| `backend/test_phase4d1_salary.py` | 81 | Kinds, formats, unknowns, the four false claims, commission-only, ownership (4d1.2), and the frontend pay fixture. |
| `backend/test_phase4d1_salary_evaluation.py` | 5 | Frozen policy and sets, the generator, coverage, labels, the regression mirror. |
| `backend/test_phase4d1_visibility.py` | 6 | Section 7. |
| `frontend/src/phase4d1.test.js` | 9 | Pay display, link wording, drawer guards, the 320 px sort CSS. |

Every changed assertion is marked "Phase 4D.1 (changed assertion)" in the
code:

1. `test_job_understanding.py`: an $8,000 stipend with no period now has
   no period (it was `total`).
2. `test_job_understanding.py` and `test_phase4d1_salary.py`: the rules
   version (4c.1 → 4d1.1 → 4d1.2).
3. `test_phase3c1_evaluation.py`: pins the original result file's hash and
   compares the current behaviour with
   `results/phase4d1_current/phase3c1_evaluation.json`.
4. `test_phase4d_salary_labels.py`: the same for `phase4d_salary.json`.
5. `phase4b.test.js` and `phase4d.test.js`: the drawers are still loaded
   only when opened, now through the guarded loader.
6. `phase4c.test.js`: a salary with no period now ends "(currency and
   period not stated)".

**Historical results are never overwritten.** Where 4D.1 changes an old
evaluation's output (3C.1, 4C freshness and its variants, 4D salary):

- the original file is kept byte for byte, and reproduces with its
  original code (`git archive 9a4c9a7`, then `--check`);
- the current behaviour is recorded apart, in
  `backend/evaluation/results/phase4d1_current/`, with
  `differences.json`.

Under the original 4D salary labels, the current reader scores dev 31/35
(it was 28) and held-out 32/35 (it was 28). The other differences come
from the new policy: supplementary amounts are kept as kinds, and
`one_time` is a kind of its own.

## 11. Database, privacy and network

- **No schema change.** No migration was added, and the readings are not
  stored.
- **Nothing new is sent anywhere.** No AI request, no provider request
  outside Find & Save, no link visit.
- **Review material is synthetic.** The review fixtures and screenshots
  use synthetic postings and temporary databases only.

## 12. Limitations

- The held-out score belongs to reader 4d1.1. Reader 4d1.2 differs by one
  ownership rule and was checked on dev and regression only.
- The three held-out error types (H017, H031/H073, H069) remain.
- The ownership rules are word lists. An unusual way of naming another
  role may still be missed. When ownership is unclear, the amount is left
  out rather than attributed to this job.
- **Found in the review, not changed: the experience level has the same
  ownership problem.** In the D18 example ("Our senior engineers earn
  $150,000 a year" in a Data Analyst Intern posting), the details show
  "Level: Senior". Phase 4D does the same (`experience.level = senior` at
  `9a4c9a7`). The level feeds matching, and this phase must not change
  ranking, so it is left for the owner to decide.
