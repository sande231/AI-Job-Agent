# Phase 3G.2 decision rule (written before any Phase 3G.2 matching change)

This rule was committed with the fresh Phase 3G.2 dataset, before any
Phase 3G.2 rule was written or run on it. The limits were chosen without
seeing any Phase 3G.2 result. Anything that turns out to be unclear is
reported, not reinterpreted afterwards.

## What is compared

Two engines, on identical inputs (the same candidates, jobs, reference
date 2026-12-01 and ranking policy):

1. **The Phase 3G.1 engine** (matching rules 3g.2, commit d7905e5). Its
   development results are recorded first, before any change
   (`results/phase3g2_dev_engine_3g1.json`).
2. **The Phase 3G.2 engine**, with three corrections:
   - the senses of scheduling;
   - experience accuracy;
   - incomplete profiles.

**Ranking policy:** D4 (`flexible_steps`) stays the default. Its order of
keys is not changed in this phase.

## Metrics (tie-aware, the Phase 3E/3F metric code, D4)

On the fresh data:

- **Ranking:** nDCG@10, P@5 with its attainable ceiling, MRR, recall@10.
- **Main list:** empty top-5 slots and strict violations in the main list.
- **False skill matches:** a requirement reported as met (or "related")
  through a skill the candidate neither shows nor lists. Ambiguous
  skills are not counted.
- **Missed requirements:** hand-labelled required groups the engine does
  not read as required.
- **Skill precision and recall**, over the hand-labelled required groups
  of every candidate x posting pair:
  - the truth is that the candidate has a skill of the group;
  - the claim is that the engine reads the group and reports it met;
  - groups whose only matching skill is ambiguous are left out.
- **Incorrect experience claims:** postings whose years the engine reports
  as met with no need for confirmation, while the hand label says they
  are not verified. Missed verified experience (the reverse) is also
  reported.
- **Incomplete profiles** (the `incomplete_profile` group):
  - Strong labels;
  - relevant postings in the main list;
  - whether every relevant posting says what information would improve
    the recommendation.
- **Per candidate:** nDCG@10.

## Decision on the development data (RC01-RC10)

The Phase 3G.2 engine is **kept** only if all of these hold against the
Phase 3G.1 engine:

1. **Experience:** incorrect experience claims are not higher, and they
   are lower if the Phase 3G.1 engine has any.
2. **False matches:** false skill matches are not higher, and they are
   lower if the Phase 3G.1 engine has any.
3. **Legitimate skills kept:** skill recall is not lower by more than
   **0.020**, and skill precision is not lower.
4. **Ranking:** mean nDCG@10 is not lower by more than **0.010**.
5. **Per candidate:** no candidate's nDCG@10 is lower by more than
   **0.100**.
6. **Main list:** strict violations in the main list are **0**, and empty
   top-5 slots are not more than the Phase 3G.1 engine's.
7. **Incomplete profiles:**
   - no Strong label for any incomplete-profile candidate;
   - relevant postings in the main list are not fewer;
   - every relevant posting of an incomplete-profile candidate lists at
     least one piece of information that would improve the
     recommendation.
8. **Regression sets (unchanged labels):** on each set, mean nDCG@10 is
   not lower than the Phase 3G.1 engine's by more than **0.010**, and the
   C2 and C9 checks are unchanged. The sets are:
   - Phase 3G.1 dev (HC01-HC18);
   - Phase 3G.1 held-out (HC19-HC30, already seen in Phase 3G.1, so a
     regression set here);
   - Phase 3G dev;
   - Phase 3F dev;
   - Phase 3E dev;
   - Phase 3A.

   On the Phase 3G.1 data, false skill matches and missed requirements are
   also not higher.

If a condition fails:
- the rule change that causes it is reverted or narrowed, on the
  development data only;
- the check is run again;
- every attempt is recorded.

If the corrections cannot pass, the safer implementation is kept: the
Phase 3G.1 behaviour for the part that fails.

The decision is written to `results/phase3g2_decision.json` before the
held-out run.

## Held-out run (RC11-RC18), once

- It runs once, after the decision is recorded, for both engines on
  identical inputs. The script refuses to run it again.
- The result is kept unchanged (`results/phase3g2_heldout_first_run.json`).
- A held-out failure is reported as it is. No rule is tuned on it.
  Whether to keep or revert a correction that fails there is left to the
  reviewer.

## Independence

The same author wrote the rules, the dataset, the labels and this
decision rule. Synthetic results say nothing about real-world accuracy.
