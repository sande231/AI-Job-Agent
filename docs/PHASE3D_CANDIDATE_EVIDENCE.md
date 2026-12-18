# Phase 3D: candidate evidence

The candidate evidence view shows what the saved resume and the profile
show about the candidate: skills with the exact words that support them,
the experience timeline, projects, education, certifications, and the
items worth a second look. It appears in **Profile & Resume → Resume
understanding**.

- Code: `backend/services/candidate_evidence.py`.
- The reading underneath it:
  [PHASE3D_RESUME_UNDERSTANDING.md](PHASE3D_RESUME_UNDERSTANDING.md).

## 1. How the view is built

`candidate_evidence(profile, reference_date=None)` builds the view each
time it is asked for, from two local sources:

1. **The saved resume text**, read by `understand_resume`.
2. **The profile's own records and skills.** These win: a record the user
   entered or corrected is authoritative.
   - If the user corrected a role's dates, the timeline uses the
     corrected dates and marks the row "corrected".
   - A row is marked "corrected" only when the dates really differ;
     otherwise it keeps the resume's own wording.
   - Overlaps and totals are recomputed on the final dates.

**What is stored:** nothing except the user's review choices (§3). No
second copy of the resume text and no cached reading. The view is never
sent to an AI provider.

**What the view contains** (`GET /profile/evidence`):

- `overview`: counts only. Skills found in the resume, skills supported
  by work, skills supported by projects, skills listed only, work
  records, projects, education records, certifications and courses, and
  items that need a look.
- `skills`: each skill with its evidence kinds, quotes (section, record,
  exact text), things mentioned but not counted (with the reason), how
  many times it is repeated (counted once), whether it is in the
  profile and who added it, and its time (stated / role / unknown).
  - The neutral summary is one of: "Supported by projects or work",
    "Supported by courses or certifications", "Listed in your resume",
    "Only in a keyword list", "No additional evidence found".
- `timeline`: each role, with its title, organization, kind, part-time,
  dates as written, duration, overlaps (with the other roles named),
  flags and whether it is in the profile.
- `totals`: professional work, internships, research, teaching and all
  work.
  - Exact months only, with no double counting.
  - Roles with uncertain dates are counted separately, never added in.
  - Each total comes with a one-sentence explanation.
- `projects`, `education`, `certifications`, `languages`.
- What could not be placed: `unrecognized_listed` (skills listed but not
  in the catalog, kept as written), `unknown_sections`, `unlabelled`.
- `notes`: the neutral stuffing signals.
- `needs_review`, `ignored`, `confirmed`: see §3.
- `rules_version`, `reference_month`, `local_only: true`.

There are no percentages, ratings, proficiency levels or confidence
scores anywhere in the view.

## 2. Endpoints

| Endpoint | What it does |
|---|---|
| `GET /profile/evidence` | The view. 404 `profile_not_found` when there is no profile. Reads only; no AI call |
| `POST /profile/evidence/review?expected_version=N` | Body `{item, decision}`, where the decision is `confirmed`, `ignored` or `undo`. Stores the choice for one item id. Returns the new view and profile. 409 if the profile changed elsewhere |
| `POST /profile/evidence/add?expected_version=N` | Body `{item}`. Adds one resume record (role, project, education entry or **earned** certification) to the profile as a structured record |

`/profile/evidence/add` follows these rules:
- **Plain resume lines are filled in place.** A plain line saved from the
  resume with no details yet gets its details filled in where it is.
- **Records the user wrote or edited are never replaced.** The request
  returns 409 `evidence_record_exists`.
- **Nothing is added twice.** The item remembers it was added; undoing
  the choice allows it again.
- **A record no longer in the resume** returns 404
  `evidence_item_not_found`.
- **Dates keep their precision.** A year-only date stays a year; no month
  is invented.

## 3. User control and provenance

- **Review choices.** "Looks right" (confirmed), "Ignore" and "Undo".
  - They are stored in `resume_profiles.evidence_review` as
    `{item_id: {decision, at, added?}}`: item ids and times, never resume
    text.
  - An ignored item stays ignored when the same resume is read again,
    and it is listed apart with Undo.
  - A choice never changes a profile fact or what the AI is given.
- **Removal.** Removing the resume clears the review choices together
  with the text. Without the text the view has nothing to show, so no
  evidence survives a deletion.
- **Manual facts are never silently replaced.** This applies to the
  profile's own records, skills the user added, upload imports (still
  through the import review) and adding from the evidence view.
- **Provenance.** Every quote names its section and record, and every
  skill says whether it is in the profile from the resume or added by
  the user.

## 4. Uploads (changes to the existing import flow)

- **First upload.**
  - Two or more degrees are saved as separate education records.
  - Earned certifications are saved as certification records.
  - Before 3D, only the first education line was kept and no
    certifications, so a re-upload offered them again as new.
- **Import review.** Every record is offered with what was read about it
  (type, dates as written, duration), including certifications.
- **Skills not proposed.** Skills mentioned only as interests, plans,
  learning, negations or a team's tools are not proposed for the profile.
- **Re-upload.** A record added from the resume is recognised as the same
  record (same title, organization and dates; same name; same degree,
  field, school and end) and shown as already in the profile, not as a
  possible duplicate.
- **Reading once.** An upload reads the resume once, and so does a view
  request (`test_upload_and_the_view_each_read_the_resume_once`).

## 5. The Profile & Resume section

- **Place in the app.** A sub-section after "Resume" in the profile
  navigation. No new main navigation item.
- **Loading.** The section is loaded only when it is first opened (a
  separate 25.7 kB chunk).
- **Tabs** (arrow keys move between them): Skill evidence, Experience
  timeline, Projects, Education, Certifications, Needs a look.
- **Filters.**
  - Skills: All, Projects or work, Courses or certifications, Listed
    only, Keyword list only, No evidence found.
  - Timeline: All, Jobs, Internships, Research & teaching, Volunteer &
    other.
  - Projects: All, Academic, Personal, Hackathons, Other.
- **Expandable evidence.** Each skill opens to its quotes and to what was
  mentioned but not counted.
- **Empty states.**
  - No profile: an explanation with a way to the Resume section; no
    request is made.
  - No resume text, or text too short: the limit is explained and
    manual entry is offered.
- **Narrow screens.** The layout works down to 320 px. Totals stack and
  long lines wrap.

## 6. Interface for Phase 3E matching (not used yet)

`matching_view(evidence)` gives a compact, local view a later matching
step could use:

- **Skills by kind of evidence:** `skills_demonstrated`,
  `skills_project`, `skills_professional`, `skills_internship`,
  `skills_studied`, `skills_listed_only`, `skills_keyword_only`, and the
  full `skill_kinds` map.
- **Months by kind of work** (exact only) and the number of roles with
  uncertain dates.
- **Education:** level, major, status and end date.
- **Certifications:** earned names, and every status.
- `rules_version`.

It has no weights and no scores. **Phase 3D does not use it in
matching:**
- the main engine, its scores and the match categories are unchanged;
- application statuses are untouched;
- the offline experiment in
  [PHASE3D_EVALUATION.md](PHASE3D_EVALUATION.md) §5 uses the existing
  formulas with different skill inputs.

### How a candidate change should invalidate old matches (for 3E)

Today a saved analysis is flagged "possibly outdated"
(`services/job_analysis.outdated_reasons`) when any of these change:
- the resume text (`analysis_resume_hash`);
- the job description (`analysis_job_hash`);
- the profile facts the AI is given (`analysis_profile_hash`, or
  `ai_profile_updated_at` for older analyses);
- the analysis rules version.

Phase 3D keeps this as it is:

| Change | Effect on saved analyses |
|---|---|
| A new or removed resume | Resume fingerprint changes → outdated |
| A record added from the evidence view | Profile facts and `ai_profile_updated_at` change → outdated |
| A review choice (confirm, ignore, undo) | No fact changes → **not** outdated |
| A new reading rules version (e.g. 3d.4 → 3d.5) | Not tracked today, because 3D evidence is not used in scoring |

If 3E uses `matching_view` in a score, it should:
1. store the evidence rules version and a fingerprint of the
   `matching_view` used, next to the existing fingerprints;
2. report "evidence rules changed" or "evidence changed" as further
   outdated reasons;
3. decide whether an "ignored" choice should remove a skill from
   matching. That is a product decision: in 3D, ignoring only hides an
   item in the review list;
4. never change an application's status because an analysis became
   outdated. This is the rule today.
