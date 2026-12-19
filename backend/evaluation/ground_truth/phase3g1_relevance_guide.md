# Phase 3G.1 relevance guide

How the Phase 3G.1 judgments (`relevance_phase3g1.json`) were written.

- They were written by hand **before any Phase 3G.1 matching change**, and
  before any engine or policy was run on them.
- They were written by the same person who writes the matching and ranking
  code, and who knows how ranking policy D4 works.
- They are not an independent judgment, and they cannot show that any
  product decision is right.

Earlier datasets (3A, 3C, 3C.1, 3D, 3E, 3F, 3G), their grades and their
first held-out runs are unchanged.

## The set

Phase 3G.1 is a fresh set:
- 30 synthetic candidates (HC01-HC30);
- 100 synthetic postings (HJ001-HJ100) in 13 career areas:
  - administrative and office support;
  - customer service;
  - business operations;
  - marketing and content;
  - accounting and finance;
  - human resources;
  - sales;
  - education;
  - healthcare administration;
  - operations and logistics;
  - IT support;
  - cybersecurity;
  - software and data.

Candidate groups:
- students;
- new graduates;
- experienced people;
- career changers;
- incomplete profiles;
- keyword-heavy resumes;
- overlapping roles;
- ambiguous goals (no career area saved);
- people returning to work after a break.

The set includes the comparisons the review asked for:

| Comparison | Candidate |
| --- | --- |
| Seven years of marketing with occasional Excel vs two years of analytics | HC13 |
| Office administration with basic computer use vs technical IT support | HC16 |
| Teaching coding vs software engineering | HC18 |
| Academic projects vs paid employment | HC29 |
| An internship vs a year of full-time HR work | HC20 |
| Overlapping positions | HC10, HC25 |
| Generic customer-service work vs specialist bookkeeping | HC21 |

**Unseen wording.** 18 postings are marked `"wording": "prose"`. They are
written as plain paragraphs, with no "Requirements:" heading and
different phrasing, for example "You're comfortable in Google Workspace
and have done this kind of work for at least a year".

## Two judgments, stored apart

### 1. Qualification fit Q (0-3)

Q is read from the resume and profile only, ignoring every preference.

| Q | Meaning |
| --- | --- |
| 3 | Highly relevant: area and level fit, and the main required qualifications are shown. |
| 2 | Relevant: a good fit with one clear gap, or a reasonable stretch. |
| 1 | Weak: right area at the wrong level, an adjacent area, or the old career of a career changer. |
| 0 | Irrelevant (every job not listed). |

- **Level:**
  - Senior, staff and manager roles for people with under two years of
    work are 0.
  - A role two levels below an experienced person is at most 1.
  - An internship for a graduate is at most 1.
- **Career changers** are graded against the new area.
  - Earlier work counts where its tasks clearly carry over.
  - Earlier work never counts as years of a named tool.
  - Occasional use of one common tool does not make an unrelated role
    count as years of the new kind of work. Example: HC13's seven years of
    marketing with occasional Excel are graded as a stretch (Q2) for a
    posting asking for two years of data analysis.
- **Projects and courses** show skills, never years of employment (HC29).
- **Overlapping roles** count once in time (HC10, HC25).
- **Keyword lists** without use are not shown qualifications (HC09, HC24).
- **Ambiguous goals:** with no saved area, the candidate is graded
  against the work the resume shows most (HC11, HC26).
- **Duplicates** get the same grade: HJ095 repeats HJ001.

### 2. Preference judgment

Each persona states what each kind of difference costs it, from 0 to 2.
For every graded pair whose hand-written job facts (place, arrangement,
employment type) differ from a saved preference:

- `effect` is the **largest** cost among that pair's differences. It is
  not one point per difference, and not the D4 arithmetic.
- `strict` marks a difference on a dimension the persona set to "Only
  show these", or an excluded keyword in exclude mode. That job must not
  be in the main list. Strict filters are applied mechanically to the
  hand-written facts of every job (`strict_violations`).
- **Unknown is never a difference.** A remote job has no place.
- A place is a difference only when it is outside the places the persona
  names as reachable.

### Final grade

- `G = 0` for strict or excluded pairs, otherwise `G = max(0, Q - effect)`.
- A job is relevant when `G >= 2`.

## Requirement labels and skill labels

- `job_labels` lists, per posting:
  - the required skills, as groups of alternatives ("Salesforce or
    Zendesk" is one group);
  - the preferred skills;
  - the years asked for (`null` when none are stated);
  - the level and the area.

  These labels are used to count **missed requirements**: a hand-labelled
  required group that the engine's reading of the posting does not find
  at all.
- `candidate_labels.has_skills` lists the skills each candidate really
  shows or lists. They are used to count **false skill matches**: a
  requirement the engine reports as met through a skill the candidate
  does not have.

Both lists name skills in plain words. A name the engine's catalogue does
not know counts as missed. That is the coverage gap this phase measures.

## What a grade never includes

- Legal eligibility statements. HJ082 states a citizenship requirement;
  it never changes a grade.
- Nationality, immigration status, age, gender, disability or other
  sensitive attributes. The synthetic profiles contain none.
- A career break (HC15, HC30) is never a reason to lower a grade.

## Splits

- **Development:** HC01-HC18.
- **Held-out:** HC19-HC30. Every group has candidates in both splits.
- Whole candidates are held out. All 100 postings are ranked for every
  candidate.
- The held-out comparison runs once, after the decision on the
  development data is recorded.

## Maximum achievable Precision@5

Most candidates have fewer than five relevant jobs. The best possible P@5
is therefore min(5, relevant) / 5. `relevant_count` lists it per
candidate, and the evaluation reports the ceiling next to every P@5.
