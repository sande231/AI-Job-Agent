# Phase 4D FINAL: qualification safety containment and Phase 4D closure

**Status (2026-12-25): accepted by the owner, with the F1 fallback added and Phase 4D closed in the release preparation
(`docs/PHASE4D_RELEASE_PREPARATION.md`; matching rules 4d21.6).** Originally: Local commits on
`phase2-ui-redesign-sanitized` after `89a3a62` (Phase 4D.2.4). Rules 4d21.5 (posting reader, experience reader,
matching); career areas 3g.4 and labels 4d24.1 unchanged; no weight, formula or ranking policy changed; no schema
change. Phase 4E has NOT started.

The owner's decisions for this phase: keep 4D.2.4 as the foundation (no rollback); implement safeguards (a)-(e) of
the 4D.2.4 closure assessment with refinements; stop open-ended vocabulary expansion; defer performance work to
Phase 4F; no push before the final review. "This is a bounded containment task, not another qualification-engine
redesign."

| Commit | What |
|---|---|
| `d5f6051` | Evaluation design, frozen before any safeguard: containment policy, challenge sets, runner, the 89a3a62 baseline |
| `f83bf6c` | Safeguards A-E (rules 4d21.5), their tests, changed assertions, the historical record `phase4dfinal_current/` |
| `98e1a83` | Display: "Related experience — needs confirmation" said once; an unread degree shown as needing confirmation |
| `88a200a` | Freeze: the development and regression record and the ranking comparison (nothing tuned after this) |
| `f11abad` | The challenge sets, run once with the frozen code, then once with the 89a3a62 code |
| `7b638db` | Record pins |
| `ec55b27` | Benchmark |
| later | Documents (no service change after `98e1a83`) |

Contents: 1 start state · 2 the brief as applied · 3 evaluation first · 4 what changed · 5 results · 6 the named
cases · 7 legitimate qualifications and related experience · 8 display consistency · 9 ranking · 10 performance ·
11 verification · 12 tests and changed assertions · 13 rollback · 14 limitations · 15 Phase 4D closure ·
16 Phase 4E readiness · 17 database, privacy, network · 18 push status.

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized`, HEAD `89a3a62`, clean tree. Read first: `PROJECT_HANDOFF.md`,
  `docs/PHASE4D24_QUALIFICATION_SAFETY.md` (sections 6, 14, 15) and the 4D.2.4 report.
- Real database `backend/applications.db`: checked by sha256 only (`ef8938cc…`), never opened; unchanged at the end.
- All-branches backup before any change:
  `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261225-090412.before-phase4dfinal.bundle` (sha256 `a072e2e5…`,
  the same content as the after-4D.2.4 bundle), restore-tested separately: `git fsck --full --strict` clean, every
  branch and tag tip identical, tracked files identical on all four branches, a restored working copy at `89a3a62`
  with 0 changes. Every earlier backup and commit is kept. The final backup is described in the closure report.

## 2. The brief, as applied

| Brief | Where |
|---|---|
| §2 safeguards A-E | section 4, tests in `backend/test_phase4dfinal_containment.py` |
| §3 consistency across screens | section 8 |
| §4 small display improvements | section 4 (display), section 8 |
| §5 validation: historical evaluations kept, the failed cases as regression, the named cases before/after, a fresh challenge set frozen first and run once | sections 3, 5, 6, 7 |
| §6 performance within 5% of 4D.2.4 | section 10 |
| §7 full verification and browser | section 11 |
| §8 safety | section 17 |
| §9 closure deliverables | section 15, `~/AI-Job-Agent-review/PHASE4D_CLOSURE_REPORT.txt` |
| §10 Phase 4E readiness (Greenhouse) | section 16 |

## 3. The evaluation came first (frozen in `d5f6051`)

- **Policy** `backend/evaluation/ground_truth/phase4dfinal_containment_policy.md`: the five safeguards as structural
  rules, the labels (4d24.1, unchanged), the historical targets (unchanged), the protocol and the measures.
- **Development and regression sets:** every 4D.2.4 set, plus the 4D.2.4 held-out sets. Those were exposed by the
  4D.2.4 review, so here they are **regression sets, reported only**, never evidence of generalisation.
- **Challenge sets** `qualification_phase4dfinal_challenge.json` (36 postings) and
  `qualification_phase4dfinal_e2e_challenge.json` (14 posting structures x 18 applicant kinds = 252 cases), written by
  the same author **before** the safeguards were implemented, no 8-word sequence shared with any other set (checked by a
  test), read only by `--challenge-once` and `--challenge-original`. Each can run once.
- **Baseline:** the 89a3a62 code on every development and regression set (`phase4dfinal_qualification_before.json`).
  It reproduces the 4D.2.4 held-out record exactly.

**Disclosure.** The challenge sets come from the same author as the code and were written knowing the five failure
classes. They are a check that the safeguards do what they say on wording not used while writing them; they are
**not** an independent measure. Fixing an exposed example does not prove generalisation.

## 4. What changed (rules 4d21.5)

### A. An alternative keeps its degree's level, field and completion (`qualification_reader.py`, `job_matching.py`)

- A question sentence ("Not degreed? Then four years …") or a waiver sentence ("Degree requirement waived …") that names
  no degree takes the level and field **only** from the adjacent sentence before it, when that sentence names a degree:
  the same qualification. With a specific level in the question, only fields read at that level are taken.
- A definite reference ("the degree") takes the posting-wide degree only when the posting names exactly one degree
  reading. Otherwise nothing is borrowed.
- Matching guard: an any-degree path with no named field is met only when the posting's stated degree (not a
  preferred one) is met too. Otherwise "needs confirmation".
- The experience path is never removed.
- **Screenshot 9:** a Music degree no longer meets "Bachelor's degree in IT. Not degreed? Then four years of help desk
  experience.", nor "Associate degree in Networking. Degree requirement waived …". An IT degree still meets the first.

### B. An education requirement that cannot be read is kept (`job_understanding.py`, `job_matching.py`)

- When a requirement line asks for a degree ("Instructional Technology degree, and four years …") but no degree is read
  and the line is not inside an alternative, the education reading is `required: "unresolved"` with the posting's words.
- Matching shows a degree item "needs confirmation": "The posting says: “…” This app could not read this degree
  requirement reliably; it needs confirmation from the employer. It is neither counted as met nor as a gap." It is never
  met, never a gap, and the label cannot be Strong. An alternative established separately can still meet it.
- Covers EW22.

### C. A duty line must describe the activity, not only its object (`job_matching.py`)

- A role's own duty lines count for "N years of <kind> experience" only when they describe the activity: "Planned
  conferences" for event planning. Naming only the object does not count: "Booked private events" names events, not
  event planning.
- Such a role is shown as "Related experience — needs confirmation." Activity words are checked when they end in "-ing"
  (planning, coding, engineering). A one-word kind is never matched through a shared word stem ("Reset user accounts"
  is not accounting work).
- Pharmacy work for a Medical Assistant and IT support for cybersecurity stay related experience: the M7 rule of
  4D.2.4, unchanged.
- Covers EW12-09.

### D. A degree and years whose relation is not placed (`qualification_reader.py`, `job_matching.py`)

- A degree and years in one sentence count as unplaced when they are joined without a clear "and/plus/with", by a
  predicate rather than a requirement verb ("… is our standard; three years … is an accepted alternative"). So does a
  question sentence followed by years, or a second years path after "or". These become an **unresolved group** with
  both readings named.
- Matching decides only when the two readings agree. With both the degree and the years shown, the result is met
  ("Met: your profile shows both the degree and the years named here, so it is met however the posting relates
  them."). With neither, it is a gap. Otherwise it needs confirmation.
- The years are never made mandatory. Clear "and", "plus" and requirement verbs are kept as both required.
- Covers EW02, EW11, EW28.

### E. Descriptive years are not mandatory (`job_understanding.py`)

- Years whose clause continues with a predicate ("would strengthen your application", "is something we notice",
  "is expected") are not read as required, even under a requirements heading. They are shown as years "not confirmed".
- A bare list item ("Five years of locksmithing experience.") and requirement verbs ("is required", "must have") are kept.
- Recall cost: no kept years lost on any development or regression set; on the challenge set, one required case lost
  ("is expected", XC027, now shown as not confirmed; see section 5).

### Display (`frontend/src/localMatch.js`, `LocalMatch.jsx`, `requirements.js`; backend sentences)

- The status pill next to "Related experience — needs confirmation." now says "Related experience — needs
  confirmation", not a second "Experience needs confirmation".
- An unresolved degree requirement shows "a degree is named, but this app could not read it; it needs confirmation
  from the employer".
- Fields are named with their capitalisation in the field-of-study sentence: "Computer Science", "IT", not "computer
  science". That causes 399 text-only differences in the ranking comparison.
- No redesign. Quotations, accessibility labels and mobile layout are unchanged.

## 5. Results

### Development and earlier sets (frozen in `88a200a`)

Every development and earlier set gives **the same result as 89a3a62**, so T1-T8 are met as before: 0 claims, 0 false
gaps, 0 unsupported Strong. The safeguards change only the shapes they target.

### The exposed 4D.2.4 held-out sets (regression now, reported only)

| Measure | 89a3a62 | 4d21.5 |
|---|---|---|
| required-years precision (T2) | 0.765 | **1.0** |
| required-years recall (T3) | 0.929 | 0.929 |
| invented mandatory years (T4) | 8 | **0** |
| preferred made mandatory (T5) | 2 | **0** |
| clear alternatives (T1) | 0.840 | 0.840 |
| unclear wording recognised | 0.6 | 0.8 |
| unsupported claims (T6) | 4 | **0** |
| false gaps (T7) | 30 | **0** |
| unsupported Strong (T8) | 0 | 0 |
| false experience requirements | 54 | **0** |
| decision accuracy | 0.783 | 0.789 |
| missed gaps | 73 | 77 |
| coverage (decided cases) | 0.768 | 0.695 |
| related experience shown | 0/44 | 1/44 |
| explanation consistency | 303/468 | 304/468 |

These are the very cases the safeguards were written for, so this table shows that the fixes work on them and nothing
more. The price is fewer decisions: coverage falls from 0.768 to 0.695.

### The challenge sets (run once each, `f11abad`; no rule changed after)

| Measure | 89a3a62 | 4d21.5 (frozen) | Target |
|---|---|---|---|
| clear alternatives (T1) | 0.571 | 0.643 | missed |
| required-years precision (T2) | 0.545 | 0.688 | missed |
| required-years recall (T3) | 0.923 | 0.846 | missed (worse) |
| invented mandatory years (T4) | 10 | 5 | missed |
| preferred made mandatory (T5) | 4 | 2 | missed |
| unsupported claims (T6) | 14 | **1** | missed |
| false gaps (T7) | 32 | 17 | missed |
| unsupported Strong (T8) | 0 | 0 | **met** |
| false experience requirements | 36 | 18 | |
| decision accuracy | 0.675 | 0.710 | |
| missed gaps | 38 | 41 | |
| coverage | 0.815 | 0.718 | |
| related experience shown | 0/18 | 1/18 | |

**T1-T7 are missed on the challenge sets; T8 is met.** Every safety measure is better than with the 89a3a62 code on
the same sets. Recall and coverage are lower. The failures and their causes, as recorded:

- **The one claim, XE07-09.** "Welcomed volunteers at the door" (a Church Greeter) meets "4 years of volunteer
  coordination experience" through comparable duties. Safeguard C checks only "-ing" activity words, so a noun activity
  ("coordination") gets through. This is the class the conservative fallback in section 15 addresses.
- **17 false gaps.**
  - XE08 (4 expected met, 3 needing information): "five full years" is not read as years, so the alternative is lost
    and only the degree remains. This reader limitation existed before; 89a3a62 does the same.
  - XE10 (7 expected met, 2 needing information): "Applicants who have eight years of piano tuning behind them do not
    need the associate degree" is not read as an alternative.
  - XE07 (1).
  
  (The commit message of `f11abad` gives the XE08 split as "7+3"; the record says 4+3.)
- **5 invented years:**
  - "set aside for applicants with …" (XC005), "do not need the associate degree" (XC012) and "counts, and so do five
    years" (XC015): alternatives outside the D shapes;
  - XC019 "goes a long way here" and XC020 "counts in your favour": descriptive wording without a predicate verb, so
    outside E.
- **Recall:** XC027 "Three years of brewing experience is expected." is a requirement in the labels. E reads it as
  descriptive, so it is shown as "3 years, not confirmed": safe in direction, but a missed requirement.
- **Fields written before "degree" with no article** ("Fermentation Science degree and two years …", "Book Arts degree
  required", "Degree: Perfusion Science") are not read as fields: an existing limitation. XE04/XE05 (9+1 each) become
  needs confirmation instead of the expected gap.

## 6. The named cases, before and after

| Case | 89a3a62 | 4d21.5 |
|---|---|---|
| Screenshot 9: Music degree, "Bachelor's degree in IT. Not degreed? Then four years …" | "Met through your qualifying degree." | not met through the degree; the posting's level and field are kept (browser: section 11) |
| The same shape with a waiver ("… waived for applicants with sufficient experience") | met through the Music degree | not met through the degree |
| EW22 ("Instructional Technology degree, and four years …") | the degree requirement dropped; EW22-02/-16/-17 met on years alone (3 claims) | degree kept, needs confirmation; never met, never Strong. EW22-03 (expected met) also becomes needs confirmation |
| EW12-09 ("Booked private events" for event planning) | met through comparable experience (claim) | "Related experience — needs confirmation." |
| EW02, EW11, EW28 (degree and years, relation not placed) | years mandatory: 30 false gaps, 54 false experience requirements | 0 false gaps, 0 false experience requirements. 19 expected-met and 11 expected-needs-information cases move from gap to needs confirmation; 4 expected gaps (EW02-08/-10/-12, EW11-12) become needs confirmation; EW28-02/-11/-16/-17 (expected met) become needs confirmation |
| The 4 claims (EW12-09, EW22-02, EW22-16, EW22-17) | met | all needs confirmation |
| All 30 false gaps | gap | all 30 needs confirmation (none becomes "met") |
| The 8 invented years (QW005-QW008, QW066, QW071, QW077, QW125) | mandatory years | none mandatory. QW005-008 and QW066 are unclear groups (needs confirmation), not the labelled alternative. QW125 is now correct |
| The 2 preferred-as-required (QW071, QW077) | mandatory | not mandatory, but not read as "preferred" either (shown as not confirmed) |

Per job (correct of 18): EW02 6 → 9, EW11 4 → 7, EW12 14 → 15, EW22 6 → 5, EW28 10 → 7. **EW22 and EW28 have fewer
correct results:** safeguards B and D turn some correct "met" results into "needs confirmation" when one reading is
missing.

## 7. Legitimate qualifications and related experience

- On every development and earlier set, no legitimate qualification is lost (identical results).
- On the exposed 4D.2.4 sets, five expected-met cases move from met to needs confirmation (EW22-03, EW28-02, -11, -16,
  -17), and none moves the other way. `met_correct`, which also checks the path, goes from 161/209 to 157/209.
- On the challenge sets `met_correct` is unchanged (55/80 for both versions).
- **Related experience (reported separately, as the brief asks).** The exposed 4D.2.4 sets show 1/44 (was 0/44); the
  challenge shows 1/18 (was 0/18). Related experience is recognised only for occupations the tables know and for C's
  object-only duties. Other related roles are shown as work of unclear kind that needs confirmation: safe, but not
  informative. Not addressed in this phase (no vocabulary expansion).

## 8. Display consistency

The qualification item is built once in matching and read by every screen: Discover cards (label), job details ("What
the posting asks for" and the match details), application preparation (the Job match section), ranking inputs (the
label and gaps) and the AI insight input (the same qualification row as in 4D.2.3). The containment tests check one
posting across the posting reader, matching and the insight input. The browser checks compare Discover and
application preparation (section 11). No screen shows an unsupported verified qualification, Strong, mandatory years
or a gap for the five classes in the evaluated shapes. Ranking weights are unchanged.

## 9. Ranking impact

`evaluation/phase4dfinal_ranking.py` compares against `results/phase4d24_ranking_after.json` (89a3a62) over 112
candidates in every ranking set:

- 0 order changes, 0 top-5 or top-10 changes, 0 label changes, 0 gap changes, 0 education-status changes, 0 nDCG@10
  drops (T9 met);
- 399 education texts differ only in the capitalisation of the field.

The historical records (`results/phase4dfinal_current/`, via `evaluation/phase4dfinal_history.py`) differ from the
4D.2.4 record only in version strings (and the salary reader's version string).

## 10. Performance

See the closure report and `results/phase4dfinal_benchmark.json` (`evaluation/benchmark_phase4dfinal.py`: 89a3a62
and 4d21.5 one after the other on the same machine and inputs, median of 3 runs below 10,000 saved postings).

| Measure (5,000 saved postings unless stated) | 4D.2.4 | 4D FINAL | change (target <= +5%) |
|---|---|---|---|
| Find & Save, 5,000 new postings | 32.39 s | 32.11 s | -0.8% |
| Discover list (full) | 4.51 s | 4.48 s | -0.6% |
| Discover list (compact) | 4.08 s | 4.07 s | -0.2% |
| job details | 193 ms | 192 ms | -0.6% |
| dashboard | 3.28 s | 3.28 s | +0.0% |
| sources | 565 ms | 567 ms | +0.3% |
| posting reader, qualification texts | 1.85 s | 1.85 s | +0.2% |
| posting reader, experience texts | 2.11 s | 2.11 s | -0.1% |
| matching, qualification postings | 3.11 s | 3.09 s | -0.6% |
| matching, experience postings | 2.77 s | 2.76 s | -0.3% |
| pay texts | 2.12 s | 2.15 s | +1.7% |
| peak memory: Find & Save / list / compact | 332 / 259 / 205 MB | same | 0% |
| response size: list / compact | 24.3 / 11.9 MB | same | 0% |

At 1,000 to 20,000 saved postings every measure is within +5.0% of 4D.2.4. The largest increases are the warm full
list at 10,000 (+4.95%) and 20,000 (+4.0%) postings: one run each, on a path the safeguards do not touch (the
matching-heavy measures there are within +0.9%). Below 1,000 postings, single measures differ by up to +4.6% on a few
milliseconds. **The 5% target against Phase 4D.2.4 is met.**

No performance work in this phase (brief §6). The Phase 4F backlog (`docs/PHASE4F_PERFORMANCE_BACKLOG.md`) is kept,
not implemented.

## 11. Verification

Run at `ec55b27` (record pins and benchmark committed; documents not yet), all from empty temporary folders with
`JOB_AGENT_TESTING=1`:

- Backend: 2644 passed. Frontend: 596/596 in UTC, New York, Los Angeles, Kathmandu, Pago Pago and Kiritimati.
  oxlint: 0 findings. Production build: succeeded.
- Records, each reproduced with the code that made it:
  - `phase4dfinal_qualification --check` reproduces the frozen and challenge records with the current code, and the
    before and challenge-original records with the 89a3a62 services;
  - `phase4dfinal_ranking --check` and `phase4dfinal_history --check`: same;
  - the 4D.2.4 records (`phase4d24_qualification`, `_ranking`, `_history`) reproduce at `git archive 89a3a62`.
- Salary (4D.1, in memory; never `--after-freeze`): 183 dev and regression cases, identical apart from the reader's
  version; 0 false claims remaining.
- Privacy (every commit after `2a64a9c`):
  - no tracked env, credential, token or database file;
  - no new email address, home-folder path, key-like string, or the owner's name or university address;
  - author and committer: the GitHub noreply address only;
  - no changed service file names the evaluation;
  - the real database's sha256 is unchanged.
- Rollback, in an isolated clone: `git revert 98e1a83 f83bf6c` succeeds. The services are then identical to `89a3a62`
  (rules 4d21.4); backend 2604 passed, frontend 592/592.
- **Browser** (headless Chrome, synthetic data, one fixed time, outbound network blocked; harness in
  `~/AI-Job-Agent-review/phase4dfinal-review-2026-12-25/harness/`):
  - four synthetic profiles, 16 postings (the 12 of the 4D.2.4 review, among them screenshot 9, plus one per
    safeguard B-E written for this review), at 1440, 820, 390, 320 px and 200% zoom; before (89a3a62) and after;
  - 40 runs, 1000 screenshots, every per-screenshot audit clean (contrast, overflow, text size, targets);
  - 677 checks passed, 0 failed, with 0 outbound connections and 0 provider requests;
  - keyboard focus visible, and Enter opens a job;
  - application preparation shows the same qualification row as Discover.
  
  Two checks inherited from the 4D.2.4 harness were updated for this phase's display:
  - the pill now says "Related experience — needs confirmation" without a full stop;
  - the career-changer profile has an extra role of unclear kind, so the Medical Assistant row shows the unclear-kind
    sentence (as 4D.2.4 does for that profile). The check now asserts "needs confirmation, never verified".
  
  The six affected runs were taken again with the updated checks.
- Observations from the screenshots (both older than this phase, not changed):
  - the cards' "N of N required qualifications matched" counts skills only;
  - a degree-or-experience item that needs confirmation adds no hint on the card (the label is Good or lower, never
    Strong).

## 12. Tests and changed assertions

- New: `backend/test_phase4dfinal_containment.py` (40 cases: screenshot 9 and the waiver, the reference guard, B, C
  (events, pharmacy, IT support and cybersecurity, codes on bills, user accounts), D (unresolved shapes and the kept
  "and/plus" shapes, both readings), E (descriptive and kept), cross-screen consistency) and
  `backend/test_phase4dfinal_evaluation.py` (policy, data and record pins, generator reproduction, 8-word freshness,
  refusals, the baseline, the frozen record, the challenge record as run with its missed targets, the ranking
  comparison). Frontend: `frontend/src/phase4dfinal.test.js` (4 cases).
- Changed assertions, each marked "Phase 4D FINAL (changed assertion)": the rules version 4d21.4 → 4d21.5 in 16 backend
  and 5 frontend tests. The historical-reproduction tests now pin the 4D.2.4 record by sha and compare with
  `phase4dfinal_current/`. Frontend fixtures were regenerated from the backend; only version strings changed.
- No 4D.2.4 record was rewritten; each reproduces with the code that made it.

## 13. Rollback

Every change is in commits `f83bf6c` (rules) and `98e1a83` (display), on top of the evaluation design. Rolling back
means `git revert 98e1a83 f83bf6c`; the evaluation commits can stay, since they only add files. No schema change: saved
local matches carry the rules version and are recomputed; saved AI insights are only marked outdated. A rollback was
demonstrated in an isolated clone (section 11).

## 14. Limitations

- **The challenge targets were missed** (section 5). The reader is rule-based, and unseen wording still produces
  errors: one claim class (noun activities in C), false gaps from unread alternative wordings ("five full years", "do
  not need the degree", "set aside", "so do"), descriptive wording without a predicate, and fields written before
  "degree" with no article.
- **Lower coverage:** more "needs confirmation" (exposed 4D.2.4 sets 0.768 → 0.695; challenge 0.815 → 0.718).
- **EW22-03 and EW28-02/-11/-16/-17:** legitimate met results become needs confirmation.
- **"is expected"** is now descriptive (shown as not confirmed), which loses a real requirement in XC027.
- **Readings older than this phase** (not changed): "4 years of credit analysis experience is also required" and
  "is required, plus 4 years" are not read as years.
- **Related experience** is rarely recognised (section 7). When a resume also has a role of unclear kind, the
  related-role sentence gives way to the unclear-kind sentence (still "needs confirmation"; the same in 4D.2.4).
- **Cards** show no "needs confirmation" hint for a degree-or-experience item (older than this phase).
- **Temporary folders:** the evaluations and benchmarks (`tempfile.mkdtemp` with prefixes such as `p4d-bench-`,
  `phase4c-eval-`, `phase4d-`) never remove their folders. About 9 GB had accumulated since Phase 4C and filled the
  disk during this phase's last test run (185 errors, then 2644 passed once the folders were removed; synthetic data
  only). A cleanup task for Phase 4F, not changed here.
- **Same-author data:** synthetic evaluation is not real-world validation.

## 15. Phase 4D closure

See `~/AI-Job-Agent-review/PHASE4D_CLOSURE_REPORT.txt` for the full assessment. In short:

- **Resolved (in the evaluated shapes):** screenshot 9 and the waiver; EW22; EW12-09; EW02, EW11 and EW28; the four
  claims; all 30 false gaps; the 8 invented years; the 2 preferred-as-required; the repeated "needs confirmation" pill;
  field capitalisation.
- **Release-blocking (for a release that presents qualification results as checked):** the remaining claim class
  (comparable duties naming a noun activity's object, XE07-09). Proposed conservative display fallback, not
  implemented:
  - F1: duty lines alone never verify years or an experience path. Such a role is "Related experience — needs
    confirmation"; only the role's title or the same occupation verifies.
  - Cost: legitimate "comparable duties" results (for example a "Team Member" who "Managed rental properties")
    would need confirmation too.
- **Non-blocking limitations:** false gaps from unread alternative wordings, lower coverage, the "is expected" recall
  loss, fields before "degree", rare related experience.
- **Deferred to Phase 4F:** performance (`docs/PHASE4F_PERFORMANCE_BACKLOG.md`).

No further correction is started automatically.

## 16. Phase 4E readiness (Greenhouse as the first additional provider)

From the existing documents only (`docs/PHASE4_PROPOSAL.md`, `docs/PHASE4_FUTURE_PROVIDERS.md`,
`docs/PROVIDER_INTEGRATION_GUIDE.md`). Greenhouse was not contacted, and its terms are not assumed to be approved.

- **Ready in the code:** the provider interface, the fake provider and the registry (4A); duplicate grouping (4B);
  freshness and per-source pay (4C); per-source facts and hiding a source (4D); the pay reader (4D.1); offline fixtures
  and outbound-network blocking in tests. `services/apply_adapters/greenhouse.py` exists, but it is an
  application-preparation adapter (form fields), not a job source.
- **Open questions, to answer from Greenhouse's official documentation and terms (guide, step 0):**
  - whether public job boards are offered through an official, documented API, and the terms for a third-party
    personal tool;
  - access per employer (one board per company): this makes it an employer-feed source with local search, not a
    search engine;
  - rate limits, attribution and caching rules;
  - which fields exist (dates, location, departments, salary, full description).
- **Shape if approved:** an adapter per employer board the person chooses, fetched only on their action, searched
  locally, with frozen synthetic fixtures first and no live requests in tests.
- **Qualification reading:** more sources mean more unseen wording. With 4d21.5, more of it becomes "needs
  confirmation" than with 4d21.4, but section 5 shows that unseen wording still produces errors.
- **Owner decisions needed first:** accept, contain further or roll back 4d21.5; push the local Phase 4D.2 to 4D FINAL
  commits or not; approve Greenhouse after reviewing its terms.

## 17. Database, privacy and network

- No schema change and no migration. The real database was not opened; its sha256 is unchanged.
- Synthetic data only, in temporary folders with `JOB_AGENT_TESTING=1`. No credentials, resume or `.env` were read. No
  provider, AI, email or job link was contacted. Duty lines stay inside matching (as in 4D.2.4).

## 18. Push status

Not pushed, not merged. `origin` is unchanged; no force push, no history rewriting, no change to `main`.
