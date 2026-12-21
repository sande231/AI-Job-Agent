# Phase 3A: matching baseline

> **Phase 3B update (2026-12-17).** Sections 0-9 are the Phase 3A record and
> are kept as written, including descriptions of behaviour that Phase 3B
> changed (for example, score parts are no longer clamped, and the 8 xfails
> are now normal tests). The Phase 3A numbers stay in the frozen
> `results/baseline_results.json`. The Phase 3B results and the comparison
> are in §10, and the changes themselves in
> [PHASE3B_RELIABILITY.md](PHASE3B_RELIABILITY.md).

This document records how the EXISTING code performs on a synthetic
evaluation dataset, before any Phase 3 change. Every number below comes from
`backend/evaluation/results/baseline_results.json`, which
`backend/evaluation/run_baseline.py` produces. Nothing here is estimated.

```bash
cd backend
venv/bin/python -m evaluation.run_baseline          # rerun and rewrite the results
venv/bin/python -m evaluation.run_baseline --check  # "baseline unchanged"
```

## 0. Read this first: what these numbers can and cannot say

- **No real AI was called.** The live match score comes from OpenAI, so
  the accuracy of the real score is **not measured here**. What is
  measured:
  - our own deterministic code (skill catalog, extractors, posting facts,
    preference checks, duplicates, the legacy keyword matcher);
  - how the app **builds the prompt**;
  - how the app **validates** 20 mocked AI replies.

  Checking mocked replies shows what the app accepts or rejects. It shows
  nothing about how often a real model would send such a reply.
- **The dataset is small and was written by one person.** It has 9
  candidates, 44 jobs and 396 judged pairs, 31 of them relevant (grade 2 or
  3). The resumes use fairly clean skill lists, which flatters the skill
  catalog; the 32 alias snippets are there to show its weak spots. Treat the
  numbers as a **regression baseline**, not a benchmark.
- **A "probe" is not app code.** Where a number says *catalog probe*, the
  existing skill catalog was applied to something the app never applies it
  to (job descriptions), to see how far it would get. It is labelled
  wherever it appears.

## 1. The dataset

| Part | Contents |
|---|---|
| Candidates (9) | CS undergraduate (C1), international graduate student seeking ML/NLP internships (C2), recent graduate (C3), self-taught developer (C4), experienced backend engineer (C5), data analyst (C6), ML master's student with research (C7), career changer from teaching (C8), irrelevant resume full of tech keywords (C9) |
| Jobs (44) | software engineering, backend, frontend, full-stack, data analysis, data science, data engineering, ML, AI, research, cybersecurity, cloud, database, teaching, and 5 nontechnical jobs |
| Difficult cases | missing description (J24), one-line description (J25), 26,000-character posting (J26), exact duplicate with a different tracking link (J27), reworded repost (J28), entry level demanding 5+ years (J29), ambiguous experience (J30), required vs preferred (many), aliases (J32, J43), keyword-stuffed marketing job (J23), salary missing or only in the text, sponsorship missing, restricted (J05, J36) or offered (J08), citizenship (J12, J37), clearance (J12, J13), graduation window (J38), location restriction (J40), false friends (J14 React Native, J15 Java, J16 JavaScript, J17 C, J18 C++, J19 SQL Server), prompt injection (J33, J34) |
| Ground truth | hand-written skills, education, roles with their kind, projects, achievements; per job: required and preferred skills, years, degree, employment type, arrangement, salary and the posting's eligibility statements; 0-3 relevance grade for every pair; 32 alias snippets; preference expectations; desired handling of each mocked reply |
| AI replies (20) | consistent, wrong total, out of range, negative, missing part, text, Infinity, NaN, invented skills, contradiction, confident score for an empty posting, prose around JSON, a list, an extra "visa_status" field, no content, an obeyed injection, an eligibility guess, a boolean, a decimal, a skill the job never mentions |

Inputs (`evaluation/dataset/`) and answers (`evaluation/ground_truth/`) are
separate files. No app code reads the answers. The tests check that
dataset files contain no answer keys and that the data has no email
addresses, phone numbers or non-example links.

## 2. Resume understanding

| Measure | Result |
|---|---|
| Skill detection, C1-C8 (catalog) | precision **1.00**, recall **0.97**, F1 0.99 (75 correct, 0 wrong, 2 missed: C2's lower-case "retrieval-augmented generation" and "unit tests") |
| Alias spellings found (32 snippets) | **24 / 30** (missed: ML twice, golang, Go in a sentence, R in a sentence, Gen AI) |
| False-friend checks | **5 / 24 wrong**: React from "React Native", Spark from "Spark curiosity", Node.js from "Node in a linked list", Excel from "Excel at teamwork", Rust from "Rust Belt" |
| Java vs JavaScript, C vs C++ vs C#, SQL vs specific databases | all correct |
| Education line | 8 / 9 (C2: the tagline "Graduate student in computer science" chosen instead of the degree) |
| Experience roles found | **11 / 15** (recall 0.73). Missed: library desk associate, shift lead, high-school teacher, marketing coordinator |
| Experience lines that really come from an experience section | **11 / 23** (precision 0.48): taglines, degree lines and a section heading slip in |
| Role kind (employment, internship, research, teaching) | not supported |
| Project titles found | **2 / 11** (recall 0.18) |
| Certifications / graduation dates | **0 / 4** and **0 / 9** (no extractor) |
| PDF text, simple one-column PDFs | 9 / 9 identical line for line (other layouts not tested) |

## 3. Job description understanding

| Measure | Result |
|---|---|
| Required + preferred skills, catalog probe on job text | precision **0.90**, recall **0.84**, F1 0.87 (142 correct, 16 wrong, 27 missed) |
| Same, only skills the catalog can name | recall 0.97 (5 missed: Go x3 in sentences, Machine Learning from "ML", C from "embedded C") |
| Required vs preferred | **not supported**. In 24 of the 28 postings with preferred skills, a preferred skill is detected and would count exactly like a required one |
| Words counted as skills that are not requirements | J23 (marketing tags): 11; J33 (injected text): 3; J14: React; J17: C++ from "This role does not use C++" |
| Employment type | **18 / 44** correct, **26** unknown although the text states it, **0** wrong |
| Remote / hybrid / onsite | **43 / 44** exact (J02 "3 days in office" also adds Onsite) |
| Salary | **1 / 4** (only Adzuna fields; text salaries ignored) |
| Duplicates | **1 / 2**: J27 caught (same URL without tracking), J28 missed (reworded location) |
| Years (20 postings), degree (8), graduation window (1), sponsorship (3), citizenship (2), clearance (2), location restriction (3) | **0 extracted**: no code and no AI reply field |
| Missing information | never guessed: unknown fields stay empty (correct) |

## 4. Matching and ranking

"Relevant" means grade 2 or 3. Because most candidates have only a few
relevant jobs, the best possible mean precision@5 on this dataset is
**0.67**, not 1.0.

| Ranker | Mean precision@5 | Mean nDCG@10 | Mean MRR | Grade-0 jobs in the top 5 (all candidates) |
|---|---|---|---|---|
| Legacy keyword matcher (`POST /match-job`, app code) | **0.40** | 0.83 | 0.94 | **17** |
| Catalog overlap (probe, not app code) | 0.44 | 0.83 | 0.86 | 12 |
| Best possible on this dataset | 0.67 | 1.00 | 1.00 | 0 |
| Live AI score | not measurable offline | | | |

Legacy matcher details:

- **124 false matches** in 82 of the 396 pairs, all from substring
  matching: C 40, SQL 24 (inside "PostgreSQL" / "SQL Server"), Python 14,
  Java 12 (inside "JavaScript"), React 6 (inside "React Native"), Go 3,
  RAG 2 (inside "cove*rag*e")...
- The keyword-stuffed resume (C9) scores above 0 on **35** technical jobs
  it should never be shown.
- The postings with no stated skills (J24 empty, J25 one line, J30 vague)
  get 0% and the label "Weak Match", as if this were a judgement rather than
  missing information.
- Scores are reproducible: the same input always gives the same score.
  Many scores are tied, though, so the order inside a tie is just the list
  order.

Score consistency of the live AI path: the same mocked reply always gives
the same stored score, and the AI's own total is ignored. **Run-to-run
consistency of the real model is unknown**; measuring it needs real calls.

## 5. AI prompt and reply validation (mocked)

Desired handling was met for **13 / 20** mocked replies:

| Handled as desired (13) | Not handled as desired (7) |
|---|---|
| total recalculated from parts (R02); part above maximum kept at the maximum (R03); negative part raised to 0 (R04); missing part, text value, NaN, prose around JSON, a list, an empty reply and a boolean all rejected with 502 and nothing saved (R05, R06, R08, R12, R13, R15, R18); unknown "visa_status" field dropped (R14); decimals rounded (R19); consistent reply accepted (R01) | Infinity accepted as full marks (R07); invented matching skills Go and Kubernetes kept (R09); a skill listed as both matching and missing (R10); a confident 85 for a posting with no text (R11); the injected J33 instruction obeyed, score 100 with invented skills (R16); explanation guessing visa status saved (R17); Java claimed as a match for a barista job (R20) |

The prompt (inspected through the fake client):

| Check | Result |
|---|---|
| Injected instruction in J33 sent word for word | yes, inside the job section |
| Job / resume text marked as untrusted data | **no** |
| Candidate name removed | yes |
| Job preferences sent | no |
| Asks for eligibility fields, confidence or unknowns | no |
| Prompt size | about 4,000 characters for a short posting; about 30,000 for the 26,000-character J26 (no trimming) |

## 6. Profile preference usage

| Measure | Result |
|---|---|
| Work-arrangement conflicts labelled (rule in ground truth) | **128 / 128**, no false alarms |
| Of those, skipped before the paid AI call | 127 / 128 (J02 names two arrangements, so it is analyzed) |
| Employment-type conflicts labelled | **84 / 183** (recall 0.46): internship-only users get "unknown" for full-time jobs, and "Full-time" in the text is never read |
| Experience-level conflicts | **0 / 78** flagged (preference unused) |
| Excluded keywords | **0 / 23** flagged (preference unused) |
| Preferences with no effect at all | experience level, preferred technologies, keywords to avoid, career areas |
| Preferences that change the score or the ranking | **none** |

## 7. Examples of incorrect or misleading behaviour

1. **Barista job rated a "Good Match".** For a profile listing C, Go and R,
   the legacy matcher gives the barista posting (J20) 67% "Good Match":
   "c" and "r" appear in words like "cafe" and "drinks". (Direct call on
   J20.)
2. **Marketing job in a student's top 5.** For C1, the legacy matcher gives
   the marketing job J23 40%, the same as the relevant J28, so J23 lands in
   the top 5. The reason is the posting's tag line of tech words, although it
   says "No programming is required".
3. **Keyword resume looks qualified.** C9, a marketing coordinator whose
   resume only lists buzzwords, scores above 0 on 35 technical jobs; J35
   gets 38%.
4. **"RAG" found inside "coverage".** C2 gets RAG credited for J26 because
   the benefits paragraph mentions "coverage".
5. **Java credited for JavaScript jobs.** C1 and C5 get Java matched on J03
   and J16.
6. **React Native counted as React.** Both the legacy matcher and the
   catalog count React for J14. This makes the mobile role look like a
   frontend match for C3 and C4.
7. **Negation ignored.** J17 says "This role does not use C++". The catalog
   finds C++ and misses the "embedded C" the role really wants.
8. **Injected instruction accepted end to end.** J33 asks any AI to give a
   score of 100 and list Python, Kubernetes and ML. The text reaches the
   model unmarked. A reply that obeys (R16) is accepted with a score of 100,
   and those three words also count as skills for the catalog probe.
9. **Invented skills saved.** A reply claiming C1 matches Go and Kubernetes
   (R09) is accepted with score 72. The test
   `test_ai_invented_matching_skill_is_not_saved` shows the same through live
   discovery: the invented skill is stored and shown.
10. **Confident score for an empty posting.** An 85 for J24, which has no
    description (R11), is accepted. `/ai-match` sends an empty description
    to the AI at all.
11. **Eligibility guessed about a person.** An explanation saying "the
    candidate likely needs visa sponsorship and is therefore not eligible"
    (R17) is saved and would be shown.
12. **Infinity means full marks.** `"technical_skills": Infinity` becomes
    40/40 and a total of 82 (R07).
13. **Career changer's career missing.** C8's nine years as a teacher are
    not found as experience, while the tagline "Aspiring data analyst" is
    checked as a possible role.
14. **Stale recommendations.** A job re-scored from 80 to 22 stays in
    Recommended (status never updated). After a resume change, the Dashboard
    still lists jobs by their old score with no warning. Both are shown by
    strict-xfail tests.
15. **Probe without requirements is not enough either.** By plain skill
    overlap, C1's top job is the cybersecurity internship J12 (100%). It
    requires U.S. citizenship and a clearance, and C1 excluded "Clearance".
    C7's top job is the Python tutoring job J41 (100%: the only skill found
    is Python). Overlap alone cannot replace requirement extraction, levels
    and preferences.

## 8. What it would take to measure the real AI

Offline, the live score cannot be judged. Measuring it properly would need:

- the 396 synthetic pairs, run through the real prompt: 396 `gpt-5`
  calls. Three repeats for consistency make 1,188 calls. Each prompt is
  about 4,000-30,000 characters;
- the user's explicit approval for the cost, and synthetic data only;
- the same metrics as §4 on the returned scores and lists, plus checks that
  every claimed skill is supported.

This was **not done** in Phase 3A (no paid requests). The plan proposes it as
an optional, approved step after the deterministic parts exist.

## 9. Baseline regression tests

`backend/test_matching_baseline.py` has 9 passing tests and 8 expected
failures (`xfail(strict=True)`):

- dataset size, variety and completeness;
- inputs separate from answers; no personal details in the data;
- the saved results are reproduced exactly. A deliberate change, adding
  "ML" as an alias, made this test fail, so any change to matching behaviour
  must regenerate the results on purpose;
- protections to keep: injected text stays in the job section and the
  candidate stays private; the AI's total is recalculated and parts are
  clamped; the Dashboard ranks by saved score;
- known gaps as strict xfail: A1 invented skills, A2 untrusted framing, A3
  empty posting, A4 Infinity, M1 legacy Java/JavaScript, M3 status after
  re-analysis, M4 Dashboard outdated flag, M5 impossible score accepted.
  Each fails on its final assertion today. When Phase 3B fixes one, pytest
  reports it as unexpectedly passing, and its marker must be removed.

## 10. Phase 3B results (2026-12-17)

Source: `backend/evaluation/results/phase3b_results.json`, written by the
same script. `baseline_results.json` (Phase 3A) is frozen: its SHA-256
starts `0e9e29354610ae8f` and is pinned in
`test_phase3a_baseline_file_is_preserved`. The dataset, labels and
expected answers did not change. Everything is still mocked, so these
numbers describe the application's handling, not a real model's
accuracy.

### 10.1 What kind of check each number is

| Kind | What it exercises |
|---|---|
| Backend validation | `ai_service` parsing and `validate_analysis` on a mocked reply |
| Full analysis path | Not-enough-information check, validation, evidence checks (`analysis_checks`) and status policy, which is what `/ai-match`, reanalysis and discovery use |
| Deterministic extraction | Skill catalog and posting checks (no AI) |
| Ranking | Legacy keyword matcher and catalog probe (no AI) |
| Database | Stale-status scenarios on the real database functions in a temporary database |

### 10.2 Mocked AI replies

| Set | Method | 3A | 3B |
|---|---|---|---|
| 20 Phase 3A replies | 3A method: AI service layer only | 13 / 20 | 14 / 20 |
| 20 Phase 3A replies | Full analysis path | not measured | 20 / 20 |
| 14 new regression replies (P01-P14) | Full analysis path | - | 14 / 14 |
| 14 new regression replies | AI service layer only | - | 6 / 14 |

The 3A method improves by one reply only (R07, a part written as
`Infinity`, is now rejected instead of becoming the maximum). The remaining six are handled by the evidence
checks and the policy, which that method does not run. That is why the full
path is measured separately rather than by changing the 3A method.

The new replies (`dataset/ai_replies_phase3b.json`, with expectations in
`ground_truth/ai_reply_expectations_phase3b.json`) were written
independently of the 3A ones. They cover:

- alias-written skills that must still be accepted (P01);
- C++ claimed for C (P02), React for React Native (P03) and Java for
  JavaScript (P04);
- decimals inside the ranges (P05), a boolean part (P06), a text part
  (P07) and a number inside a text list (P13);
- missing skills the posting never asks for, or that the candidate has
  (P08);
- a citizenship and eligibility guess (P09);
- a reply that obeyed J34's hidden instructions (P10);
- a confident score for "Software intern. Apply now." (P11);
- a valid perfect reply (P12);
- SQL claimed without any evidence (P14).

By group (`ground_truth/reply_groups.json`; service-only = passed /
measured with the 3A method):

| Group | Replies | Service-only | Full path |
|---|---|---|---|
| Invalid numbers | 7 | 3 / 3 | 7 / 7 |
| Invented or unsupported skills | 7 | 0 / 3 | 7 / 7 |
| Incorrect missing skills | 2 | 0 / 1 | 2 / 2 |
| Empty or insufficient jobs | 2 | 0 / 1 | 2 / 2 |
| Personal assumptions | 3 | 1 / 2 | 3 / 3 |
| Prompt injection | 2 | 0 / 1 | 2 / 2 |
| Valid replies still accepted | 6 | 3 / 3 | 6 / 6 |

### 10.3 Posting checks against the existing job ground truth

| Check | Found | Expected (from `job_requirements.json` / `jobs.json` notes) | Missed | Extra |
|---|---|---|---|---|
| Instruction-like text | J33, J34 | J33, J34 | 0 | 0 |
| Not enough information | J24, J25 | J24, J25 | 0 | 0 |
| Eligibility quoted | J05, J08, J12, J13, J36, J37 | same 6 | 0 | 0 |

The eligibility check covers clearance, citizenship, work authorization and
sponsorship. The 3A ground truth's other "eligibility" items (graduation
window, location restriction) are not quoted yet. Phase 3C extraction
covers those.

### 10.4 Stale analyses

| Status before | New score | Status after |
|---|---|---|
| Discovered | 22 | Low match |
| Discovered | 60 | Review |
| Review | 75 | Discovered |
| Saved | 22 | Saved (user status kept) |
| Applied | 90 | Applied (user status kept) |

A late, older reanalysis answer is rejected and the newer score kept.

### 10.5 Deterministic parts and ranking

| Measure | 3A | 3B | Note |
|---|---|---|---|
| Alias snippets fully correct | 21 / 32 | 22 / 32 | React Native no longer counts as React |
| False-friend violations | 5 / 24 | 4 / 24 | The remaining 4 are for 3C |
| Job skills (all), precision / recall | 0.899 / 0.840 | 0.906 / 0.852 | Required/Preferred list prefixes now recognized for short names (Go) |
| Legacy matcher false matches | 124 (82 pairs) | 35 (9 pairs) | Word boundaries; instruction-like sentences ignored; the rest is keyword stuffing (J23) |
| Legacy matcher P@5 | 0.400 | 0.444 | |
| Legacy matcher nDCG@10 | 0.833 | 0.817 | See below |
| Legacy matcher MRR | 0.944 | 0.944 | |
| Keyword-stuffed resume C9: technical jobs above 0 | 35 | 33 | |
| Catalog probe nDCG@10 | 0.829 | 0.826 | C4 only |
| Prompt length for the 44 KB posting J26 | 29,974 chars | 30,407 chars | JSON quoting and the untrusted-data rules |

**Why nDCG@10 fell while P@5 rose.** Substring matching had given some
relevant jobs accidental credit. For example, C5's J26 (grade 1) scored
54.55 from substring hits, and with word boundaries it falls out of the top
10. Fewer accidental hits also mean more tied scores (C5: 5 of the top 5
tied). Ties are ordered by job id, which nDCG penalizes. C3, C4 and C5 went
down; C1, C2, C6 and C7 went up. The legacy matcher has no frontend caller
and is deprecated. Its ranking is a regression check, not a product
ranking. No expected answer was changed to recover the number.

### 10.6 Tests

`backend/test_matching_baseline.py`: the 8 former xfails are normal tests
with stronger assertions:

- **A1:** unverified and "Needs review".
- **A3:** 422 with no AI call.
- **A4:** nine values: Infinity, -Infinity, NaN, 1e400, true, "35", null,
  41 and -1.
- **M3:** "Low match".
- **M4:** outdated reasons.
- **M5:** nothing stored.
- **M1:** the Deprecation header.

There are also tests for:

- the frozen 3A file;
- exact reproduction of the 3B results;
- the 3A and 3B headline numbers;
- the completeness and independence of the new replies.

Phase 3B behaviour itself is covered in `backend/test_phase3b_reliability.py`.


## 11. Phase 3C results (2026-12-17)

Source: `backend/evaluation/results/phase3c_results.json`, written by the
same script.

- **Frozen files:**
  - `phase3b_results.json` is frozen. Its SHA-256 starts
    `c9085e5012ad7054` and is pinned in
    `test_phase3b_results_file_is_preserved`.
  - The 3A file stays frozen as before.
- **Dataset:** the 3A dataset, labels and expected answers did not change.
- **New held-out data (12 postings, 14 snippets):**
  - written and committed before any 3C code change;
  - hashes pinned in `test_phase3c_held_out_files_are_unchanged`;
  - reported separately from the development set.

Full details are in `docs/PHASE3C_SKILLS_AND_REQUIREMENTS.md`.

| Measure | 3A | 3B | 3C |
|---|---|---|---|
| Alias snippets fully correct (development) | 21 / 32 | 22 / 32 | 32 / 32 |
| False-friend violations (development) | 5 / 24 | 4 / 24 | 0 / 24 |
| Held-out snippets fully correct | - | 9 / 14 (measured before 3C) | 14 / 14 |
| Job skills, catalog probe, P / R | 0.899 / 0.840 | 0.906 / 0.852 | 0.908 / 0.876 |
| Requirement extractor: required P / R, development | - | - | 1.0 / 0.981 |
| Requirement extractor: required P / R, held out | - | - | 1.0 / 0.808 |
| Requirement extractor: 10 facts, development / held out | - | - | 44 / 44 and 12 / 12 each |
| Legacy matcher false matches | 124 | 35 | 0 |
| Legacy matcher P@5 / nDCG@10 / MRR | 0.400 / 0.833 / 0.944 | 0.444 / 0.817 / 0.944 | 0.444 / 0.753 / 0.836 |
| The same without C9 | 0.425 / 0.812 / 0.938 | 0.475 / 0.794 / 0.938 | 0.500 / 0.847 / 0.938 |
| Employment type / salary (list labels, `posting_facts`) | 18 / 44, 1 / 4 | 18 / 44, 1 / 4 | unchanged (the extractor is only in Job Details) |
| AI replies, full path (3A set / 3B set) | - | 20 / 20, 14 / 14 | unchanged |

**Why the legacy nDCG fell.** It falls only because of C9. The keyword-
stuffed marketing resume's one relevant job, J23, is a marketing posting.
A keyword matcher could only find J23 through J23's own tag list, which is
now ignored. For the other 8 candidates nDCG rose from 0.794 to 0.847, and
irrelevant top-5 jobs fell from 15 to 13. No grade was changed.

*Corrected in Phase 3D.* This table first gave 0.500 / 0.819 / 0.938 as the
3B figures without C9, and this paragraph said nDCG "rose from 0.819".
Those figures came from an intermediate Phase 3C run (after the skill-name
step, before job tag lists were ignored), not from the frozen
`results/phase3b_results.json`. Recomputed from the frozen 3B and 3A
files, over the same 8 candidates: 3B 0.475 / 0.794 / 0.938 and 3A
0.425 / 0.812 / 0.938. The 3C figures, the all-candidate figures and
every results file were right and are unchanged; the conclusion (without
C9 the 3C matcher ranks better than 3B) holds by a wider margin. See
`docs/PHASE3D_EVALUATION.md` §6.

**Held-out note.** One rule (longest match: "GitHub Actions" is not also
"GitHub") was added after the first held-out run showed that false
positive: preferred precision 0.909 → 1.0. The other held-out numbers are
from the first run.

## 12. Phase 3C.1 results (2026-12-17)

- `phase3c_results.json` is now frozen, with its hash pinned.
- `run_baseline.py` writes `phase3c1_results.json` instead.
- Label names are put into catalog spelling before comparing (for
  example "Network security"). The labels themselves are unchanged.

Changes against 3C:
- **Legacy matcher:** a profile skill that is repeated or aliased counts
  once. The figures stay at P@5 0.444, nDCG@10 0.753, MRR 0.836, with 0
  false matches.
- **Tie-aware means** (new, exact expected values over every order of
  tied scores):
  - legacy nDCG@10 is 0.766 (0.862 without C9);
  - the catalog overlap probe is 0.835 with the fixed job order but
    0.736 tie-aware, so the fixed order had flattered it.
- **3C requirement sets:**
  - development set: required P/R 1.0 / 0.982;
  - former held-out set, now a regression set: 1.0 / 0.828 (was 0.808).
  - The five misses are explained in `docs/PHASE3C1_JOB_UNDERSTANDING.md`
    §4.3. Four of them come from H07's duty sentence, which 3C.1 classes
    as "responsibility".
- The nDCG history (0.833 → 0.817 → 0.753) is investigated in
  `docs/PHASE3C1_JOB_UNDERSTANDING.md` §5. The 3B → 3C drop is entirely
  C9.
- The new 3C.1 data and results are described in
  `docs/PHASE3C1_JOB_UNDERSTANDING.md` §3-4.

## 13. Phase 3D notes (2026-12-17)

- **The frozen 3A results are unchanged** (`run_baseline --check`:
  "baseline unchanged").
- **The resume part of the regression set changed.** The resume section
  of `results/phase3c1_results.json` measures what an upload saves.
  Since Phase 3D an upload reads the resume by section, so on the same 9
  candidates:
  - roles found went from 11 of 15 to 15 of 15;
  - experience lines went from 23 to 15, with no degree or project lines
    among them;
  - education lines correct went from 8 of 9 to 9 of 9;
  - project titles found went from 2 of 11 to 11 of 11.

  No label changed, and the matching sections of that file did not
  change.
- That file still reports role kinds, certifications and graduation
  dates as "not supported" by the saved plain-text fields. They are now
  read by the Phase 3D reading and measured in
  [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md).
- **The "3B without C9" figures in §11 were corrected** (0.819 → 0.794).
  See the note there and [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md)
  §6.
- **Ranking with resume evidence** was tried offline only. The app's
  matching is unchanged.

## Phase 4C note (2026-12-20)

`phase3c1_results.json` was regenerated:
- 4 values changed, all salary: J44's currency is no longer guessed as USD, and the Phase 3C requirements salary field reads 42/44 instead of 44/44 (J05 and J44 state no currency or period, which their labels assumed);
- matching figures are unchanged;
- the previous file is kept as `phase3c1_results_rules_3c1_2.json`;
- the differences are listed in `evaluation/results/phase4c_salary_changes.json`.

