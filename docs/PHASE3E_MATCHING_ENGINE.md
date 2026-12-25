# Phase 3E: the local matching engine

Phase 3E compares each saved job with the candidate's profile and resume
evidence on this server. It uses fixed rules, with no AI request, no
weights and no percentages. Every view shows the same result and the
same order: Discover Jobs, job details, the Dashboard and application
details. The AI analysis from earlier phases still exists. It is
optional, runs only when the user asks for it, and is shown separately.

- Code: `backend/services/job_matching.py` (rules `3e.1`),
  `backend/services/job_ranking.py` (order, policy `3e.1`),
  `backend/services/career_areas.py`, `backend/services/locations.py`.
- API: `local_match` on every saved job in `GET /discovered-jobs`,
  `GET /discovered-jobs/{id}`, the reanalyze responses,
  `GET /applications/{id}/analysis`, the live preview and `GET /dashboard`.
- Frontend: `frontend/src/localMatch.js`,
  `frontend/src/components/discover/LocalMatch.jsx`.
- Ranking and labels: [PHASE3E_RANKING_POLICY.md](PHASE3E_RANKING_POLICY.md).
- Evaluation and performance: [PHASE3E_EVALUATION.md](PHASE3E_EVALUATION.md).

## 1. The workflow before Phase 3E (audit, at commit 4e7bbd0)

| Step | Before 3E | Where |
|---|---|---|
| Discovery | Every new job was sent to the AI (`run_match_analysis`). Sample discovery kept only scores of 70 and up (or "needs review"). Live discovery dropped scores below 55 ("Match score below review threshold"). | `main.py` `/jobs/discover-and-save`, `/jobs/live-discover-and-save` |
| Status | `system_status_for(analysis, checks)`: 70+ Discovered, 55-69 Review, below 55 Low match, unverified Needs review | `main.py`, `services/match_policy.py` |
| Discover tabs | Recommended = system status Discovered or Review, which came from the AI score | `frontend/src/discovery.js` |
| Order | By saved AI `match_score` | `discovery.js` |
| Dashboard top jobs | Recommended statuses with a valid or outdated analysis, sorted by AI score | `main.py` `/dashboard` |
| Job details | AI score ring, AI skills analysis, AI insights; 3C requirements read-only | `JobDetailsPanel.jsx` |
| Application details | The saved AI analysis | `ApplicationAnalysis.jsx` |
| Freshness | `analysis_resume_hash`, `analysis_job_hash`, profile hash and `ANALYSIS_VERSION` mark an AI analysis outdated | `services/job_analysis.py` |
| Preferences | Titles, locations, employment types and arrangements changed the search. A posting that named only an arrangement the user had not chosen was skipped before the AI ran. Industries were shown as a fit check. Experience level, technologies, keywords to avoid and career areas were **saved but not used**. | `services/job_preferences.py`, `PREFERENCE_USE` |
| Matching / missing skills | Written by the AI analysis (checked against the resume since 3B) | `services/analysis_checks.py` |

Problems this phase addresses:

- the order depended on a paid AI score;
- a job without an analysis could not be recommended;
- discovery spent AI credits on every new job;
- four preferences did nothing;
- jobs that conflicted with a preference disappeared instead of being
  shown as conflicts.

## 2. Architecture

```
saved job (title, location, description, search details)
   │  build_job: 3C.1 reading (requirements, groups, years, degree,
   │  graduation window, employment, location, eligibility quotes),
   │  career areas of the title, level of the title and posting
   ▼
match(candidate, job) ──► compact result (lists) / detail (one job)
   ▲
   │  build_candidate: 3D evidence per skill (kinds, quotes, ids),
   │  review choices, ignored items, excluded skills, roles and months,
   │  education records, career targets and background, level, preferences
profile + saved resume text
```

- **Lists** get the compact result: label, coverage, career, level, gaps,
  preference summary, conflicts, excluded flag, the skills the posting
  names (names only, at most 15) and the rank. They carry no quotes and
  no evidence.
- **Single-job views** get the detail:
  - every requirement, with the posting's words, its options, and the
    evidence that supports it (each item shown once per requirement);
  - the other checks (experience, education, level, career);
  - the nine preferences;
  - eligibility quotes, unknowns, gaps;
  - the rank and whether the job is tied with the next one.
- `rules_version`, `policy_version` and `catalog_version` are returned
  with every response (`matching` in the dashboard).
- Identical inputs and versions give identical results. The tests check
  this, and the evaluation reproduces its pinned results exactly.

## 3. Requirement-level comparison

Each requirement unit from the 3C.1 reading is compared on its own.
There are no totals:

| Unit | Rule |
|---|---|
| One skill | The best outcome for that skill |
| Any one of (Python or Java) | The best option. When Python is supported, Java is never reported as missing |
| All of (React and TypeScript) | Each one checked; all covered = covered; some = Partly supported |
| At least N of | Covered when N options are covered; fewer = Partly supported ("1 of the 2 needed") |
| Ambiguous wording | Treated as all-of, with the note "The posting's wording is unclear" |
| Degree or equivalent experience | Handled in education: "This app does not decide what counts as equivalent" (never two mandatory items) |

- Repeated requirements and aliases are merged by 3C.1 and the catalog.
  They count once.
- When a posting has no required section, the skills it names are the
  basis ("3 of 3 skills the posting names matched"). The text says so.

Outcomes (labels shown in the app):

| Outcome | Label | Meaning |
|---|---|---|
| supported | Verified match | Shown in work, projects, research, teaching, coursework or a certification |
| self_reported | Listed skill | In a skills list or summary, or added on the Profile page, with nothing showing its use |
| related | Related skill | A neighbouring skill (Flask for Django); never counted as matched |
| partially | Partly supported | Part of an all-of or at-least group |
| unknown | Needs review | Only in a keyword list in the resume. Confirm it in Resume understanding to count it |
| none | No evidence found | Nothing in the profile mentions it. This is not a claim that the person lacks it |
| excluded | Excluded from matching | The user left this skill out of matching |

A skill that *supports* another one (PostgreSQL → SQL) passes on its
strength. A *related* one only gives "Related skill". An ignored evidence
item is never used through such a link either.

## 4. Evidence (Decision 1 and Decision 2)

- Evidence kinds stay separate: project, work experience, internship,
  research, teaching, volunteer work, course, certification, skills list,
  summary, keyword list, profile skills. Each one is shown with its kind
  and the resume's own words.
- **Ignore in matching** (one item): the item is left out; any other
  source still supports the skill. Each item's id is
  `ev:{skill}:{kind}:{hash of its normalized words}`. The id stays the
  same across re-uploads and edits that leave the words unchanged, so
  review choices survive (tested).
- **Leave this skill out of matching** (the whole skill): saved in
  `matching_exclusions` and reversed with "Use this skill in matching
  again" (`POST /profile/matching/exclusions`, with a version check;
  at most 200). The resume, the profile skills and the review choices
  are never changed or deleted.
  - The choice stays when the resume is removed, because it is about a
    skill name, not resume text.
  - With no resume, Resume understanding lists the excluded skills with
    the same "Use this skill in matching again" button (tested), so it
    always stays reversible.
- No proficiency, mastery or years are inferred:
  - years are compared only when the resume states them for that skill;
  - the length of a job never becomes years of a skill;
  - coursework never gives years.
- Neutral wording: "No evidence found" never means the person lacks the
  skill.

## 5. Experience, level and education

- **Overall years**: only when the posting asks for a number.
  - Roles in the job's area of work, or with no clear area, are counted.
    Overlapping months are counted once.
  - Roles clearly in another area are reported separately. When they
    would reach the minimum, the result is "uncertain": whether they
    count is the employer's call. Otherwise the text names them ("your
    roles in this area cover no time (other work: 5 months)").
  - Roles with unclear dates make the result "uncertain".
  - More years than the range asks for is shown as information only:
    "Never a reason to hide it".
- **Skill-specific years** ("3+ years of Python") are compared only with
  years the resume states for that skill. Otherwise the result is "Not
  stated", with the reason.
- **Level**: from the title ("Senior", "Intern") or the posting (new
  grad, entry level), compared with the saved experience level.
  - Phase 4D.2 (matching rules 4d2.1): the title and posting levels come from
    `services/experience_reader.py`. The posting's level counts only when a
    sentence states it about the opening itself ("This is a senior role"),
    never from other people ("Our senior engineers earn …"). A title range
    ("Junior to Senior") is no level. A manager of a department ("Office
    Manager") has no place on the scale, as before. Other people's and the
    organisation's years are never years asked for. The scale and its use
    are unchanged; the level text says where the level comes from. See
    `docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md`.
  - Phase 4D.2.1 (matching rules 4d21.1): a degree-or-experience alternative
    ("A degree in IT, or 3 years of comparable work experience") is one
    requirement. Each path is met, clearly not met or unknown, from the
    person's own evidence; the requirement is met through either path and
    counted once. It is a gap only when every path is clearly not met.
    Otherwise more information is needed (never a gap, never "Unable to
    verify"; Strong needs it settled, as for unverified years). An
    unrelated degree or one in progress does not qualify (except for
    internships), and equivalent experience is never decided. A student
    position is said as such, never as an internship. See
    `docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md`.
  - Phase 4D.2.2 (matching rules 4d21.2): years that are part of a
    degree-or-experience requirement are explained once, on the "Education
    or experience" row ("Experience is an alternative to the degree. There
    is no separate mandatory experience requirement."), never as "The
    posting does not ask for a number of years.". A degree in progress meets
    a degree path only for an internship that does not ask for a completed
    degree, or where the posting accepts current enrolment (M1). A statement
    the reader could not interpret is quoted and needs confirmation: never
    met, never a gap, and Strong waits for it. Weights, formulas and the
    ranking policy are unchanged. See
    `docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md`.
  - Phase 4D.2.3 (matching rules 4d21.3, career areas 3g.3):
    - Years the posting mentions without saying they are required are
      "unconfirmed": shown as needing confirmation, never a gap.
    - M6: a named field is met by the same or a related field. A degree in
      another known field is a gap ("...; your degree is in Music."), and an
      unknown field needs confirmation.
    - M7: when career areas are unclear, a role naming the job's occupation
      or kind of work counts.
    - Skill years with no work history are a gap.
    - Strong also needs required years and the degree to be verified.
    - A security guard is not cybersecurity.
    - Weights, formulas and the ranking policy are unchanged. See
      `docs/PHASE4D23_QUALIFICATION_FINALIZATION.md`.
  - Phase 4D.2.4 (matching rules 4d21.4, career areas 3g.4; M7 changed with
    the owner's approval):
    - A role counts as verified experience only with evidence about the
      occupation or the work: its title, its own duty lines, or the same
      occupation within a broad area (`career_areas.OCCUPATIONS`). The same
      broad area alone is "Related experience — needs confirmation.": never
      verified years, never a gap by itself, never Strong.
    - Common occupations outside every career area (food service, trades,
      personal care, cleaning, driving, protective, grounds, craft) are other
      work for a job in a recognised area.
    - Volunteer work in the same field is related, never ignored.
    - A degree clause naming a discipline the reader could not read is never
      met by the level alone (M8); more known field families.
    - A resume work history that could not be read is never shown as missing
      years.
    - Weights, formulas and the ranking policy are unchanged. See
      `docs/PHASE4D24_QUALIFICATION_SAFETY.md`.
  - Phase 4D FINAL (matching rules 4d21.5; safeguards A-E, no weight changed):
    - An alternative keeps its degree's level and field (from the adjacent
      sentence of the same qualification only); an any-degree path is met only
      when the stated degree is.
    - An education requirement that cannot be read is kept and needs
      confirmation: never met, never a gap, never Strong.
    - A duty line counts only when it describes the activity, not only its
      object ("Booked private events" is not event planning): otherwise
      related experience.
    - A degree and years whose relation the posting does not place are decided
      only when both readings agree; otherwise needs confirmation. See
      `docs/PHASE4D_FINAL_CONTAINMENT.md`.
  - Experienced people are never removed from internships. Without a
    chosen level, an internship gives them no conflict.
  - When the user has chosen a level, a job well below it is a
    preference conflict. It is still shown (tested).
- **Education**:
  - An expected degree is not a completed one: "yours is expected May
    2028 (an expected degree is not a completed one)". For internship
    postings, a degree in progress counts.
  - "Currently pursuing" postings compare with studies in progress or a
    future graduation date.
  - Graduation windows compare month and year. A year with no month is
    "uncertain" when inside the window.
  - Degrees from other countries are never converted. They stay "not in
    a form this app can read".
  - GPA and returning-student status are not part of the profile, so
    they are "unknown".
  - Nothing about immigration status is inferred from education.

## 6. Career areas (`career_areas.py`)

- A job's areas come from its title. When the title names no known area,
  the first lines of the posting are read. An unknown family of work
  stays unknown.
- The candidate's **target** areas are their saved Career areas and
  preferred titles. Only when neither is saved are the recent role
  titles and the headline used.
- **The career-changer's choice wins over the resume.** A marketer who
  chose Data analysis is matched against data jobs. Earlier marketing
  roles become **background** ("Your earlier work was in this area").
- Skills never decide an area: a marketer who wrote one Python script is
  not a software candidate.
- Alignment: aligned, related (neighbouring areas such as backend and
  full-stack), background, unknown, different.
- Students and people whose evidence comes from academic projects keep
  full access to "Good" and "Strong" (PHASE3E_RANKING_POLICY.md).

## 7. Preferences (all nine; Decision 3)

Every preference gets one of: **Aligned**, **Partially aligned**,
**Conflict**, **Unknown**, **Not configured**.

- An empty preference is "Not configured" and changes nothing.
- No preference is ever rewritten by the app, and none is sent to any AI
  (tested).
- *Hard* preferences describe the job itself. A conflict in one of them
  turns a Strong, Good or Worth reviewing job into **Preference
  conflict**. Such a job is still saved, listed under Other saved and
  openable.
- *Soft* preferences only change the order among otherwise equal jobs.

| Preference | Kind | Aligned | Partially aligned | Conflict | Unknown |
|---|---|---|---|---|---|
| Job titles | soft | all words of a preferred title are in the job title | shares words, or not a preferred title but in the career areas | none of the above | posting has no title |
| Career areas | soft (the area also decides the label, §6) | the job's area is one of them | related or background area | different area | the job's area is unclear |
| Experience level | **hard** | same level (within half a step) | one step above or below | well above, or well below the chosen level | the posting's level is unclear |
| Technologies | soft | the posting asks for one | the posting mentions one or something close | mentions none of them | names no technology the app knows |
| Employment type | **hard** | the posting says a chosen type (internship, co-op and similar count for Internship) | co-op or assistantship for Internship | the posting says another type, or is not an internship when only Internship is chosen | not stated |
| Locations | **hard** | same city, or a whole-state preference that contains it; a remote job limited to a state that contains a preferred place | same state, another city (distance not checked) | every preferred place is elsewhere ("The posting mentions relocation" added when it does) | remote (no limit, or a limit that does not include the places), or a place the app cannot read |
| Remote / hybrid / onsite | **hard** | every arrangement the posting names was chosen (office days shown) | some of them | none of them | not stated |
| Industries | soft | the company or posting uses words of that industry | - | - | otherwise (never a conflict: postings rarely say) |
| Excluded keywords | separate | none appear | - | a keyword is in the title or description: the job goes last, under Other saved, marked "Contains a keyword you excluded". It is never deleted. | - |

The Profile page helper text (`PREFERENCE_USE`) states exactly this.
`docs/PREFERENCES.md` has the search side.

## 8. Location and arrangement

- `locations.py`:
  - "Baltimore, Maryland", "Baltimore, MD" and "baltimore md" are the
    same place;
  - two cities in one state are only "the same state", never "near";
  - no geocoding, maps or external service is used.
- **Remote is not worldwide.** A remote posting limited to a state, a
  country or a time zone is shown with that limit: "Remote, limited to
  Maryland by the posting. Only you know whether that includes you."
- A preferred location is a preference, not a residence. Nothing about
  where the person lives, or may legally work, is inferred.
- **Known limitation:** the 3C.1 reader recognises "must reside / live /
  be located in Maryland", but not "Maryland residents only". Such a
  posting shows as plain remote.

## 9. Eligibility and privacy

- Sponsorship, work-authorization, clearance, citizenship and enrollment
  statements are **quoted** under "Eligibility stated in the posting",
  with the note "Quoted only. It never changes the label, and this app
  does not assess whether it applies to you."
- There is no legal determination and no inference of visa needs,
  residency or citizenship. Nothing is lowered for nationality,
  citizenship, age, gender, disability or immigration status: none of
  these is an input.
- Matching sends nothing anywhere. It writes no logs with profile
  content. It stores only `matching_exclusions` (skill names the user
  chose).

## 10. Optional AI, kept separate

- With no API key, matching, ranking, Discover, Dashboard and
  application details all work.
- Discovery (sample and live) **saves every new job without any AI
  request** (`ai_requests: 0`). There is no AI threshold any more. Jobs
  are matched locally.
- Opening Discover, the Dashboard, a job or an application never calls
  the AI (tested per page).
- "Get AI analysis" / "Reanalyze" opens a confirmation first ("Run an AI
  analysis of this job?"). The dialog lists what is sent:
  - the job's title, company and description;
  - the resume text and profile facts, with name, email, phone, address
    and links removed;
  - the profile's skill list, including skills left out of matching.

  It also lists what is never sent: preferences, contact details and
  links, the local match and the evidence review choices.
- Ignoring an item or excluding a skill applies to matching only. The
  resume text sent to the AI is the redacted resume as uploaded, so the
  words of an ignored item are still in it. The dialog says so.
- A saved AI analysis is shown under **AI analysis (optional)**.
  - It is marked "earlier analysis" when outdated.
  - It is never reinterpreted as a local match (a stored 97 stays the
    AI's 97).
  - It never moves a job between tabs.
- No new AI explanation generation was added. No job provider was added
  or extended.

## 11. Dashboard and applications

- Dashboard **Top Recommended Jobs** shows Strong, Good and Worth
  reviewing jobs, in the same order and with the same labels as
  Discover. Excluded jobs and jobs already moved to Applications are
  left out. The dashboard also returns `recommended_jobs_count`,
  `local_match_counts` and `matching` (`uses_ai: false`).
- Application details show the local match for the job, then the AI
  section.
- A recommendation change never changes an application status, a
  saved-job status the user chose, or any material (tested: status
  unchanged after preference and skill edits).

## 12. Freshness and caching

- **What a result depends on.**
  - Candidate: `candidate_fingerprint`, a hash of skills, sources,
    entries, review choices, exclusions, preferences, the resume text's
    hash, the rule, catalog, resume-rules and career-area versions, and
    the month (graduation and "present" roles depend on the date). Names,
    contact details and file names are not part of it.
  - Job: `job_fingerprint` (title, location, description, search details
    and versions).
- **In-process caches only** (`job_matching.py`):
  - parsed jobs (2,048, least recently used);
  - one candidate;
  - compact results for that candidate (4,096).
  - Nothing derived is written to the database.
- **No stale results.** Every profile or resume write goes through
  `upsert_resume_profile`, which clears the candidate caches. A changed
  fingerprint also misses the cache by itself. Removing the resume
  clears the caches and its quotes (tested: no quote of a deleted resume
  remains).
- **No paid calls on refresh.** Refreshing re-runs the local match only.
- **Overlapping updates.**
  - Profile writes need `expected_version` (409 when stale, tested for
    exclusions).
  - The caches are guarded by a lock. A result computed for an older
    candidate key is not stored under the new one.
  - The details panel ignores a response for a job that is no longer
    shown (`acceptsResponse`).
  - During a discovery run the lists say "Previous results - updating".
- **AI analyses** keep their own freshness (resume, job and profile
  hashes, `ANALYSIS_VERSION`). They are marked outdated, never silently
  replaced.

## 13. Database (schema 10)

- One additive column: `profile.matching_exclusions` (JSON list,
  default `[]`). It is added by the repeat-safe migration and tested on
  all ten saved legacy schemas (`test_populated_migrations.py`).
- No match results, scores or evidence are stored. They are derived on
  request. List responses carry no evidence or quotes.
- Deleting the resume leaves no evidence behind. Ignored evidence is
  stored only as the item ids in the existing `evidence_review`.

## 14. Limitations

- Rules, not understanding:
  - a requirement the 3C.1 reader misses is not compared;
  - "X residents only" and a bare "Python or Java." line are not read as
    requirements;
  - the catalog has few nontechnical skills, so many nontechnical
    postings rely on career area and level.
- "More required skills matched" counts skills, not proportions, so a
  longer posting can rank above a shorter one that is fully covered
  (C6 in the evaluation).
- Location knows US states and cities by name only. It has no
  distances and no other countries' regions.
- Industry matching is a short word list.
- The list response at 1,000 jobs is about 3 MB, mostly descriptions.
  The compact match adds about 1.6 kB per job.
- The labels, thresholds and dataset were all written by one author, and
  the evaluation is synthetic. Real-world accuracy is unknown.
