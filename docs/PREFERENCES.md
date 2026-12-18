# Job preferences: what each one does

This audit (Phase 2G, updated in Phase 3E, December 2026) was checked against the code in
`backend/services/job_preferences.py`, `backend/services/ai_candidate.py`,
`backend/main.py` (`PREFERENCE_FIELDS`) and the helper text in
`frontend/src/profileWorkspace.js` (`PREFERENCE_USE`). It describes the
app as it is now.

The columns:

- **Saved**: stored in the profile (`job_preferences` section).
- **Discover search**: changes which Adzuna searches are run.
- **Matching (Phase 3E)**: how the local match uses it
  (`services/job_matching.py`).
  - *Hard*: a clear conflict turns a Strong, Good or Worth reviewing job
    into "Preference conflict". The job is still saved and shown.
  - *Soft*: changes the order among similar jobs only.
- **Sent to AI**: included in any text sent to the AI.

| Preference | Saved | Discover search | Matching (Phase 3E) | Sent to AI |
|---|---|---|---|---|
| Preferred job titles | yes | yes: each title is a search keyword, up to `MAX_SEARCHES`; with none, the default internship keywords | soft: order only | no |
| Internship or full-time (`employment_types`) | yes | Internship only: "intern" is added to each title that does not already say it. Full-time only: `full_time=1` and `what_exclude=intern internship`. Both or neither: no filter | **hard**: a clear conflict gives "Preference conflict" | no |
| Preferred locations | yes | yes: one search per location (`where`) | **hard**; remote jobs limited to a state are compared with it | no |
| Remote, hybrid or onsite (`work_arrangements`) | yes | Remote adds one search without a location ("title remote"); Adzuna has no remote filter | **hard**; a conflicting job is saved and shown, never skipped | no |
| Preferred industries | yes | no (Adzuna has no industry filter; a note says so) | soft: order only; never a conflict | no |
| Experience level | yes | no | **hard**: a job clearly above, or well below, the chosen level | no |
| Preferred technologies | yes | no | soft: order only | no |
| Keywords to avoid (`excluded_keywords`) | yes | no | the job is listed last under Other saved and marked; never deleted | no |
| Career areas | yes | no | the target areas: they decide the career alignment and win over the resume (career changers) | no |

- Matching results use Aligned, Partially aligned, Conflict, Unknown and
  Not configured. An empty preference is Not configured and changes
  nothing.
- The exact rules are in
  [PHASE3E_MATCHING_ENGINE.md](PHASE3E_MATCHING_ENGINE.md) §7.
- **Since Phase 3E nothing is skipped before AI any more.** Discovery
  makes no AI request, and every new job is saved and matched locally.
  `clear_conflict` is no longer called. The older `preference_fit`
  check is still returned with job results for the search side.

## Where the user is told

Each preference on the Profile page carries a note (`PREFERENCE_USE`)
that says what it does in the search and in matching. Every field is
used; no note says "not used".

## Internship and full-time behaviour

Covered by `backend/test_job_preferences.py`:

- `test_locations_are_searched_with_where_and_remote_nationwide`: Internship only, so "Backend Engineer" is searched as "Backend Engineer intern", plus a remote search.
- `test_full_time_only_uses_documented_adzuna_filters`: Full-time only adds `full_time=1` and excludes intern / internship.
- `test_both_employment_types_add_no_filter`: both chosen means no filter and the title stays unchanged.
- Employment fit: an internship title is a conflict for Full-time only. For Internship only, a title without "intern" is unknown, never a conflict.

## Not sent to the AI

No preference is part of `candidate_text_for_ai` or
`ai_profile_facts` (`AI_PROFILE_FIELDS` lists headline, career
objective, education, expected graduation, skills, experience, projects,
certifications and spoken languages). Preferences only decide which
searches run and how saved jobs are matched, on this computer.
