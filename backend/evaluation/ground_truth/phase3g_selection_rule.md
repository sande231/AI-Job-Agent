# Phase 3G ranking selection rule (written before any comparison)

Committed together with the fresh Phase 3G dataset, before any Phase 3G
policy was run on it. The numbers below were chosen without seeing Phase
3G results. Anything that turns out to be unclear is reported, not
reinterpreted after the fact.

## Policies compared

All three are existing policies in `services/job_ranking.py`, run offline
on identical inputs (the same candidates, jobs, reference date and match
results):

- **D4 `flexible_steps`**: the default since Phase 3F. It stays the
  default during the whole investigation.
- **D2 `flexible_conflicts_first`**: the qualifications label decides the
  step; within a step, fewer flexible conflicts come first.
- **D5 `flexible_steps_conflicts_first`**: D4, then fewer flexible
  conflicts first within a step.

A (the Phase 3E order) is reported for reference only and is not a
candidate.

## Metrics (all tie-aware, from the Phase 3E/3F metric code)

- Primary: mean **nDCG@10**.
- Also: P@5 with its attainable ceiling, MRR, recall@10, empty top-5 slots
  (top-5 positions without a recommended job), strict violations in the
  main list, and per-candidate nDCG@10 changes against D4.
- Unchanged regression sets: Phase 3F dev (FC01-FC10), Phase 3E dev and
  the Phase 3A set, with the C2 and C9 checks.

## Decision on the development data (GC01-GC07)

A challenger (D2 or D5) is **proposed** only if all of these hold against
D4 on Phase 3G dev:

1. Mean nDCG@10 at least **+0.010** higher.
2. No candidate's nDCG@10 lower by more than **0.050**.
3. No candidate group's mean nDCG@10 lower by more than **0.020**.
4. Strict violations in the main list: **0**. Empty top-5 slots: not more
   than D4.
5. Mean P@5 not lower by more than **0.020**.
6. On the unchanged regression sets (3F dev, 3E dev, 3A): mean nDCG@10 not
   lower than D4 by more than **0.010** on any set, and the C2 and C9
   checks unchanged.

If both qualify, the higher dev nDCG@10 is proposed; on equal nDCG@10, D4
stays. If neither qualifies, D4 stays and nothing is proposed.

The decision is written to `results/phase3g_decision.json` before the
held-out run.

## Held-out run (GC08-GC12), once

- Runs once, after the decision is recorded. The script refuses to run it
  again.
- If a challenger was proposed and on held-out it is lower than D4 by more
  than 0.010 mean nDCG@10, or breaks limit 2 or 4 above, the proposal is
  **withdrawn** and reported as such.
- Held-out numbers are never used to pick between policies.

## What a "proposal" means

Nothing is switched in the product during Phase 3G. A proposed default is
presented in the final report for review. D4 stays the default until the
user approves a change.

## Engine changes during Phase 3G

Matching changes (for example reading transferable experience for career
changers) are developed on the development data only (Phase 3F dev and
Phase 3G dev). They are frozen before the held-out run. Their effect is
reported per candidate on every set, including any regression.
