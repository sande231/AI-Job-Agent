# Phase 3G.2 label guide

How the Phase 3G.2 judgments (`relevance_phase3g2.json`) were written.

- They were written by hand **before any Phase 3G.2 matching change**, and
  before either engine was run on this data.
- They were written by the same author who writes the matching and ranking
  code. They are not an independent judgment.
- Earlier datasets, their grades and their first held-out runs are
  unchanged. In particular, the Phase 3G.1 labels for HC20 are not edited.
  Where this guide disagrees with them, the disagreement is reported
  separately (`docs/PHASE3G2_EVALUATION.md`).

## The set

- 18 synthetic candidates (RC01-RC18) and 40 synthetic postings
  (RJ01-RJ40).
- Split by whole candidate: development RC01-RC10, held-out RC11-RC18.
- Each split covers the three Phase 3G.1 held-out regressions, with
  positive, negative and ambiguous examples, in several career areas.

| Focus | Development | Held-out |
| --- | --- | --- |
| Scheduling, positive | RC01 (interview scheduling as a recruiting duty), RC07 (client meetings and partners' calendars) | RC11 (patient appointments), RC13 (shifts for a team), RC17 (orientation sessions) |
| Scheduling, negative | RC02 (cron backups, SQL Server Agent reports), RC10 (posts in Hootsuite) | RC12 (own informational interviews, attending mock interviews), RC18 (automated dashboard refreshes) |
| Scheduling, ambiguous | - | RC14 (project milestones and subcontractor work) |
| Experience in a neighbouring area | RC03 (IT support toward information security), RC04 (marketing with Excel toward data analysis), RC07 (office administration toward accounting), RC08 (teaching programming toward software engineering) | RC17 (office administration toward HR) |
| Verified experience (controls) | RC09 (security analyst) | RC18 (data analyst), RC13 (operations) |
| Coursework, not a certification | RC02 (Security+ prep course) | RC17 (CompTIA A+ study course) |
| Incomplete profile | RC05 (degree and one skill saved as "Microsoft Excel"), RC06 (headline, goal and area only) | RC15 (degree and goal only), RC16 (one skill, part-time only) |

Career areas: human resources, software engineering, cybersecurity, IT
support, data analysis, marketing, accounting, administrative work,
operations and logistics, healthcare administration, customer service
and education.

## Skills a candidate has (`has_skills`)

A skill is listed when the resume shows it or the person lists it. A
skill implied by a more specific one is also listed: Greenhouse is an
applicant tracking system, and Workday is an HRIS.

**Scheduling.** Scheduling is the office skill of arranging other
people's time: appointments, meetings, interviews and shifts.

| Wording | Sense | Scheduling? |
| --- | --- | --- |
| "Scheduled candidate interviews across five hiring managers' calendars" | Interview scheduling as a recruiting duty: coordinating several people's calendars | Yes |
| "Scheduled client meetings and managed the partners' calendars" | Coordinating calendars for several people | Yes |
| "Scheduled patient appointments for three dentists" | Managing appointments professionally | Yes (also Patient Scheduling) |
| "Scheduled shifts for a team of 18 associates" | Workforce scheduling | Yes (also Staff Scheduling) |
| "Scheduled orientation sessions for new hires" | Arranging sessions for other people | Yes |
| "Scheduled informational interviews with alumni for my own job search" | Personally scheduling one's own interview | No |
| "Attended scheduled mock interviews" | Taking part in an interview someone else scheduled | No |
| "Scheduled nightly database backups with cron", "Scheduled automated reports with SQL Server Agent", "Scheduled automated dashboard refreshes in Tableau Server" | Automated software scheduling | No |
| "Scheduled posts in Hootsuite" | Automated content scheduling | No |
| "Scheduled project milestones and subcontractor work in Smartsheet" | Project scheduling (planning work, and partly arranging other people's time) | Ambiguous |

## Ambiguous skills (`ambiguous_skills`)

These are skills a careful reader could credit or not. Examples:
- RC14's project scheduling;
- RC03's phishing triage as incident response;
- RC07's invoices as accounts payable.

They are counted neither as a false match nor as a missed skill.

## Experience (`months_by_area`, `experience`)

- **Months by area.** These are months of work in each career area,
  from the dates on the resume (reference date 2026-12-01). The area is
  what the work was, read by a person.
  - A front desk receptionist at a dental practice did both
    administrative work and healthcare administration (RC11).
  - A help desk technician who triages reported phishing did IT support,
    not information security (RC03).
- **Area of the years asked for (`years_area`).** For each posting that
  states years, this is the area the years refer to: "3+ years in
  information security" means cybersecurity. "2+ years of professional
  experience" (RJ24) is `general`: any work counts.
- **`experience[candidate][job]`.** This is `true` when the months in
  that area reach the years asked for, and `false` otherwise.
  - `false` does not mean the person is unqualified. It means the years
    are not verified as that kind of work, and the employer decides
    whether related work counts.
  - An **incorrect experience claim** is a posting where the engine says
    the years are met, with no need for confirmation, while this label is
    `false`.

## Grades

- **Q** is the qualification fit, from 0 to 3. It ignores preferences
  and follows the Phase 3G.1 guide:
  - 3: area and level fit, and the main requirements are shown;
  - 2: a good fit with one clear gap, or a reasonable stretch;
  - 1: weak, adjacent, or the old career of a career changer;
  - 0: every posting not listed.
- **Career changers** (RC03, RC04, RC07, RC08, RC17) are graded against
  the new area. A posting in the old area is at most 1.
- **Incomplete profiles** are graded on what the person says they want
  (career area, goal, degree) and what they show. A posting in their area
  at their level is 2, never 3: too little is known for "highly
  relevant". Missing information is not treated as missing
  qualifications.
- **G** (the grade used for ranking) is 0 for a posting that breaks a
  strict preference (RC10: full-time only; RC16: part-time only), and Q
  otherwise. No candidate states another preference.
