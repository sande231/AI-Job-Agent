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
