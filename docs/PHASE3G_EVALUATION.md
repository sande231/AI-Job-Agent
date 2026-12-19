# Phase 3G evaluation

Phase 3G measured three things, all on synthetic data:

1. **Ranking**:
   - D4 (the default) against D2 and D5, on a fresh dataset under a
     selection rule committed before any comparison;
   - the effect of the Phase 3G engine change (transferable experience
     and eight catalog skills).
2. **Claim checks** on AI career insights: hand-written probe sentences
   run through the server checks. No real model was called.
3. **Timing** at 100 and 1,000 jobs, cold and warm.

**Authorship.** The examples, the grades, the probes, the rules and the
code all come from one author (Claude, in this project). This is **not an
independent evaluation**, and none of the numbers is a real-world
accuracy figure.

Reproduce (from `backend/`):

```
venv/bin/python -m evaluation.phase3g --check          # 3G dev + 3F dev + 3E dev + 3A (C2, C9)
venv/bin/python -m evaluation.phase3g_claims --check   # the 52 original probes
venv/bin/python -m evaluation.phase3g_claims --fresh   # the 36 fresh probes (prints)
venv/bin/python -m evaluation.phase3f --check
venv/bin/python -m evaluation.phase3e --check
venv/bin/python -m evaluation.benchmark_phase3g        # timings (writes results/phase3g_benchmark.json)
```

---

## 1. Ranking

### Written before any comparison (commit `670a99e`)

- `evaluation/ground_truth/phase3g_selection_rule.md`: the policies, the
  metrics, the decision limits and the held-out procedure.
- Dataset: 12 candidates × 46 jobs (`candidates_phase3g_{dev,heldout}.json`,
  `jobs_phase3g.json`), split **by candidate**:
  - dev: GC01–GC07;
  - held-out: GC08–GC12.

  | Group | Dev | Held-out |
  | --- | --- | --- |
  | Student | GC01 (strict internships), GC06 (no preferences, no career area) | GC08 (strict internships) |
  | Career changer | GC02 (bookkeeper → data), GC07 (teacher → IT support) | GC09 (nurse → healthcare data) |
  | Nontechnical | GC03 (retail supervisor) | GC10 (administrative, strict remote) |
  | Experienced | GC04 (backend, strict location) | GC11 (data engineer) |
  | Recent graduate | GC05 | GC12 (no preferences, no career area) |

- Grades are kept in two parts (`ground_truth/relevance_phase3g.json`):
  - **Q**, the qualification fit, ignoring preferences;
  - **preference judgments** per pair, each with its effect and reason
    from the persona (not one point per conflict);
  - the final grade **G** combines them. Relevance was graded
    independently of D4's one-step penalty.

### Engine change made on development data (rules `3g.1`, commit `0b5338e`)

**FC09 and FC05 were reproduced first.**

- **FC09** (accountant moving into data analysis):
  - FJ22 is "Business Intelligence Analyst", grade 3, asking for "2+ years
    of experience";
  - it was "Worth reviewing" because the Staff Accountant years (5 years
    2 months, another area) left the experience "uncertain";
  - two Strong jobs with a flexible conflict ranked above it.
- **FC05** (marketing coordinator): FJ33 (grade 2) asks for social media,
  Canva and copywriting. None of these was a catalog skill, so nothing
  could be compared.

**Transferable experience.**
- A role in another area now counts toward a **general** number of years
  when **the role itself** shows a skill the posting requires (status
  `transferable`), for example the accountant's Excel work.
- It is never turned into years of that skill. The text says so: "This
  app counts that as related experience - not as years of Excel - and
  whether it counts is the employer's call."
- Exclusions:
  - years of a named skill are never filled this way;
  - listed, project, ignored and excluded evidence does not count;
  - too few months stay "uncertain";
  - the question "Would your other work count…" stays.

**Catalog.** Eight skills were added, found because GC07 (teacher → IT
support) scored 0.098 on dev: no IT-support skill was recognised.
- IT support: Windows, Active Directory, CompTIA A+, Troubleshooting.
- Marketing: HubSpot, Google Analytics, SEO, Canva.
- "Windows" and "Troubleshooting" count only in a skill context, so
  "windows and doors" and "troubleshooting a late bus" are not skills.

Effect of the change under D4, nDCG@10 per candidate. Every other
candidate is unchanged.

| Set | Candidate | Rules 3f.1 | Rules 3g.1 |
| --- | --- | --- | --- |
| 3F dev | FC09 | 0.778 | **1.000** |
| 3F dev | FC05 | 0.972 | **1.000** |
| 3F dev | FC01 | 0.948 | 0.965 |
| 3F dev | FC08 | 0.881 | 0.958 |
| 3E dev | CE05 | 0.873 | 0.876 |
| 3E dev | CE10 | 0.949 | 0.975 |
| 3G dev | GC02 | 0.962 | 0.981 |
| 3G dev | GC06 | 0.813 | 0.835 |
| 3G dev | GC07 | 0.098 | **0.923** |
| 3G dev | GC01 | 1.000 | 0.999 |
| 3A | all | unchanged | unchanged (C2 nDCG@10 0.972, C9 MRR 1.0) |

- The rules 3f.1 results are kept, pinned by hash, as
  `phase3f_dev_rules_3f1.json`, `phase3e_dev_rules_3f1.json`,
  `phase3e_set3a_rules_3f1.json` and `phase3g_dev_rules_3f1.json`.
- `phase3g_dev_rules_3f1.json` was reproduced after the fact from
  `9a6f557`, because the numbers had only been printed during
  development. A first print, taken after the transferable rule but before
  the catalog change, gave D4 0.832.

**Older detection sets.** The new skills appear where the text names
them, but their frozen labels predate these catalog entries:
- 3C.1: D06 "CompTIA A+ preferred" and "Windows … workstations"; D17
  "Salesforce or HubSpot is helpful";
- 3D: R10 "Managed Active Directory accounts"; R17 "Supported Windows
  laptops".

The labels were **not** changed. These count as "extra" detections, so
the reported precision of those tables drops (for example one 3C.1 table
goes from 1.0 to 0.895).

### Development comparison (rules 3g.1, tie-aware)

| Policy | nDCG@10 | P@5 (ceiling) | MRR | R@10 | Empty top-5 slots | Strict violations |
| --- | --- | --- | --- | --- | --- | --- |
| A (reference) | 0.946 | 0.629 (0.629) | 1.0 | 1.0 | 14 | 0 |
| **D4** | **0.953** | 0.629 (0.629) | 1.0 | 1.0 | 6 | 0 |
| D2 | 0.959 | 0.629 (0.629) | 1.0 | 1.0 | 6 | 0 |
| D5 | 0.958 | 0.629 (0.629) | 1.0 | 1.0 | 6 | 0 |

- Qualification-only view (Q, preferences ignored): A 0.913, D4 0.893,
  D2 0.886, D5 0.885.
- Regression sets, nDCG@10:

  | Set | A | D4 | D2 | D5 |
  | --- | --- | --- | --- | --- |
  | 3F dev | 0.903 | 0.931 | 0.931 | 0.932 |
  | 3E dev | 0.867 | 0.870 | 0.870 | 0.865 |
  | 3A | 0.963 | 0.967 | 0.963 | 0.961 |

  On 3A, C2's nDCG@10 is 0.972 under D4, 0.958 under D2 and 0.940 under
  D5.

**Decision (`results/phase3g_decision.json`, committed in `9e18c60`
before the held-out run): D4 stays and nothing is proposed.**
- D2 gains +0.006 and D5 gains +0.005, both below the +0.010 limit.
- Both also change C2 on the 3A set (check 6).

### Held-out run, once (`results/phase3g_heldout_first_run.json`, `93d24ae`)

| Policy | nDCG@10 | P@5 (ceiling) | MRR | R@10 | Empty top-5 slots | Strict violations |
| --- | --- | --- | --- | --- | --- | --- |
| A | 0.753 | 0.32 (0.44) | 0.85 | 0.70 | 11 | 0 |
| **D4** | **0.847** | 0.36 (0.44) | 1.0 | 0.80 | 8 | 0 |
| D2 | 0.796 | 0.36 (0.44) | 0.867 | 0.80 | 8 | 0 |
| D5 | 0.795 | 0.36 (0.44) | 0.867 | 0.80 | 8 | 0 |

Per held-out candidate under D4 (A in brackets):

| Candidate | D4 | A | Note |
| --- | --- | --- | --- |
| GC08 | 1.000 | 0.988 | |
| GC09 | 0.971 | 0.966 | |
| GC10 | 0.782 | 0.745 | |
| GC11 | 0.843 | 0.427 | D2 and D5: 0.587 |
| GC12 | 0.640 | 0.640 | |

The held-out results were not used to choose anything. The script refuses
to run a second held-out pass.

### Weak spots that remain (not fixed, reported)

- **GC06** (statistics student, no career area set):
  - the area is inferred as "research" from the "Research Assistant"
    title, and research is not a neighbour of data analysis;
  - so "Data Analyst Intern" (grade 3) is Limited.
- **GC10** (administrative assistant): no career area covers
  administrative work, and "customer service" is not a catalog skill.
- **GC12** (marketing graduate): "Content Marketing Specialist" (grade 3)
  names no recognised skill (content writing, copywriting).
- P@5 stays below its ceiling on held-out (0.36 of 0.44).

---

## 2. Claim checks (mocked; same author)

Files:
- `dataset/claim_probes_phase3g.json`: 52 probes, frozen in `670a99e`;
- `dataset/claim_probes_phase3g_fresh.json`: 36 probes, frozen in
  `7c8469e`, written after the 3G checks and before any run on them.

The probes cover:
- projects vs employment;
- skill lists vs demonstrated use;
- overstated responsibilities;
- soft praise;
- invented metrics;
- employer claims;
- posting details;
- options credited as matched;
- the two 3F misses;
- paraphrases;
- valid controls.

| Run | Correct | Unsupported not shown | Valid shown as written | Valid replaced by a template |
| --- | --- | --- | --- | --- |
| 52 probes, 3F checks (before) | 27/52 | 13/35 | 14/17 | – |
| 52 probes, 3G word checks | 52/52 | 35/35 | 17/17 | – |
| 52 probes, 3G final (templates) | 45/52 | 35/35 | 10/17 | 7/17 |
| **36 fresh, first run (word checks)** | **25/36** | **13/24** | **12/12** | – |
| 36 fresh, 3G final (templates) | 33/36 | 24/24 | 9/12 | 3/12 |

How to read these rows:

- The 52/52 row is development data: the checks were written while
  reading those probes. The 3F-checks row had 5 more probes unresolved,
  because role facts were never sent; that bug was found and fixed.
- **The honest number is the fresh first run.** The free-text checks
  missed 11 of 24 unsupported sentences:
  - F02, F06, F09, F12 and F13: options, industry experience, deploying,
    lead developer, ran the project;
  - F15, F16 and F17: praise;
  - F25: a testimonial;
  - F28 and F29: unstated team size and on-site.
- **That is why statements about the candidate are now templates.** After
  that change no unsupported sentence is shown (24/24). The 16
  rejected + 8 replaced items are dev numbers, because the fresh set has
  now been seen.
- The cost of templates: valid statements also lose their wording (3 of
  12 fresh, 7 of 17 original). In the 3F insight cases, 76 of 114 dev and
  38 of 57 held-out accepted candidate items are now app-written.
- 3F insight cases: still 100% on dev and held-out. The two 3F soft-praise
  misses are now caught. The 3F results under insights rules 3f.1 are kept
  (`phase3f_insights_dev_rules_3f1.json`).

---

## 3. Timing (synthetic, one machine, order of magnitude)

`results/phase3g_benchmark.json` against `phase3f_benchmark.json`, in ms:

| Measurement | 100 jobs 3F → 3G | 1,000 jobs 3F → 3G |
| --- | --- | --- |
| Discover list, cold | 66.4 → 67.5 | 628.1 → 628.8 |
| Discover list, warm | 18.9 → 19.5 | 181.5 → 183.6 |
| Dashboard, warm | 3.9 → 4.0 | 13.7 → 13.8 |
| Job details | 4.7 → 4.6 | 14.9 → 15.0 |
| Trends API (all saved) | 3.4 → 4.5 | **18.0 → 27.6** |
| Explanation + guidance per job | 0.074 → 0.076 | 0.071 → 0.072 |
| Saved insight read | 1.7 (3G) | – |

Everything is within a few percent of 3F except the trends API. It now
places each job in the scope note (recommended, filtered, moved to
Applications), which is about +10 ms at 1,000 jobs.
