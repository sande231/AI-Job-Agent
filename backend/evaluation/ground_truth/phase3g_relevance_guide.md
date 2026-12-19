# Phase 3G relevance guide

How the Phase 3G ranking judgments (`relevance_phase3g.json`) were written.
They were written by hand **before any Phase 3G matching, ranking or
evaluation code**, and before any Phase 3G policy was run on them. They
were written by the same person who writes the matching and ranking code,
who also knows how ranking policy D4 works. They are not an independent
judgment, and they cannot show that any product decision is right.

The Phase 3A, 3E and 3F datasets, their grades and their first held-out
runs are unchanged. This is a fresh set: 12 new synthetic candidates
(GC01-GC12) and 46 new synthetic jobs (GJ01-GJ46).

## Why a new grade definition

The Phase 3F grade was `G = T - c`, where `c` counted the flexible
conflicts. That is the same arithmetic as ranking policy D4 ("one step
lower per flexible conflict"), so the 3F set could not tell whether D4's
fixed penalty matches what people want. Phase 3G separates the two
judgments and does not use a per-conflict formula:

1. **Qualification fit Q (0-3)**, from the resume and profile only,
   ignoring every preference. Same scale as the 3F technical grade:

   | Q | Meaning |
   |---|---|
   | 3 | Highly relevant: area and level fit, the main required qualifications are shown. |
   | 2 | Relevant: a good fit with one clear gap, or a reasonable stretch. |
   | 1 | Weak: right area at the wrong level, an adjacent area, or the old career of a career changer. |
   | 0 | Irrelevant (every job not listed). |

   - Senior, staff and manager roles for people with under two years of
     work are 0. A role two levels below an experienced person is at
     most 1.
   - An internship for a graduate is at most 1.
   - A career changer is graded against the new area. Earlier work counts
     where its tasks clearly carry over (a bookkeeper's monthly Excel
     reports for a reporting analyst asking for "2+ years of experience"),
     never as years of a named technology.
   - Duplicates (GJ43 repeats GJ01) get the same grade.

2. **User preference judgment**, written per pair from the persona text,
   for every graded pair whose hand-written job facts differ from a
   preference:
   - `effect` 0, 1 or 2: how much less useful the persona says the job
     is. It is judged from the persona's stated priorities, **not one
     point per conflict**. Two conflicts can cost 0 (GC01: "a strong
     summer internship anywhere is fine"); one conflict can cost 2 (GC03:
     "part-time would not pay the bills").
   - `strict`: the job breaks a strict ("Only show these") filter. It must
     not be in the main list. Strict filters are applied mechanically to
     the hand-written facts of every job (`strict_violations`).
   - `excluded`: an excluded keyword in "exclude" mode (treated like a
     strict filter).
   - **Unknown is never a conflict.** A remote job has no place; a posting
     that does not state the arrangement or type breaks nothing.
   - Same state is not a place conflict unless the persona says so.

3. **Final grade** `G = 0` for strict or excluded pairs, otherwise
   `G = max(0, Q - effect)`. A job is relevant when `G >= 2`.

Both inputs are stored separately (`qualification`,
`preference_judgments`), so later work can re-grade with a different
combination without rewriting the hand judgments.

## What a grade never includes

- Legal eligibility statements (`eligibility_notes`); they never change a
  grade.
- Nationality, immigration status, age, gender, disability or other
  sensitive attributes. The synthetic profiles contain none of them.

## Splits

- **Development:** GC01-GC07 (two students, two career changers, one
  nontechnical, one experienced, one recent graduate).
- **Held-out:** GC08-GC12 (one each of student, career changer,
  nontechnical, experienced, recent graduate). Whole candidates are held
  out. The held-out comparison runs once, after the decision on the
  development data is recorded.
- All 46 jobs are ranked for every candidate.

## Maximum achievable Precision@5

Every candidate has fewer than five relevant jobs, so the best possible
P@5 is (relevant jobs) / 5. `relevant_count` lists it per candidate, and
the evaluation reports the ceiling next to every P@5.
