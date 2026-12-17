# Job preferences: what each one does

This audit (Phase 2G, December 2026) was checked against the code in
`backend/services/job_preferences.py`, `backend/services/ai_candidate.py`,
`backend/main.py` (`PREFERENCE_FIELDS`) and the helper text in
`frontend/src/profileWorkspace.js` (`PREFERENCE_USE`). It describes the
app as it is now. Nothing here is a plan for Phase 3.

The columns:

- **Saved**: stored in the profile (`job_preferences` section).
- **Discover search**: changes which Adzuna searches are run.
- **Result check**: shown as a match, conflict or unknown on job results (`preference_fit`).
- **Before AI**: can skip a job before its paid AI analysis (`clear_conflict`).
- **Sent to AI**: included in any text sent to the AI.
- **Display only**: saved and shown on the Profile page, nothing else.

| Preference | Saved | Discover search | Result check | Before AI | Sent to AI | Display only |
|---|---|---|---|---|---|---|
| Preferred job titles | yes | yes: each title is a search keyword, up to `MAX_SEARCHES`; with none, the default internship keywords | yes (title fit) | no | no | no |
| Internship or full-time (`employment_types`) | yes | Internship only: "intern" is added to each title that does not already say it. Full-time only: `full_time=1` and `what_exclude=intern internship`. Both or neither: no filter | yes (employment fit) | no | no | no |
| Preferred locations | yes | yes: one search per location (`where`) | yes (location fit) | no | no | no |
| Remote, hybrid or onsite (`work_arrangements`) | yes | Remote adds one search without a location ("title remote"); Adzuna has no remote filter | yes (arrangement fit) | yes: only when the posting names exactly one arrangement that was not chosen | no | no |
| Preferred industries | yes | no (Adzuna has no industry filter; a note says so) | yes (industry fit) | no | no | no |
| Experience level | yes | no | no | no | no | yes |
| Preferred technologies | yes | no | no | no | no | yes |
| Keywords to avoid (`excluded_keywords`) | yes | no | no | no | no | yes |
| Career areas | yes | no | no | no | no | yes |

## Where the user is told

Each preference on the Profile page carries a note (`PREFERENCE_USE`):
the five used fields say how Discover uses them, and the four reserved
fields say "Saved for your reference. Not used by Discover or matching
yet." (Keywords to avoid: "Jobs are not filtered by these yet.")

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
searches run and which results are flagged.

## Reserved for Phase 3 (not implemented)

These are saved but unused. Ideas, if Phase 3 picks them up:

- **Keywords to avoid**: skip a job whose title contains one, before analysis, saving AI credits. This must be visible and reversible.
- **Experience level**: flag "senior" / "lead" titles as a conflict for entry-level or intern.
- **Preferred technologies**: rank results by overlap with the description, with no AI needed.
- **Career areas**: group or filter results.

Each of these would change which jobs a user sees. Each should get
helper text that says exactly what it does, and tests like the ones
above.
