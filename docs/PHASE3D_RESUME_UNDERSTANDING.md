# Phase 3D: resume understanding

Phase 3D reads a saved resume more carefully than the old extractors did.
It finds the sections, the records inside them (roles, projects, degrees,
certifications), their dates as written, and for each skill the exact
lines that support it. Everything runs locally, on the text already
stored. Nothing is sent to an AI provider, and no OCR or outside
document service is used.

- Reading code: `backend/services/resume_understanding.py` (rules version
  `3d.4`) and `backend/services/resume_dates.py`.
- PDF text: `backend/services/resume_parser.py`.
- The derived view built on top of the reading:
  [PHASE3D_CANDIDATE_EVIDENCE.md](PHASE3D_CANDIDATE_EVIDENCE.md).
- Measurements: [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md).

The labels and the rules have the same author (one session), so the
measurements show how closely the rules follow the label guide on
synthetic resumes. They are not an independent evaluation and not
real-world accuracy.

## 1. Audit of the pipeline before Phase 3D

The old extractors were measured on the new 3D dataset before any 3D rule
was written (`evaluation/results/phase3d_baseline_{dev,heldout}.json`,
reader `baseline` in `evaluation/phase3d.py`).

| Part (before 3D) | What it did | Measured gap (dev / held-out) |
|---|---|---|
| `resume_parser.extract_text_from_pdf` | pypdf `extract_text()` per page | Two-column pages interleaved left and right; page headers and footers repeated on every page; no layout information |
| Sections | None: every extractor scanned the whole text with keywords | 0 of 82 / 0 of 48 sections |
| `experience_extractor` | Lines containing role or date words | Roles: 26 found, 28 wrong lines, 13 missed (F1 0.559) / F1 0.594. Degrees, projects and skills lines were returned as experience. No dates, kinds or part-time |
| `project_extractor` | Lines containing project words | F1 0.32 / 0.60. No category, team or the candidate's own part |
| `profile_extractor` (education) | The first line that looks like a degree | One degree only: F1 0.50 / 0.571. No level, status or graduation date |
| Certifications | Not extracted | 0 of 12 / 0 of 10 |
| `skill_catalog.detect_skills` | Catalog names anywhere in the text | F1 0.978 / 0.977. Interests, plans, negations ("no experience with Go") and teammates' tools were all credited; no quotes, no location |
| Dates and durations | None | 0 of 100 / 0 of 60 duration checks |
| Keyword stuffing | A repeated skill counted once (since 3C.1); nothing else | 0 of 20 stuffing checks |
| Scanned or empty PDF | A generic "no text found" message | Outcome correct (9 of 9 PDFs); no explanation and no way forward |

## 2. Section detection

- **Headings.** A line is a heading when it is short and matches a known
  heading in any case, spacing or punctuation:
  - "EXPERIENCE", "Work History", "Professional Experience";
  - "E X P E R I E N C E", "Experience:", "— Projects —";
  - "Relevant Coursework", "Technical Skills", "Certifications & Licenses";
  - "Hackathons", "Volunteer Work", "Leadership & Activities", "Honors and
    Awards", "Languages", "Interests", "Publications", "Research",
    "Teaching".

  21 section kinds in all (`SECTION_LABELS`).
- **Inline headings.** "Skills: Python, SQL" counts as a heading only
  when the resume is written in that style and no standalone heading is
  open. Otherwise a line such as "Languages: English" inside an open
  section would close it.
- **Unknown sections** keep their own heading ("Other section") and their
  text. **Text before the first heading** is kept as unlabelled text.
  Nothing is dropped.
- **Contact lines** (email, phone, links) never become records.
- **Missing headings.** When a resume has no headings, sections cannot be
  named. The records and skills are still read from the whole text. This
  is the one remaining gap in the measurements (5 dev and 3 held-out
  sections, all in the "missing headings" PDFs).

### PDFs

- **Repeated headers and footers.** Top and bottom lines repeated on
  several pages are removed after the first page (`_remove_repeated`), so a
  repeated "Name — Page 2" line does not become a record.
- **Two columns.** A page whose lines fall clearly into two separated
  x-ranges is read column by column, and wrapped lines are joined
  (`_column_lines`, `_join_wrapped`). Other pages are read as before.
- **Multiple pages.** Pages are joined in order, and a record can
  continue across a page break.
- **Empty, image-only or corrupted files.** The upload says no text could
  be read. It explains that scanned pages cannot be read here because no
  text recognition is used, and points to entering the details by hand in
  Profile & Resume. The profile is not changed.

## 3. Structured records

Every record keeps its own line(s) from the resume and the section it was
found in. Nothing is invented: a field that is not written stays empty.

| Record | Fields |
|---|---|
| Experience | title, organization, location if written, dates as written, kind, part-time, section |
| Project | title (how it was found: after a separator or a connector word), category (academic, personal, hackathon, research software, open-source contribution, or just "project"), team ("team of 5", "our team"), the candidate's own part, own technologies |
| Education | institution, degree as written, level, major, status (completed, in progress, not completed, or not stated; "expected" is in progress), end date, GPA if written, coursework kept apart |
| Certification | name, issuer, status (earned, expired, in progress, course, exam preparation, planned), dates |
| Others | languages as written (no level is invented), awards, leadership, volunteer, hackathons and publications kept with their section |

## 4. Experience kinds

`EXPERIENCE_KIND_LABELS`: job, internship, contract, freelance, research,
teaching, volunteer, training (not work), not clear.

- **The role's own words decide.** "Intern" or a section named
  "Internships" means an internship: it is never counted as full-time
  professional work. A "Volunteer Tutor" is volunteer work, not teaching
  (rules 3d.3).
- **Projects are not employment.** A class project, capstone or hackathon
  is a project even when it names a company as the client.
- **Coursework is not experience.** "Relevant coursework: Databases" is
  studied, not used at work.
- **Part-time** is kept as written. It is never converted into full-time
  months.
- **AI suggestions are not facts.** Nothing an AI wrote earlier becomes
  evidence; the reading uses the resume text and the profile only.

## 5. Skill evidence

For each catalog skill the reading keeps every mention, each with:
- the exact quote, with character offsets into the stored text (the
  evaluation checks that each quote is byte-for-byte present);
- the section and the record it belongs to;
- its kind (`EVIDENCE_KIND_LABELS`): listed in your skills, only in a
  keyword list, used in a project, supported by work experience, used in
  an internship / research / teaching / volunteer work, studied in a
  course, named in an earned certification, mentioned in your summary.

**Mentioned but not counted** (`REASON_LABELS`):
- mentioned as an interest;
- mentioned as currently learning;
- mentioned as not yet used ("no experience with Go");
- used by a team or colleagues, with the candidate's own use not stated
  ("Teammates handled the Unity front end");
- mentioned as a plan ("preparing for the AWS exam");
- own use not clear;
- only in an expired certification.

These are shown to the user, never hidden. They give no credit.

**What is never produced:** proficiency levels (expert, advanced,
senior), percentages, ratings, confidence scores, or years of experience
per skill. A skill's time is one of:
- **stated:** the candidate's own figure ("3 years of Python"), shown as
  written and marked as self-reported;
- **role:** the length of the roles that mention it, with the warning
  that this is "how long those roles lasted, not proof of continuous use";
- **unknown:** "Not stated".

## 6. Keyword stuffing (C9 and the stuffing cases)

The investigation into C9, the keyword-stuffed marketing resume, is in
[PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md) §5. The reading keeps five
neutral signals:
- the same skill repeated many times;
- repeated lines;
- a keyword-only section ("Keywords", "Key terms");
- sentences copied from job postings ("Requirements:", "… is a plus");
- duplicate sections.

The consequences:
- **Repetition counts once.** A skill written 20 times gives one credit
  (`test_twenty_repetitions_give_one_credit_and_a_neutral_note`).
- **Keyword lists are kept separate.** A skill found only in a keyword
  list is "Only in a keyword list". It is not "listed in your skills" and
  not demonstrated. The same skill used in a real project still counts.
- **Copied requirement text gives no credit.**
- **Neutral wording.** The note says, for example, "Appears 20 times in
  the resume; counted once." Nothing calls the candidate dishonest, and
  a long skill list on its own is not flagged.

## 7. Dates and durations

`resume_dates.py` reads dates as written ("Jan 2024 – Present",
"06/2023 – 08/2023", "2019 – 2022", "Summer 2025", "Expected May 2027",
"Since March 2024", "03.2017 – 12.2020") and keeps their precision.

- **The original wording is always kept and shown.**
- **Precision.** A date is a month, a year, a season, "present", or
  nothing.
  - A year never gets a month, and a season never gets months.
  - "2023" stays "2023"; months are never invented.
- **"Present"** ends in the reference month. The reference month can be
  injected, so tests and evaluations do not depend on today's date.
- **Durations** count inclusive calendar months (Jan–Dec 2024 is 12).
  - The count is exact only when both ends are months (or present).
  - Otherwise it is a range ("Between 1 year 1 month and 2 years 11 months") or unknown,
    never a guessed number.
- **Totals** are kept separately for professional work, internships,
  research, teaching and all work.
  - Each total is the union of exact months, so overlapping jobs are not
    counted twice.
  - Roles with uncertain dates are counted and named, never added in.
- **Flags:** overlapping roles, missing dates, an end before its start,
  and a "completed" item with a future date. Flags are shown with the
  record; they are never accusations.

## 8. Projects

The candidate's own part is kept apart from the team's:
- "I built" counts as the candidate's own work;
- "our team built" counts as team context;
- "I assisted with" is kept as written.

The project's own technologies come from its lines only. A project whose
title is unclear (found only through a connector word, or no title at
all) is offered as a plain line for the user to edit, not as a guessed
structured record.

## 9. Education

- "Expected May 2027" means in progress. It is never shown as completed.
- Coursework, a minor or "some college coursework toward a B.A." is not a
  degree.
- The level is read from the degree's own words (high school, associate,
  bachelor's, master's, doctorate, diploma, certificate, or other
  qualification). A degree from another system ("Licence en Informatique") keeps
  its own name and field, accented letters included, and is not mapped
  to a US equivalent. Only some foreign degree names are recognised (see
  [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md) §8).
- No field about citizenship, immigration status or work authorization
  exists, and nothing is inferred from a school's country, a name,
  languages or locations (`test_education_gives_no_citizenship_or_work_authorization_fields`).

## 10. Certifications

Each certification gets one status: earned, expired, in progress,
training course, preparing for the exam, or planned. Only **earned** certifications
are saved at first upload or can be added from the evidence view. An
expired certification gives no skill credit. A planned exam is a plan.
Certifications are not checked with any issuer.

## 11. Rules versions

| Version | When | Change |
|---|---|---|
| 3d.1 | First held-out run | As measured on the dev split only |
| 3d.2 | After the first held-out run | General fixes, listed in [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md) §3 |
| 3d.3 | After the browser review | "Volunteer" in a role's own title takes precedence ("Volunteer Tutor" was read as teaching). Dev and held-out results unchanged |
| 3d.4 | While writing the docs | Accented letters allowed in a field of study ("Mathématiques" was dropped). Dev and held-out results unchanged |

The version appears in the evidence view and in every results file.
