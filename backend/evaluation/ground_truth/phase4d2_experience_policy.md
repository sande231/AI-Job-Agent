# Phase 4D.2 experience attribution policy and labelling guide (labels 4d2.1)

Written and committed **before** any experience rule is changed. The
labels, the acceptance criteria and the runner
(`evaluation/phase4d2_experience.py`) are frozen with this file. The
reader is tuned on the dev set only. The held-out set is run **once**,
after the reader is frozen.

## 1. The question

What level, and how many years of experience, does the posting ask of **the
person applying for this opening**? Words about anyone else, or about the
company, are not evidence about the opening.

## 2. Level taxonomy (`experience.level`)

| Value | Meaning | Matching level (unchanged scale, `LEVEL_WORDS`) |
|---|---|---|
| `intern` | internship, co-op, student position, graduate or research assistantship held by a student | 0 |
| `apprentice` | apprenticeship | 0 |
| `new_grad` | new-graduate role or graduate programme ("Graduate Analyst Programme", "New Grad") | 1 |
| `entry` | entry level: "Entry-Level", "Associate ...", "... I", "no experience required" stated as the level | 1 |
| `junior` | "Junior" / "Jr." | 1 |
| `mid` | "Mid-Level", "... II" | 2 |
| `senior` | "Senior" / "Sr." / "... III" | 3 |
| `staff` | staff or principal engineer and similar ("Staff Engineer", "Principal Analyst", "Architect") | 4 |
| `lead` | "Lead ...", "Team Lead", "Tech Lead" | 4 |
| `manager` | a people-management role: "Engineering Manager", "Accounting Manager", "Manager of ..." | 5 |
| `director` | director and executive: "Director", "Head of", "VP", "Chief ...", "Executive Director" | 5 |
| `null` | not stated, or no clear evidence | none |

Phase 4D.1 used four values (`new_grad`, `entry`, `junior`, `senior`). Every
new value maps to a matching level the engine already had for job titles
(`services/job_matching.py`, `_TITLE_LEVELS`). The matching scale, weights,
formulas and ranking policy are not changed. A client that knows only the old
four values shows nothing for a new one, exactly as it showed nothing when
the level was unknown.

**Manager titles:**
- A manager of a department or unit is `manager`: engineering, software, IT,
  security, data, accounting, finance, payroll, billing, operations, office,
  store, clinic, practice, customer service or support, sales, marketing, HR,
  facilities, warehouse, restaurant, or "General Manager".
- So are "Manager of ..." and "Manager, ...".

**Not a level:**
- "Product Manager", "Project Manager", "Program Manager", "Account Manager",
  "Case Manager", "Property Manager", "Social Media Manager", "Content
  Manager", "Community Manager" and "Brand Manager": role names, not people
  management.
- "Executive Assistant": "executive" names whom the assistant supports.
- "Supervisor" titles (shift or call-centre supervisor): the matching scale has
  no value for first-line supervision, so they are labelled `null` unless the
  posting states a level. "Staff Accountant", "Staff Nurse", "Staff Writer" ("staff" is not
a level there); "Senior Care", "Senior Living", "Senior Services" (clients);
"Lead Generation" (a marketing task). These are labelled `null` unless other
role-owned evidence states a level.

## 3. Evidence hierarchy (strongest first)

1. **The advertised job title.** A level word in the title is the job's level.
2. **The provider's structured employment type** (internship, co-op).
3. **Explicit statements about the opening:** "This is an entry-level
   role", "We are hiring a Senior Data Engineer", "As a mid-level analyst you
   will ...", "This internship ...", "ideal for recent graduates".
4. **Years required** decide matching's level only when nothing above states
   one (the existing matching rule). They never become `experience.level`.
5. **Not evidence about the opening:**
   - references to other people (senior engineers, managers, mentors,
     supervisors, directors, team leads, executives, customers, previous
     employees);
   - other openings;
   - future promotions or positions after graduation ("interns may become
     full-time engineers", "a path to senior roles");
   - salary comparisons about other employees;
   - reporting lines ("reports to the Director of Engineering");
   - academic standing ("college junior or senior", "senior students");
   - responsibilities ("lead a small project", "manage the front desk",
     "mentor new hires").

**Conflicts:** when the title states one level and the posting explicitly
states the opening is a different level, `experience.level` keeps the title's
level and a conflict is recorded (`conflicts`, kind `experience_level`)
naming both. No resolution is invented. The existing conflict "internship,
new graduate or entry level but asks for 3+ years" stays, and applies to
`intern`, `apprentice`, `new_grad` and `entry`. `junior` with 5+ required
years is also a conflict.

Employment type and level are kept apart. A full-time job is not senior; a
part-time job is not entry level; an internship may ask for experience.

## 4. Years of experience

- **Required** (`min_years`, `max_years`): years asked of the applicant and not
  marked preferred. "Applicants must have 3 years of Python experience",
  "Requires 2+ years of professional experience", "Minimum 5 years of relevant
  experience", a bullet under a requirements heading "4+ years in IT support",
  "3-5 years of experience" (3 to 5). The highest minimum of the required
  statements is the minimum (the existing rule).
- **Preferred** (`preferred_min_years`, `preferred_max_years`; new keys): "1-2
  years preferred", "2+ years is a plus", years under a preferred heading.
  Preferred years are never required years.
- **No experience required** (`optional`: true): "No prior professional
  experience required", "No experience necessary".
- **Not the applicant's:** other people's experience ("Our engineers have 10
  years of experience", "Work with a manager who has 15 years of experience",
  "Learn from professionals with 8+ years of experience"), the team's ("The team
  brings 50 years of combined experience"), the organisation's history ("Our
  company has 25 years of industry experience", "Founded 20 years ago",
  "serving clients for over 30 years"), and time spans that are not experience
  ("after two years, interns may ..."). None of these is required or preferred
  years.
- An alternative qualification ("a bachelor's degree or 4 years of equivalent
  experience") stays an alternative group (existing Phase 3C.1 handling). It
  is not a plain required minimum.
- A skill mention without a number is never turned into years.
- "Currently pursuing a bachelor's degree" is education, not years.

## 5. Labels

Every case has:

| Field | Meaning |
|---|---|
| `level` | a value from section 2, or `null` |
| `level_clear` | `true` when the label follows directly from sections 2-3 (stated, or clearly not stated); `false` for a genuinely ambiguous posting (scored apart, not in the accuracy figure) |
| `level_conflict` | `true` when section 3 requires a conflict |
| `required_years` | `{"min": n, "max": n or null}` or `null` |
| `preferred_years` | `{"min": n, "max": n or null}` or `null` |
| `no_experience_required` | `true` / `false` |
| `not_applicant_years` | numbers in the posting that are not the applicant's (they must not appear as required or preferred years) |
| `targeted` | `"negative"`: the posting mentions senior or management people or wording, but the opening is below senior or unknown; `"positive"`: a genuine senior, staff, lead, manager or director opening; otherwise `null` |
| `kinds` | tags for reporting (`other_person`, `reports_to`, `academic_standing`, `future_role`, `responsibility`, `salary_other`, `org_history`, `other_years`, `required_years`, `preferred_years`, `no_experience`, `conflict`, `title_not_level`, `genuine_senior`, `management`, `multi_person`, `alternative`, `long`, `short`, ...) |

## 6. Sets

- **dev** (`dataset/experience_phase4d2_dev.json`): at least 100 postings,
  used for tuning.
- **held-out** (`dataset/experience_phase4d2_heldout.json`): at least 100
  postings written with **different sentence templates** (no sentence
  template is shared between the splits; the runner reports the largest
  8-word overlap between any dev and held-out posting). Run once.
- **regression** (`dataset/experience_phase4d2_regression.json`): the
  examples already observed (the Phase 4D.1 Data Analyst Intern screenshot
  case D18, the held-out salary postings H017, H018, H037, H065 and H091 that
  read "senior" from other people, and the owner's examples from the Phase
  4D.2 instructions, word for word). These are regression cases only, never a
  held-out set.
- **ranking** (`dataset/candidates_phase4d2.json`,
  `dataset/jobs_phase4d2_ranking.json`, `ground_truth/relevance_phase4d2.json`):
  8 synthetic candidates and 36 postings. The grades follow a written rule
  (section 8), computed from the hand labels before any rule change.

The areas covered:
- internships, software engineering, data analysis, cybersecurity, IT support;
- accounting, marketing, healthcare administration, customer service,
  administrative roles, management;
- graduate positions and experienced professionals;
- short and long descriptions;
- postings with several people, levels and salary owners;
- alternative qualifications;
- ambiguous requirements.

The candidate profiles cover career changes, international students and
incomplete profiles.

All data is synthetic and written by the same author as the reader. It is not
independent real-world validation.

## 7. Acceptance criteria (proposed by the owner; frozen here)

| # | Criterion | Target |
|---|---|---|
| A1 | The Data Analyst Intern posting (D18) | level `intern`, never `senior`; matching level 0 |
| A2 | Level accuracy on clearly labelled cases (dev and held-out, each) | at least 95% |
| A3 | Precision of required years (cases where the reader reports required years) | at least 0.98 |
| A4 | Recall of explicit required years | at least 0.90 |
| A5 | False seniority in targeted negatives (reader level senior or above where the label is below senior or null) | 0 |
| A6 | Invented required years (the reader reports required years where the label has none) | 0 |
| A7 | Valid senior, staff, lead, manager or director openings lost (targeted positives) | 0 |
| A8 | Salary readings | identical to the Phase 4D.1 reader on every 4D.2 case and on the Phase 4D.1 dev and regression sets (70/70); the four 4D false claims stay corrected |
| A9 | Ranking engine | `services/job_ranking.py` and the matching weights, formulas and preference rules unchanged; every ranking change explained; every candidate whose nDCG@10 falls by more than 0.100 investigated |

Coverage (stated levels the reader reports) and `null` answers are reported
apart. Accuracy over **stated** levels only is reported next to A2, so that
answering `null` for hard postings cannot raise the score.

## 8. Ranking set grades (written rule)

Each candidate has an area and a target level (matching scale). For each
posting, from its hand labels (area, true level on the matching scale, or
`null`):

- **3**: same area and the true level equals the target level, or is one
  half-step from it;
- **2**: same area and one step from the target, or a related area at the
  target level;
- **1**: same area and two steps from the target, a related area one step
  away, or the same area with level `null`;
- **0**: otherwise (a different area, or three or more steps away).

The incomplete-profile candidate has no target level. Their grades use area
only: same area 2, related area 1, otherwise 0.

## 9. Protocol

1. Commit this policy, the sets, the ranking set and grades, and the runner.
   Record the Phase 4D.1 reader's results first (`--before`).
2. Change the reader. Tune on dev and regression only.
3. Freeze the reader and record its dev results.
4. Run the held-out set once (`--heldout-once`). Commit the results as they
   come out.
5. A later change is disclosed: its version has no fresh held-out score.
