# Phase 3G.1 evaluation

Synthetic data only. The rules, the evaluation data, the hand grades and
labels and the claim probes were all written by the same author, so
nothing here is an independent judgment. Mocked AI answers measure what
this server's checks do with fixed wording, not how a real model behaves.

## 1. What was frozen before any change

| Commit | What |
|---|---|
| f0e8a98 | 30 synthetic candidates (HC01-HC18 dev, HC19-HC30 held-out, split by whole candidate, every group in both) x 100 postings in 13 career areas (18 in prose with no requirement headings); hand qualification grades and persona preference costs stored apart; hand requirement labels per posting and hand skill labels per candidate; the decision rule (`evaluation/ground_truth/phase3g1_decision_rule.md`). Hashes pinned in `test_phase3g1_evaluation.py`. |
| 96b6216 | `evaluation/phase3g1.py` and the Phase 3G engine's dev results (`results/phase3g1_dev_engine_3g.json`), recorded before any rule change; FC09 reproduced. |
| 143be34 | 48 new claim-probe wordings and 3 whole answers (`dataset/claim_probes_phase3g1.json`). |
| 1a0ae1c | Their first run with the unchanged Phase 3G checks (`results/phase3g1_claims_before_changes.json`, never rewritten). |

**Disclosure.** The posting titles are shared by the dev and held-out
splits (the split is by candidate). They were visible while the new career
area patterns were written, so the held-out run tests new candidates, not
new posting vocabulary.

## 2. FC09 (0.812 vs 0.778)

The Phase 3F text quoted 0.812 for FC09 under D4. That figure was never
measured: it was the career-changer group mean (0.966) minus FC09's change.
The engine at e4ca69e / 9a6f557 gives A 0.932 -> D4 0.778
(`results/phase3g1_fc09_reproduction.json`). 0.778 is correct; D4 stays the
ranking default (not reconsidered in this phase).

## 3. Development iterations (HC01-HC18)

All 17 attempts are logged in `results/phase3g1_dev_attempts.json`
(D4 nDCG@10, tie-aware, HC01-HC18). Every attempt was judged by the frozen
rule; three were reverted (8, 9, 10) and one is kept only as a patch (17).

| # | Change (shortened from the log) | nDCG@10 | Rule |
|---|---|---|---|
| 1 | about 110 nontechnical skills; office, service, HR and healthcare-admin areas; transferable alignment; career inference | 0.804 | failed: false skill matches 47 > 12 (tool -> function relations such as Salesforce -> CRM); HC04, HC11, HC16 drop |
| 2 | tool -> function relations become hints (no credit); "Training" read as a heading; **a course never credits a credential skill (CompTIA A+, CompTIA Security+, CISSP, ITIL)** | 0.820 | failed: HC11 -0.327, HC16 -0.284 |
| 3 | customer service <-> IT support transferable | 0.827 | failed: HC11, HC16 |
| 4 | a transferable job with no named skills is not "Worth reviewing"; business degree as a supporting signal | 0.859 | failed: HC11 -0.145, HC16 -0.153 |
| 5 | business degree -> business analysis only | 0.859 | failed |
| 6 | operations <-> business analysis transferable | 0.862 | failed: HC16; marketing, sales, ambiguous goals |
| 7 | "Customer Account Manager" back to sales only; "Troubleshooting" only after a technical word | 0.872 | failed: HC11 -0.123 |
| 8-10 | three single removals tried | 0.868-0.870 | failed; reverted |
| 11 | customer service <-> sales pair removed | 0.871 | failed: groups |
| 12 | past-tense activity verbs at a bullet or line start count | 0.887 | failed: marketing -0.039 |
| 13 | Mailchimp and Klaviyo support Email Marketing | 0.887 | failed: marketing -0.039 |
| 14 | photo, video and design tools in the catalogue | 0.891 | **pass** |
| 15 | section 7 (years from an unrelated role), with an alignment side effect | 0.885 | failed: keyword heavy -0.059, marketing -0.034 |
| 16 | carry-over for years kept apart from career alignment | 0.889 | **pass (kept)** |
| 17 | a bullet that is only "SEO" no longer read as a heading (GC12) | 0.879 | failed: HC09 -0.119, marketing -0.085; kept only as `docs/proposed/phase3g1_bullet_seo_heading_fix.patch` |

## 4. Decision on development data (`results/phase3g1_decision.json`)

| | Phase 3G engine | Phase 3G.1 engine |
|---|---|---|
| D4 nDCG@10 (tie-aware) | 0.639 | 0.889 |
| P@5 (ceiling 0.578) | 0.330 | 0.439 |
| MRR | 0.719 | 1.000 |
| R@10 | 0.694 | 0.921 |
| Empty top-5 slots | 13 | 5 |
| Strict violations in the main list | 0 | 0 |
| False skill matches (hand skill labels) | 12 | 10 |
| Missed requirements (of 289 hand groups) | 208 | 49 (prose 45 -> 30 of 53) |

Worst candidate changes: HC17 -0.070, HC18 -0.047 (limit 0.100). No group or
area mean dropped more than 0.030. Regression sets: phase3g_dev +0.012,
phase3f_dev +0.025, phase3e_dev +0.005, set 3A -0.002; C2 and C9 unchanged.
All six checks pass: **keep the Phase 3G.1 engine**. Recorded in 1a51b72,
before the held-out run.

## 5. The first held-out run (HC19-HC30, `results/phase3g1_heldout_first_run.json`)

Run once, after the decision; the Phase 3G engine ran in a worktree of
248a5f9 with the frozen data copied in. Never rewritten, and no rule was
changed after it.

| | Phase 3G engine | Phase 3G.1 engine |
|---|---|---|
| D4 nDCG@10 | 0.669 | 0.824 |
| P@5 (ceiling 0.45) | 0.283 | 0.383 |
| MRR | 0.754 | 0.835 |
| Empty top-5 slots | 14 | 7 |
| Strict violations | 0 | 0 |
| False skill matches | 3 | **16** |
| Missed requirements | 208 | 49 |

Per candidate: HC19 +0.158, HC20 +0.577, HC21 +0.138, HC22 +0.275,
**HC23 -0.246**, **HC24 -0.146**, HC25 +0.157, HC26 +0.324, HC27 +0.808,
**HC28 -0.290**, HC29 0.000, HC30 +0.105.

**Held out, the decision rule would have failed**: three candidates drop by
more than 0.100, two groups (incomplete profile -0.246, keyword heavy
-0.146) and one area (cybersecurity -0.218) drop by more than 0.030, and
false skill matches rise. The dev result does not carry over cleanly.
What went wrong (diagnosed only, nothing tuned):

- **HC20, 13 of the 16 false matches**: "Scheduled interviews" is credited as
  the skill Scheduling; the hand labels do not list it. Debatable either
  way, but by the frozen labels it is a false match.
- **HC28 / HJ081** (grade 3): "Networking fundamentals" is now read as a
  requirement the candidate does not show, so strong -> good.
- **HC28 / HJ083** (grade 0) now ranks first: CISSP or Security+ is now read
  and met, and IT support years are credited toward "3+ years in information
  security" - a years error.
- **HC23** (a thin profile: one skill): three requirements of HJ019 are now
  read, so it drops to limited, while grade-0 postings rise.
- **HC24**: an order swap among cybersecurity postings.

## 6. Remaining known errors

- The SEO bullet-heading bug (GC12: GJ40 Content Marketing Specialist stays
  "insufficient"); the fix failed the rule and is only a proposed patch.
- Years from a related area are credited too generously (HC28 / HJ083).
- Past-tense verbs at a bullet start ("Scheduled") count as the skill.
- Hand-label inconsistency: a Mailchimp newsletter counts as email
  marketing, but Salesforce does not count as CRM.
- The engine identification in the comparison files has `catalog: null` in
  both engines (the catalogue version is not exported under that name); the
  matching rules version identifies them.

## 7. AI career insight checks (rules 3g.2)

Frozen Phase 3G.1 probes, first run (3g.1 checks) and after the changes.
The checks were changed after seeing the first run, so the second run is
not a fresh test.

| | 3g.1 checks | 3g.2 checks |
|---|---|---|
| Unsupported items accepted (of 35) | 4 | 0 |
| Unsupported items replaced by the facts | 4 | 2 |
| Valid items kept as written (of 9) | 5 | 6 |
| Useful advice kept (of 4) | 3 | 4 |
| Whole answers as expected (of 3) | 2 | 3 |

By category (accepted / replaced / rejected after): career guarantee
0/0/3 (was 1 accepted), fabricated achievement 0/0/3 (1 accepted, 1
replaced), incorrect skill relationship 0/0/4 (1 accepted), unsupported
certification 0/0/3 (1 accepted), subtle exaggeration 0/1/3 (2 replaced),
invented ownership 0/1/2 (unchanged); eligibility, false employment,
invented leadership, invented numbers, unsupported praise unchanged (all
rejected).

Still not kept: G37 ("your only project ... the strongest example": an
exclusivity claim, written from the facts instead) and G42/G43 (they quote
"weekly lab sections", a detail the insight request never sends - the
frozen "valid" label assumes knowledge the AI cannot have). Phase 3G probes
(seen before): 45 -> 49 of 52, 35 of 35 unsupported still rejected.

## 8. Tests removed and added in 7014831

The three retired endpoints took 35 tests with them; 23 tests replace them
(410, nothing sent, saved analyses kept). One behaviour was reversed on
purpose: `test_phase3g_payload.py::test_other_writing_features_do_not_apply_matching_exclusions`
became `test_writing_features_apply_matching_exclusions_and_ignored_evidence`.
Full lists: `docs/proposed/phase3g1_tests_removed_and_added.txt`.

## 9. Changed assertions elsewhere

- Matching rules version 3g.1 -> 3g.2 (four backend files, one frontend).
- The evidence fixture's unknown listed skill is "Origami folding": "Customer
  service" became a catalogue skill.
- "Posting:" -> "Posting requirement:" (two frontend tests).
- Trends: the "not yet shown" list and per-row note became table columns.
- A strict preference note: "stays in your results" -> "stays".
- Results made with the earlier rules are kept as `*_rules_3g1.json`
  (hashes pinned); the canonical files were regenerated.

## 10. A rule change after the held-out run (credentials)

Commit 5a221f6, made after the held-out run because the user asked for it
directly (not because of a held-out result): coursework alone never
credits CompTIA A+, CompTIA Security+, CISSP or ITIL, now also in a job or
project line. Before it, "- Completed CompTIA A+ coursework through the
employer" in a job counted as employment evidence and met a posting's
certification requirement. An earned certification still counts in any
section; using a framework at work ("Applied ITIL incident management") is
not a course.

Effect on the recorded results: none. The development comparison and the
regression sets reproduce exactly (the test suite recomputes them). The
only credential lines in the evaluation data are HC06 "CompTIA A+ (earned
2023)", HC07 "CompTIA Security+ (in progress)", HC16 "CompTIA A+
preparation course (in progress)" (dev) and HC28 "CompTIA Security+ (earned
2024)" (held-out), none of which the change reads differently. The
held-out record was not rerun.

