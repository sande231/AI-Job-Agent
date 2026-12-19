# Phase 3G.1 decision rule (written before any Phase 3G.1 matching change)

Committed with the fresh Phase 3G.1 dataset, before any Phase 3G.1 rule
was written or run on it. The numbers were chosen without seeing Phase
3G.1 results. Anything that turns out to be unclear is reported, not
reinterpreted after the fact.

## What is compared

Two engines, on identical inputs (the same candidates, jobs, reference
date 2026-12-01 and ranking policy):

1. **The Phase 3G engine** (matching rules 3g.1, commit 248a5f9). Its
   development results are recorded first, before any change
   (`results/phase3g1_dev_engine_3g.json`).
2. **The Phase 3G.1 engine:** career areas, skill catalogue, career
   inference and the transferable-experience review.

**Ranking policy:** D4 (`flexible_steps`) stays the default and is not
reconsidered in this phase. A (Phase 3E) is shown for reference only.

## Metrics (tie-aware, the Phase 3E/3F metric code)

- **Primary:** mean nDCG@10 under D4.
- **Also:**
  - P@5 with its attainable ceiling;
  - recall@10 and MRR;
  - empty top-5 slots;
  - strict violations in the main list;
  - false skill matches;
  - missed requirements, overall and on the prose postings;
  - per-candidate, per-group and per-career-area results.
- **Regression sets (unchanged grades):**
  - Phase 3G dev (GC01-GC07);
  - Phase 3F dev;
  - Phase 3E dev;
  - Phase 3A, with the C2 and C9 checks.

## Decision on the development data (HC01-HC18)

The Phase 3G.1 engine is **kept** only if all of these hold against the
Phase 3G engine:

1. **Quality:** either
   - mean nDCG@10 is at least **+0.010** higher; or
   - it is not lower by more than **0.005**, and missed requirements fall
     by at least **10%**.
2. **Per candidate:** no candidate's nDCG@10 is lower by more than
   **0.100**.
3. **Per group:** no candidate group's or career area's mean nDCG@10 is
   lower by more than **0.030**.
4. **Strict and empty slots:** strict violations in the main list are
   **0**, and empty top-5 slots are not more than the Phase 3G engine's.
5. **False matches:** false skill matches are not higher than the Phase
   3G engine's.
6. **Regression sets:** on each set, mean nDCG@10 is not lower than the
   Phase 3G engine by more than **0.010**, and the C2 and C9 checks are
   unchanged.

If a condition fails:
- the rule changes that cause it are reverted or narrowed on the
  development data only;
- the check is run again;
- each attempt is reported.

The decision is written to `results/phase3g1_decision.json` before the
held-out run.

## Held-out run (HC19-HC30), once

- It runs once, after the decision is recorded, for both engines on
  identical inputs. The script refuses to run it again.
- The result is kept unchanged (`results/phase3g1_heldout_first_run.json`).
- If a defect is found afterwards and corrected, the corrected numbers
  are reported separately. The first run is never rewritten, and
  held-out numbers are never used to tune a rule.

## Independence

The same author wrote the rules, the dataset, the grades and this
decision rule. The comparison shows whether the changes behave as
intended on hand-made cases. It is not an independent evaluation.
