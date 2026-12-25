# Phase 4D.2.4 qualification policy (labels 4d24.1)

Frozen before any reader, matching, career-area or display rule of Phase 4D.2.4 changes. Every earlier policy, dataset,
label and result stays as it is (`phase4d23_qualification_policy.md`, labels 4d23.1, and everything before it). This
policy adds to them; where it differs (sections 3 and 4), the difference is stated, and the owner approved it.

Rules version under evaluation: **4d21.4** (posting reader, experience reader and matching), career areas **3g.4**.
Ranking policy D4 (3f.1), its weights and formulas are not changed.

## 1. The failures this phase addresses (exposed, from the 4D.2.3 held-out record and the 4D.2.2 e2e dev set)

| # | Category | Exposed examples | Cause (4d21.3) |
|---|---|---|---|
| G1 | Field punctuation and lead phrases | QZ009-QZ012, QZ041-QZ044, QZ065 "a bachelor's degree in Dietetics - or ...", "failing a degree" | a dash after the field is kept in the field; a lead phrase is read as a field |
| G2 | Conditional question | QZ068 / EZ25 "Not degreed? Then four years of ..." | the question is not read as the condition "without a degree", so the years become required |
| G3 | Slash between a degree and years | QZ133 "Bachelor's degree / five years of experience." | the slash is not read as an unclear relation, so the years become required |
| G4 | Nested with an equivalent | QZ126, QZ128 / EZ28 "Three years ... plus a degree in Logistics or comparable experience." | the second path is not years, so the whole statement stays unclear and the required years are lost |
| G5 | Waiver | QZ069 "The degree requirement is waived for anyone with five years of ..." | a waiver is not read as an alternative path |
| G6 | Equivalent combination | QZ073 "an equivalent mix of training and experience" | only the word "combination" is read as the combined path |
| G7 | "Graduates of a X program" | QZ067 "Graduates of a Library Science master's program" | the field and level of a program are not read |
| G8 | Interrupting phrases | QZ118 ", in addition," / QZ125 "Degree in Kinesiology, as well as two years ..." | "in addition" read as a field; years after "as well as" not joined to the degree |
| G9 | "X majors who have completed their degree" | QZ137 / EZ27 (4 unsupported claims) | the field of "X majors" is not attached to a completed degree, so a degree in any field is shown as met |
| G10 | Same broad area, different occupation | EZ12-09 Pharmacy Cashier for Medical Assistant (1 claim, 1 Strong); ED29-09 Warehouse Clerk for Logistics Planner | M7 (4d21.3) verifies any role in the job's career area, however different the occupation |
| G11 | Volunteer and transferable roles | EZ03-09, EZ08-09 | a volunteer role is ignored altogether, so years it might cover become a gap |
| G12 | Display | "Education: Degree in it — completed" | majors are stored in lower case and shown as stored |

## 2. Reading rules (postings; 4D.2.3 rules R1-R10 kept)

- **R11 Field phrases.** A degree's field is also read from: "X majors" (also "X majors who have completed their degree",
  which is a completed degree in X), "graduates of a/an X (bachelor's / master's / associate) program(me)" (the level
  when named), "applicants/candidates holding / with / who hold a degree in X", "holders of an X degree", "a degree from
  an X program". A field never ends in punctuation or a dash, and is never a lead or linking phrase ("failing a degree",
  "in addition", "also", "otherwise", "either").
- **R12 Conditional question.** "Not degreed?", "No degree?", "Don't have a degree?", "Without a degree?" followed by
  years make those years a path of an alternative with any degree (conditional), never required years.
- **R13 Slash.** "Degree / N years" (a slash between a degree and years) is an unclear relation: needs confirmation,
  the posting's words kept, no required years.
- **R14 Waiver.** "The (bachelor's) degree requirement is waived / can be waived for (applicants / anyone / candidates)
  with N years of ..." is an alternative: the degree, or N years. "... with sufficient / significant / relevant
  experience" is an alternative whose experience side this app never decides (equivalent experience).
- **R15 Equivalent combination.** "an equivalent combination / mix / blend of education (training, schooling) and
  experience (work)" is the combined path (experience: combination); this app never decides it. Next to a degree it is
  the degree's alternative; next to years it is the years' alternative (the years are then not mandatory).
- **R16 Nested with an equivalent.** "N years ... plus/and a degree (in X) or comparable / equivalent experience" is
  nested: N required years, plus the degree or equivalent experience.
- **R17 Uncertainty never makes years mandatory.** Years in a sentence that also names a degree and an alternative or
  condition cue (or, /, otherwise, instead, waived, in lieu, substitute, equivalent, combination, without, if not,
  failing, not degreed) are never required years unless the sentence is read completely as cumulative or nested.
  When the relation is not read, the statement needs confirmation with the posting's words (R10).

## 3. Applicant rules (matching)

- **M7 Comparable experience (CHANGED; approved by the owner for Phase 4D.2.4).** Being in the same broad career area
  is not enough to make a role comparable professional experience. A role counts as **verified** experience for years
  only with evidence about the occupation or the work:
  - (a) the years are general professional experience (unchanged: every role counts);
  - (b) the role's title names the job's occupation (level words ignored) or the kind of work the years name (4d21.3,
    now applied whatever the career areas);
  - (c) the role's own responsibility lines describe the kind of work the years name (every distinctive word of that
    kind of work is in them), and the role is not in a different recognised area;
  - (d) the role and the job are the same occupation within their career area (a general list of occupations per broad
    area: a pharmacy cashier and a medical assistant are different occupations in healthcare; a warehouse clerk and a
    logistics planner in operations), or the area is itself one occupation (software engineering and its
    specialisations, data analysis, data engineering, data science, machine learning, cloud, DevOps, cybersecurity).

  A role in the same broad area that is a different occupation, a role in a neighbouring area (IT support for a
  cybersecurity job), a volunteer role in the same work, and a role in another area that used the posting's skills
  are **related (potentially transferable) experience**: shown as **"Related experience — needs confirmation."**, never
  verified years, and never a gap by themselves (a gap only when even counting them the years are not reached).
  A security guard is never cybersecurity experience (3g.3, kept). Unrelated work is never verified.
- **M8 Field safety.** A degree in another known field never meets a field the posting names (M6 kept). When a degree
  requirement names a discipline this app cannot read or judge, the degree requirement needs confirmation for an
  applicant with a degree of the right level: never met by the level alone, never a gap.
- **M9 Strong.** Strong alignment needs every mandatory requirement resolved: no unresolved experience requirement
  (related, transferable or unclear years) and no degree requirement or alternative needing confirmation (4d21.3 kept).
- **M1-M6** of 4D.2.2/4D.2.3 are kept (degree in progress, unresolved never a gap, Strong needs resolved alternatives,
  preferred alternative never a gap, one explanation, the field rule).
- **Display.** D1: "Related experience — needs confirmation." for related experience (M7). D2: a field is shown as the
  posting writes it or in title case, with common abbreviations in capitals (IT, CS, HR, HVAC, GIS, UX ...), never
  as a lower-case word ("Degree in IT", never "Degree in it"). D3: Discover cards, job details, Applications,
  application preparation and the AI insight inputs show the same qualification sentence and outcome, once.

## 4. Labels

Postings: as 4d23.1 (structure, paths, clear, conditional, required/preferred/unconfirmed years, optional, fields,
completed, targeted).

Applicants (end to end; raw posting text through the reader and matching; nothing pre-parsed). Labels are computed by
the set maker from the structure label and the synthetic applicant's facts, never from the app's output:
- experience facts: `verified_months` (roles that are comparable by M7 (a)-(d), as the set author writes them: the
  job's own occupation, a role named for the kind of work, a role whose duties describe the kind of work),
  `related_months` (related experience by M7: a different occupation in the same field, a role in another area that
  used the posting's skills), `complete` (every role has exact dates), `thin`;
- a years option is **met** when verified months reach the years; **needs information** when verified plus related
  months reach them, or the record is incomplete or thin; otherwise **not met**. (4d23.1 labelled every
  "transferable" applicant needs information whatever the years; 4d24.1 labels it not met when even its related
  months fall short.)
- a degree option: M1 and M6 as 4d23.1;
- 18 applicant kinds per posting: the 14 of 4d23.1 plus `same_area_other_occupation` (six years in a different
  occupation of the same field, exact dates, high school), `comparable_duties` (six years in a role with a neutral
  title whose duty line describes the kind of work, high school), `student_with_experience` (a degree in progress and
  six years in the job's own occupation), `changer_new_degree` (a completed degree in the posting's field and six years
  in an unrelated occupation);
- `category` per applicant: **student** (degree_in_progress, student_with_experience), **recent_graduate**
  (degree_no_experience, different_discipline, related_field, field_not_shown), **experienced** (experience_no_degree,
  both, experience_same_kind, comparable_duties, incomplete_employment), **career_changer** (transferable,
  experience_unrelated, same_area_other_occupation, insufficient_duration, changer_new_degree), **incomplete_profile**
  (neither_complete, incomplete_education);
- `related_shown`: True when the label is needs information because of related experience only (the shown outcome
  should say "Related experience — needs confirmation.");
- `completed_shown` as 4d23.1.

## 5. Sets

- **Development** (`qualification_phase4d24_dev.json`, `qualification_phase4d24_e2e_dev.json`): new postings for G1-G12
  and every earlier failure category, re-phrased (every earlier failure is a regression case), and new applicants of
  the 18 kinds. Used while writing the rules.
- **Regression (development use)**: every earlier qualification set, read from its own file and never changed, with
  the labels it was frozen with: 4D.2.3 dev and e2e dev, 4D.2.2 dev, regression and e2e dev, 4D.2.1 dev, and the
  exposed held-out sets of 4D.2.1, 4D.2.2 and **4D.2.3** (reported apart; never fresh validation).
- **Fresh held-out** (`qualification_phase4d24_heldout.json`, `qualification_phase4d24_e2e_heldout.json`): written by a
  separate generator (`make_qualification_phase4d24_heldout.py`) before any rule changes, in sentence frames, industries,
  occupations, degree fields and vocabulary the earlier and development sets do not use (a test checks no shared 8-word
  sequence with any other qualification posting). At least 130 postings with at least 60 clear alternatives; at least
  32 end-to-end structures x 18 applicants covering students, experienced applicants and career changers. Read only by
  `--heldout-once` and, after it, `--heldout-original`.

## 6. Protocol

1. This policy, the sets, the runner and the baseline of the 4d21.3 code are committed before any rule changes.
2. Rules change; development and regression sets may be read freely.
3. The implementation is frozen (a commit recording the development results) before the held-out run.
4. The held-out sets are run **once** with the frozen code, then once with the 4d21.3 code. No rule changes after.
5. If any acceptance target fails: documented honestly, whether it blocks release is assessed, a containment strategy
   is proposed; no automatic correction and no new correction phase.

Independent validation: not possible in this project (one author wrote the policy, labels, generators and rules; no
second labeller; no real postings may be used). Every result is a synthetic evaluation, not real-world validation.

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

Reported separately (no target): overall decision accuracy; accuracy by applicant category and by kind; coverage
(share of applicants whose label is met or not met that get a decided outcome); uncertainty rate (share shown needs
information; share of postings with unconfirmed or unresolved statements); missed qualification gaps (label not met,
shown otherwise); false experience requirements; field accuracy; completed recall and display; related experience
shown; explanation consistency; ranking changes. Accuracy is never obtained by marking everything unknown: coverage
and missed gaps are reported next to every accuracy.
