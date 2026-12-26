# Phase 4D.2.4: qualification safety finalisation and Phase 4D closure review

> **Later (2026-12-25):** Phase 4D FINAL (`docs/PHASE4D_FINAL_CONTAINMENT.md`) added safeguards A-E, and the release
> preparation (`docs/PHASE4D_RELEASE_PREPARATION.md`) added F1: a role's duty lines alone never verify experience
> (related experience, needs confirmation). The four claims and 30 false gaps of the held-out run below stay fixed.
> Phase 4D is closed.

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized` (local commits only). **Held-out
acceptance not met** (section 6). Every target was met on the development sets and on every earlier set used for
development. The fresh held-out sets (run once, after the freeze) met T8 (no unsupported Strong) but missed T1-T7:

| Target | Held-out (4D.2.4) | Same held-out, 4D.2.3 code | Target |
|---|---|---|---|
| T1 clear alternative accuracy | 0.840 | 0.707 | >= 0.95 |
| T2 required-years precision | 0.765 | 0.657 | >= 0.98 |
| T3 required-years recall | 0.929 | 0.821 | >= 0.95 |
| T4 invented mandatory years | 8 | 12 | 0 |
| T5 preferred years made mandatory | 2 | 2 | 0 |
| T6 unsupported claims (e2e) | 4 | 19 | 0 |
| T7 false gaps (e2e) | 30 | 82 | 0 |
| T8 unsupported Strong (e2e) | **0** | 0 | 0 |
| T9 ranking nDCG@10 drops above 0.100 | **0** | - | 0 |

Every held-out error count is lower than or equal to the Phase 4D.2.3 code's on the same sets. All 84 false gaps and
false experience requirements come from **three postings** worded in ways the reader does not know, and the 4 claims
come from two causes (section 6). **The browser review after the freeze found a further unsupported-claim class**
(two-sentence degree-or-experience alternatives lose the degree's field; section 14); it is not fixed, since no rule
may change after the held-out run. Performance is within +2.4% of Phase 4D.2.3 on every measure (target 5%: met;
section 10). The Phase 4D closure assessment (section 15) proposes a small structural containment step before any
release. Nothing was pushed or merged. Phase 4E has not started.

Rules versions:
- posting reader, experience reader and matching: **4d21.4**;
- career areas: **3g.4** (occupations within a broad area);
- labels: **4d24.1**;
- unchanged: the pay reader (4d1.2) and the ranking policy (D4, `flexible_steps`, 3f.1), with the same weights,
  formulas, penalties and filters.

Commits (oldest first):

| Commit | What |
|---|---|
| `bdd5958` | Evaluation design, frozen before any rule changed: policy (failures G1-G12, rules R11-R17, the owner-approved M7 change, M8, M9, D1-D3), development and fresh held-out sets from separate generators, the runner, the 4d21.3 baseline |
| `5119404` | The rules (reader, experience reader, matching, career areas, evidence details), the display fix, tests, changed assertions, regenerated fixtures, the history record |
| `02269d8` | Implementation frozen: development and regression results and the ranking comparison recorded before the held-out run |
| `0881f70` | The held-out sets run once with the frozen code, then once with the Phase 4D.2.3 code |
| later | Record pins, benchmark, documents (no service change after `02269d8`) |

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized`, HEAD `3c8dbd3`, clean tree; real database sha256 `ef8938cc…5ab250`
  (unchanged throughout; never opened).
- Backup before any change: `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261225-001900.before-phase4d24.bundle`
  (sha256 `29a084b1d2b101d0b5f44c7265f7e193f32c99c3619f3dba2e9f252a97bf36e0`, 8 refs, `git bundle verify` okay).
- Separate restore test: `fsck --full --strict` clean; 4 branch and tag tips identical; tracked files identical
  on every branch; restored working copy `3c8dbd3` with 0 changes. Every earlier backup and commit is kept.

## 2. The brief, as applied

| Brief | Where |
|---|---|
| §2 M7: the same broad area is not enough; related experience needs confirmation; never verified, never automatically a gap; no Strong with an unresolved mandatory requirement; weights unchanged; policy and ranking impact documented | policy M7/M9; `career_areas.OCCUPATIONS`, `other_occupation`, `same_occupation`; `job_matching._experience`; sections 5 and 9 |
| §3 degree and field (EZ27 causes; the four phrasings; unrelated degree never meets a required field; related only when supported; unknown needs confirmation; completed vs in progress) | R11, M8; section 5 |
| §4 experience wording (the five phrasings; never mandatory years from an unresolved alternative; keep genuinely mandatory years; keep the words and say "Needs confirmation") | R12-R17; section 5 |
| §5 display ("Degree in IT"; acronyms; no repeated sentences; the same information everywhere) | D2/D3; section 5; browser checks (section 11) |
| §6 performance (no rewrite; against 4D.2.3 and 4D.2.1; 5% target; Phase 4F backlog) | section 10 and `docs/PHASE4F_PERFORMANCE_BACKLOG.md` |
| §7 evaluation (every earlier set as regression; fresh held-out; freeze; one run; all measures; every failure with its cause) | sections 4 and 6 |
| §8 verification | section 11 |
| §10 delivery, Phase 4D closure, Phase 4E readiness | sections 14-16 (limitations, closure, readiness) |

## 3. The failures, classified first (policy section 1)

G1-G12, from the exposed 4D.2.3 held-out record and ED29-09: a field followed by " - or" kept the dash; a field
after a lead phrase; "Not degreed? Then N years" read as required years; "Degree / N years" read as years; "waived for
applicants with N years" not read; "an equivalent combination" not read next to years; nested "N years plus a degree
or comparable experience"; years followed by the work ("three years coaching clients"); "X majors who have completed
their degree" with no field (EZ27: an Accounting degree shown as met); G10 the same broad area for a different
occupation (EZ12-09 Pharmacy Cashier for Medical Assistant: 1 claim, 1 Strong; ED29-09 Warehouse Clerk for Logistics
Planner); G11 a volunteer role ignored, so years it might cover became a gap; G12 "Degree in it".

## 4. The evaluation came first (frozen in `bdd5958`)

- Policy `backend/evaluation/ground_truth/phase4d24_qualification_policy.md`: R11-R17, M7 (changed, owner-approved),
  M8, M9, D1-D3, targets T1-T9 unchanged, the label rules (4d24.1) and the protocol.
- Development sets: 69 postings; 32 end-to-end structures x 18 applicant kinds = 576 cases, five applicant
  categories (students, recent graduates, experienced, career changers, incomplete profiles). Every earlier failure
  is a re-phrased regression case.
- Fresh held-out sets from a separate generator: 137 postings (75 clear alternatives); 34 structures x 18 = 612
  cases; occupations, industries and fields the other sets do not use; no 8-word sequence shared with any other set.
- Every earlier set kept with its own labels as regression; the exposed 4D.2.3 held-out sets reported apart.
- The 4d21.3 baseline recorded first (`results/phase4d24_qualification_before.json`): development e2e 16 unsupported
  claims, 32 false gaps, 54 false experience requirements; the exposed 4D.2.3 record reproduced exactly.

## 5. What changed

### Reading (`job_understanding.py`, `qualification_reader.py`, `experience_reader.py`; rules 4d21.4)

- **R11 fields named around the degree:** "Biology majors who have completed their degree" (a completed degree in
  Biology), "Graduates of a Computer Science program", "Graduates of a Library Science master's program, or …",
  "Holders of an X degree", "a Public Health degree", "Applicants holding a degree in Accounting" (already read). A field
  never ends in a dash, an em dash, "in addition" or "and ,", and is never a lead phrase. A level or place word
  ("a Bachelor's program", "in the United States") is not a field.
- **M8 field signal:** a degree clause that names a discipline the reader could not read is marked `field_unread`;
  matching never meets it by the level alone.
- **R12** "Not degreed?" and any short question carrying a degree condition make the years a conditional path.
- **R13** "Degree / N years" is unclear (needs confirmation, the words kept, no required years).
- **R14** a waiver of the degree requirement for N years (or for sufficient, significant, relevant … experience) is
  the degree's alternative.
- **R15** "an equivalent combination / mix / blend of education (training, schooling) and experience (work)" is a
  combined path, also next to years (the years are then not mandatory).
- **R16** "N years … plus/and a degree (in X) or comparable experience": N years kept as required, plus the degree or
  equivalent experience (nested), also without a comma.
- **R17** the conservative fallback also covers otherwise, failing, not degreed, a slash, combination.
- Years followed by the work itself ("three years coaching clients") are read.

### Matching (`job_matching.py`, rules 4d21.4; `career_areas.py` 3g.4; `candidate_evidence.py`)

- **M7 (changed with the owner's approval).** A role counts as verified experience only with evidence about the
  occupation or the work:
  - (a) general years: every role (unchanged);
  - (b) its title names the job's occupation or the kind of work the years name, or the years name the career area
    itself ("2+ years of healthcare administration experience");
  - (c) its own duty lines describe that activity (an activity word must appear as the activity: "estimating for
    bids", "coded charts"; "checked the codes on bills" is not coding);
  - (d) the same occupation within a broad area (`career_areas.OCCUPATIONS`: nursing, operations, customer service,
    administrative, healthcare administration, education, sales, marketing, HR, accounting, finance, research, IT
    support, design), or an area that is one occupation (software and its kinds, data, ML, AI, cloud, DevOps,
    cybersecurity, product management, business analysis).

  Otherwise a role in the same broad area, a neighbouring area or volunteer work in the same field is **related
  experience**: the text starts "Related experience — needs confirmation.", it is never verified, never a gap by
  itself (a gap only when even counting it the years fall short) and never Strong. An alternative met only through
  related experience says "Related experience — needs confirmation." Examples (tests): Pharmacy Cashier ≠ Medical
  Assistant; Warehouse Clerk ≠ Logistics Planner; IT Support Specialist ≠ Cybersecurity Analyst; a Security Guard is
  never cybersecurity.
- **Other recognised work.** Common occupations outside every career area (food service, trades, personal care,
  cleaning, driving, protective, grounds, craft) are other work for a job in a recognised area (a barista for a
  nursing job): not comparable unless the title or duties name the job's work.
- **G11.** A volunteer role is related (same work) or unclear, never ignored.
- **M8.** More known field families (health professions, library and museum studies, skilled trades, legal, social
  services, aviation, fire science, accounting and finance), so a clearly different field is a gap and a neighbouring
  one needs confirmation. A discipline that is not read is never met by the level alone.
- **Unread work history.** A resume Experience section whose dated lines are not read as work roles (or are read as
  training, "Engineer Trainee") is never shown as missing years: "your resume's work history could not be read".
- Duty lines reach matching through `candidate_evidence(details=True)`; the API response is unchanged (test). Duty and
  occupation lookups are cached.

### Display (`frontend/src/requirements.js`, backend sentences)

- **D2:** fields with common abbreviations in capitals (IT, CS, HR, HVAC, GIS, UX, …) and other words in title
  case; a field already written with capitals is shown as written. "Education: Degree in IT — completed", never
  "Degree in it". The Education row, the Either / or choices and the M6 field sentences use the same rule. The older
  field-of-study sentence from Phase 3 ("The posting names accounting; your profile does not show a field of study.")
  still shows the field in lower case (section 14).
- **D3:** the qualification sentence and its outcome come from the same match rows on Discover cards, job details,
  Applications, application preparation and the AI insight input. The browser checks compare Discover with
  application preparation (section 11); the AI insight input's rows are pinned by the Phase 4D.2.3 tests.

## 6. Results

### Development (frozen in `02269d8`, before the held-out run)

| Set | Result |
|---|---|
| 4D.2.4 postings (69) | T1-T5 met: clear alternatives 1.0, required years precision 1.0 and recall 1.0, 0 invented, 0 preferred made mandatory, fields 1.0 (before: 0.789 / 0.75 / 0.75 / 3; fields 0.725) |
| 4D.2.4 e2e (576) | 0 claims (16 before), 0 false gaps (32), 0 unsupported Strong, 0 false experience requirements (54); decision 0.938 (0.722) |
| by category | students 63/64, recent graduates 127/128, experienced 153/160, career changers 134/160, incomplete profiles 63/64 |
| every earlier posting set | T1-T5 met (1.0) |
| every earlier e2e set | 0 claims, 0 false gaps, except one false gap on the exposed 4D.2.3 set (EZ08-09, below) |

EZ08-09 (reported only): its 4d23.1 label makes every transferable applicant need information; under the 4d24.1
label rule (policy section 4) six related years for a ten-year path are not met. A label-rule difference, not
relabelled.

Missed gaps on development (28) are all shown as needing confirmation, never as met. Most are unrelated work that
adds up to more than the years asked ("whether that counts is the employer's call", rule 3G kept).

### Held-out (run once, `0881f70`)

| Measure | 4D.2.4 | 4D.2.3 code |
|---|---|---|
| postings: clear alternatives / precision / recall | 0.840 / 0.765 / 0.929 | 0.707 / 0.657 / 0.821 |
| invented mandatory years / preferred made mandatory | 8 / 2 | 12 / 2 |
| fields / unclear recognised / nested | 0.944 / 0.6 / 0.8 | 0.806 / 0.2 / 0.4 |
| e2e decision accuracy | 0.783 | 0.616 |
| unsupported claims / false gaps / unsupported Strong | 4 / 30 / 0 | 19 / 82 / 0 |
| false experience requirements / missed gaps | 54 / 73 | 108 / 97 |
| coverage / uncertainty rate | 0.768 / 0.449 | 0.686 / 0.423 |
| completed shown / related shown | 54/54 / 0/44 | 54/54 / 0/44 |
| students / recent graduates / experienced / changers / incomplete | 58/68, 112/136, 135/170, 115/170, 59/68 | 50/68, 80/136, 102/170, 94/170, 51/68 |

Held-out sets of different phases are not comparable with each other: the Phase 4D.2.3 code scored 0.936 clear
alternatives and 0.923 precision on its own held-out set, but 0.707 and 0.657 on this one, which was written around
the failure classes of the earlier sets with new wordings. The comparison that counts is the same set with both codes.

**Every held-out failure and its cause** (no rule changed after the run):

Postings (24 with problems):

| Cases | Wording | Cause | Effect |
|---|---|---|---|
| QW005-008 | "A bachelor's degree in X is our standard; N years of … is an accepted alternative." | "accepted alternative" is not an alternative cue the reader knows | 4 invented years |
| QW066 | "Applicants with six years of line work are exempt from the associate degree requirement." | R14 reads "waive", not "exempt" | 1 invented year |
| QW071, QW077 | "… would strengthen your application", "… is welcome" | not preferred cues | 2 invented, 2 preferred made mandatory |
| QW125 | "A degree plus two years, or else four years, in the field." | "or else" after a cumulative pair is not split | 1 invented year (should be unclear) |
| QW025-028 | "A bachelor's degree in X, unless you have N years …" | "unless you have" is not a condition the reader knows | unresolved: needs confirmation (no invented years) |
| QW068 | "… - otherwise three years …" | dash before "otherwise" | unresolved (safe) |
| QW062 | "Short of a degree? Then four years …" | R12 lists "Not degreed / No degree / Without a degree"; "Short of" is not a degree condition | unconfirmed years (safe in the postings set; required under a "Requirements" header, below) |
| QW073, QW078 | "Retail leadership of five years is a plus", "Four years at a lock shop would be a strong plus" | years after a noun or before "at a …" not read | preferred years missed |
| QW091 | "This post demands four years of …" | "demands" is not a required cue | unconfirmed (safe) |
| QW096 | "Prior kitchen jobs aren't needed." | optional wording not known | optional missed |
| QW115-117 | "Health Information Technology associate degree with …", "Industrial Design degree, and …", "Translation Studies degree as well as …" | a field before "degree" with no article is not read | field missed; QW115 years unconfirmed |
| QW119 | "Six years of EMS work plus a bachelor's degree or two extra years of EMS leadership." | "two extra years" is not an equivalent | nested alternative missed (6 years kept, correct) |
| QW126 | "Education and experience may be combined at the hiring manager's discretion." | not recognised as unclear | none (no years) |
| QW017 | "Baking and Pastry Arts" | a field split at "and" | field wrong |

End to end (612; 197 cases with any problem):
- **False gaps (30) and false experience requirements (54):** all on three postings: EW02 ("is our standard; … is
  an accepted alternative": 11 false gaps, 18 false requirements), EW11 ("exempt from the associate degree
  requirement": 13, 18) and EW28 ("Short of a degree? Then four years … is the bar" under "Requirements": 6, 18).
  In each, the years became mandatory because the alternative was not read.
- **Unsupported claims (4):** EW22-02, -16, -17: "Instructional Technology degree, and four years of instructional
  design experience": the degree, written with no article or level, was not read at all, so applicants without a degree
  were matched on the years alone. EW12-09: a Restaurant Manager whose duty line is "Booked private events" was counted
  for "event planning" years, because "planning" is in the list of generic words, so only "event" had to match.
- **Missed gaps (73):** 70 are shown as needing confirmation and 3 as met (the claims above); none is shown as a gap.
  By applicant: unrelated work that adds up to more than the years asked (22; rule 3G: "whether that counts is the
  employer's call"), too few years in roles of unclear kind (13), a degree in a different discipline that the field
  families do not decide (11), and the rest spread over in-progress, incomplete and career-changer profiles. By
  posting, two account for 24: EW23 "Kinesiology majors who have already completed their degree are invited", read as
  preferred ("invited"), so different fields are not gaps (12); EW22, whose degree was not read (12).
- **Related experience shown 0/44:** the held-out occupations are new; the related roles are not in the occupation
  table or the area patterns, so they are shown as needing confirmation as work of unclear kind, without the
  "Related experience" wording (safe, but less informative).
- **Met shown as needing confirmation (28):** the cost of the conservative rules (coverage 0.768).
- **Explanation consistency 303/468:** the outcome sentence follows the outcome, so the 165 differences are the cases
  above seen as text: mostly "More information is needed to verify either qualification path." where the label
  expects "Your profile does not show either qualification path." (32), "Related experience — needs confirmation."
  (31) or "Met through your comparable experience." (11), and the unclear-statement sentence on postings whose
  alternative was not read.

### Disclosures

- **Same author.** The policy, every set, both generators and the rules were written by the same author (Claude).
  The held-out generator was written before any rule changed and uses new occupations, industries, fields and
  frames, but it is not independent. Independent real-world validation was not possible in this phase: it would need
  someone other than the author to label anonymised real postings.
- **The 4D.2.4 development set re-uses wording from the exposed 4D.2.3 held-out failures** (policy section 5:
  every earlier failure is a regression case). The 4D.2.3 freshness test now covers the sets that existed when it ran
  (changed assertion).
- **An accidental look at one held-out record during development.** A label-count script over every e2e set file also
  read the 4D.2.2, 4D.2.3 and 4D.2.4 held-out e2e files for label counts per kind, and printed the first 600 characters
  of one 4D.2.4 held-out applicant record (EW01-09: a "Hospital Transporter", kind transferable). No held-out posting
  text was shown. No rule was written or changed from it (no rule names transporters; EW01 is listed above with its
  results).

## 7. M7: the policy change and its effect

- **Before (4d21.3):** any role in the job's career area was verified, however different the occupation.
- **After (4d21.4):** see section 5. Uncertain experience is never verified years and never automatically a gap. A
  mandatory experience requirement met only by related experience blocks Strong (M9).
- **Effect on the sets:** the G10 cases are related (EZ12-09: no claim, no Strong; ED29-09: needs confirmation).
  Historical: Phase 3G.2 RC03/RJ33 (a help desk technician's years are not verified network administration years:
  now related) and HC25 (a Math Tutor and Math Teacher for an Education Program Coordinator: related).

## 8. Display consistency

The match rows (requirement sentence and outcome) are the single source for every view and for the AI insight input.
"Related experience — needs confirmation." is the start of the experience text or the alternative's outcome, shown
once. The browser checks (section 11) compare the same synthetic job in Discover and in application preparation.

## 9. Ranking impact (T9)

`evaluation/phase4d24_ranking.py` against the Phase 4D.2.3 after-record, every ranking set with D4 (no weight or
formula changed):
- 112 candidates; **0 nDCG@10 drops above 0.100**; every candidate named in the briefs keeps its order;
- 1 top-10 order changed: HC25 (HJ060 and HJ058 swap; nDCG@10 0.998 → 0.988);
- 3 labels lower because related experience now needs confirmation: CE16/JE65 Strong → Good (a Financial Analyst for
  2+ years of "Data analysis or Finance" work), RC13/RJ27 Strong → Good (a Warehouse Shift Lead for 2+ years of
  Operations work), HC25/HJ060 Good → Review (a Math Tutor and Math Teacher for an Education Program Coordinator). These
  are the cost of the stricter M7: the Financial Analyst case is arguably finance work, but the job is a data analyst
  role and the years name no occupation, so it is shown as needing confirmation (never as a gap);
- 11 education statuses: JE02 now reads "Computer Science" in "Currently enrolled in a Computer Science degree
  program" (a Data Science student needs confirmation; others gain a field row);
- 171 experience texts (mostly the "Related experience — needs confirmation." wording and other work named as such);
  0 gap changes.

## 10. Performance

No performance rewrite (brief §6). The only additions on the matching path are cached: the occupation sets per
broad area, the other-occupation lookup and the duty-line word stems (`functools.lru_cache`), and the duty lines
come with the evidence the candidate view already builds (`candidate_evidence(details=True)`).

`evaluation/benchmark_phase4d24.py` (the 4D.2.2 inputs, development only), results in
`results/phase4d24_benchmark.json`: Phase 4D.2.1 (99ef84b), Phase 4D.2.3 (3c8dbd3) and Phase 4D.2.4 run one after
the other on the same quiet machine (Apple M4, 16 GB), median of 3 runs below 10,000 saved postings.

| Measure (5,000 saved postings unless stated) | 4D.2.1 | 4D.2.3 | 4D.2.4 | vs 4D.2.3 (target <= +5%) | vs 4D.2.1 |
|---|---|---|---|---|---|
| Find & Save, 5,000 new postings | 31.95 s | 32.40 s | 31.96 s | -1.4% | +0.0% |
| Discover list (full) | 4.33 s | 4.49 s | 4.50 s | +0.2% | +3.8% |
| Discover list (compact) | 3.89 s | 4.07 s | 4.08 s | +0.2% | +4.9% |
| warm compact list | 0.97 s | 0.97 s | 0.96 s | -0.6% | -0.9% |
| job details | 194 ms | 195 ms | 196 ms | +0.3% | +0.8% |
| dashboard | 3.09 s | 3.27 s | 3.28 s | +0.5% | +6.1% |
| sources | 570 ms | 568 ms | 570 ms | +0.4% | +0.0% |
| posting reader, qualification texts | 1.36 s | 1.80 s | 1.84 s | +2.4% | +35.6% |
| posting reader, experience texts | 1.81 s | 2.09 s | 2.11 s | +1.1% | +16.8% |
| matching, qualification postings | 2.27 s | 3.03 s | 3.09 s | +2.0% | +36.1% |
| matching, experience postings | 2.46 s | 2.74 s | 2.77 s | +1.0% | +12.4% |
| peak memory: Find & Save / list / compact | 331 / 259 / 205 MB | 332 / 259 / 205 MB | 332 / 259 / 205 MB | 0% | +0.1% |
| response size: list / compact | 24.3 / 11.9 MB | same | same | 0% | 0% |

At 1,000 and 20,000 saved postings the picture is the same: every measure is within +2.4% of Phase 4D.2.3 (largest:
the reader on qualification texts, +2.2% to +2.4%), memory and response sizes are unchanged. **The 5% target against
Phase 4D.2.3 is met.** Against Phase 4D.2.1, the overheads documented in Phase 4D.2.3 remain (reader +35%, matching
+35% on qualification postings, dashboard +6%); this phase added about 1-2 points to them. Proposed work for Phase 4F
(not implemented): `docs/PHASE4F_PERFORMANCE_BACKLOG.md`.

## 11. Verification

Run at `391dd7e` (record pins and benchmark committed; documents not yet), all from empty temporary folders with
`JOB_AGENT_TESTING=1` (log `verification.log` in the review folder):
- **Backend suite:** 2,593 passed. **Frontend suite:** 592 passed in each of six time zones (UTC, New York, Los
  Angeles, Kathmandu, Pago Pago, Kiritimati). **oxlint:** no output. **Production build:** 416.74 kB main chunk.
- **This phase's records:** `phase4d24_qualification --check` reproduces the frozen and held-out records exactly;
  with a copy whose `services` come from `git archive 3c8dbd3` it reproduces the before and held-out-original
  records exactly. `phase4d24_ranking --check` and `phase4d24_history --check` reproduce exactly.
- **Historical:** every earlier evaluation either reproduces its own record or, where rules versions changed, is
  reproduced through `results/phase4d24_current/` (version strings, plus the RC03/RJ33 and HC25 changes of section 7).
  The Phase 4D.2.3 records reproduce with the Phase 4D.2.3 code (3c8dbd3), and the Phase 4D.2.2 records with af499b9.
- **Salary (4D.1):** 183 dev and regression cases identical apart from the posting reader's version; 0 false claims
  (in memory; the after-freeze mode was not run).
- **Explanation self-consistency (development sets only, post hoc):** 4D.2.4 dev 576/576, 4D.2.2 dev 300/300, 4D.2.3
  dev 406/420 (14 C4 cases: years shown both as required and as an alternative path; the same count as in the Phase
  4D.2.3 verification).
- **Privacy, every outgoing commit since `2a64a9c`:** real database sha256 unchanged (`ef8938cc…5ab250`); no tracked
  env, credential, token or database file; no email address, home-folder path, key-like string, or the owner's
  university address or name added; author and committer of every commit the GitHub noreply address.
- **Rollback** in an isolated clone: section 13.
- **Browser** (headless Chrome, synthetic data, before and after with the same data and steps): Phase 4D.2.3 (git archive of
  3c8dbd3) and Phase 4D.2.4, four synthetic profiles (an IT degree; IT support experience; a pharmacy cashier changing
  careers; a Music degree), twelve synthetic postings plus one application, one fixed time, at 1440 px, 820 px, 390 px,
  320 px and 200% zoom; 40 runs, 728 screenshots taken, 340 of them in the gallery (harness and gallery in the review
  folder).
  - 494 checks passed, 0 failed: every reading rule (R11-R16), the M7 cases (related experience for the cashier and
    for IT support, never Strong; the same occupation still counts), "Degree in IT", the same "Education or experience"
    row in Discover and in application preparation for every profile, keyboard (visible focus, Enter opens a job),
    cards (no overflow, no text under 11 px, no horizontal scroll).
  - 728 per-screenshot audits clean (horizontal overflow, unnamed controls, unlabelled fields, duplicate ids, text
    contrast); the longest qualification sentences wrap without overflow at 320 px and 200% zoom.
  - No page errors, no outside requests, no AI request, no provider request, 0 outbound connections.
  - Logged, not checked (a known defect, section 14): the Music graduate's "Met through your qualifying degree." on
    the two-sentence alternatives (q07, q08), at every width.
  - Headless Chrome only (no Safari, no real device, no screen reader).

## 12. Tests and changed assertions

- New: `test_phase4d24_qualification.py` (39: every reading rule, the M7 examples, M8, unread work history, display,
  the unchanged API view, versions, no service file names the evaluation), `test_phase4d24_evaluation.py` (frozen
  files, generators, label rules, held-out refusal, the frozen, held-out and held-out-original records as run, the
  ranking comparison), `frontend/src/phase4d24.test.js` (3).
- Changed assertions, each marked "Phase 4D.2.4 (changed assertion)" with the old value: rules versions (4d21.3 →
  4d21.4, 3g.3 → 3g.4) in the backend and frontend tests that pin them; the barista of `test_phase3g1_matching.py` (other work now, still needing
  confirmation); the 3C.1 Education row in title case; the 4D.2.3 freshness check (sets that existed when it ran);
  the historical reproductions now compare with `results/phase4d24_current/` and pin the 4D.2.3 record byte for byte.
- Frontend fixtures regenerated from the real responses: version strings only.

## 13. Rollback and deployment safety

**Rollback:** revert `5119404` (the rules, display, tests and history record), keeping its one-line scope change to
`backend/test_phase4d23_evaluation.py`; that test's 8-word freshness check would otherwise also compare the 4D.2.4 sets
(of `bdd5958`, which stay) with the exposed 4D.2.3 held-out set they deliberately re-use:

    git revert --no-commit 5119404
    git checkout 5119404 -- backend/test_phase4d23_evaluation.py
    git commit

Demonstrated in a temporary clone at `391dd7e` (`rollback.log` in the review folder):
- the revert applies without conflicts;
- `backend/services` and `frontend/src` are then identical to `3c8dbd3`; the only test files that differ from
  `3c8dbd3` are the 4D.2.4 evaluation-record tests and the 4D.2.3 freshness scope;
- the backend suite passes (2,554) and so does the frontend suite (589);
- `phase4d23_qualification`, `phase4d23_ranking` and `phase4d23_history --check` reproduce the Phase 4D.2.3 records;
- `phase4d24_qualification --check` reproduces the 4d21.3 records (before and held-out original).

The evaluation design (`bdd5958`), the frozen records (`02269d8`, `0881f70`), the pins and benchmark (`391dd7e`) and
the documents stay as a record. No schema change is involved; saved local matches carry the rules version, so they
are recomputed, and saved insights are only marked outdated, so nothing in a database needs undoing.

**Deployment:** see section 15. The known unsupported-claim classes (section 14) argue for the containment step before
any release that presents qualification results as checked.

## 14. Limitations, including defects found after the freeze

- **The held-out acceptance failure (section 6).** The reader is rule-based. Wordings outside its families still
  produce errors: "is our standard; … is an accepted alternative", "exempt from the … degree requirement", "Short of a
  degree?", "or else", preferred cues such as "would strengthen your application" or "is welcome", and a field written
  before "degree" with no article ("Instructional Technology degree").
- **Found in the browser review, after the freeze (not fixed; no rule may change after the held-out run).**
  - **An unsupported claim in two-sentence alternatives (new reach in this phase).** "Bachelor's degree in IT. Not
    degreed? Then four years of help desk experience." and "Associate degree in Networking. Degree requirement waived
    for applicants with sufficient experience." become "Degree or 4 years of experience." and "Degree or equivalent
    experience.": the degree path loses the level and the field the first sentence named, so a Music graduate is shown
    "Met through your qualifying degree." The posting reader's Education fact still has the right level and field
    (bachelor's, IT); the alternative built by R12 and R14 takes its degree path from the second sentence only. Under
    4D.2.3 the same postings gave a different error: four mandatory years (a false gap for experienced applicants),
    with the field kept. Reach: no end-to-end set contains this structure (which is why the frozen measures did not
    see it); 5 development postings have a degree path without a field while the posting names one elsewhere (DV009,
    DV010, DV042, DQ067, DQ078), so the class is older than this phase. Containment: section 15.
  - The Phase 3 field-of-study sentence ("The posting names accounting; your profile does not show a field of
    study.") shows the field in lower case; it appears more often now that more fields are read.
  - The status badge "Experience needs confirmation" stands next to the sentence "Related experience — needs
    confirmation." The words "needs confirmation" appear twice, though not the same sentence.
- **Related experience is recognised only for occupations the tables know** (held-out related shown 0/44). Other
  roles in a related field are shown as work of unclear kind that needs confirmation: safe, but less informative.
- **Rules versus wording.** Each new held-out set has found wordings the rules did not know: the held-out results of four
  phases (4D.2.1 to 4D.2.4) show that adding rules does not reach T2 >= 0.98 on unseen wording. The safe direction is
  structural: what the reader cannot place needs confirmation.
- **Same-author data** (section 6). Synthetic evaluation is not real-world validation.

## 15. Phase 4D closure assessment

Phase 4D set out to give facts about sources (4D, accepted), correct the pay reader (4D.1, accepted and pushed) and
make the qualification reading safe and accurate (4D.2 to 4D.2.4). The qualification steps are local, not pushed.

**Where 4d21.4 stands.**
- Better than or equal to the 4D.2.3 code on every measure of this phase's fresh held-out sets (claims 19 → 4, false
  gaps 82 → 30, invented years 12 → 8, false experience requirements 108 → 54, decision accuracy 0.616 → 0.783), and at 0
  claims, 0 false gaps and 0 unsupported Strong on every development and earlier set (one reported label-rule
  difference).
- The M7 change works as the owner asked: the same broad area is related experience, never verified years, never
  Strong. Three ranking labels went down for it; no nDCG@10 drop above 0.100 (T9 met).
- Performance is within 2.4% of 4D.2.3.

**Each missed target: does it block release, and how to contain it.**

| Target | Missed by | Effect for a person | Blocks release? | Containment proposed (not implemented) |
|---|---|---|---|---|
| T6 unsupported claims (4 held-out, plus the two-sentence class found in review) | the claims say "met" or count years that are not there | could lead someone to apply believing a requirement met | **Yes, for a release that presents qualification results as checked**, until contained | (a) an alternative's degree path with no level or field takes the level and field of the posting's Education fact, or else needs confirmation; (b) a requirement item that says "degree" but yields no degree reading needs confirmation and blocks "met" and Strong (EW22); (c) a duty line counts for a kind of work only when it names the activity itself ("planned events"), not only its object ("Booked private events" for event planning, EW12-09) |
| T7 false gaps (30) and T2/T4 (required-years precision 0.765, 8 invented years) | years made mandatory when the alternative was not read | a person may skip a job they qualify for; labels lower | No as a safety matter (nothing is claimed); yes as a quality matter worth containing | (d) years in a requirement item that also names a degree, joined by anything other than a clear "and/plus/with" or a requirement verb, are "unconfirmed" (needs confirmation), never required: this would cover EW02, EW11 and EW28 without new vocabulary |
| T5 preferred made mandatory (2) | preferred cues not known | as T7 | No | (e) a sentence about years with no requirement verb that is not a bare list item ("N years of X") stays unconfirmed even under a requirements heading ("Retail leadership of five years is a plus"); measure its cost in recall |
| T1 clear alternatives (0.840), T3 recall (0.929) | unread alternatives and unread years | mostly "needs confirmation" (safe); otherwise as T7 | No, once (d) is in place | none beyond (d) |

**Recommendation.**
1. Close the open-ended qualification work at 4d21.4. Do not start another vocabulary-driven correction phase: the
   held-out record shows the limit of that approach.
2. Before any release, a small containment step limited to (a)-(e): structural guards that turn what the reader
   cannot place into "needs confirmation". Each is a few lines in matching or the reader, with tests; measure them on
   the development and earlier sets, plus a small fresh set from someone other than the author if possible. Whether
   that needs a new held-out run is the owner's decision.
3. Real-world validation: the owner (or someone other than the author) labels about 30 anonymised real postings. That
   is the only independent measure of the reader.
4. Until then, the screens already say "Worked out on this server … A label is not a prediction"; the posting's words
   are quoted beside every requirement the reader could not interpret.

## 16. Phase 4E readiness

Phase 4E in `docs/PHASE4_PROPOSAL.md` is **additional sources, one at a time**, each with its terms reviewed and
approved by the owner first, off until the owner adds credentials or turns it on.

- **Technically ready:** the source adapter interface and fake source (4A), duplicate grouping (4B), freshness and
  per-source pay (4C), per-source facts and hiding a source (4D), the pay reader (4D.1). Tests use fake sources and
  block outbound network.
- **Interaction with this phase:** more sources mean more posting wording the reader has not seen. With the
  containment step (section 15), unseen wording becomes "needs confirmation" rather than a claim or a false gap.
  Without it, the T6 and T7 classes above would show up more often.
- **Needed before 4E starts (owner decisions):**
  - accept, contain or roll back 4d21.4, and decide on pushing the local Phase 4D.2 to 4D.2.4 commits;
  - choose the first source and review its terms;
  - keep the Phase 4F performance work (`docs/PHASE4F_PERFORMANCE_BACKLOG.md`) separate: 4E does not depend on it.
- **Assessment:** 4E can start after the owner's decision on section 15. It does not depend on the qualification
  targets being met, but a release with more sources should include the containment step.

## 17. Database, privacy and network

- No schema change and no migration. Saved local matches carry the rules version (now 4d21.4), so they are
  recomputed; saved AI insights are only marked outdated.
- The real database was not opened; its sha256 is unchanged.
- Synthetic data only, in temporary folders with `JOB_AGENT_TESTING=1`. No credentials, resume or `.env` were read.
  No provider, AI, email or job link was contacted.

## 18. Push status

Not pushed and not merged. The Phase 4D.2 to 4D.2.4 commits remain local. Waiting for the owner's review.

**Later:** the owner kept 4d21.4 as the foundation and approved the containment proposals (a)-(e) of section 15.
Phase 4D FINAL (rules 4d21.5) implements them as safeguards A-E; the defect found after the freeze (section 14) is
resolved there. See `docs/PHASE4D_FINAL_CONTAINMENT.md`.
