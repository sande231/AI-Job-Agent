# Phase 4D.2.3 qualification policy (labels 4d23.1)

Frozen before any reader, matching or display rule of Phase 4D.2.3 changes. The Phase 4D.2.2 policy
(`phase4d22_qualification_policy.md`, labels 4d22.1) and every earlier policy, dataset, label and result stay as they are.
This policy adds to them; where it differs (sections 4 and 5), the difference is stated.

Rules version under evaluation: **4d21.3** (posting reader, experience reader and matching). Ranking policy D4 (3f.1),
its weights and formulas are not changed.

## 1. The failures this phase addresses (exposed, from the 4D.2.2 held-out record)

| # | Category | Exposed examples | Cause (4d21.2) |
|---|---|---|---|
| F1 | Required versus preferred | QX084 "We'd be thrilled if you had four years", QX088 "... will stand out" | years with no cue of a known family are read as **required** by default |
| F2 | Optional / no experience required | QX091 "You don't need any previous experience", QX092 "Experience is not a requirement", QX093 "isn't necessary" | no-experience wording read only from a fixed list of phrases |
| F3 | Other people's and the company's years | QX102 "Supervisors here average nine years of tenure" | ownership read only from framings listed in the experience reader |
| F4 | Parenthetical alternatives | QX033 "an associate degree in Accounting (alternatively, three years ...)" | "alternatively" is a lead word only at the start of a unit |
| F5 | Degree field | EH14 "Degree holders in Accounting or candidates with two years ..." | the field is read only after "degree in"; a plain degree requirement is met by a degree in any field |
| F6 | Degree AND experience | EH22 "A degree in Finance as well as four years ..." | "as well as" is not a conjunction the reader joins on, so the degree is not read |
| F7 | Degree OR equivalent experience | QX016 / EH11 "We accept 5 years ... instead of the B.S. requirement" | an active substitution with "we" as subject falls to the unresolved fallback |
| F8 | Completed versus in progress | (display) "A completed bachelor's degree ... or 1 year" | M1 is applied, but the word "completed" is not in the requirement sentence shown |
| F9 | Experience-only applicants | 13/30 held-out e2e "experience, no degree" | 16 of 17 misses: the applicant's role has the job's own title, but neither side is in a recognised career area, so the years are "in roles whose kind of work is unclear" and need confirmation (3G.2) |
| F10 | Years phrasing | QX053 "three years spent working in childcare" | "spent working in" not read as experience |

## 2. Reading rules (postings)

- **R1 Strength of years.** Years of experience are **required** only with positive evidence: a required or
  qualifications section (heading or list under it); an obligation word in the clause (must, required, requires,
  minimum, at least, need, should have, essential, mandatory); or qualification framing (a clause or list item that
  *is* the requirement: "3+ years of ...", "You have/bring 3 years ..."). Years with a **soft** cue are **preferred**:
  the known preferred families plus soft modality: a hypothetical ("if you have/had/bring", "should you have"), an
  evaluative benefit ("will stand out", "sets you apart", "gives you an edge", "a leg up", "is an advantage"), or an
  affect of the employer ("we'd be thrilled/delighted/happy/excited if", "we'd love"). Years with **neither** are
  **unconfirmed**: shown as needing confirmation with the posting's own words, never required years, never a gap,
  never preferred.
- **R2 Optional.** Experience is optional when a requirement word is negated around the experience noun ("don't need
  any previous experience", "experience is not a requirement", "isn't necessary", "no prior background needed",
  "not expected"). An offer of training alone never waives stated years (4D.2.2 rule kept).
- **R3 Ownership.** Years whose subject is a person or group other than the applicant (supervisors, staff, our nurses,
  the founders, mentors, the team, members) or the organisation (the company, we have been, in business, founded,
  served ... for) are never the applicant's.
- **R4 Parenthetical alternative.** "X (or N years ...)", "X (alternatively, N years ...)", "X (N years ... also
  accepted)" make N years a path of the same requirement as X.
- **R5 Field.** A degree's field is read from: "degree in X", "X degree", "Bachelor/Master of Science in X", "B.S. in X",
  "degree holders in X", "graduates in X", "a major in X", "majoring in X", "concentration in X". Several fields joined by
  "or" / "," are alternatives. "or a related / similar / relevant field (discipline)" opens the field.
- **R6 Degree AND experience.** "as well as", "along with", "in addition to", "combined with", "coupled with",
  "together with", "plus", "and" join the degree and the years cumulatively unless an alternative structure says
  otherwise (nested A AND (B OR C) kept).
- **R7 Degree OR experience.** Active substitution with any subject ("we accept/consider/take N years ... instead of /
  in place of / in lieu of the degree (requirement)") is an alternative. "or equivalent experience" stays an
  alternative whose experience side this app never decides (needs information).
- **R8 Completed.** "completed", "finished", "earned", "conferred", "must hold/have graduated" mark a completed degree.
- **R9 Years phrasing.** "N years spent (working) in/on/as ...", "N years working in ...", "N years in the field".
- **R10 Fallback.** A statement whose relation is not read stays **needs confirmation** with the posting's text; it is
  never met, never a gap, and gives no required years (4D.2.2 rule kept).

## 3. Applicant rules (matching)

- **M6 Field (changed from 4D.2.2 for plain degree requirements).** For a degree whose field the posting names
  (a degree path or a plain degree requirement):
  - no field shown in the applicant's degree -> needs information;
  - the same field (exact, word containment, known abbreviation) -> met;
  - a related field (same field family, or the same distinctive word stem) -> met if the posting accepts related fields,
    else needs information;
  - another field -> **not met** (the posting names the field). When the posting accepts related fields and the app
    cannot judge the relation (either field outside its field families) it shows needs information; the label stays
    not met, so this counts as a conservative miss, never as a claim or a gap.
  A degree from an unrelated discipline never satisfies an explicitly required field. (4D.2.2: a plain degree
  requirement was met by any field, with a separate "different field" note.)
- **M7 Comparable experience (experience-only applicants).** A role counts as verified experience for years when it is
  in the same career area as the years (3G.2, unchanged), **or**, when either side has no recognised career area, the
  role's title names the same occupation as the job title (level words such as senior, lead, II ignored) or names the
  kind of work the years name ("Technical Writer" for "technical writing experience"). A role in a different
  recognised area is never verified (transferable or related, as before). Unrelated experience is never verified.
- **M1-M5** of 4D.2.2 are kept (degree in progress, unresolved never a gap, Strong needs resolved alternatives,
  preferred alternative never a gap, one explanation).
- **Display.** The requirement sentence says "completed" when the posting requires a completed degree
  ("Completed bachelor's degree in IT or 1 year of experience."). Discover, job details, Applications, application
  preparation and the AI insight inputs show the same qualification sentence and outcome.

## 4. Labels

Postings (as 4d22.1, plus):
- `required_years`: unconditional required years (None if none); `preferred_years`; `optional`;
- `unconfirmed_years`: years the posting states without requirement or preference evidence (R1), expected to be shown as
  needing confirmation (None if none);
- `fields`: the field(s) the degree must be in, lowercase (None when no field or not assessed);
- `completed`: True when the posting requires a completed degree;
- `structure`, `paths`, `clear`, `conditional`, `targeted` as 4d22.1.

Applicants (end to end; raw posting text through the reader and matching; nothing pre-parsed):
- outcome met / not_met / needs_information, and the path for met, from the facts of the synthetic applicant by the
  rules M1-M7 (labels are computed by the set maker from the structure label and the applicant facts, never from the
  app's output);
- 14 applicant kinds per posting: the ten of 4D.2.1/4D.2.2 plus `experience_same_kind` (the role names the kind of
  work, not the job title), `experience_unrelated` (a long role in an unrelated occupation, exact dates),
  `related_field` (a completed degree in a related field of the same family), `field_not_shown` (a completed degree
  with no field).
- `completed_shown`: True when the posting requires a completed degree (the shown requirement must say "completed").

## 5. Sets

- **Development** (`qualification_phase4d23_dev.json`, `qualification_phase4d23_e2e_dev.json`): new postings for every
  category F1-F10 and the 4D.2.2 structures, new applicants. Used while writing the rules.
- **Regression (development use)**: every earlier qualification set, read from its own file and never changed:
  4D.2.2 dev, regression, 4D.2.1 dev, the exposed 4D.2.1 held-out set, **the exposed 4D.2.2 held-out postings and
  end-to-end sets** (labels 4d22.1, scored with the 4d22.1 rules for comparability, and reported apart).
- **Fresh held-out** (`qualification_phase4d23_heldout.json`, `qualification_phase4d23_e2e_heldout.json`): written by a
  separate generator (`make_qualification_phase4d23_heldout.py`) before any rule changes, in sentence frames and
  vocabulary the development sets do not use (a test checks no shared 8-word sequence with any earlier or development
  posting). At least 120 postings with at least 60 clear alternatives; at least 30 end-to-end structures x 14 applicants.
  Read only by `--heldout-once` and, after it, `--heldout-original`.

## 6. Protocol

1. This policy, the sets, the runner and the baseline of the 4d21.2 code are committed before any rule changes.
2. Rules change; development and regression sets may be read freely.
3. The implementation is frozen (a commit recording the development results) before the held-out run.
4. The held-out sets are run **once** with the frozen code, then once with the 4d21.2 code. No rule changes after.
5. If any acceptance target fails: documented, work stops, a safe continuation is recommended; no automatic correction.

Independent validation: not possible in this project (one author wrote the policy, labels, generators and rules; no
second labeller, no real postings may be used). Disclosed in the report.

## 7. Measures and acceptance targets (held-out; also reported on dev and regression)

| | Target |
|---|---|
| T1 Clear alternative accuracy (structure, paths, years) | >= 0.95 |
| T2 Required-years precision | >= 0.98 |
| T3 Required-years recall | >= 0.95 |
| T4 Invented mandatory years (required years where the label has none) | 0 |
| T5 Preferred years treated as mandatory | 0 |
| T6 Unsupported qualification claims (e2e: shown met, label not met or needs information) | 0 |
| T7 False qualification gaps (e2e: shown not met, label met or needs information) | 0 |
| T8 Unsupported Strong alignment (e2e: Strong, label not met or needs information) | 0 |
| T9 No individual ranking nDCG@10 decline above 0.100 (all ranking sets, D4 unchanged) | 0 |

Reported separately (no target): coverage (share of applicants whose label is met or not met that get a decided
outcome), uncertainty rate (share shown needs information; share of postings with unconfirmed or unresolved
statements), field accuracy, completed recall and display, optional recall, preferred recall, decision accuracy by
applicant kind, explanation consistency (frozen 4D.2.2 definition and the label-free diagnostic).
Accuracy is never obtained by marking everything unknown: coverage is reported next to every accuracy.
