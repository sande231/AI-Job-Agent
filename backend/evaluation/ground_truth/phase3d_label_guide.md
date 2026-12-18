# Phase 3D label guide (resume understanding and candidate evidence)

Written before any Phase 3D code. The dev and held-out labels follow these
rules. The same author writes the labels and the rules, so this is **not**
an independent evaluation; the guide only keeps the labels consistent.

Reference date for every case: **2026-12-01** (an injectable "today").
"Present", "Current" and "Now" end in the reference month.

## Sections

Every heading line gets one kind:
- `summary`: Summary, Professional Summary, Profile, About Me
- `objective`: Objective, Career Objective
- `education`: Education, Academic Qualifications, Academic Background
- `coursework`: Relevant Coursework, Coursework, Coursework & Training
- `experience`: Experience, Work Experience, Professional Experience,
  Employment, Employment History, Work History
- `teaching`: Teaching, Teaching Experience
- `internships`: Internships, Internship Experience
- `projects`: Projects, Personal Projects, Academic Projects, Selected
  Projects, Technical Projects
- `research`: Research, Research Experience
- `publications`: Publications
- `certifications`: Certifications, Licenses & Certifications,
  Certificates
- `skills`: Skills, Technical Skills, Core Skills, Tools, Technologies
- `keywords`: Keywords, Key Terms, ATS Keywords
- `hackathons`: Hackathons
- `volunteer`: Volunteer Experience, Volunteering, Community Service
- `leadership`: Leadership, Leadership & Activities, Activities
- `awards`: Awards, Honors, Honors & Awards
- `languages`: Languages
- `interests`: Interests
- `additional`: Additional Information, Other
- `unknown`: a heading-like line of no known kind

The first line (the name) is the header, not a section. Text before the
first heading with no heading is "unlabelled" and must stay visible.

## Experience records

`kind` comes from the record itself, then from its section:
- `internship`: the title or section says intern / internship / co-op.
- `research`: research assistant, research fellow, graduate researcher,
  lab member, or a record in a Research section.
- `teaching`: teaching assistant, tutor, grader, instructor.
- `contract`: "contract", "contractor".
- `freelance`: "freelance", "self-employed", "independent consultant".
- `volunteer`: a Volunteer section, or "volunteer" in the title.
- `training`: a bootcamp or course listed as if it were a job
  ("Bootcamp Student"). Not work; not in any total.
- `employment`: any other paid-looking job title in Experience.
- `unknown`: not decidable.

Part-time is noted (`part_time: true`) but never converted.

## Dates

- `start` / `end` are `YYYY-MM` for month precision, `YYYY` for year
  precision, `YYYY-summer|fall|spring|winter` for seasons, `present` for
  ongoing, null if missing.
- Year-only dates never get a month. Seasons never get months.

## Durations (months)

- Inclusive calendar months: Jan 2024 - Dec 2024 is 12.
- `present` ends in the reference month (2026-12).
- Per record: `months` when both ends have month precision (or present);
  otherwise a `range` [min, max]: years A - B gives
  [(B-A-1)*12 + 2, (B-A+1)*12]; one year A - A gives [1, 12]; a season
  gives [1, 4]; "2021 - Present" gives [months from Dec 2021, months from
  Jan 2021]; a missing end gives no duration.
- Category totals count only records with an exact duration: the
  **union** of their months (no double counting), as `exact_months`, plus
  `uncertain_records`, the number of records in the category whose
  duration is a range or unknown. Nothing uncertain is added to a total.
- Categories: `professional` = employment + contract + freelance;
  `internship`; `research`; `teaching`; `total_work` = union of all of
  these. Volunteer work and projects are not in these totals.

## Skills

For each catalog skill the resume mentions, the evidence kinds the
candidate has (a skill can have several):
- `listed`: named in a skills/technologies section.
- `keyword_list`: named only in a Keywords section (kept, but separate).
- `project`: used by the candidate in a project.
- `employment`, `internship`, `research`, `teaching`, `volunteer`: used by
  the candidate in that kind of record. Contract and freelance records give
  `employment`.
- `coursework`: a course named in coursework or education
  ("Introduction to Machine Learning" supports Machine Learning), or a
  completed training course (a certification entry with status `course`).
- `certification`: an earned (not expired) certification names it.
- `summary`: only claimed in the summary/objective.

Not credited (listed under `not_credited` with the reason):
- `interest`: "interested in", "would like to learn".
- `learning`: "currently learning", "learning".
- `negated`: "no experience with", "not ... yet".
- `team_context`: "worked with a team that used X", "the team used X",
  unless the candidate's own use is stated.
- `planned`: "preparing for", "plan to", "studying for".
- `ambiguous`: the skill appears in the candidate's record but their own
  use is unclear ("wrote tests for a React app").
- A skill only in an in-progress, planned or expired certification gets
  no `certification` kind.

A repeated skill counts once per kind.

## Projects

Every project record: `title` (as written), `category` (academic /
personal / hackathon / research / open_source / unknown - from its section or
its own words: "course", "capstone", "class" mean academic; hackathon
names mean hackathon; "personal" or "independent" mean personal; a
plain Projects section alone gives unknown), `team` (individual / team /
unknown), and the technologies the candidate used. Technologies listed on
the project's own line count as used; technologies only the team or
teammates used do not.

## Education

Each record: `institution`, `level` (high_school, associate, bachelor,
master, doctorate, diploma, certificate, other; the level the text itself
names - "Bachelor of Technology" is bachelor, "High School Diploma" and
"GED" are high_school, "Diplom" and "Diploma in ..." are diploma, a
foreign name such as Abitur or Licence is other), `major` (as written, null
if none), `status` (completed / in_progress / incomplete / unknown),
`end` (graduation or expected graduation, same date format), `gpa` only
when written. "Expected" means in_progress when the date is after the
reference date. A foreign qualification keeps its own name and level
`diploma` or `other`; it is never converted. "Coursework toward" a degree
is `incomplete`. Coursework alone is not a degree.

## Certifications

Each: `name` and `status`: earned / expired / in_progress / course /
exam_prep / planned. "Completed an AWS course" is `course`; "Preparing
for" is `exam_prep`; "Expected" or "in progress" is `in_progress`;
"Planned" or "plan to" is `planned`; an expiry date before the reference
date is `expired`.

## Flags

Resume-level flags: `overlap` (two work records share a month), `missing_dates` (a work record
without dates), `invalid_range` (end before start),
`future_completed` (an end date after the reference date on a record not
marked current or expected).

Keyword stuffing labels: `repeated_skills` (a skill written more than once
in one skills section, aliases included), `repeated_lines` (an identical
bullet or line repeated), `duplicate_sections` (two sections of the same
kind with the same heading), `keyword_section` (a Keywords section exists)
and `copied_requirements` (a summary that reads like a job posting's
requirements; its skills get no `summary` kind and it creates no
education or experience record).

Names that are not in the catalog but are listed in a skills section are
`unrecognized_listed`: they must stay visible, never dropped or guessed.
