# Phase 4D.2.3: qualification accuracy, safety and performance finalisation

Status: implemented, tested and documented on `phase2-ui-redesign-sanitized`
(local commits only). **Held-out acceptance not met** (section 6). Every target
was met on the Phase 4D.2.3 development sets. One earlier unsupported claim
remains on the 4D.2.2 e2e dev set (ED29-09, section 6). The held-out errors fell
sharply against the Phase 4D.2.2 code. Still, the fresh held-out sets missed:
- T1 clear alternatives: 0.936 against 0.95;
- T2 required-years precision: 0.923 against 0.98;
- T3 recall: 0.889 against 0.95;
- T4 invented years: 2 against 0;
- T6 unsupported claims: 5 against 0;
- T7 false gaps: 8 against 0;
- T8 unsupported Strong: 1 against 0.

**Performance targets were partly missed** (section 10). Find & Save is within its target. The lists are at the limit. The dashboard (+6%), the posting reader (+33% on qualification texts) and matching (+34% on qualification postings) are over their targets against Phase 4D.2.1. As the brief asks, this is documented, work stopped, and a safe continuation is recommended (section 16). No correction was made after the held-out run. Nothing was pushed or merged. Phase 4E has not started.

Rules versions:
- posting reader, experience reader and matching: **4d21.3**;
- career areas: **3g.3**;
- labels: **4d23.1**;
- unchanged: the pay reader (4d1.2) and the ranking policy (D4, `flexible_steps`, 3f.1), with the same weights, formulas, penalties and filters.

Commits (oldest first):

| Commit | What |
|---|---|
| `80728df` | Evaluation design, frozen before any rule changed: policy, sets, runner, and the 4d21.2 baseline |
| `617653a` | The rules (reader, experience reader, matching, career areas), display, the AI insight input, fixed-clock tests, changed assertions, history and ranking records |
| `dbc0fe9` | Performance changes with byte-identical output (equivalence record), plus the behaviour tests |
| `ea6c97a` | Implementation frozen: development results recorded before the held-out run |
| `50268d4` | The held-out sets run once with the frozen code, then once with the Phase 4D.2.2 code |
| later | Evaluation pins, benchmark, documents (no service change after `ea6c97a`) |

## 1. Start state and backups

- Branch `phase2-ui-redesign-sanitized` at `af499b9` (end of Phase 4D.2.2). `origin/phase2-ui-redesign` = `2a64a9c`, `main` = `55ef9ab`.
- Real database: never opened; only its sha256 was compared (unchanged: `ef8938cc…`).
- Backup `AI-Job-Agent-all-branches.20261224-090853.before-phase4d23.bundle` (sha256 `29e829d9…`): `git bundle verify` "is okay", 8 refs. Restore-tested in a separate clone:
  - `fsck --full --strict` clean;
  - every branch and tag tip identical;
  - every branch's tracked files identical;
  - the restored working copy at `af499b9` with 0 changes.
- The final backup is recorded in section 11.

## 2. The brief, as applied

From the owner's Phase 4D.2.2 review:
- the improvements made are accepted;
- the remaining incorrect qualification claims and the performance regression are not;
- this is one bounded corrective phase before Phase 4E, with no open-ended parser rewrite.

Each requirement and where it is addressed:

| Brief | Where |
|---|---|
| §2 underlying causes with general rules (never the evaluation's examples) | sections 3 and 5 |
| §2 investigate QX033, QX084, QX088, QX102, EH14, EH22 | section 3 (all six now read correctly) |
| §2 an unrelated discipline never satisfies an explicitly required field | M6, section 5 |
| §2 insufficient or ambiguous → needs confirmation, the posting's text kept | R1 unconfirmed years, R10, the fallback |
| §3 experience-only 13/30: interpretation errors separated from career-area limits | section 7 |
| §4 completed degree shown; the same row on every screen and in the AI insight input | sections 5 and 9 |
| §5 profile first, cheap filters, no repeated parsing, output equivalence, benchmark | section 10 |
| §6 frozen design and implementation, held-out run once, disclosures, 250/280 vs 600/600 | sections 4, 6 and 8 |
| §7 suites, six time zones, deterministic clocks, history, salary, ranking, screenshots, privacy, backup | section 11 |

## 3. The failures, classified first (policy section 1)

The exposed 4D.2.2 held-out errors were classified by cause before any rule changed:

| # | Category | Exposed example | Cause in 4d21.2 | Now |
|---|---|---|---|---|
| F1 | Required versus preferred | QX084 "We'd be thrilled if you had four years", QX088 "… will stand out" | years with no known cue defaulted to **required** | R1: required only with positive evidence, otherwise "unconfirmed" |
| F2 | Optional / no experience | QX091–QX093 "don't need any previous experience", "isn't necessary" | fixed phrase list | R2: negated requirement words |
| F3 | Other people's years | QX102 "Supervisors here average nine years of tenure" | listed framings only | R3: group, tenure and service framings |
| F4 | Parenthetical alternative | QX033 "(alternatively, three years …)" | "alternatively" only at the start of a unit | R4: a parenthetical with years is its own unit |
| F5 | Degree field | EH14 "Degree holders in Accounting …" | field read only after "degree in"; any degree met a field requirement | R5 fields from level-less degrees; M6 field rule |
| F6 | Degree AND experience | EH22 "A degree in Finance as well as four years …" | "as well as" not joined | conjunction families |
| F7 | Degree OR equivalent | QX016 / EH11 "… instead of the B.S. requirement" | active substitution fell to the fallback | R7 |
| F8 | Completed vs in progress | "A completed bachelor's degree … or 1 year" | M1 applied, but "completed" not shown | R8: shown with the requirement |
| F9 | Experience-only applicants | 13/30 held-out "experience, no degree" | 16/17: the job's own title with no recognised career area | M7 (section 7) |
| F10 | Years phrasing | QX053 "three years spent working in childcare" | not read as experience | wider years patterns |

All six named cases now read correctly. On the exposed 4D.2.2 posting set every measure is 1.0, except QX077: an "unclear" label the reader resolves. That is a known label disagreement, reported only and never tuned. On the exposed end-to-end set, EH14 and EH22 give no unsupported claim.

## 4. The evaluation came first (frozen in `80728df`)

- **Policy:** `evaluation/ground_truth/phase4d23_qualification_policy.md`. It holds the failures, reading rules R1–R10, applicant rules M6 (field) and M7 (comparable experience), the completed-degree display, targets T1–T9, the protocol, and the statement that independent validation was not possible.
- **Development:**
  - 87 postings;
  - 30 end-to-end structures × 14 applicant kinds (420 cases). Four kinds are new: same kind of work, unrelated work, related field, and field not shown.
- **Held-out, from a separate generator module:**
  - 139 postings (74 clear alternatives);
  - 32 structures × 14 applicants (448 cases);
  - no 8-word sequence shared with any other set (tested).
- **Regression:** every earlier set is kept; the exposed 4D.2.2 held-out sets are reported apart.
- **Baseline:** the 4d21.2 code's results, recorded first (`results/phase4d23_qualification_before.json`):
  - dev clear alternatives 0.697;
  - required-years precision 0.488;
  - 20 invented years;
  - 9 preferred made mandatory;
  - e2e dev: 20 unsupported claims, 26 false gaps;
  - the exposed 4D.2.2 held-out record reproduced exactly.

## 5. What changed

### Reading (`job_understanding.py`, `qualification_reader.py`, `experience_reader.py`; rules 4d21.3)

- **R1 strength of years.** Years are **required** only with positive evidence:
  - a requirements section;
  - an obligation ("must", "need", "we are looking for … with");
  - years-first or label-first framing;
  - a list item joined to another requirement.

  Soft wording makes years **preferred**. Anything else is **"unconfirmed"**: shown as "N years mentioned, not stated as required (needs confirmation from the employer)", never required and never a gap.
- **R2:** negated requirement words ("isn't necessary", "not a requirement") and answered questions make experience optional.
- **R3:** the company's history and other people's years (teams, veterans, supervisors, "people who came with …") are not the applicant's.
- **R4:** a parenthetical with years is its own unit, so "(or 2 years of …)" and "(alternatively, …)" become alternatives.
- **R5 fields:**
  - fields come from level-less degrees too ("a degree in Finance", "graduates in", "X majors");
  - never "any field";
  - never a degree mentioned only in comparison ("matters more to us than a degree");
  - field categories ("a quantitative field") are kept as categories.
- **R7:** substitutions such as "instead of the B.S. requirement", "failing that", "if not".
- **R10:** hedged substitutions ("in some cases", "at our discretion") stay unresolved and need confirmation.
- **R8:** "completed" is recorded on the alternative only when the posting says so.
- Invitations ("Biology majors encouraged to apply") are preferred, not required.

### Matching (`job_matching.py`, rules 4d21.3; `career_areas.py` 3g.3)

- **M6 field rule:**
  - a field the posting names and the applicant's degree shares, or a related one where the posting accepts related fields, **meets**;
  - **another known field is a gap** ("…; your degree is in Music.");
  - a related or unknown field needs confirmation;
  - a field category is not judged;
  - the field can be read from the degree line itself ("B.S. Computer Science").
- **M7 comparable experience:** when areas are unclear, a role naming the job's occupation or kind of work counts. The frozen policy keeps same-career-area roles counted as before.
- **Skill years with no work history** at all are a gap, as general years have been since 3G.2.
- **Strong** also needs required years and the degree to be verified.
- **A security guard is not cybersecurity** (career areas 3g.3).
- **The AI insight input** carries the same "Education or experience" requirement and result as every screen (`career_insights.build_request`, `payload.job.qualifications`). Saved insights already record the matching rules version, so they show as outdated and are never regenerated automatically.

### Display (`frontend/src/requirements.js`)

- "Completed degree in IT or 1 year of experience." where the posting asks for a completed degree.
- "Degree" for a degree of unspecified level.
- Unconfirmed years: "N years mentioned, not stated as required (needs confirmation from the employer)".
- The "Education or experience" row and the Phase 4D.2.2 mobile layout are unchanged.

### Performance (`dbc0fe9`; identical output)

- Clauses with no degree word, or with none of "year", "yr", "month", skip the patterns that need them. The pre-checks were proven never narrower than the patterns on 40,000 generated texts.
- A clause's years are read once per posting (a memo reset for every posting).
- Clause spans are kept per text and per thread.
- One union search runs before the eight first-pass relation cues.
- `evaluation/phase4d23_equivalence.py` compares readings, requirements and detailed matches for every posting text of every dataset against `617653a` (the same rules without these changes): **2,722 postings, 0 different**.

## 6. Results

### Development (frozen in `ea6c97a`, before the held-out run)

| Set | Result |
|---|---|
| Dev postings (87) | clear alternatives 1.0, required years precision 1.0 and recall 1.0, 0 invented, 0 preferred made mandatory, fields 1.0, completed 1.0, unconfirmed 1.0, optional 0.875 (DQ023 "Teaching experience isn't necessary" kept conservative) |
| Earlier posting sets (4D.2.2 dev and regression, 4D.2.1 dev) | 1.0 on every target |
| E2E dev (420) | decision 0.926 (4d21.2: 0.693); **0 unsupported claims (20), 0 false gaps (26), 0 false experience requirements (70), 0 unsupported Strong (4)**; completed shown 42/42 (0/42); coverage 0.899 (0.74); uncertainty 0.34 (0.40) |
| E2E 4D.2.2 dev (300) | decision 0.96 (0.917); 1 unsupported claim (ED29-09, see below); 0 false gaps; 0 unsupported Strong (1) |
| Exposed 4D.2.2 e2e (300; reported only) | decision 0.937 (0.887); 0 unsupported claims (3); 0 false gaps; experience-only 29/30 (13/30) |

ED29-09 (pre-existing, not relabelled):
- A Warehouse Clerk's years count toward a Logistics Planner's requirement, because both roles are in the operations career area.
- The frozen M7 keeps same-area roles as verified. A stricter rule was tried and reverted, because it contradicted the frozen policy.
- It is a limit of career-area granularity (section 15).

### Held-out (run once, `50268d4`)

| Measure (target) | 4d21.3 (frozen) | 4d21.2 code | Met? |
|---|---|---|---|
| T1 clear alternatives (≥ 0.95) | **0.936** | 0.808 | no |
| T2 required-years precision (≥ 0.98) | **0.923** | 0.561 | no |
| T3 required-years recall (≥ 0.95) | **0.889** | 0.852 | no |
| T4 invented mandatory years (0) | **2** | 18 | no |
| T5 preferred made mandatory (0) | **0** | 9 | **yes** |
| T6 unsupported claims (0) | **5** | 6 | no |
| T7 false gaps (0) | **8** | 41 | no |
| T8 unsupported Strong (0) | **1** | 1 | no |
| E2E decision accuracy | 0.806 | 0.656 | (reported) |
| False experience requirements | 14 | 42 | (reported) |
| Fields / completed / unconfirmed | 0.833 / 1.0 / 1.0 | 0.722 / 0.8 / 0.0 | (reported) |
| Completed shown | 42/42 | 0/42 | (reported) |
| Coverage / uncertainty | 0.774 / 0.429 | 0.672 / 0.446 | (reported) |

Every held-out error, by cause (postings: 19 with a problem; end-to-end: decision errors traced to the same postings):

| Cause | Postings | E2E effect |
|---|---|---|
| A field followed by " - or" kept the dash ("Dietetics - or", "Journalism -"); "failing a degree" read as a field | 9 field misses (QZ009–QZ012, QZ041–QZ044, QZ065) | none: the field still matched by its first word |
| "Not degreed? Then four years …" not read as a question about the degree | 1 invented year (QZ068) | EZ25: 14 false experience requirements, 6 false gaps |
| "Bachelor's degree / five years" (slash) read as required years | 1 invented year (QZ133) | |
| "N years plus a degree or comparable experience" (nested, the second path not years) stays unclear | QZ126, QZ128: 2 required years missed | EZ28: 10 cases "needs information" where the label decides |
| "The degree requirement is waived for anyone with five years …" not read | QZ069 unclear | |
| "an equivalent mix of training and experience" not read as an equivalent path | QZ073 | |
| "Graduates of a Library Science master's program" gives no field | QZ067 | |
| ", in addition," split the field ("in addition" read as a field) | QZ118 | |
| "Degree in Kinesiology, as well as two years …" years not joined | QZ125 | |
| "Biology majors who have completed their degree": the field is not attached to the completed degree | QZ137 | EZ27: **4 unsupported claims** (an Accounting degree shown as met) |
| A Pharmacy Cashier counted as comparable to a Medical Assistant (same broad area, frozen M7) | | EZ12-09: **1 unsupported claim, 1 unsupported Strong** |
| A volunteer or shop clerk role with no area against "N years of casework / curation" | | EZ03-09, EZ08-09: 2 false gaps (label: needs information) |

None of these was corrected: the rules were frozen, and the held-out run had happened.

### Disclosures

- **Same author.** One author wrote the policy, the labels, both generators and the rules. The held-out generator is a separate module, written before the rules changed, and no rule was changed after the held-out run. Still, the sets share an author's sense of how postings are phrased. **Independent validation was not possible:** there was no second labeller, and real postings may not be used.
- **QX077** stays a label disagreement on the exposed set, reported only.
- **The exposed 4D.2.2 e2e set** improved overall (0.887 → 0.937), but "different discipline" (27 → 23) and "insufficient duration" (27 → 23) fell. All 8 cases are the frozen M6 rule being conservative. The field the posting names (Health Information Management, Respiratory Therapy, Computer Networking, Pharmacy Technology, Occupational Safety) is not on the known-field list, so a Music or Theatre degree needs confirmation instead of being a gap: a missed gap, never an unsupported claim.

## 7. The experience-only investigation (brief §3; F9)

The exposed 4D.2.2 held-out set had 13/30 "experience, no degree" applicants correct. Separating the 17 misses:

| Cause | Cases | Kind |
|---|---|---|
| The applicant's role had the job's own title (e.g. "Medical Coder II" for a Medical Coder), but neither side was in a recognised career area, so the years were "in roles whose kind of work is unclear" (3G.2) | 16 | career-area limit |
| EH22: "as well as" not joined, so the degree was not read | 1 | interpretation error |

The fix stays safe:
- M7 counts a role only when it names the job's occupation or kind of work, by word stems with the generic activity words ("support", "operations", "management", …) excluded;
- unrelated work is never counted;
- evidence rules are not weakened;
- ranking weights are unchanged.

Result: experience-only **30/30** on dev, **29/30** on the exposed set, **31/32** on the fresh held-out set.

The remaining limits:
- "Experience, same kind" is 24/30 on dev and 20/32 on held-out; "experience, unrelated" is 10/30 and 10/32. Roles in no recognised area still need confirmation rather than being decided. This is conservative.
- One held-out case counted a different occupation in the same broad area (EZ12-09, above).

## 8. 250/280 versus 600/600 (brief §6)

Two different measures, both reported in Phase 4D.2.2:
- **250/280** is the frozen, **label-based** explanation check on the exposed 4D.2.2 held-out e2e set: 280 cases with an alternative, unclear or nested requirement. For an alternative, it passes only when the shown outcome sentence equals the **labelled** outcome. An explanation that is self-consistent but reaches a different outcome from the label fails it. So it tracks decision accuracy on those cases as much as wording. With 4d21.3 it is 261/280 on that set, and 255/336 on the fresh held-out set.
- **600/600** was a **label-free** post-hoc diagnostic, written after the 4D.2.2 held-out run. It checks only that each explanation agrees with itself, whatever the label:
  - no "no number of years" beside an alternative;
  - the row is its requirement plus its outcome;
  - the outcome fits the status;
  - no years shown both as required and as an alternative path;
  - the summary agrees with the row.

  A wrong but coherent explanation passes it.

With 4d21.3, the diagnostic gives:
- 300/300 on the 4D.2.2 dev and held-out e2e sets;
- 448/448 on the fresh held-out set;
- 406/420 on the 4D.2.3 dev set.

The 14 dev "failures" are all one posting (DE16: "two years of SOC experience, plus a degree in Cybersecurity or two **additional** years"). The required years and the alternative years are different years, and the labelled outcome is matched. The diagnostic's C4 check predates nested "additional years" postings, so these are false positives of the diagnostic.

## 9. Ranking impact and how it is shown

`evaluation/phase4d23_ranking.py` compared every ranking set (112 candidates) under the unchanged D4 policy:
- **0 nDCG@10 declines above 0.100** (T9 met);
- 40 orders changed (top 5 in 8, top 10 in 13);
- 9 label changes, all explained by the rules:
  - Strong → Good: unverifiable skill years (C5 J15/J44, CE05 JE15, CE15 JE57, HC13 HJ088), or the degree unknown because no education is shown (HC12 HJ021/HJ072, HC18 HJ091);
  - HC14 HJ091 Strong → Review: graduated, while the posting asks for someone pursuing a degree.
- Means barely moved (3A 0.964 → 0.967; 3G.1 dev 0.882 → 0.894).
- CE20 is the only named candidate whose order changed: JE73 asks for a degree in Computer Science, and CE20's degree is in Marketing (M6: now a gap), so JE73 moves from 6th to 18th. nDCG@10 is unchanged (0.843).
- History records: `results/phase4d23_current/`, reproduced by `phase4d23_history --check`.

The display was checked in the browser (section 11):
- the "Education or experience" row with "Completed …";
- the field outcome;
- unconfirmed years;
- the same row in Discover, job details and application preparation;
- the same requirement and result in the AI insight input (unit test).

## 10. Performance

**Profile first.** Over 2,000 development postings, the 4d21.2/4d21.3 reader built a clause unit, with its degree and years scans, for every sentence, including sentences with no degree word and no "year", "yr" or "month". It also read a clause's years several times: once for the units and again for the experience reader. The changes in `dbc0fe9` address exactly these costs. They are exact pre-checks, never heuristics, and the output is byte-identical (section 5).

On the 4D.2.2 qualification texts, the posting reader went from 0.56 to 0.45 ms a posting, against the unoptimised 4d21.3 rules (4D.2.1: 0.365).

**Benchmark.** `evaluation/benchmark_phase4d23.py` ran Phase 4D.2.1 (a `git archive` of `99ef84b`, the reference in the brief) and Phase 4D.2.3 one after the other:
- on a quiet machine (Apple M4, 16 GB);
- with the same synthetic inputs as Phase 4D.2.2, development inputs only;
- at 100, 1,000, 5,000, 10,000 and 20,000 saved postings;
- median of 3 runs below 10,000, one run from 10,000.

Record: `results/phase4d23_benchmark.json`.

| Measure (target against 4D.2.1) | 100 to 20,000 postings | At 20,000 | Met? | (4D.2.2, for comparison) |
|---|---|---|---|---|
| Find & Save, new postings (≤ 5%) | −0.5% to +0.5% | 129.8 s → 129.2 s | **yes** | +4% to +5% |
| Lists, full and compact, first load (≤ 5%) | +3.3% to +5.3% | compact 15.9 s → 16.4 s | borderline: over at 100 (+5.3%) and on the full list at 10,000 (+5.0%) | +11% to +15% |
| Dashboard (≤ 5%) | +6.1% to +6.7% | 12.4 s → 13.2 s | **no** | +15% to +18% |
| Warm lists, details and trends | 0% to +3% up to 5,000; +5% to +8% from 10,000 | details 10.9 s → 11.7 s | (no separate target) | +14% to +22% from 10,000 |
| Posting reader, qualification texts (≤ 10%) | +31.6% to +32.9% | 0.27 → 0.36 ms a posting | **no** | +45% to +47% |
| Posting reader, experience texts (≤ 10%) | +14.9% to +16.3% | 0.36 → 0.42 ms a posting | **no** | +29% to +38% |
| Posting reader, pay texts (≤ 10%) | +7.8% to +8.6% | 0.39 → 0.42 ms a posting | yes | |
| Matching, qualification postings (≤ 10%) | +33.5% to +35.1% | 0.46 → 0.61 ms a job | **no** | +31% to +32% |
| Matching, experience postings (≤ 10%) | +10.9% to +12.4% | 0.49 → 0.55 ms a job | **no** | +24% to +28% |
| Duplicate review, grouping, sources, hide and restore | −10% to +5% (one +13.7%: evidence at 20,000, a single run) | unchanged | | −2% to +5% |
| Response sizes and peak memory | 0.0% to +0.1% | list 97.4 MB, peak 873 MB | yes | 0% |

**Reading the numbers:**
- Against Phase 4D.2.2, most user-facing views improved by roughly two thirds of their overhead:
  - dashboard +15–18% → +6%;
  - lists +11–15% → +3–5%;
  - warm views at 20,000 +14–22% → +5–8%;
  - Find & Save +5% → 0%.
- The posting reader's overhead fell by about a third (+45% → +33% on qualification texts, +29–38% → +15–16% on experience texts).
- **Matching on qualification postings did not improve** (0.60 → 0.61 ms a job). It rebuilds the job, which reads the posting, and the new 4d21.3 matching rules (field families, M7 word stems, the field outcome) add about as much work as the reader optimisation removed.
- The job cache (6,144 entries) keeps warm lists up to 5,000 postings unaffected.

**Limitations of the benchmark:**
- one machine;
- synthetic postings (real postings are longer, so reader time per posting would grow, but the ratio should hold);
- a single run from 10,000, so differences of a few percent there are within run-to-run noise (the 4D.2.1 warm list at 20,000 was 3% slower than 4D.2.3's, for example);
- no browser rendering time.

**Not done, and why:** the remaining reader and matching overhead was found after the freeze. Further optimisation, such as caching the built job's reading across matches, or computing the field families and M7 stems once per job instead of once per match, would change no output but touches matching. It was not started after the held-out run, as the brief asks (section 16).

## 11. Verification

Full log: `verification.log` in the review folder.

**Suites**
- Backend: **2,543 passed**. The application-date tests now run on a fixed clock, so a run across local midnight can no longer fail them.
- Frontend: **589 passed in six time zones** (UTC, New York, Los Angeles, Kathmandu, Pago Pago, Kiritimati).
- Lint: clean (oxlint, 0 findings). Production build: fine (main chunk 416.74 kB, unchanged).

**Evaluations** (from empty temporary folders)
- `phase4d23_qualification --check`: the frozen dev record and the held-out record reproduce. With the `af499b9` services, the 4d21.2 baseline and the held-out-original record reproduce.
- `phase4d23_ranking --check` and `phase4d23_history --check` reproduce exactly.
- `phase4d23_equivalence --all` (after the held-out run, held-out sets included): 3,309 postings, 0 different from `617653a`.
- The Phase 4D.2.2 records reproduce with their own code (`git archive af499b9`): `phase4d22_qualification`, `phase4d22_ranking` and `phase4d22_history --check`.
- Phase 4D.1 salary, dev and regression (183 cases): identical apart from the posting reader's version string, with 0 false claims remaining. Salary extraction is unchanged.
- Historical evaluations: the same status lines as in Phase 4D.2.2. Results whose original files predate later rules say "CHANGED" or "DIFFERENT" against those originals; their current state is recorded in `results/phase4d23_current/` and reproduced.
- The explanation self-consistency diagnostic (section 8): 300/300, 300/300, 448/448, and 406/420 (DE16 false positives).

**Browser** (headless Chrome over CDP, synthetic data, one fixed time 2026-12-24 17:00 UTC; before = `af499b9` with the same data and steps). Harness: `harness/` in the review folder.
- 5 sizes (desktop 1440, tablet 820, phone 390, small phone 320, 200% zoom) × 4 profiles (a qualifying IT degree; 6 years of IT support and no degree; a Music degree; an IT degree in progress) × before / after = 40 runs and **616 screenshots**.
- **497 checks passed, 0 failed** (369 after, 128 before). They cover:
  - "Completed degree in IT or 1 year of experience." in the requirement and the match row for every profile;
  - the field rule (an IT degree meets "Computer Science or Information Technology"; a Music degree is a gap; never "shows one" for Music);
  - degree and experience with another field (an IT degree is a gap for Accounting);
  - unconfirmed years: "3 years mentioned, not stated as required", never a gap;
  - other people's years; no experience needed; the parenthetical alternative; the hedged substitution;
  - the same kind of work (IT support years count for desktop support);
  - the Phase 4D.2.2 "Education or experience" fix kept;
  - the application preparation row identical to Discover ("Completed bachelor's degree in IT or 3 years of comparable experience." with the profile's outcome);
  - the cards (no overflow, nothing under 11 px), keyboard focus and Enter;
  - no page errors.
- Two desktop runs were repeated after a harness check named the wrong row label ("Education" instead of "Degree"). The page content was right in both, and their earlier log lines were replaced.
- Accessibility and layout audit on every screenshot: **616/616 clean** (no horizontal overflow, unnamed control, unlabelled field, duplicate id or low contrast).
- Network: 0 outside requests, 0 AI requests, 0 provider requests and 0 blocked outbound connections in all 40 runs.
- Before against after (desktop):
  - the 4D.2.2 code showed "Degree in IT or 1 year of experience." (no "completed");
  - a Music degree "meets" a Computer Science or IT requirement, with a separate "different field" row;
  - "At least 3 years (Help Desk 3 years)" for "Join our team with 3+ years …";
  - "SQL 2 years" required for "encouraged to apply";
  - "The posting does not ask for a number of years." rather than "no experience is required" for "Retail experience isn't required".
- Found in review, not fixed: "Degree in it" (section 15).
- Not covered: Safari, real devices and screen readers.

**Privacy** (all 40 outgoing commits, `2a64a9c..HEAD`):
- author and committer are the GitHub noreply address only;
- 0 email addresses, 0 home-folder paths and 0 key-like strings added;
- 0 occurrences of the owner's university address or name;
- no sensitive file in any commit;
- no tracked env, credential, token or database file;
- the real database's sha256 is unchanged.

**Backup:** see the final report (the final bundle is made and restore-tested after the last commit).

## 12. Tests and changed assertions

New tests:
- `test_phase4d23_evaluation.py` (11):
  - the frozen design and records;
  - the generators reproduce the sets;
  - sizes and coverage;
  - no shared 8-word sequence;
  - labels follow the written rules;
  - held-out refusal;
  - raw text only;
  - the 4d21.2 baseline;
  - the frozen dev record;
  - the held-out records as run, misses included;
  - the ranking comparison and the equivalence record.
- `test_phase4d23_qualification.py` (48):
  - R1–R10;
  - M6 and M7;
  - the security-guard area;
  - Strong;
  - the pre-checks are never narrower than the patterns (40,000 generated texts);
  - the memo answers as reading afresh;
  - clause spans are never shared across texts;
  - the AI insight input carries the same rows.
- `test_application_lifecycle.py`: a fixed clock (2026-12-15) for the application-date tests, so they no longer depend on midnight (the Phase 4D.2.2 failure).

Every changed assertion is marked "Phase 4D.2.3 (changed assertion)":
- **Versions 4d21.2 → 4d21.3** (backend and frontend fixtures; `phase3f.test.js`).
- **"encouraged to apply" and "Join our team with 3+ years" are now unconfirmed** (R1), in the 4D.2.1 and 4D.2.2 tests.
- **Reproduction tests** (3C.1, 3E, 3F, 3G ranking, 3G.1, 3G.2, 4D salary labels) pin the Phase 4D.2.2 records by hash. They compare the live results with `phase4d23_current/`, and each difference is named.

Fixtures were regenerated. Their requirement sentences now read "Completed degree in IT or 1 year of experience." where the posting says "completed". No test was skipped or weakened.

## 13. Rollback and deployment safety

**Rollback:** `git revert 1364bfa dbc0fe9 617653a` (newest first: the record pins and insight test, the performance changes and behaviour tests, the rules). Demonstrated in a temporary clone at `3b0038b` (`rollback.log` in the review folder):
- the three reverts apply without conflicts;
- `backend/services` and `frontend/src` are then identical to `af499b9`;
- the backend suite passes (2,492) and so does the frontend suite (589);
- `phase4d22_qualification`, `phase4d22_ranking` and `phase4d22_history --check` reproduce the Phase 4D.2.2 records;
- `phase4d23_qualification --check` reproduces the 4d21.2 baseline and the held-out-original record.

The evaluation design (`80728df`), the frozen records, the benchmark and the documents stay as a record. No schema change is involved, and saved insights are only marked outdated, so nothing in a database needs undoing. The fixed clock of `test_application_lifecycle.py` is part of `617653a`. It can be kept on its own, since it changes no service.

**Deployment:** see section 16. The reader is conservative where it is unsure: unconfirmed years, unresolved statements and unknown fields need confirmation and are never gaps. The held-out errors that remain are confident readings of wordings outside its families.

## 14. Database, privacy and network

- No schema change and no migration. Saved local matches carry the rules version (now 4d21.3), so they are recomputed. Saved AI insights are only marked outdated.
- The real database was not opened; its sha256 is unchanged.
- Synthetic data only, in temporary folders with `JOB_AGENT_TESTING=1`.
- No credentials, resume or `.env` were read.
- No provider, AI, email or job link was contacted.

## 15. Limitations

- **The held-out acceptance failure (section 6).** The reader is rule-based. Phrasings outside its families still produce errors:
  - a dash or slash between the degree and the years;
  - a question in another form;
  - a field attached to "majors who have completed their degree".

  The errors fell sharply against the Phase 4D.2.2 code (invented years 18 → 2, false gaps 41 → 8), but they are not zero.
- **Career-area granularity (ED29-09, EZ12-09).** Different occupations in one broad area (warehouse and logistics planning; pharmacy cashier and medical assistant) count as comparable under the frozen M7.
- **The known-field list.** M6 decides a gap only between two known fields; anything else needs confirmation.
- **Experience in no recognised area** still needs confirmation rather than being decided (conservative).
- **Performance (section 10).**
- **A display defect found in the screenshot review (not fixed: found after the freeze).** "What the posting asks for" shows "Education: Degree in **it** — completed, …" for "A completed degree in IT …".
  - The backend has always stored a posting's majors in lower case (as in 4D.2.2).
  - Before this phase, a level-less "a degree in IT" produced no Education fact. R5 now records one, so the lower case shows, and "IT" reads as the word "it".
  - The either/or sentence and the match row show "IT" correctly.
  - Fix (display only, one line): show majors as the posting wrote them, or keep known abbreviations in capitals.
- **Same-author data** (section 6).

## 16. Recommended safe continuation

No correction was started after the held-out run, and no parser rewrite is proposed. Three bounded options for the owner's decision:

1. **Keep 4d21.3 with the documented limitations (recommended as the base).**
   - It is safer than the 4D.2.2 code on every held-out measure:
     - invented years 18 → 2;
     - preferred made mandatory 9 → 0;
     - false gaps 41 → 8;
     - false experience requirements 42 → 14;
     - unsupported claims 6 → 5;
     - unsupported Strong 1 → 1.
   - Every user-facing view except matching got faster than in 4D.2.2.
   - Rolling back to 4D.2.2 would bring back more errors than it removes.
2. **A small "uncertain means confirmation" step (4D.2.4, rules 4d21.4), measured on a new held-out set.** It covers only the error classes found here, each turned toward "needs confirmation" rather than read more cleverly:
   - years in a qualification clause the reader could not place in a structure become "unconfirmed", never required (QZ068, QZ133; in EZ25 this would remove 14 false experience requirements and 6 false gaps);
   - a field ending in a dash, or a lead phrase ("failing a degree", "in addition"), is never a field;
   - "X majors who have completed their degree" keeps the field on the completed degree (EZ27's 4 claims);
   - M7 counts a different occupation in the same broad area only as "needs confirmation" (ED29-09, EZ12-09). This changes the frozen M7, so it needs the owner's decision.
   - The display fix for majors in lower case ("Degree in it", section 15).

   The same-author limit would remain. An independent check would need someone other than the author to label a small set of anonymised real postings. That is the only way to measure the reader independently.
3. **A performance-only step with identical output (no rules change, proven by the equivalence runner).**
   - Build a job's reading once and share it across matches.
   - Compute the field families and the M7 word stems once per job instead of once per match.
   - Merge the reader's remaining per-clause pattern scans.
   - This should bring the dashboard and matching close to their targets. A reader within 10% of 4D.2.1 is unlikely without removing rules, because 4d21.3 reads more than 4d21.1 does by design (strength, fields, ownership, completed).

Phase 4E should wait for this decision.

## 17. Push status

Not pushed and not merged. The Phase 4D.2, 4D.2.1, 4D.2.2 and 4D.2.3 commits remain local. Waiting for the owner's review.

**Later:** the owner chose option 2 and approved the M7 change. Phase 4D.2.4 (rules 4d21.4) was measured on new held-out sets; see `docs/PHASE4D24_QUALIFICATION_SAFETY.md`.
