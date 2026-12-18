# Phase 3D: evaluation

How the Phase 3D resume reading, candidate evidence and ranking
experiment were measured. Every number here comes from a committed
results file in `backend/evaluation/results/`. Each can be reproduced
offline: no network, no AI, synthetic data only.

**Read this first.** I wrote the dataset, the labels, the label guide and
the reading rules myself, in one session. The held-out split was written
and pinned (SHA-256) before any rule was written. Even so, the same
author's habits are on both sides.

These numbers show how closely the rules follow the label guide on 32
synthetic resumes. They are **not** an independent human evaluation and
**not** real-world accuracy. Real resumes are messier, and the PDFs here
were generated, not exported from real word processors.

## 1. Data

- **Resumes:** 20 development and 12 held-out synthetic resumes
  (`dataset/resumes_phase3d_{dev,heldout}.json`). They cover:
  - students, transfer and international education;
  - interns, recent graduates and experienced engineers;
  - data, ML research and security;
  - career changers, marketing and nontechnical candidates;
  - overlapping and unclear dates, keyword stuffing, unfamiliar
    technologies and many certifications.
- **Labels** (`ground_truth/resume_labels_phase3d_*.json`, rules in
  `ground_truth/phase3d_label_guide.md`), per resume:
  - sections, education, experience records with kind and dates;
  - projects, certifications, skill evidence kinds, skills not to credit;
  - duration totals, flags and stuffing signals.
- **Focused cases** (`ground_truth/resume_cases_phase3d_*.json`): skill
  evidence, dates, overlap sets, projects, education, certifications,
  unsupported claims and stuffing.
- **18 PDFs** made locally with pypdf, 9 per split:
  - one column, two columns, two pages with a repeated header and
    footer, bullets, spaced headings and missing headings;
  - empty, image-only and corrupted files.
- **Ranking:** the existing 9 candidates × 44 jobs with their frozen
  relevance grades (`ground_truth/relevance.json`). No grade was changed.

Commands (from `backend/`, with `JOB_AGENT_TESTING=1`):

```bash
venv/bin/python -m evaluation.phase3d baseline dev|heldout   # the old extractors
venv/bin/python -m evaluation.phase3d current                # rules 3d.4, both splits -> phase3d_current.json
venv/bin/python -m evaluation.phase3d_ranking --check        # "phase3d ranking reproduced exactly"
venv/bin/python -m evaluation.benchmark_phase3d              # -> phase3d_benchmark.json
```

`test_phase3d_evaluation.py` pins:
- the held-out files and the first-run results;
- the current headline figures;
- the ranking experiment.

## 2. Plain text: before and after

The cells show TP / FP / FN, then F1. "Old" means the extractors before
Phase 3D, on the same data and scored the same way.

| Area | Dev, old | Dev, 3d.4 | Held-out, old | Held-out, 3d.4 |
|---|---|---|---|---|
| Sections | 0 / 0 / 82 | 82 / 0 / 0, 1.0 | 0 / 0 / 48 | 48 / 0 / 0, 1.0 |
| Experience records | 26 / 28 / 13, 0.559 | 39 / 0 / 0, 1.0 | 19 / 17 / 9, 0.594 | 28 / 0 / 0, 1.0 |
| Projects | 4 / 9 / 8, 0.32 | 12 / 0 / 0, 1.0 | 3 / 3 / 1, 0.60 | 4 / 0 / 0, 1.0 |
| Education | 9 / 2 / 16, 0.50 | 25 / 0 / 0, 1.0 | 6 / 1 / 8, 0.571 | 14 / 0 / 0, 1.0 |
| Certifications | 0 / 0 / 12 | 12 / 0 / 0, 1.0 | 0 / 0 / 10 | 10 / 0 / 0, 1.0 |
| Skills | 154 / 4 / 3, 0.978 | 157 / 0 / 0, 1.0 | 63 / 3 / 0, 0.977 | 63 / 0 / 0, 1.0 |
| Evidence kinds | 0 / 0 / 250 | 250 / 0 / 0, 1.0 | 0 / 0 / 103 | 103 / 0 / 0, 1.0 |
| Project technologies | 0 / 0 / 7 | 26 / 0 / 0, 1.0 | 0 / 0 / 4 | 5 / 0 / 0, 1.0 |
| Flags | 0 / 0 / 5 | 5 / 0 / 0, 1.0 | 0 / 0 / 4 | 4 / 0 / 0, 1.0 |
| Exact quotes | - | 286 of 286 | - | 117 of 117 |

The old column's denominators for project technologies (7 and 4) differ
from the new ones (26 and 5). The old reader returned fewer project
records, so fewer technology labels could be compared.

**Field checks** (correct / total, dev then held-out; the old extractors
had none of these fields, so they score 0 except where noted):

| Field | Dev | Held-out |
|---|---|---|
| Experience start, end, kind, organization, part-time | 39 / 39 each | 28 / 28 each |
| Education level, major, status, end | 25 / 25 each | 14 / 14 each |
| Education GPA | 2 / 2 | - |
| Certification status | 12 / 12 | 10 / 10 |
| Project category, team | 12 / 12 each | 4 / 4 each |
| Duration exact months, uncertain records | 100 / 100 each | 60 / 60 each |
| Not credited: rejected (old: 1 / 3, 1 / 4), reason | 3 / 3, 3 / 3 | 4 / 4, 4 / 4 |
| Stuffing: 5 signals | 20 / 20 each | 12 / 12 each |
| Languages | 3 / 3 | 5 / 5 |
| Unlabelled text kept; unrecognized listed skills kept | 20 / 20; 8 / 8 | 12 / 12; 8 / 8 |

**Focused cases** (dev, then held-out):

| Case set | Old | 3d.4 |
|---|---|---|
| Skill evidence | 0 / 20, 0 / 23 | 20 / 20, 23 / 23 |
| Dates | 0 / 14, 0 / 14 | 14 / 14, 14 / 14 |
| Overlaps | 0 / 6, 0 / 6 | 6 / 6, 6 / 6 |
| Projects (records; fields) | F1 0.0 and 0.25; 0 / 2, 0 / 7 | F1 1.0; 23 / 23, 25 / 25 |
| Education | 0 / 8, 0 / 8 | 8 / 8, 8 / 8 |
| Certifications | 0 / 8, 0 / 8 | 8 / 8, 8 / 8 |
| Unsupported claims | 6 / 10, 6 / 9 | 10 / 10, 9 / 9 |
| Stuffing | 0 / 20, 0 / 20 | 20 / 20, 20 / 20 |

Perfect development scores are expected: the rules were written against
that split. The held-out scores below are the more honest measure.

## 3. The first held-out run, reported separately

The held-out split was run once with rules **3d.1** before any fix. The
result is pinned in `results/phase3d_heldout_first_run.json`.

| Area (held-out) | First run (3d.1) | After fixes (3d.2 to 3d.4) |
|---|---|---|
| Sections, experience, projects, skills, evidence kinds, flags | all 1.0 | unchanged |
| Education | 13 / 1 / 1, F1 0.929 | 14 / 0 / 0 |
| Certifications | 8 / 2 / 2, F1 0.80 | 10 / 0 / 0 |
| Skill evidence cases | 22 / 23 | 23 / 23 |
| Education cases | 7 / 8 | 8 / 8 |
| PDF errors | T01 two columns: 2; T12 bullets: 4; T03 missing headings: 3 | T03 missing headings: 3 |

The errors, and the general rule each one led to (rules 3d.2):

1. **T08: "Some college coursework toward a B.A. in Sociology"** was read
   as an education record whose institution was "college". The real
   school (Example Community College) was missed.
   - Rule: a school word counts as an institution only as part of a
     capitalised name.
2. **T12: certifications read as "Cisco Certified Network Associate
   (CCNA) — Cisco"**, with the issuer joined to the name. This gave two
   false positives and two misses, in plain text and in the bullets PDF.
   - Rule: an em dash ends a certification name.
3. **F13: "Teammates handled the Unity front end; I built the Node.js
   leaderboard API".** The line, which has no title separator, was taken
   as a project title, so its clauses were never read as evidence.
   - Rule: a line with no title separator that reads as a sentence is a
     description. Its own clause ("I built …") then counts, and the
     teammates' clause does not.
4. **EH04: "Licence en Informatique"** lost its field.
   - Rule: for the foreign qualifications the rules name (Licence,
     Abitur, Baccalaureate), the field after "en", "de" or "in" is kept as
     written.
5. **T01 two-column PDF:** the education entry (Example Polytechnic
   Institute) and the skill Deep Learning were missed. The PDF had joined
   the "Coursework:" line onto the degree line.
   - Rule: "Coursework:" inside a line starts the coursework.

**Disclosure about T01.** While developing the two-column reading on the
dev PDFs, I also looked at the extracted text of the held-out T01 PDF.
This was before the first held-out run, but its layout may still have
influenced the column rule. The T01 PDF result is therefore not a clean
held-out measurement. Its first-run errors (above) are reported as they
were.

All five fixes are general rules. Each has a focused test on a new
synthetic phrase in `test_resume_understanding.py`. (These tests were
added at the end of the phase, while this document was being written.) No label was changed. After the fixes,
every held-out figure is perfect except the missing-headings PDF
sections. Because the fixes were made after seeing these errors, the
post-fix held-out figures are no longer unseen data. The first run is
the better estimate.

Two later versions changed no dev or held-out result:
- **3d.3** ("Volunteer" in a role's own title) came from the browser
  review, not from an evaluation error.
- **3d.4** came from writing the test for rule 4 above, which showed
  that accented letters ("Mathématiques", "Économie") ended a field of
  study, so the field was dropped. Field names may now contain accented
  letters. The held-out "Informatique" has no accent, so this changed no
  measured result.

## 4. PDF versus plain text

Each split has 6 text PDFs (made from the same resumes as their plain
text) plus an empty, an image-only and a corrupted file.

- **Outcome:** 9 of 9 per split, with or without 3D. Text PDFs give text.
  Empty and image-only PDFs give "no text" with the manual-entry
  explanation. The corrupted file gives a clear error (`PdfStreamError`
  is caught).
- **Errors per layout, dev** (old → 3d.4):
  - one column 39 → 0, two columns 32 → 0, multiple pages 42 → 0;
  - bullets 30 → 0, unusual spacing 28 → 0, missing headings 24 → 5.
- **Errors per layout, held-out** (old → 3d.4):
  - one column 40 → 0, two columns 37 → 0, multiple pages 32 → 0;
  - bullets 30 → 0, unusual spacing 36 → 0, missing headings 31 → 3.
- **Section recall on PDFs:** dev 23 of 28 (0.821), held-out 21 of 24
  (0.875). All the misses are in the missing-headings files, which have
  no headings to find. Their records and skills are still read correctly
  (every other PDF area is 1.0).

The plain text and the PDFs differ only in those sections. Repeated
headers and footers, two columns and page breaks no longer cause errors
in these generated files.

## 5. Ranking: C9 and the offline experiment

`evaluation/phase3d_ranking.py` (results in `results/phase3d_ranking.json`)
runs the unchanged legacy keyword formula and the catalog overlap probe
on all 9 candidates × 44 jobs, C9 included, with three skill inputs:

- **A, profile skills:** what the app uses today. This reproduces the
  production figures exactly (pinned by a test).
- **B, without unsupported skills:** A minus skills the resume shows
  *only* in a keyword list or as an interest, plan, learning, negation
  or a team's tools. Skills the resume never mentions are kept.
- **C, demonstrated only:** only skills the resume shows in projects or
  work.

This is an experiment only. The app's ranking, its scores, the weights
and every relevance grade are unchanged.

### Results

Grades: 2–3 relevant, 1 weak, 0 irrelevant. "Tie-aware" averages over
every order of tied scores, so a fixed job order cannot flatter a
formula.

| Formula, input | P@5 / nDCG@10 / MRR | Tie-aware | Tie-aware without C9 | Irrelevant in top 5 (scored above 0 + unfilled) | Weak in top 5 | Relevant outside top 10 |
|---|---|---|---|---|---|---|
| Legacy, A | 0.444 / 0.753 / 0.836 | 0.467 / 0.766 / 0.836 | 0.525 / 0.862 / 0.938 | 13 (13 + 0) | 12 | 4 |
| Legacy, B | 0.444 / 0.753 / 0.838 | 0.470 / 0.778 / 0.844 | 0.525 / 0.862 / 0.938 | 13 (8 + 5) | 12 | 4 |
| Legacy, C | 0.467 / 0.727 / 0.764 | 0.478 / 0.753 / 0.793 | 0.535 / 0.834 / 0.879 | 13 (7 + 6) | 11 | 5 |
| Catalog probe, A | 0.489 / 0.835 / 0.861 | 0.488 / 0.736 / 0.707 | 0.528 / 0.760 / 0.744 | 10 (10 + 0) | 13 | 4 |
| Catalog probe, B | 0.467 / 0.724 / 0.756 | 0.472 / 0.688 / 0.674 | 0.528 / 0.760 / 0.744 | 11 (6 + 5) | 13 | 5 |
| Catalog probe, C | 0.467 / 0.725 / 0.765 | 0.470 / 0.702 / 0.725 | 0.525 / 0.775 / 0.802 | 11 (5 + 6) | 13 | 6 |

### C9 (the keyword-stuffed marketing resume)

- The resume lists 13 technical skills only in a keyword list (Python,
  Java, JavaScript, React, Node.js, AWS, Kubernetes, Docker, Machine
  Learning, Generative AI, LLMs, SQL, TensorFlow). The reading puts each
  in "Only in a keyword list", with a neutral note. Nothing calls the
  candidate dishonest.
- **With A** (today), the legacy top 5 for C9 is J02, J28, J32, J35 and
  J01. These are technical jobs, all graded 0, scored 30.77 / 23.08 on
  keyword overlap alone.
- **With B**, those 13 skills are not counted. Every technical job scores
  0 for C9, so its top 5 is **unfilled** (5 places with score 0). No
  irrelevant job is recommended to C9 with a score above 0.
- **C9's one relevant job is J23** (Marketing Coordinator). No skill-based
  formula finds it, because C9 has no evidenced marketing skill in the
  catalog. The 3A catalog probe found it only through J23's own tag list,
  which 3C stopped using. Finding J23 needs role and career-area
  matching, which is Phase 3E work.
- **For C1–C8, B is identical to A:** none of them has keyword-only
  skills. B changes only what it should.

### Why C (demonstrated only) is not recommended

C drops skills that are real but simply listed: C1 loses C, SQL, Git,
GitHub, Linux, Data Structures and Algorithms. C2's MRR falls from 0.75
to 0.425, and the legacy MRR over all candidates falls from 0.836 to
0.764. Students list skills they really have without a project line for
each one.

### Recommendation for 3E

- Use B as a filter: skills seen only in a keyword list or as interests
  or plans are shown as "not counted as a match", never silently dropped.
- Keep listed skills.
- Add no new weights.

### Irrelevant top-5 counts versus P@5, and unfilled places

P@5 counts relevant jobs (grade 2–3) among the five places. A top 5 can
miss a relevant job in three different ways, and they mean different
things:

1. an **irrelevant job scored above 0**: a wrong recommendation;
2. a **weak job** (grade 1): neither right nor wrong;
3. an **unfilled place** (score 0): no recommendation at all.

So "13 irrelevant in the top 5" for A and for B are not the same thing.
For B, 5 of the 13 are C9's unfilled places, which a user would see as
"no match", not as a recommended job.

P@5 also has a ceiling. C6, C8 and C9 have only 2, 2 and 1 relevant jobs,
so their best possible P@5 is 0.4, 0.4 and 0.2. The mean of the
per-candidate maximums is 0.667.

### Remaining errors (legacy, A)

| Candidate | Irrelevant in top 5 | Relevant outside top 10 |
|---|---|---|
| C1 | J06 | J38 |
| C3 | J02 | - |
| C5 | J02, J28 | J34 |
| C6 | J02 | - |
| C8 | J43, J02, J28 | J41 |
| C9 | J02, J28, J32, J35, J01 | J23 |

J02 and J28 are backend internships that share many skills with
experienced or non-student candidates. Skills alone cannot see that an
internship is the wrong level for C5. That needs level and preference
matching (3E).

## 6. The earlier "3B without C9" discrepancy

The Phase 3C docs gave the 3B legacy figures without C9 as 0.500 / 0.819
/ 0.938, and said nDCG "rose from 0.819 to 0.847" in 3C. Recomputing from
the frozen files over the same 8 candidates:

| Results file | P@5 / nDCG@10 / MRR without C9 |
|---|---|
| `baseline_results.json` (3A) | 0.425 / 0.812 / 0.938 |
| `phase3b_results.json` (3B, frozen) | **0.475 / 0.794 / 0.938** |
| `phase3c_results.json` (3C) | 0.500 / 0.847 / 0.938 |

The 0.819 came from an intermediate Phase 3C run, after the skill-name
step and before job tag lists were ignored, while C9 still scored 1.0. It
was copied into the "3B" column by mistake.

- **Corrected:** `docs/PHASE3_MATCHING_BASELINE.md` §11 and
  `docs/PHASE3C_SKILLS_AND_REQUIREMENTS.md`, each with a note saying
  what changed.
- **Unchanged:** the results files, the all-candidate figures and
  `docs/PHASE3C1_JOB_UNDERSTANDING.md`, which already used 0.794.
- **Conclusion:** the same, by a wider margin. Without C9, 3C ranks
  better than 3B (nDCG 0.794 → 0.847).

## 7. Performance

`evaluation/benchmark_phase3d.py` → `results/phase3d_benchmark.json`.

- **Inputs:** synthetic resumes. The 100-resume run cycles through the 32
  dataset resumes; the reference month is fixed.
- **Memory:** `tracemalloc` peak, which counts Python allocations only.
- **Times:** wall-clock on this Mac. They vary between runs and give the
  order of magnitude only.

| Workload | Result |
|---|---|
| Reading (`understand_resume`) | 1 resume 0.9 ms; 10 resumes 0.75 ms each; 100 resumes 0.66 ms each (66 ms in all) |
| Full evidence view | 1 resume 14.9 ms (first call: one-time pattern compilation); 10 resumes 0.84 ms each; 100 resumes 0.77 ms each |
| Long resumes | 317 words 5.8 ms (0.11 MB); 1,320 words 22.6 ms (0.30 MB); 5,280 words 109 ms (1.4 MB) |
| 150 listed skills (132 recognised) | 17.5 ms, 0.41 MB |
| PDF reading (`extract_pdf`) | dataset two-page PDF 2.0 ms (0.07 MB); synthetic 10-page PDF (34.8 kB) 33.6 ms (0.45 MB) |

- **Time grows roughly linearly with length.** Nothing is cached between
  requests, and nothing needs to be.
- **No repeated parsing.** An upload reads the resume once, and so does a
  view request (tested). Adding a record reads it twice: once to find the
  record, once to return the refreshed view.
- **No external calls on opening Profile.** The section is a local
  request; the privacy matrix and the browser run both recorded 0 AI
  requests and 0 outbound connections.
- **Bundle:**
  - before 3D, opening Profile loaded 87.3 kB of script; it now loads
    89.0 kB (69.9 kB page and 19.2 kB shared);
  - the Resume understanding section is a separate 25.7 kB chunk (7.2 kB
    gzip), loaded only when opened;
  - CSS grew by about 8 kB;
  - the main bundle is unchanged (511.9 kB).

## 8. Limitations

- **Same author** for the data, the labels and the rules (see the top).
- **The PDFs were generated by a script.** Real resumes from Word, Google
  Docs, LaTeX or design tools have other layouts. Tables, text boxes,
  icons, three columns and unusual fonts were not tested.
- **No OCR**, by design. Scanned resumes need manual entry.
- **Missing headings:** sections cannot be named, although records and
  skills are still read.
- **English first.** Dates in other languages, non-Latin scripts and
  right-to-left text were not tested. A degree from another system keeps
  its own name and is not converted.
- **Foreign degree names.** Only some are recognised. "Grado en
  Ingeniería Informática" is kept as an education record without its
  field, and "Laurea in Informatica" is not recognised as education at
  all (its line stays in the section text). The degree words were not
  widened after the held-out run, to avoid tuning to it.
- **The skill catalog has 132 skills.** Other skills are kept as
  "unrecognized" but get no evidence.
- **The ranking experiment** uses 9 candidates and 44 jobs: too few for
  firm conclusions about weights, which is one reason none were added.
- **Not tested on real devices or with a screen reader.**
