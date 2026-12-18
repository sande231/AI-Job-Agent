# Phase 3E relevance guide

How the Phase 3E relevance grades (`relevance_phase3e.json`) were written.
They were written by hand, **before any Phase 3E matching or ranking rule
existed**, by the same person who later wrote the rules. They are not an
independent judgment.

## What a grade measures

A grade answers one question: **how strongly would a careful career
adviser recommend this job to this person, from what the person's
profile and resume actually show?**

| Grade | Meaning |
|---|---|
| 3 | Highly relevant. The career area and level fit, and the main required qualifications are shown by the resume or profile. |
| 2 | Relevant. A good fit with one clear gap, or a reasonable stretch (a language change for an experienced engineer, a master's student for a bachelor's internship). |
| 1 | Weak. The right area at the wrong level, an adjacent area, the person's previous career when they now target another one, or a posting too empty to judge (at most 1). |
| 0 | Irrelevant. Every job not listed. |

## What a grade includes

- **Skills.** What the resume or profile shows. Skills that appear only
  in a keyword block are ignored (CE07); one passing use does not change
  someone's career (CE20).
- **Career area.** The person's stated target area comes first. A
  career changer is graded against the new area; the old career is at
  most 1.
- **Level.**
  - Senior, staff and manager roles for people with under two years of
    work are 0.
  - A role two levels below an experienced person is at most 1.
  - An internship or co-op that requires current enrollment is 0 for
    someone who has graduated.
- **Education requirements.** A required degree level, current
  enrollment and a stated graduation window. Missing months are never
  guessed: May 2027 is outside "December 2027 - June 2028".
- **Contradictory postings** (entry-level and 5+ years) are at most 1.
- **Duplicates.** Two listings of the same posting get the same grade.
- **Incomplete profiles** (CE09) are graded on what was typed. An
  entry-level role that asks for exactly those skills gets at most 2.

## What a grade does not include

- **Preferences:** location, work arrangement, employment type, excluded
  keywords and industries. They are labelled separately in
  `preference_expectations_phase3e.json` ("aligned", "conflict",
  "uncertain"), for clear cases only.
- **Legal eligibility statements:** citizenship, clearance, export
  control and sponsorship. They are listed in
  `relevance_phase3e.json` under `eligibility_notes`, are shown to the
  candidate as the posting's own words, and are never used to grade
  anyone.
- Nothing about a person's nationality, immigration status, age, gender,
  disability or other sensitive attributes. The synthetic profiles
  contain none of them.

## Splits

- **Development:** candidates CE01-CE14 and jobs JE01-JE56.
- **Held-out:** candidates CE15-CE20 and jobs JE57-JE80, frozen and
  hash-pinned before any rule was written.
  - The cloud and DevOps family (JE57-JE60) exists only in the held-out
    split.
  - The held-out evaluation ranks each held-out candidate against all 80
    jobs. A second check ranks the development candidates against all 80
    jobs, so the unseen jobs compete with the seen ones.
