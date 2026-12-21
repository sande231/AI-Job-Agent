# Phase 3C.1: job understanding completion, evaluation expansion, reliability

Date: 2026-12-17. Branch `phase2-ui-redesign` (local only). Starts from
`2490710`, the last Phase 3C commit.

Backup before any change:
- `~/AI-Job-Agent-backups/AI-Job-Agent-all-branches.20261217-182940.after-phase3c.bundle`
- 1,178,326 bytes, mode 600, SHA-256 `d5517779ce2a0bc9…`.
- `git bundle verify` OK. Restored in a temporary folder: fsck clean;
  HEAD and the 3 branch tips match; the trees and all 336 tracked files are
  identical. The temporary restore was deleted.

## 1. Audit of the original Phase 3C specification (before any 3C.1 change)

Classification of every requirement in the Phase 3C.1 brief, against the
code at `2490710`:

- **Done:** already implemented and tested.
- **Thin:** implemented, but insufficiently tested.
- **Partial:** partially implemented.
- **Missing:** not implemented.
- **Defer:** better deferred to a later phase.

### 1.1 Skill catalog (§3 of the brief)

| Requirement | Status | Evidence |
|---|---|---|
| Single shared catalog | Done | `services/skill_catalog.py`, used by resumes, requirements, claim checks and the profile editor |
| Coverage of the 106 listed technologies | Partial | 67 present, 39 missing: Bootstrap, Svelte, Express (only "Express.js"/"ExpressJS"), ASP.NET, Oracle, SQL Server, DynamoDB, Cassandra, Kafka, Airflow, Hadoop, dbt, Snowflake, Databricks, BigQuery, ETL, data pipelines, SciPy, Seaborn, neural networks, embeddings, vector databases, model evaluation, Jenkins, the 7 security items, Salesforce, SAP, ServiceNow, Confluence, Microsoft 365, Google Workspace, communication, project management |
| Counts | Done (measured) | 91 canonical skills, 41 aliases, 7 context-only spellings |
| Skill categories | Missing | Only code comments group the entries; there is no category data |
| Related-skill relationships | Partial | 14 symmetric families (53 pairs) in `services/analysis_checks.py`, used only to label AI claims "related". There are no directional relationships (PostgreSQL → SQL) in the catalog |
| Legitimate aliases only, user skills preserved, unknown technologies left visible | Done | Aliases are spellings of the same skill. `canonical_skill` keeps unknown text as typed. Job Details still shows the full description |
| No "every capitalized word is a skill" | Done | Only catalog spellings are detected |

### 1.2 Skill understanding (§4)

| Requirement | Status | Evidence |
|---|---|---|
| Longest match | Done | `_longer_names` (GitHub Actions, React Native); tested |
| Java/JavaScript, React/React Native, C/C++/C#, GitHub/GitHub Actions, Go, R/R&D, Rust Belt, excel at, spark curiosity, RAG/coverage, Node/Node.js | Done | `test_phase3c_skills.py`, alias snippets 32/32 |
| SQL vs NoSQL | Thin | NoSQL is not a catalog skill; "NoSQL" does not match SQL (word boundary), but this is untested |
| .NET vs ASP.NET | Missing | Neither is in the catalog |
| Match type: exact, alias, related, version, ambiguous, ordinary word | Missing | `detect_skills` returns names only; no match type, no versions ("Python 3.11", "Java 17"), and context-only names without a context are silently dropped rather than reported as ambiguous |
| Directional relationships (PostgreSQL supports SQL; SQL does not prove PostgreSQL), no full credit for related | Missing | Only the symmetric 3B families |

### 1.3 Requirement classification (§5)

| Requirement | Status | Evidence |
|---|---|---|
| Required / preferred / mentioned with quotes | Done | 3C extractor, tested |
| Responsibility (duty sentences, H07) | Partial | Duty-sentence skills land in "other" together with every other mention. There is no responsibilities section or "responsibility" class |
| Company technology, informational mention, unknown | Missing | All are "other" |
| Explicitly not required | Partial | Negation ignores the skill ("We don't use", "No X required"). "Helpful but not required" and "No prior X experience is necessary" are untested |
| Mixed sentences ("Python is required and Java is preferred") | Missing | One class per clause split only on ";", and the preferred cue wins for the whole clause. Checked: that sentence gives Python **and** Java as preferred |
| Instructions, benefits, company background, keyword lists | Partial | Instructions and keyword lists: done. Benefits and company background: no sections |
| Preserve contradictions and ambiguity | Missing | No conflict output |

### 1.4 Logical requirement groups (§6)

| Requirement | Status |
|---|---|
| Any-of ("Python or Java", "React, Angular or Vue", "one of AWS, Azure or GCP"), at-least-N, nested ("Python and either React or Angular"), all-of | Missing: every skill is listed individually |
| Alternative qualifications ("Bachelor's or equivalent experience", "3 years or a master's") | Partial: "or equivalent experience" is a degree flag; "years or a degree" is not represented |
| Alternatives not counted as separate missing skills later | Missing (no groups to use) |

### 1.5 Experience and education (§7)

| Requirement | Status |
|---|---|
| Minimum years, ranges (lower bound), written numbers, "+", "at least" | Done (tested) |
| Maximum years, months ("six months"), entry-level / new graduate wording, internship experience, skill-specific years ("3 years of Python and 1 of SQL"), overall vs area ("5 overall, including 2 in cloud"), explicitly optional experience | Missing: only the first minimum is kept |
| Contradiction (entry-level asking for 5 years) | Missing |
| Degree level, required / preferred / or equivalent | Done |
| Pursuing vs completed, majors, returning student, minimum GPA | Missing |
| Graduation window | Done (month-year ranges) |
| Candidate's own years | Defer (3D, by the brief) |

### 1.6 Employment and location (§8)

| Requirement | Status |
|---|---|
| Internship, full-time, part-time, contract | Done (first one found) |
| Temporary, contract-to-hire, apprenticeship, co-op (as its own type), seasonal, research assistantship; several types at once | Missing (co-op counts as Internship; "temporary role" counts as Contract) |
| Remote / hybrid / onsite | Done (44/44, 12/12) |
| Restriction quote (country, time zone, students only) | Done |
| State residency kept separate from the arrangement ("Remote, but applicants must reside in Maryland") | Partial: the arrangement and a quote, but no structured kind or value |
| Office attendance, relocation, travel | Missing |
| Job board vs description disagreement | Missing |

### 1.7 Compensation (§9)

| Requirement | Status |
|---|---|
| US-dollar hourly / annual ranges, K, "to", job-board fallback, budget not salary | Done (tested) |
| Monthly, weekly, stipend (lump sum), unpaid, several location-specific ranges, original wording | Missing (first amount only; period hour/year only) |
| £ / € / CAD and other explicit currencies; no guessing of ambiguous symbols | Missing: "CAD 65,000 annually", £ and € amounts are not read at all. Every "$" amount is labelled USD, even in a Canadian posting (checked: `extract_requirements` on these inputs) |
| Signing bonus, revenue not salary | Partial: a pay cue is needed, but "a $5,000 signing bonus" next to "salary" would be read as pay |
| No conversion, no annualizing | Done (none is done) |

### 1.8 Eligibility (§10)

| Requirement | Status |
|---|---|
| No sponsorship / will sponsor; citizenship; clearance level | Done |
| Work authorization as its own statement (not implying no sponsorship) | Partial: quoted by `posting_checks`, but the extractor does not report it |
| Current vs future sponsorship, conditional ("may be available") | Missing |
| Citizenship vs permanent residents, export control (ITAR / "U.S. person"), CPT / OPT, student enrollment | Missing |
| Conflicting statements | Missing |
| Nothing inferred about the user; 3B privacy protections | Done (tested in 3B; the extractor only reads the posting) |

### 1.9 Evidence traceability (§11)

| Requirement | Status |
|---|---|
| Quote per skill and fact | Done |
| Exact quotations | **Partial: a 3C quote can be reconstructed.** It joins a heading to a bullet ("Nice to have: Docker"), collapses whitespace and is shortened with "...". The UI presents it in quotation marks as if it were exact |
| Character offsets, source section, rule, ambiguity / conflict flags | Missing |
| Rules versioned | Done (`EXTRACTOR_VERSION = "3c.1"`) |
| HTML, headings, bullets, repeated content | Partial: HTML and bullets are tested; repeated content is not |

### 1.10 Keyword stuffing and ranking (§12)

| Requirement | Status |
|---|---|
| 3A / 3B results preserved | Done (hashes pinned) |
| 3C results preserved | Partial: `phase3c_results.json` is the live file, not frozen |
| C9 kept in the main figures and reported separately | Done for the means (`means_without_C9`); no per-candidate diagnostic section |
| Consistent tie handling | Partial: ties are broken by job order and counted (`top5_with_tied_scores`), but no tie-independent metric is reported |
| Duplicate keywords or aliases cannot multiply credit | **Missing.** The legacy matcher counts a repeated or aliased skill again. Checked: skills ["Python", "python", "Rust"] against "Required: Python." give 2 matches, 66.67% |
| Main application ranking unchanged | Done (the AI score is untouched) |

### 1.11 Evaluation, measurement, performance, UI (§13-16)

| Requirement | Status |
|---|---|
| Phase 3C.1 dataset (100 normalization, 50 ambiguous, 40 jobs, 20 each of alternatives, negation/contradiction, experience/education, salary, eligibility), dev / held-out split frozen before tuning | Missing: 3C has 44 dev jobs, 12 held-out jobs and 46 snippets |
| The 3C held-out set relabelled as a regression set | Missing (it influenced the longest-match rule) |
| Per-category counts with denominators; positives separate from "absent" cases | Partial: fields are "x/44", without separating stated from not-stated |
| Performance at 1 / 44 / 100 / 500 / 1,000 jobs, long postings, memory, unbounded input | Partial: one timing (J26 < 0.1 s); no input limit |
| Lists stay light; opening details makes no AI call | Done (tested) |
| UI: responsibilities, alternatives, richer experience / education / pay / location, eligibility detail, unclear or contradictory notes, exact evidence | Partial: required, preferred, mentioned, 6 facts and ignored text |

### 1.12 Deferred on purpose

- Personalized scoring with groups, years or relationships: 3D, by the brief.
- The candidate's own years of experience: 3D.
- Using the extractor in the main ranking or the AI prompt: 3D.
- Optional AI extraction for unreadable postings (plan §2.2): not in this
  brief; would cost money.

## 2. What Phase 3C.1 added

All of it is deterministic code (no AI, no network). It is shown read-only
in Job Details and changes no score, ranking or status.

- **Skill catalog** (`services/skill_catalog.py`): 132 canonical skills
  (was 91), 93 aliases (was 41), 11 categories, 15 names read only in a
  technical context (was 7: C, R, Go, Spark, Excel, Rust, Node; added
  Bootstrap, Jenkins, Snowflake, Cassandra, Communication, Pandas,
  Express, Oracle), 48 directional "supports" entries and 18 symmetric
  related families. `skill_relation(have, need)` returns
  same / supports / related / none. "Related" never gives full credit.
  Example: PostgreSQL supports SQL, but SQL does not support PostgreSQL.
- **Skill mentions** (`skill_mentions`): longest match first. Each
  mention carries its offsets, its match type (exact or alias), its
  version (Python 3.11, C++17, HTML5) and its category. Ambiguous short
  names are flagged rather than guessed. Pairs tested: Java/JavaScript,
  React/React Native, SQL/NoSQL, C/C++/C#, GitHub/GitHub Actions, Go as a
  verb, R/R&D, Rust/Rust Belt, Excel/"excel at", Spark/"spark curiosity",
  RAG/coverage, .NET/ASP.NET, Node/Node.js.
- **Posting reader** (`services/job_understanding.py`, rules version
  `3c1.2`):
  - Headings and same-line labels; sentences and clauses with offsets.
  - Each technology is classed as required / preferred / responsibility /
    company / not required / informational. A conflict is reported
    instead of choosing.
  - Logic: any, at least N, all, ambiguous and/or, plus degree / years /
    equivalent-experience alternatives. A group is one requirement
    (`requirement_units`).
  - Experience: minimum, maximum and range, years per skill, level,
    internship experience, "no experience needed", and contradictions.
  - Education: level, majors, status, minimum GPA, returning student, and
    the graduation window.
  - Employment types, with job-board conflicts.
  - Location: arrangements, office days, country / state / city /
    time-zone / student restrictions, relocation, travel, and conflicts.
  - Every pay statement in its own currency and period. Stipends and
    unpaid roles are recognised. Bonuses, revenue and budgets are left
    out. Nothing is converted or annualised, and a bare "$" is read as
    USD only with US context.
  - Eligibility statements: work authorization, sponsorship (with
    "now or in the future" and conflicting statements), citizenship and
    permanent residents, clearance, export control, CPT/OPT and
    enrollment. These describe the posting; the user is never assessed.
- **Evidence:** every fact carries the posting's exact words with
  offsets, the section, the rule and the heading.
  - The heading is kept beside the quote, never inside it, so nothing
    normalised is presented as a quote.
  - HTML list items become lines, and repeated lines are read once.
  - A sentence that states several location facts is listed once per
    fact.
- **Limits:** input is capped at 400,000 characters and the text read at
  60,000 (`truncated` is reported). The 3C and 3C.1 rules read one shared
  capped text.
- **`extract_requirements`** keeps every Phase 3C key, so older clients
  work, and adds `rules_version`, `truncated`, `skill_classes`,
  `ambiguous_mentions`, `groups`, `experience`, `education`,
  `employment_types`, `location`, `compensation` and `conflicts`.
- **Legacy matcher** (`services/job_matcher.py`, `POST /match-job`): a
  skill repeated or aliased in the profile now counts once (the audit
  found ["Python", "python", "Rust"] giving 2 matches).
- **UI** (`PostingRequirements.jsx`, `requirements.js`): adds used in the
  work, either/or, years per skill, education details, every pay
  statement, work arrangement with office days, who can apply,
  relocation, travel, eligibility the posting states, and an "Unclear or
  contradictory" note.
  - The heading is shown as "Under …" beside the quote.
  - A sentence behind several facts is quoted once.
  - Empty parts are hidden.
  - The older "Eligibility stated in the posting" section is not repeated
    when the new one is shown.
  - Older responses render as before.

No database change: requirements are computed when a job's details are
opened and are not stored.

## 3. Evaluation data

Written by the same person who wrote the rules (me, the assistant), in
one session. **This is not an independent human evaluation**, and none of
the figures are real-world accuracy.

| Set | Dev | Held-out |
|---|---|---|
| Skill normalization cases | 50 | 50 |
| Ambiguous-word cases | 25 | 25 |
| Snippets (alternatives, negation/contradiction, experience/education, salary, eligibility) | 50 (10 each) | 50 (10 each) |
| Postings (18 families) | 20 (D01-D20) | 20 (K01-K20) |

- The held-out files and the label guide are pinned by SHA-256 in
  `test_phase3c1_evaluation.py`.
- The held-out split was frozen in `98a7a31`, before any 3C.1 rule
  existed. No held-out output was looked at until the recorded first run
  (`3674e99`).
- **However**, I wrote the held-out texts and the rules in the same
  session, with the held-out texts in mind. The held-out numbers are
  therefore optimistic. They are evidence that the rules generalise to
  text I wrote, not to real postings.

Label corrections, recorded in the files:
- D13 (dev) work arrangements changed ["Hybrid"] → ["Hybrid", "Onsite"],
  because the guide says "as in 3C" and 3C keeps Onsite when the text
  says on-site.
- No held-out label was changed.
- The guide says every group carries a class, but the alternative groups
  in the labels have none. The evaluator therefore compares alternatives
  on their options only.

The Phase 3C held-out postings (H01-H12) influenced 3C's longest-match
rule. In 3C.1 they are reported as a **regression set**, not as held-out
data.

## 4. Results

Files:
- `evaluation/results/phase3c1_before_changes.json`: the unchanged 3C
  code (`0bfea21`).
- `phase3c1_heldout_first_run.json`: the first held-out run of the 3C.1
  rules, before any fix (`3674e99`, rules 3c1.1).
- `phase3c1_evaluation.json`: the final results, both splits (rules
  3c1.2).

The first two are pinned by hash; the third is reproduced exactly by a
test. Regenerate with `venv/bin/python -m evaluation.phase3c1`; check with
`--check`.

### 4.1 Held-out: unchanged 3C code → first 3C.1 run → final

| Measure | 3C code | First run | Final |
|---|---|---|---|
| Normalization cases fully right | 15/50 | 47/50 | 50/50 |
| Ambiguous cases fully right | 17/25 | 23/25 | 25/25 |
| Versions read | 0/7 | 7/7 | 7/7 |
| Required skills in postings (P / R) | 0.636 / 0.318 | 1.0 / 1.0 (22) | 1.0 / 1.0 |
| Preferred skills (P / R) | 1.0 / 0.231 | 1.0 / 1.0 (13) | 1.0 / 1.0 |
| Responsibility technologies (R) | 0/23 | 23/23 | 23/23 |
| Informational precision | 0.054 (35 false) | 1.0 | 1.0 |
| Groups found | 0/5 | 5/5 | 5/5 |
| Pay statements | 12/17 | 17/17 | 17/17 |
| Employment types | 5/12 | 12/12 | 12/12 |
| Conflicts found | 0/2 | 2/2 | 2/2 |
| Snippets fully right: alternatives / negation / exp-edu / salary / eligibility | 1 / 2 / 2 / 1 / 4 (of 10) | 9 / 8 / 10 / 10 / 10 | 10 each |
| Exact evidence, postings | n/a | 182/182 | 192/192 |

- "Absent" cases (the label says the fact is not stated) are counted
  separately in the files.
- In the final run every absent case is correct, so no fact was reported
  that the posting does not state. The 3C code once read a minimum number
  of years where none was stated (10/11).
- The final evidence count is higher than the first run's because of the
  per-fact location evidence. All of it is exact.

First-run errors (all fixed in `c6bc58d`):
- Skill cases:
  - N057 "pandas" (lower case);
  - N076 "shell scripting";
  - N082 "embedded C";
  - A039 "R and Python.";
  - A050 "Rust is our main language".
- Snippets:
  - L11 "Go or Rust": Rust and the group were missed;
  - G11 "Spark would be nice to have" and G12 "Rust is optional": not
    read as preferred.
- The fixes are general (context words, an alias, "joined to a confirmed
  skill", preference phrasing), not case-specific. The second run had 0
  errors on both splits.

### 4.2 Dev

- All classes have P = R = 1.0: required 35, preferred 17,
  responsibility 26, company 2, not required 1, informational 5.
- Every field and absent case is correct; evidence is 224/224 exact.
- The unchanged 3C code had required recall 0.629 and responsibility
  0/26 here.

### 4.3 Phase 3C regression set (`phase3c1_results.json`)

- Dev (44 postings): required P/R 1.0 / 0.982; preferred 1.0 / 1.0;
  every field 44/44.
- 3C held-out, now a regression set (12): required P/R 1.0 / 0.828
  (24/29; 3C reported 0.808).
- The five misses:
  - **H07, four misses** (Java, Spring Boot, AWS, REST API). They come
    from "You will design APIs in Java and Spring Boot and run them on
    AWS." The 3C label counts duty technologies as required. 3C.1
    deliberately classes them as *responsibility*, the class the brief
    asked for, so they are found but not "required". This is a label
    convention difference, not a lost skill. The frozen label was not
    changed.
  - **H08, one miss:** "LLMs" in "Join our language team to train and
    evaluate LLMs", read as informational.
- Four labelled skills are outside the catalog (Statistics,
  Accessibility, Community management, Windows), so they cannot be found
  and are excluded as "catalog-unreachable", as in 3C.
- Catalog probe on the 44 postings: P / R 0.911 / 0.911.
- Resume skills (C1-C8): P 0.987. The one false positive is C5's "Data
  Pipelines": a real mention, but the frozen 3A label lacks it. The label
  is unchanged.

### 4.4 Remaining known errors and weak spots

- None on the 3C.1 data. Since the data and the rules share an author,
  this says little about real postings.
- Regression set: the five misses above.
- Things the rules do not do:
  - read tables;
  - read languages other than English;
  - read pay written in words ("eighty thousand");
  - read requirements split across distant sentences;
  - decide between conflicting statements (they are reported instead);
  - name skills outside the catalog (they stay visible in the
    description).

## 5. Ranking investigation (§12)

Legacy keyword matcher (`POST /match-job`, no frontend caller):

| | 3A | 3B | 3C / 3C.1 |
|---|---|---|---|
| nDCG@10, all 9 candidates | 0.833 | 0.817 | 0.753 |
| nDCG@10 without C9 | 0.812 | 0.794 | 0.847 |

- **3A → 3B:** C5 (0.706 → 0.571) and C3 (0.729 → 0.682) dropped when
  substring false matches were removed. The old scores were partly
  right by accident.
- **3B → 3C:** the whole drop is C9 (1.0 → 0.0); every other candidate
  improved.
  - C9 is a marketing coordinator whose resume ends with a "Keywords"
    list of technologies.
  - Their one relevant job, J23 (marketing), had been found only through
    J23's own tag list. 3C correctly stopped counting tag lists, and C9's
    technical keywords then matched 32 technical jobs.
  - This is a resume-evidence problem, not dishonesty. A long skills list
    is not treated as dishonest.
- C9 stays in the main figures. The figures without C9 are reported
  beside them.
- **Ties:** the matcher gives many jobs the same score, and the fixed
  job order used to break ties flattered some results.
  `evaluation/metrics.tie_aware_metrics` now reports the exact expected
  P@5, nDCG@10 and MRR over every order of tied jobs:
  - legacy: nDCG 0.766 (0.862 without C9);
  - catalog probe: 0.835 with the fixed order, but only 0.736 tie-aware.
- A repeated or aliased profile skill now counts once.
- Nothing was tuned to move these numbers.

For Phase 3D:
- use resume experience evidence (roles, projects) rather than skill
  lists;
- treat a resume "Keywords" section the way posting tag lists are
  treated;
- report tie-aware metrics from the start.

## 6. Performance (`evaluation/results/phase3c1_benchmark.json`)

Run with `venv/bin/python -m evaluation.benchmark_phase3c1` (synthetic
postings, this machine).

| Input | Time |
|---|---|
| 1 / 44 / 100 / 500 / 1,000 postings | 0.001 / 0.028 / 0.068 / 0.345 / 0.704 s (≈0.7 ms each) |
| 20,000 characters | 0.013 s |
| 60,000 characters (cut to 60,000) | 0.044 s |
| ~1,000,000 characters, unique lines / one line | 0.119 / 0.084 s (cut) |
| 54,000 characters of HTML | 0.176 s |
| Peak memory, 1,000 postings | 0.17 MB |

- Before the shared capped text, a 1,000,000-character input took 2.2 s:
  the 3C reader read it whole. The clause lookup was a linear scan
  (it now uses bisect).
- Lists (`/discovered-jobs`, `/applications`, `/dashboard`) never run the
  reader. Opening a job does, with no AI call and no network request.
  `test_lists_never_read_descriptions_and_details_do` checks this.

## 7. Screenshots

`~/AI-Job-Agent-review/phase3c1-screenshots-2026-12-17/` (outside the
repo):
- desktop at 1440 px and mobile at 390 px, 15 images;
- a README, the audit log, and the harness scripts.

Synthetic data and a temporary backend with a fake AI and outbound
connections refused; there were no page errors and the browser triggered
no AI requests. This is headless Chrome, not a real device or a screen
reader.

## 8. Limitations

- The evaluation data is synthetic and shares an author with the rules.
  No figure here is a real-world accuracy.
- Only English, and only the catalog's skills.
- Requirements are computed for display only. Phase 3C.1 does not use
  them in any score, ranking or AI prompt.
- The candidate side is unchanged: no years of experience, no evidence
  from roles or projects.
- The deprecated `POST /match-job` and
  `POST /applications/{id}/interview-prep` endpoints are kept, with their
  protections.

## 9. Phase 4C update (rules 3c1.2 -> 4c.1)

Phase 4C removed the readers' currency and period guesses:
- "$" no longer means USD;
- 1,000 or more, or "k", no longer means per year;
- the job board's amounts get neither;
- "per day" is now read.

The frozen labels are unchanged:
- the 3c1.2 current results are kept as `evaluation/results/phase3c1_results_rules_3c1_2.json` and `phase3c1_evaluation_rules_3c1_2.json`;
- `phase3c1_results.json` and `phase3c1_evaluation.json` are regenerated.

Every changed value is in `evaluation/results/phase4c_salary_changes.json`:
- compensation scores fall (for example, held-out jobs 17/17 -> 1/17), only because the labels record USD/year for texts that do not state them;
- no other field changed.

See `docs/PHASE4C_FRESHNESS_AND_SALARY.md`, section 7.

