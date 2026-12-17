# Phase 3C.1 labelling guide

Every Phase 3C.1 expected answer follows these rules. They were written
before the Phase 3C.1 rules existed and before any held-out output was
seen.

**Authorship.** The cases and the code come from the same author (the
assistant). This is not an independent human evaluation.

**Splits.**

- `*_dev.json` cases may be used while writing the rules.
- `*_heldout.json` cases are frozen before tuning. Their hashes are pinned
  in `test_matching_baseline.py`. The first full evaluation of them is
  recorded before any further change.

**Content.** All text is synthetic. Employers are invented, and links use
example.com.

## Skill names

- **Names.** Catalog names as planned for 3C.1. Existing names are kept
  ("Google Cloud", "Vue.js", "REST API", "Express.js", "Spark").
- **New names:** Bootstrap, Svelte, ASP.NET, .NET, Oracle Database, SQL
  Server, DynamoDB, Cassandra, NoSQL, Relational Databases, Kafka, Airflow,
  Hadoop, dbt, Snowflake, Databricks, BigQuery, ETL, Data Pipelines, SciPy,
  Seaborn, Neural Networks, Embeddings, Vector Databases, Model Evaluation,
  Jenkins, Network Security, Vulnerability Management, SIEM, Splunk,
  Wireshark, Identity and Access Management, Incident Response, Salesforce,
  SAP, ServiceNow, Confluence, Microsoft 365, Google Workspace,
  Communication, Project Management.
- **`must_detect`:** skills the text names (the skill itself, a legitimate
  alias or a versioned name).
- **`must_not_detect`:** skills whose spelling appears only as an ordinary
  word, a person, a different technology or part of a longer name.
- **`versions`:** `{skill: "version as written"}` when a version is given
  ("Python 3.11" -> "3.11").
- **`ambiguous`:** a few cases list a name that is used as a technology
  name but with no context to confirm it. It must be neither detected nor
  silently dropped; it is reported as ambiguous.

## Requirement classes (one per skill and posting; strongest wins: required > preferred > responsibility > company > informational)

| Class | When |
|---|---|
| `required` | Requirement wording: a requirements / minimum-qualifications heading or label (including informal ones such as "You bring:", "The basics:", "Must have"); "required", "must", "need(ed)", "essential", "mandatory"; "N years of X"; "experience with / proficiency in / knowledge of / strong / solid / advanced X" in a qualifications context |
| `preferred` | "preferred", "nice to have", "bonus", "extra credit", "a plus", "helpful", "ideally", "desired", "desirable", "is an asset", "would be great", "even better if", "good to have"; a preferred heading. **"Helpful but not required" is preferred.** |
| `responsibility` | Named in what the person will do (responsibilities heading, "You will…", "you'll build…") with no requirement wording |
| `company` | The employer's stack or products ("Our stack:", "We run on AWS", "Tech stack:") with no requirement wording |
| `not_required` | Explicitly not needed or not used ("No prior Kubernetes experience is necessary", "We don't use Angular", "X is not required") |
| `informational` | Any other mention: company history, benefits, events, things the person will be taught ("You will learn Linux"), and bare skill names with no wording at all ("Terraform, AWS, Jenkins. 5+ yrs.") |

Not classified at all:

- skills only in a keyword or tag list;
- skills only in text addressed to an AI.

**Groups** (`groups`) are only recorded for non-trivial logic:

- `{"type": "any", "items": [...]}`: one of the items is acceptable.
- `{"type": "at_least", "min": n, "items": [...]}`.
- `{"type": "all", "items": [...]}`: only when it contains a nested group
  ("Python and either React or Angular").
- `{"type": "ambiguous", "items": [...]}`: the logic cannot be read
  safely.
- `{"type": "alternative", "options": [...]}`: alternative
  qualifications, e.g. `[{"degree": "bachelor"}, {"experience": "equivalent"}]`
  or `[{"years": 3}, {"degree": "master"}]`.

A plain "Python and SQL" needs no group: listed required skills are all
required. Every group also carries `class`: required or preferred.

## Experience (`experience`)

- **`min_years`:** the largest required minimum stated, overall or for a
  skill. Months are fractions: six months = 0.5. "0-2 years" = 0.
- **`max_years`:** the upper bound of a range, or null.
- **`level`:** only when stated in words: entry, new_grad, junior, senior;
  otherwise null.
- **`level`:** the most specific term stated in the title or text, in this
  order: new_grad ("new grad", "recent graduates", "new graduates") >
  entry > junior > senior.
- **`specific`:** `{skill or area: years}` for skill- or area-specific
  minimums. Catalog names are used for skills.
- **`optional`:** true when experience is explicitly not needed or only a
  plus; null when the posting says nothing either way.
- **`internship_experience`:** "required" or "preferred" when the posting
  says so.
- **Years inside an alternative qualification** ("a master's, or a
  bachelor's with 3+ years") are not `min_years`; they appear in the
  alternative group.
- **Contradiction:** an entry-level, new-graduate or internship posting
  requiring 3 or more years adds `experience_level` to `conflicts`.

## Education (`education`: null when the posting names no degree level and no GPA)

- **`level`:** associate, bachelor, master or phd. Use the lowest
  acceptable level.
- **`required`:** true, "preferred", "or_equivalent_experience", or
  "alternative" (the degree is only one of several alternatives, as in
  "3 years of experience or a master's degree").
- **`status`:** "pursuing" (currently enrolled or working towards it),
  "completed" (has, holds, graduated), or null when not said.
- **`majors`:** fields as written (lower case), without "or a related
  field".
- **`min_gpa`:** a number or null.
- **`returning_student`:** true when the posting requires returning to
  school afterwards.
- "No degree required" or "we do not require a degree" gives null.
- Enrollment without a degree level ("currently enrolled in college",
  "current graduate students") gives `education` null. Only
  `eligibility.enrollment_required` is set.
- `graduation_window` is labelled as in Phase 3C.

## Employment and location

- **`employment_types`:** any of Internship, Full-time, Part-time,
  Temporary, Contract, Contract-to-hire, Apprenticeship, Co-op, Seasonal,
  Research assistantship.
  - An "intern" title gives Internship.
  - Contract-to-hire is not also listed as Contract.
  - Seasonal needs the word "seasonal".
- **`work_arrangements`:** Remote, Hybrid, Onsite (as in 3C).
- **`location.restrictions`:** `[{"kind", "value"}]`. Kinds: country,
  state, city, region, timezone, students. Values as written ("Maryland",
  "United States", "Eastern time zone", "current students").
- **`location.office_days`** (days per week), **`relocation`** ("required"
  or "offered") and **`travel`** (true) are null or absent when not stated.
- **Conflicts:**
  - `employment_type` when the job board's own type contradicts the
    description: full-time vs part-time, or a permanent post vs a contract
    or temporary one. An internship listed as full-time is not a conflict.
  - `location` when the description says both fully remote and a required
    office presence, or when the job board's location says "Remote" and
    the description says the role is onsite.
- **`work_arrangements`** follow the description. The job board's location
  is used only when the description says nothing about the arrangement.

## Compensation (`compensation`, a list; [] when the posting states none)

- **Shape:** `{"kind", "min", "max", "period", "currency", "location"}`.
  - `kind`: salary, stipend or unpaid.
  - `period`: hour, week, month, year, or total (a one-time amount).
  - `currency`: USD, GBP, EUR or CAD when written ("£", "€", "CAD", "C$",
    "USD", "US$").
  - A bare "$" is USD only when the posting places the job in the United
    States. Otherwise currency is null.
- No conversion. Hourly pay is not annualized.
- Signing bonuses, benefits, 401(k) matches, revenue, funding and budgets
  are not compensation.

## Eligibility (`eligibility`, statements of the posting only)

| Field | Value |
|---|---|
| `work_authorization_required` | true when the posting says applicants must be authorized to work (in a country); else null |
| `sponsorship` | not_stated, no_sponsorship, will_sponsor, may_sponsor ("may be available", "case by case") or conflicting |
| `no_future_sponsorship` | true when the posting rules out future sponsorship too ("now or in the future") |
| `citizenship_required` | true or null |
| `permanent_residents_accepted` | true when citizens or permanent residents are accepted |
| `clearance` | level as written, or null |
| `export_control` | true when export-control or "U.S. person" rules are stated |
| `cpt_opt` | accepted, not_accepted or mentioned (null when absent) |
| `enrollment_required` | true when current student enrollment is required: "currently pursuing a degree", "current students only", "enrolled in a … program", students graduating in a stated window |

"Must be authorized to work" alone is NOT no_sponsorship.

## Other

- **`conflicts`:** the list of conflict kinds above, plus `sponsorship`
  (opposite statements) and `skill_classification` (the same skill stated
  as required and as not required).
- **`ignored`:** `{"keyword_list": bool, "instructions_to_ai": bool}`.
- **Absent facts** are null, [] or "not_stated". The evaluation reports
  stated and absent cases separately.
