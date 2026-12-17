# Phase 3A: matching baseline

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
