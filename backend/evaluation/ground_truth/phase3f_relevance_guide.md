# Phase 3F relevance guide

How the Phase 3F ranking grades (`relevance_phase3f.json`) were written.
They were written by hand **before any Phase 3F matching or ranking
change**, by the same person who later wrote those changes. They are not
an independent judgment.

The Phase 3A and Phase 3E datasets are unchanged. This is a fresh set:
15 new synthetic candidates (FC01-FC15) and 60 new synthetic jobs
(FJ01-FJ60).

## Why a new grade definition

The Phase 3E grades ignored preferences on purpose. Phase 3F must test
the approved product decision about preferences ("Decision 2"):

> Worth reviewing should not automatically outrank every Preference
> conflict job. Flexible preferences influence ranking but do not
> automatically place an otherwise highly relevant job below every other
> opportunity. Strict preferences must require explicit user selection.

So a Phase 3F grade answers: **how useful is it to show this job to this
person near the top of their main list, given what their profile shows
AND the preferences they set?**

Because the grade includes the decision itself, a ranking that follows
the decision is expected to score better on it. The comparison measures
**how well** each ranking follows it, **and what it costs** elsewhere:
technical relevance, career area and level, the unchanged Phase 3E and
3A sets, and per-candidate regressions. It cannot show that the decision
is right.

## Step 1: technical grade T (0-3)

The same rules as `phase3e_relevance_guide.md`:

| T | Meaning |
|---|---|
| 3 | Highly relevant. The career area and level fit, and the main required qualifications are shown by the resume or profile. |
| 2 | Relevant. A good fit with one clear gap, or a reasonable stretch. |
| 1 | Weak. The right area at the wrong level, an adjacent area, the person's previous career when they now target another one. |
| 0 | Irrelevant. Every job not listed. |

- Senior, staff and manager roles for people with under two years of
  work are 0.
- A role two levels below an experienced person is at most 1.
- An internship that requires current enrollment is 0 for someone who
  has graduated. An internship for a graduate is at most 1.
- A career changer is graded against the new area; the old career is at
  most 1.
- Duplicates (FJ59 repeats FJ01) get the same grade.

## Step 2: preferences (written as hand facts, applied mechanically)

Every job has hand-written facts in `relevance_phase3f.json`
(`job_facts`): its place (a city and state, or Remote), its work
arrangement and its employment type. They are written from the posting
by hand, not from this app's reading of it.

Each candidate's preferences have a **mode**:

- **prefer** (flexible): the preference influences the order.
- **only** (strict): the person asked to see only matching jobs in the
  main list.
- Excluded keywords: **warn** or **exclude**.

The grade G is then:

1. **Strict filter broken** (mode "only", and the job's fact clearly
   differs): G = 0, and the job is listed in `strict_violations`. It
   must not appear in the main (recommended) list.
2. **Excluded keyword, mode "exclude"**: G = 0.
3. Otherwise G = max(0, T - c), where c is the number of **clear
   flexible conflicts** (place, arrangement, employment type) plus one
   for an excluded keyword in mode "warn".
4. **Unknown is never a conflict.**
   - A remote job has no place: it never breaks a location preference,
     strict or flexible.
   - A posting that does not state the arrangement or type breaks
     nothing.
5. **Same state is not a conflict.** Baltimore, MD and Columbia, MD are
   different cities in one state. The distance is never checked.
6. **Level and career area** are already in T, so they are not counted
   again as preference conflicts.

A job is **relevant** when G >= 2. That is the same threshold as Phase
3E.

## What a grade never includes

- Legal eligibility statements (citizenship, clearance). They are listed
  under `eligibility_notes` and never change a grade.
- Anything about nationality, immigration status, age, gender,
  disability or other sensitive attributes. The synthetic profiles
  contain none of them.

## Splits

- **Development:** candidates FC01-FC10.
- **Held-out:** candidates FC11-FC15. The whole candidate is held out.
  Their grades are frozen in the same commit as the development grades,
  and pinned by hash before any Phase 3F rule.
- **Jobs:** all 60 jobs are ranked for every candidate. The held-out
  check is about unseen people, not unseen jobs.

## Maximum achievable Precision@5

Some candidates have fewer than five relevant jobs. Their best possible
P@5 is (relevant jobs, at most 5) / 5. `relevance_phase3f.json` lists
the relevant count per candidate, and the evaluation reports the
ceiling next to every P@5.
