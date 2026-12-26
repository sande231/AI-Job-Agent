# Phase 4D release preparation: conservative fallback F1, temporary-folder cleanup, Phase 4D closure

**Status (2026-12-25): implemented and verified on `phase2-ui-redesign-sanitized` after `65f5739` (Phase 4D FINAL).**
Matching rules 4d21.6; the posting reader and experience reader stay 4d21.5; career areas 3g.4 and labels 4d24.1
unchanged. No weight, formula or ranking policy changed, and no schema change. Phase 4E has NOT started; Greenhouse was
not contacted. The push status is in section 16.

The owner's decisions for this task (after reviewing `Phase4D-Closure-Review.zip`):
1. keep Phase 4D FINAL at `65f5739` as the foundation;
2. approve the proposed F1 conservative fallback;
3. fix the evaluation temporary-directory leak;
4. accept the documented remaining accuracy limitations for continued development;
5. close Phase 4D after verification;
6. conditionally authorise the push of the development branch;
7. no merge into main;
8. no Phase 4E implementation.

"This is a small release-preparation task. No additional qualification parser expansion, new vocabulary campaign or
engine redesign."

| Commit | What |
|---|---|
| `69fe44f` | F1 (matching rules 4d21.6), its tests, changed assertions, frontend fixtures (version strings only), the historical record `phase4drelease_current/` |
| `18e2e1c` | The F1 records: qualification sets and ranking sets against the Phase 4D FINAL records, with pins |
| `e4f4b1e` | Temporary-folder cleanup (`evaluation/tempdirs.py`) in 16 scripts, with tests |
| `ba0b0b5` | `JOB_AGENT_KEEP_TEMP=1` to keep a run's folders for debugging |
| later | Benchmark record and documents (no service change after `69fe44f`) |

Contents: 1 start state · 2 F1 · 3 how F1 was evaluated · 4 results · 5 the named cases · 6 the trade-off ·
7 consistency across views · 8 ranking · 9 temporary-folder cleanup · 10 performance · 11 verification ·
12 browser · 13 tests and changed assertions · 14 rollback · 15 remaining limitations · 16 push · 17 Phase 4D
closure and Phase 4E readiness.

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized`, HEAD `65f5739`, clean tree; `origin/phase2-ui-redesign` at `2a64a9c`,
  `origin/main` and `main` at `55ef9ab` (checked with `git ls-remote`); repository `user.email` is the GitHub noreply
  address. Read first: the Phase 4D closure report, `PROJECT_HANDOFF.md` and `docs/PHASE4D_FINAL_CONTAINMENT.md`.
- Real database `backend/applications.db`: checked by sha256 only (`ef8938cc…`), never opened.
- All-branches backup before any change:
  `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261225-173030.before-phase4d-release.bundle` (sha256
  `d5c9c949…`), verified with `git bundle verify` and restore-tested: a clone has every branch tip
  (`phase2-ui-redesign-sanitized` `65f5739`, `phase2-ui-redesign` `3737077`, `main` `55ef9ab`), the same tree as the
  working copy, and a clean `git fsck`. Every earlier backup is kept.

## 2. F1: duty lines alone never verify experience (matching rules 4d21.6)

Before (4d21.5), a role counted as verified experience when (b) its title named the job's occupation or the kind of
work the years name, (c) its own duty lines described that kind of work, or (d) it was the same occupation of a shared
career area. The last unsupported claim of the Phase 4D FINAL challenge run (XE07-09: "Welcomed volunteers at the door"
meeting "4 years of volunteer coordination experience") came through (c).

Now (4d21.6, `services/job_matching.py`, `_experience`):
- only (b) a matching title or (d) the same occupation verifies, and only with enough documented time
  (unchanged rules for time);
- a role that qualifies only through its duty lines is related experience: status `transferable`, needs
  confirmation, and its sentence starts with "Related experience — needs confirmation." and says "work whose duties
  describe this kind of work; duties alone are not verified experience";
- on a degree-or-experience requirement, its experience path is "related" (needs confirmation), never "met";
- for years of a kind of work that is also a skill ("1+ year of medical billing experience"), years of the skill are
  still never worked out from how long a job lasted (Phase 3G.2): the result stays `unknown`, and when such a role
  would reach the years its sentence starts with "Related experience — needs confirmation." too;
- never a gap because of F1 (related experience is not a gap; a real shortfall of documented time still is);
- never Strong while the experience needs confirmation (unchanged rule: Strong needs confirmed experience);
- a volunteer role, an object-only duty line (Phase 4D FINAL C) and roles of unclear kind behave as before.

The display needed no change: the Experience row already shows "Related experience — needs confirmation" once, as its
tag, whenever the experience needs confirmation and the sentence starts with it (Phase 4D FINAL display).

## 3. How F1 was evaluated

- F1 was implemented as proposed in the Phase 4D closure report; nothing was tuned on any evaluation set.
- `evaluation/phase4drelease_qualification.py` runs every Phase 4D FINAL development and regression set, and the
  Phase 4D FINAL challenge sets, now regression sets reported apart (`postings_exposed_challenge`,
  `e2e_exposed_challenge`): they were run once in Phase 4D FINAL and examined, so they are not fresh validation. It
  compares every case with the Phase 4D FINAL records (`phase4dfinal_qualification.json`, `_challenge.json`; rules
  4d21.5, kept byte for byte) → `results/phase4drelease_qualification.json` and `_comparison.json`.
- There is no fresh validation set in this task, and no claim of independent validation.
- One display adjustment was made before the record was written: the 3G.1 development history showed a duty-only role
  (HC10) whose years-of-a-skill result had lost the related-experience wording; the sentence now starts with it
  (status unchanged). It changes no outcome on any set.

## 4. Results (Phase 4D FINAL → F1)

Every development target is still met. Posting sets: identical (the posting reader is unchanged).

| End-to-end set | decision accuracy | claims | false gaps | missed gaps | coverage | needs-information rate | met correct |
|---|---|---|---|---|---|---|---|
| e2e_dev | 0.938 → 0.911 | 0 | 0 | 28 | 0.912 → 0.875 | 0.352 → 0.378 | 175/183 → 160/183 |
| e2e_4d23_dev | 0.926 | 0 | 0 | 25 | 0.899 | 0.340 | 117/123 |
| e2e_4d22_dev | 0.970 | 0 | 0 | 7 | 0.956 | 0.347 | 88/90 |
| e2e_exposed_4d22 | 0.957 | 0 | 0 | 8 | 0.943 | 0.343 | 85/90 |
| e2e_exposed_4d23 | 0.904 → 0.897 | 0 | 1 | 32 | 0.870 → 0.861 | 0.371 → 0.377 | 110/120 → 107/120 |
| e2e_exposed_4d24 | 0.789 → 0.766 | 0 | 0 | 77 | 0.695 → 0.662 | 0.520 → 0.542 | 157/209 → 143/209 |
| e2e_exposed_challenge | 0.710 → 0.687 | **1 → 0** | 17 | 41 | 0.718 → 0.682 | 0.417 → 0.448 | 55/80 → 48/80 |

- 3,805 cases; 53 changed. No unsupported claim, unsupported Strong, false gap or false experience requirement was
  added on any set; the only problem added is "explanation inconsistent" on the 39 cases of section 6.
- Unsupported Strong: 0 on every set, and no Strong label on any case whose qualification is not met (shown or
  expected).
- Related experience recognised: challenge 1/18 → 2/18 (XE07-09 now shows it); exposed 4D.2.4 1/44; development 7/36.
- Posting sets (unchanged): every development set at 1.0 (clear alternatives, required-years precision and recall)
  with 0 invented and 0 preferred-as-required years; exposed 4D.2.4 0.84 / 1.0 / 0.929 with 0 and 0; challenge
  0.643 / 0.688 / 0.846 with 5 invented years and 2 preferred-as-required.

## 5. The named cases

- **XE07-09** (challenge): "Welcomed volunteers at the door" for "4 years of volunteer coordination experience" (a
  degree-or-experience requirement): Phase 4D FINAL "met through comparable experience" (an unsupported claim); now
  "Related experience — needs confirmation." (needs information, the label's outcome). Tests:
  `test_phase4drelease_fallback.py` (the case itself, three re-phrasings, and duties that do name coordination).
- **The four unsupported claims of Phase 4D.2.4** (EW12-09, EW22-02, EW22-16, EW22-17): still not claims.
- **The 30 false gaps of Phase 4D.2.4**: still none (the exposed 4D.2.4 set has 0 false gaps).
- **The 3G.1 development history** (`results/phase4drelease_current/`): one difference apart from version strings,
  HC10 / HJ062 (a Billing Clerk submitting medical billing claims, "1+ year of medical billing experience"): meets →
  unknown, now named as related experience. Every other historical evaluation is identical apart from version strings.

## 6. The trade-off: legitimate results that now need confirmation

39 cases whose expected outcome is met, and which Phase 4D FINAL showed as met, now show "needs confirmation"
(none became a gap or anything else): 39 of the 787 previously correct "met" results (5.0%).

| Set | Cases | Which |
|---|---|---|
| e2e_dev | 15 | DF01, DF02, DF03, DF04, DF05, DF07, DF15, DF18, DF20, DF21, DF22, DF23, DF24, DF29, DF30 (candidate -16) |
| e2e_exposed_4d23 | 3 | EZ04, EZ14, EZ31 (candidate -11) |
| e2e_exposed_4d24 | 14 | EW03, EW04, EW05, EW06, EW08, EW09, EW10, EW12, EW13, EW14, EW16, EW30, EW31, EW34 (candidate -16) |
| e2e_exposed_challenge | 7 | XE01, XE02, XE03, XE06, XE07, XE11, XE14 (candidate -16) |

All are the "comparable duties" candidates of each set: a "Team Member" (or similar) whose duty lines describe the
job's work. Their experience is real in the synthetic data, but this app can no longer tell it from a duty line that
only sounds like the work, so the employer must confirm it. That is the cost the closure report predicted.

## 7. Consistency across views

Every view reads the same match result (`job_matching.match_saved`): Discover cards, the full and compact lists, job
details, the application view (`saved_job_match_detail`), the free explanation and guidance (`job_explanation`), and
the AI insight input (`career_insights.build_request`, which copies the experience sentence and the qualification
rows). Tests: the API test in `test_phase4drelease_fallback.py` (details, full list and compact list agree; no
experience gap; not Strong), the insight-input and guidance test (the input carries the related-experience sentence;
the guidance key is "experience_to_confirm"), and the browser checks (section 12: the application view shows the same
Experience row as Discover).

## 8. Ranking

`evaluation/phase4drelease_ranking.py` (every ranking set: 3A, 3E, 3F, 3G, 3G.1, 3G.2 dev and held-out, the 4D.2
set; 112 candidates; D4 order, policy unchanged) against the Phase 4D FINAL after-record:
- 0 order changes (top 5, top 10 and full), 0 label changes, 0 gap changes, 0 education changes, 0 nDCG@10 drops
  (none above 0.100: nothing to investigate);
- 6 experience texts change (CE01/JE31, FC03/FJ44, FC05/FJ34, HC03/HJ052, HC10/HJ062, HC29/HJ010): each names a
  duty-only role as related experience; five of them move from met to needs confirmation (`transferable` or
  `unknown`; FC05/FJ34 was already `unknown`), with the same order and label.

## 9. Temporary-folder cleanup

**Found:** 18 `tempfile.mkdtemp` calls in 16 scripts (the benchmarks of Phases 3E to 4D.2.1, which the later
benchmarks reuse; `run_baseline.py`; `phase4c_freshness.py`; `phase4d_reliability.py`; the two legacy recorders in
`test_data/`) made folders and never removed them. Some run inside the test suite: each full backend run left 25
folders (6 `job-agent-eval-`, 13 `p4b-legacy-`, 6 `phase4d-`, about 40 MB), measured with this task's first test run.
About 9 GB had accumulated by Phase 4D FINAL.

**Fix (`backend/evaluation/tempdirs.py`):** each script makes its top folder with `tempdirs.make(prefix)`. The process
that made a folder removes it:
- at normal exit and after an uncaught exception (atexit);
- after Ctrl-C (KeyboardInterrupt ends the interpreter normally);
- on SIGTERM and SIGHUP (the folders are removed, then the process ends by the same signal);
- at the end of a `with tempdirs.scoped(...)` block.

Only folders that process made are removed: a forked child never removes its parent's, a folder made by another
process is refused, and nothing is found by a pattern. `JOB_AGENT_KEEP_TEMP=1` keeps them (paths listed at exit). A
SIGKILL or power cut cannot be handled; those folders keep their prefix. Outputs written to a given path
(`OUT.json`, `evaluation/results/`) are not in these folders and are never touched.

**Tested:** `test_phase4drelease_tempdirs.py` (14 tests in their own TMPDIR: success, failure, `sys.exit`, SIGINT,
SIGTERM, SIGHUP, the SIGKILL limitation, a fork, unrelated folders kept, `scoped`, the keep flag, the baseline and
reliability runners, and no unscoped `mkdtemp` left), and real runs with a private TMPDIR:

| Run | Exit | Left behind |
|---|---|---|
| benchmark, 100 postings, normal | 0 | none |
| benchmark, invalid size (fails after making its folder) | 1 | none |
| benchmark, 20,000 postings, SIGTERM after 3 s | 143 | none (2 folders while running) |
| benchmark, 20,000 postings, SIGHUP after 3 s | 129 | none (2 folders while running) |
| benchmark, 20,000 postings, Ctrl-C (SIGINT) after 3 s | -2, after 127 s | none (2 folders while running) |
| baseline runner, `--check` | 0 | none |
| reliability runner, `--check` | 0 | none |
| historical record (`phase4drelease_history`, runs the 4C evaluation twice) | 0 | none |
| full backend suite | 0 | none (was 25 per run) |

Ctrl-C reaches a benchmark at once, but while the app's test client is serving a request (Find & Save of 20,000
postings takes about two minutes), the client waits for that request before raising it; then the folders are
removed. A Ctrl-C sent from a non-interactive shell to a background job does nothing (such jobs start with SIGINT
ignored); SIGTERM works there.

Folders already left by earlier phases were not removed (they were not made by this task's processes); the 25 folders
left by this task's own first test run, before the fix, were removed by their exact names. Disk space (startup disk, free):
- about 18 GB at the start of the task, about 9 GB before the cleanup checks;
- 8.99 GB before and after the real-script cleanup runs;
- 8 GB after the last full suite (unchanged by it).

The drop came mostly from the operating system's own temporary files (about 8.7 GB of iPhone sync files, unrelated to
the project and left alone). The project's older leftovers, from runs before the fix (about 410 MB in the user's
temporary folder):
- `p4a-bench-` 85 (85 MB), `p4c-bench-` 28 (171 MB), `p4d21-bench-` 18, `p4d1-bench-` 6, `p4d2-bench-` 6;
- `p4b-prof-` 7 (38 MB), `p4a-prof-` 7, `p4a-diff-` 4, `p4c-probe-group-` 3;
- `phase4d-` 6 (47 MB), `job-agent-eval-` 6 and `p4b-legacy-` 13 (all three from the Phase 4D FINAL test runs).

They can be removed by hand when no run is active.

## 10. Performance

`evaluation/benchmark_phase4drelease.py` ran Phase 4D FINAL (a git archive of `65f5739`, matching 4d21.5) and the
release preparation (matching 4d21.6) one after the other on the same machine (Apple M4, 16 GB) and the same synthetic
inputs: 100, 1,000 and 5,000 saved postings (median of 3 runs) and 10,000 and 20,000 (one run) →
`results/phase4drelease_benchmark.json`. Target: no major workflow slower by more than 5% than `65f5739`.

| At 5,000 saved postings | 65f5739 | F1 | Change |
|---|---|---|---|
| Find & Save (new postings) | 32,271 ms | 31,929 ms | -1.1% |
| Discover list (full / warm) | 4,518 / 1,365 ms | 4,485 / 1,359 ms | -0.7% / -0.4% |
| Compact list | 4,089 ms | 4,069 ms | -0.5% |
| Job details | 193.6 ms | 192.9 ms | -0.4% |
| Dashboard | 3,288 ms | 3,280 ms | -0.2% |
| Sources | 570.1 ms | 570.7 ms | +0.1% |
| Qualification and experience matching | 3,107 / 2,775 ms | 3,094 / 2,767 ms | -0.4% / -0.3% |
| Peak memory (save / list / compact) | 332 / 259 / 205 MB | the same | 0% |
| Response size (list / compact) | 24,325 / 11,932 KB | the same | 0% |

Largest change of any timed measure at each size: 100 postings +2.8% (duplicate review, 3.51 → 3.61 ms), 1,000
+1.4%, 5,000 +1.6% (hiding, 247.8 → 251.7 ms), 10,000 +1.6%, 20,000 +0.7%. Nothing is slower by more than 5%: F1 only
changes which branch a duty-only role takes. The full table: `phase4drelease_benchmark.json` (both runs side by side).

## 11. Verification

All on the final code (matching 4d21.6), synthetic data only:
- **Backend:** 2687 passed (full suite; 0 temporary folders left).
- **Frontend:** 598/598 in each of six time zones (UTC, America/New_York, America/Los_Angeles, Asia/Kathmandu,
  Pacific/Pago_Pago, Pacific/Kiritimati). oxlint: 0 findings. Production build: succeeded.
- **Records, each reproduced with the code that made it:**
  - with `git archive 65f5739`: `phase4dfinal_qualification --check` reproduces the frozen and challenge records
    (the challenge-original record names its 4d21.4 code, reproduced in Phase 4D FINAL); `phase4dfinal_ranking --check`
    and `phase4dfinal_history --check`: same;
  - with the current code: `phase4drelease_qualification --check`, `phase4drelease_ranking --check` and
    `phase4drelease_history --check`: same.
- **Salary (4D.1, in memory; never `--after-freeze`):** 183 dev and regression cases, identical to the recorded
  results apart from version strings; every target met; 0 false claims.
- **Not re-run:** no held-out or challenge run (they refuse).
- **Privacy (all 62 commits after `2a64a9c`, the remote branch):**
  - author and committer are the GitHub noreply address only;
  - no tracked env, credential, token, database, document or binary file;
  - no email address, home-folder or temporary-folder path, key-like string, or the owner's name or university
    address in any added line;
  - the outgoing files are text: code, documents, synthetic datasets and JSON records (the largest about 4 MB);
  - no changed service file names the evaluation;
  - the real database's sha256 is unchanged (checked by hash only, never opened).

## 12. Browser

Headless Chrome over the DevTools protocol, with a temporary backend and database. The synthetic profiles and
postings were added through the app's own API, and the fixed time was 2026-12-25 17:00 UTC. No provider and no AI;
outbound network blocked. Before (Phase 4D FINAL, a git archive of `65f5739`) and after (F1), with the same data and
steps:
- Five profiles (each a 7-year role, high school, the same skills):
  - "Welcomed volunteers at the door" (XE07-09);
  - comparable duties (a Team Member who planned events);
  - a verified Event Planner;
  - a Barista (unrelated);
  - a role without dates.
- Postings:
  - volunteer coordination, alone and as the experience path of a degree-or-experience requirement;
  - event planning, alone and as the experience path of a degree-or-experience requirement;
  - a medical assistant;
  - an Event Planner posting saved to Applications.
- Sizes: desktop 1440 px, tablet 820 px, phone 390 px, small phone 320 px and 200% zoom (a 1440 px window shown at
  720 CSS px).

Results:
- 50 runs; 453 checks passed, 0 failed. Layout audit: no issue on 170 screenshots. No page error, no horizontal page
  scroll, no card text under 11 px, and no Strong card.
- 0 outbound connections and 0 provider requests in every run.
- After F1:
  - the volunteer postings show "Related experience — needs confirmation" (before: verified years, and "Met through
    your comparable experience");
  - comparable duties show it once, with "duties alone are not verified experience";
  - the Event Planner is still verified (7 years, and met on the alternative);
  - the Barista and the undated role are unchanged;
  - the application view shows the same Experience row as Discover.
- Labels did not change, and keyboard focus and Enter work on the list.
- The page design is unchanged: the frontend source is identical to `65f5739` apart from tests and fixtures.

Gallery and top 10 pairs: in the review package (`~/AI-Job-Agent-review/phase4drelease-review-2026-12-25/`).
Headless Chrome only: no Safari, no real device, no screen reader.

## 13. Tests and changed assertions

- New: `backend/test_phase4drelease_fallback.py` (19), `backend/test_phase4drelease_evaluation.py` (10),
  `backend/test_phase4drelease_tempdirs.py` (14), `frontend/src/phase4drelease.test.js` (2).
- Changed assertions, each marked "Phase 4D release preparation (changed assertion)":
  - two duty tests now expect related experience that needs confirmation (`test_duties_that_describe_the_work_count`
    in `test_phase4d24_qualification.py`, `test_planning_events_is_event_planning` in
    `test_phase4dfinal_containment.py`; before: "meets");
  - the matching rules version 4d21.5 → 4d21.6 in 11 backend and 4 frontend tests (the reader version stays 4d21.5);
  - the historical-reproduction tests pin the Phase 4D FINAL record by sha and compare with `phase4drelease_current/`.
- Frontend fixtures regenerated from the backend: version strings only.
- No Phase 4D FINAL record was rewritten.

## 14. Rollback

F1 is commit `69fe44f` (its records `18e2e1c` only add files); the cleanup is `e4f4b1e` and `ba0b0b5`. Rolling back F1:
`git revert 18e2e1c 69fe44f` (matching rules back to 4d21.5; saved local matches carry the rules version and are
recomputed; saved AI insights are only marked outdated). Rolling back the cleanup: `git revert ba0b0b5 e4f4b1e`
(outputs unchanged either way). No schema change.

Demonstrated in an isolated clone: `git revert 18e2e1c 69fe44f` applies cleanly. Services and frontend source are then
byte-identical to `65f5739` (matching 4d21.5). Backend 2658 passed (2687 without the 29 F1 tests). Frontend 596/596.

## 15. Remaining known limitations

- **Accuracy targets:** the Phase 4D FINAL challenge targets T1-T7 remain unresolved (T8 met). F1 removed the one
  remaining claim; it did not address the other failures: 17 false gaps on the challenge set (XE08 "five full years"
  not read as years; XE10 "do not need the degree" not read as an alternative; XE07-06), 41 missed gaps there, 5
  invented and 2 preferred-as-required years, required-years recall 0.846 ("is expected" read as descriptive).
- **More "needs confirmation":** coverage falls on every set F1 touches (section 4); 39 legitimate results need
  confirmation (section 6). Related experience is still rarely recognised beyond duty lines (2/18 on the challenge).
- **Missed gaps** (a real gap shown as needing confirmation): 28 development, 77 on the exposed 4D.2.4 set, 41 on the
  challenge set. One false gap remains on the exposed 4D.2.3 set (EZ08-09, older than Phase 4D FINAL).
- **Same-author synthetic data:** every set and label comes from the same author as the code; no independent or
  real-world validation. This is not production-ready matching accuracy.
- **Older than this task:** "4 years of credit analysis experience is also required" and "is required, plus 4 years"
  are not read as years; cards show no "needs confirmation" hint for a degree-or-experience item; the cards' "N of N
  required qualifications matched" counts skills only.
- **Wording (older than this task):** volunteer coordination belongs to the Human resources career area, so its
  sentence reads "4+ years of Human resources work" (seen in the browser review). The F1 outcome is right; the name of
  the kind of work is broad.
- **Temporary folders:** SIGKILL and power cuts cannot be cleaned up after; Ctrl-C waits for an in-flight test-client
  request.

## 16. Push

The owner authorised one push, `git push origin
refs/heads/phase2-ui-redesign-sanitized:refs/heads/phase2-ui-redesign`, only if every condition holds:
- tests pass;
- XE07-09 is contained;
- no new claims or Strong;
- no unapproved ranking changes;
- the backup is verified and restore-tested;
- the working tree is clean;
- the remote branch is unchanged at `2a64a9c`;
- the push is a fast-forward;
- every outgoing commit uses the noreply address;
- the outgoing history passes the privacy scan.

The rules: no force push, no history rewriting, no other branch, no tags, no merge, and the original local branch
`phase2-ui-redesign` is never pushed.

The conditions checked before the push are in sections 4, 8, 11 and 13 of this document. The push itself and its
verification (remote commit and tree equal to the local ones, 0 ahead and 0 behind, main unchanged) are recorded in
`~/AI-Job-Agent-review/PHASE4D_RELEASE_PREPARATION_REPORT.txt`. A commit recording them here would itself be
unpushed.

## 17. Phase 4D closure and Phase 4E readiness

**Phase 4D is closed** (the owner's decision 5, after the verification above).
- **Final state:**
  - posting reader and experience reader 4d21.5, matching 4d21.6, career areas 3g.4, labels 4d24.1, ranking policy
    3f.1;
  - 0 unsupported claims and 0 unsupported Strong on every evaluation set;
  - the documented limitations of section 15 accepted for continued development;
  - not validated independently and not production-ready matching accuracy.
- **What was not done (as the brief asks):** no parser expansion, no vocabulary campaign, no engine redesign, and no
  automatic correction cycle.
- **Phase 4E readiness:**
  - nothing blocks starting Phase 4E technically: the tree is clean, the tests pass and the performance is within
    target;
  - Phase 4E starts only when the owner instructs it, with its own brief;
  - the earlier condition still applies: before any Greenhouse work, the owner confirms the terms of use;
  - Greenhouse was not contacted.
- **Recommended before any real-world use:** independent validation on anonymised real postings.
