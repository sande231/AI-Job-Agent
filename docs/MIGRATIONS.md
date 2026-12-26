# Database migrations

The app uses one SQLite file, `backend/applications.db`. There is no
separate migration tool: each time the backend starts, `backend/main.py`
runs the `create_*` functions in `backend/database/`, and they bring an
older database up to date.

## How an upgrade works

- **New tables** use `CREATE TABLE IF NOT EXISTS`. An existing table is
  left alone.
- **New columns** use `ALTER TABLE ... ADD COLUMN`. A column that is
  already there is skipped (either by catching SQLite's "duplicate
  column" error or by checking `PRAGMA table_info` first).
- **New indexes** use `CREATE INDEX IF NOT EXISTS`.
- No start-up step deletes rows, renames or drops columns, or rewrites
  stored values. Data written in an older shape is read as it is and
  changed only when the user next saves it. For example, profile records
  stored as plain text lines are shown as text-only records until edited.

Running the upgrade twice changes nothing the second time.

## Tables (end of Phase 2)

`applications`, `discovered_jobs`, `resume_profiles`, `resume_imports`,
`processed_emails`, `interview_reminders`, `application_documents`,
`application_document_versions`, `application_preparation`,
`interview_rounds`, `interview_preparation`, `interview_questions`.

## Before upgrading a database you care about

1. Stop the backend.
2. Copy `backend/applications.db` somewhere outside the repository.
3. Start the backend. Check that your data looks right.

To restore, stop the backend and copy the file back.

## How Phase 2G checked this

Without opening any rows, the table definitions of a real database were
read through a read-only connection and copied into an empty temporary
database. Then the start-up upgrade ran against the copy. The result had
the same 12 tables and columns as a newly created database, a second
run changed nothing, and the real file's checksum was the same before
and after. The backend test suite also covers upgrades from older table
shapes on temporary databases.

## Populated upgrade tests (Phase 2G.1)

`backend/test_data/legacy_schemas/` holds the table definitions that
eight earlier versions created, from the first backend (1 table) to the
end of Phase 2F (12 tables; Phase 2G did not change the schema). Phase
3D added a ninth (see below). They
were made by running each commit's `create_*` functions in an empty
temporary folder.

`backend/test_populated_migrations.py` builds a temporary database from
each one, fills it with synthetic records in the shapes that version
wrote, and runs today's upgrade three times. It checks that ids, values,
record counts and links between tables are unchanged, foreign keys and
integrity checks pass, the result matches a new database table for
table and column for column, a second run changes nothing, everything
reads back through the API, and reading writes nothing. The records
include complete and incomplete profiles, decided and pending resume
imports, saved jobs with and without analyses, applications in six
statuses (one a status no current version writes), a cover letter with
three versions, past and upcoming interview rounds, practice answers,
notes, follow-ups, missing optional fields and legacy date formats
(`October 14, 2025 at 2:30 PM`, `09/20/2025`, `2025-10-02T11:00`).

One thing the upgrade deliberately leaves alone: resume uploads decided
before Phase 2F still hold their extracted text, because start-up never
rewrites stored values. Uploads decided since Phase 2F keep only the
file name, date and decision. The old texts are cleared when the user
removes their resume from the Profile page.

## Phase 3B columns

`discovered_jobs` gained four additive columns:

- `analysis_version` (TEXT);
- `analysis_checks` (TEXT, JSON);
- `analysis_issue` (TEXT, JSON);
- `analysis_revision` (INTEGER NOT NULL DEFAULT 0).

They are added by the same startup migration and checked by the populated
upgrade tests. Existing rows keep their analysis. Rows without
`analysis_version` read as outdated ("earlier matching rules") until the
user reanalyzes them. Nothing is deleted or rewritten.

## Phase 3D column

`resume_profiles` gained one additive column, `evidence_review` (TEXT,
JSON). It holds the Resume understanding review choices as
`{item_id: {decision, at, added?}}`. A missing or empty value reads as
"no choices yet"; nothing is backfilled. It is added by the same start-up
migration (`PROFILE_3D_COLUMNS`) and is cleared when the resume text is
removed.

The populated upgrade tests now cover **9** historical schemas. Schema
`09_745cf22.sql` is the start of Phase 3D, with the Phase 3B columns.
For every schema the test also opens `/profile/evidence`, so each old
profile shape reads without error.

## Phase 3E column

`resume_profiles` gained one additive column, `matching_exclusions`
(TEXT, JSON list of skill names). It holds the skills the user chose to
leave out of job matching.

- It is added by the same start-up migration (`PROFILE_3E_COLUMNS`).
  A missing or empty value reads as `[]`; nothing is backfilled.
- It is not cleared when the resume is removed: it is a choice about
  skill names, like a preference. It stays reversible from Resume
  understanding.
- No match result, label, rank or evidence is stored. They are worked
  out on request, so the change needs no data migration and leaves
  nothing stale behind.
- `discovered_jobs` is unchanged. Existing AI scores and statuses are
  kept as they are, and are shown only as the optional AI analysis.

The populated upgrade tests now cover **10** historical schemas. Schema
`10_4e7bbd0.sql` is the end of Phase 3D. For every schema the test also
reads the profile (`matching_exclusions` is `[]`), lists the saved jobs
(each with a `local_match` of rules `3e.1`) and opens the Dashboard
(`uses_ai` is false).

## Phase 3F: one column and one table

- **`resume_profiles.preference_modes`** (TEXT, JSON object).
  - It holds the strict/flexible mode per preference, for example
    `{"employment_types": "only", "excluded_keywords": "warn"}`.
  - It is added by the same start-up migration. A missing or empty value
    reads as `{}`, which means every preference is flexible ("prefer") and
    excluded keywords "exclude", the same as before.
  - Nothing is backfilled: **no existing profile became strict.**
- **`career_insights`** (new table): one checked AI insight per
  discovered job.
  - Columns: `discovered_job_id` UNIQUE, references `discovered_jobs`
    ON DELETE CASCADE; `content`; `candidate_fingerprint`;
    `job_fingerprint`; `rules_version`; `matching_version`; `model`;
    `created_at`.
  - It starts empty. It holds no request payload.
  - It is cleared when the resume is removed.
- `discovered_jobs` is unchanged. Earlier AI analyses (`analysis`,
  scores, notes) are kept and shown read-only as "Earlier AI analysis
  (historical)".

The populated upgrade tests now cover **11** historical schemas, adding
the end of Phase 3E. For every schema the test checks that:

- the profile reads with `preference_modes` = `{}`;
- the saved jobs list with `local_match` of rules `3f.1` and no job is
  filtered by a strict preference;
- `career_insights` exists and is empty;
- deleting a job leaves no orphaned insight.

## Phase 3G: no schema change; secure_delete

- No table or column was added.
- Every connection now sets `PRAGMA secure_delete = ON`, so deleted rows
  (for example a removed AI insight) are overwritten in the database file
  instead of only being unlinked. It is a connection setting, not a
  migration: it changes nothing in an existing database until rows are
  deleted.
- Saved local matches move from rules `3f.1` to `3g.1`. They are
  recomputed when read (the version is part of the cache key), and nothing
  is rewritten at start-up.
- Saved insights made with insights rules `3f.1` show as outdated
  (existing behaviour). Nothing is regenerated by itself.
- The populated upgrade tests (11 schemas) now expect `local_match` of
  rules `3g.1`.

## Phase 3G.1: one added column

- `application_document_versions.privacy_fingerprint TEXT` (ADD COLUMN,
  only if missing; safe to run again). It records which privacy choices
  (skills left out, evidence ignored) an AI-written version was made with,
  so a later change can mark it "Affected by privacy changes". Existing rows
  get NULL, meaning unknown: they are never flagged, and nothing is rewritten
  or deleted. Versions you wrote yourself always store NULL.
- Saved local matches move from rules `3g.1` to `3g.2`; they are recomputed
  when read, and nothing is rewritten at start-up. The populated upgrade
  tests now expect `3g.2`.
- No table was added or removed. The three retired endpoints (410) leave
  saved analyses as they are; they are still shown, read-only.
- The consent key from the confirmation preview is not stored in the
  database.

## Phase 3G.2: no schema change

- No table or column was added, changed or removed.
- Saved local matches move from rules `3g.2` to `3g.3`. They are
  recomputed when read, and nothing is rewritten at start-up. The
  populated upgrade tests now expect `3g.3`.
- Saved AI career insights record the matching rules they were written
  with. After the upgrade, an insight written under `3g.2` is shown as
  outdated (the existing Phase 3F behaviour). It is kept, and nothing is
  regenerated automatically.
- The insight check rules stay `3g.2`. The one change there (a next step
  that only repeats a requirement's learning advice is not shown twice)
  applies to new answers only. A version bump would have marked every
  saved insight outdated for a display-only change.

## Phase 4A: no schema change

- No table or column was added, changed or removed.
- Jobs saved by a live search now carry `search_details.source_record`:
  - the provider, its job id, the retrieval time, and the standard fields the provider states (section 4 of `docs/PHASE4A_DISCOVERY_ARCHITECTURE.md`);
  - it lives in the existing JSON text column;
  - older rows simply do not have it.
- The matching fingerprint leaves `source_record` out, so saved jobs from before Phase 4A keep their fingerprints and matches. All Phase 3 evaluations reproduce exactly.
- Sample jobs are stored exactly as before.

## Phase 4B: identity columns and duplicate decisions (additive)

- **New `discovered_jobs` columns** (all `TEXT`, all derived from the row's own title, company, location, link and `search_details.source_record`; nothing is invented):
  - `identity_key`: the Phase 4A title/company/location lookup in `LOWER(TRIM())` form (ASCII-only lowering, spaces trimmed, exactly as SQLite did);
  - `legacy_url_key`: the Phase 4A link lookup (lowercased, before `?`);
  - `link_key`: a job-specific link in comparison form (null for careers pages and shared forms);
  - `provider`, `provider_job_id`: from the provider record. Older rows get `adzuna` or `sample` from their source name, and no job id;
  - `requisition_id`: only when the provider stated one;
  - `employer_key`, `title_key`, `identity_version`.
- **Indexes:**
  - `idx_discovered_identity`, `idx_discovered_legacy_url`;
  - `idx_discovered_link` (partial);
  - `idx_discovered_provider_job` (partial);
  - `idx_discovered_requisition` (partial);
  - `idx_discovered_employer_title`.

  The Find & Save, manual and sample duplicate lookups now use them and give exactly the Phase 4A answers.
- **New tables:**
  - `duplicate_actions`: one row per decision of the person (group, different, separate, representative), with `undone_at`;
  - `duplicate_pair_decisions`: its pair decisions, `job_a < job_b`, cascading with the action.

  Automatic groups are never stored: they are computed when read.
- **How the upgrade runs:**
  - missing columns are added (a concurrent start that added them first is tolerated);
  - every row not yet at this normalization version is filled in **one transaction** (`BEGIN IMMEDIATE`). An interrupted upgrade leaves no half-filled row, and the next start finishes it;
  - indexes and tables use `IF NOT EXISTS`, and a second run changes nothing;
  - no existing value is changed, and no row is deleted.
- **Tests:**
  - `test_populated_migrations.py` adds the Phase 4A schema (`12_4ed9540.sql`);
  - `test_phase4b_integration.py` covers:
    - an upgrade from a populated Phase 4A database with duplicates, missing provider records and broken JSON;
    - three repeated runs, an interrupted run, four concurrent upgrades;
    - foreign keys, removing a source, deleting an application.
- **Removing a source:** `database.remove_discovered_job(id)` deletes that posting and the decisions that name it. It never deletes an application, which keeps its own copy of the job. There is no UI control for it yet.

## Phase 4C: search and observation records (additive)

- **No change to existing tables:** no column is added to `discovered_jobs`, and no existing row is changed.
- **New tables** (`database/freshness.py`, created from `create_discovered_jobs_table()`):
  - `discovery_searches`: one row per planned search of a Find & Save run (searched_at, provider, signature, status `complete`/`failed`/`not_tried`, exhaustive, received, page_size);
  - `posting_observations`: one row per saved posting returned by a search (discovered_job_id with `ON DELETE CASCADE`, search_id, signature, observed_at, and the posting date, closing date and status as the source stated them then);
  - indexes `idx_discovery_searches_signature` (signature, searched_at) and `idx_posting_observations_job` (discovered_job_id, observed_at).
- **Nothing is backfilled:**
  - a saved job from before Phase 4C has no observation until a search returns it again;
  - its "first discovered" time comes only from its own `source_record.retrieved_at` (Phase 4A and later), read when needed, never copied;
  - "last seen" stays unknown.
- **Idempotent:** `CREATE ... IF NOT EXISTS` in one transaction; repeated starts change nothing.
- **Removing a source:** `remove_discovered_job` also deletes that posting's observations (foreign keys are not enforced on every connection).
- **Source record (JSON):**
  - new postings also keep `salary_min`, `salary_max`, `salary_text`, `posted_text`, `expires_text` and `status`, when stated;
  - older rows are read as they are.
- **Tests:**
  - `test_populated_migrations.py` adds the Phase 4B schema (`13_c6ae6de.sql`, 13 schemas);
  - `test_phase4c_freshness.py` upgrades a populated Phase 4B database three times. Rows and applications are unchanged, and no observation or search is invented;
  - the 4C matrix's migration scenarios start from the Phase 4B schema.

## Phase 4D: source settings and provider run outcomes (additive)

- **No change to existing tables:** no column is added to `discovered_jobs`, `discovery_searches` or `posting_observations`, and no existing row is changed.
- **New tables** (`database/source_settings.py`, created from `create_discovered_jobs_table()` after the Phase 4C tables):
  - `source_settings`: one row per source the person hid or restored (`source_key` primary key = the provider id, e.g. `adzuna`, or `manual`; `hidden` 0/1; `updated_at`). Display only;
  - `provider_runs`: one row per provider per Find & Save run, including a run that ended in an error (`started_at`, the same time as that run's Phase 4C search records; `recorded_at`; `provider`, `provider_name`; `status` complete/partial/failed; `failure` kind; `ended_in_error`; counts of requests, results received, usable, unusable and without a link; searches planned, complete, failed, not tried);
  - index `idx_provider_runs_provider` (provider, started_at).
- **Nothing is backfilled.** A run from before Phase 4D is known only from its Phase 4C search records: it is counted as a run whose outcome was not recorded, and its requests and results stay unknown (`null`), never zero.
- **Idempotent:** `CREATE ... IF NOT EXISTS`; repeated starts change nothing. Hide and restore use `BEGIN IMMEDIATE` and an upsert, so two at once leave one row per source.
- **Nothing is deleted by hiding:** hiding writes only `source_settings`. Removing a saved posting does not touch either table (they do not refer to postings).
- **Tests:**
  - `test_populated_migrations.py` adds the Phase 4C.1 schema (`14_c3bc26c.sql`, 14 schemas);
  - `test_phase4d_sources.py` upgrades a populated Phase 4C.1 database three times (every row kept, the new tables empty, a legacy run counted as "outcome not recorded"), checks a restart keeps a hidden source hidden, and runs hides and restores from six threads at once;
  - the 4D matrix's migration scenario (R23) starts from the Phase 4C.1 schema.

## Phase 4D.1: no schema change

- No table, column or index was added or changed. Pay readings are worked
  out when a posting is read and are not stored, so no backfill was needed.
- The migration tests (`test_populated_migrations.py`, the Phase 4D upgrade
  test) pass unchanged.

## Phase 4D.2: no schema change

- No table, column or index was added or changed. Experience readings are
  worked out when a posting is read and are not stored.
- Matching results are cached in memory only, keyed by
  `MATCHING_RULES_VERSION` (now 4d2.1), so they are recomputed.
- Saved AI insights made with matching rules 3g.3 are shown as outdated
  ("matching rules changed"), never regenerated or overwritten. AI analyses
  and saved application materials are not touched.
- The migration tests pass. One assertion checks the matching rules version
  of an upgraded database (now 4d2.1).

## Phase 4D.2.1: no schema change

- No table, column or index was added or changed. Alternative
  qualifications and student positions are worked out when a posting is
  read and are not stored.
- Matching results are cached in memory only, keyed by
  `MATCHING_RULES_VERSION` (now 4d21.1), so they are recomputed.
- Saved AI insights made with matching rules 4d2.1 are shown as outdated
  ("matching rules changed"), never regenerated or overwritten (the owner's
  decision 3).
- The migration tests pass. One assertion checks the matching rules version
  of an upgraded database (now 4d21.1).

## Phase 4D.2.2: no schema change

- No table, column or index was added or changed. Qualification structures
  are worked out when a posting is read and are not stored.
- Matching results are recomputed because `MATCHING_RULES_VERSION` is now
  4d21.2. Saved AI insights made with 4d21.1 are shown as outdated, never
  regenerated (the owner's decision).
- One migration test assertion checks the matching rules version of an
  upgraded database (now 4d21.2).

## Phase 4D.2.3: no schema change

- No table, column or index was added or changed.
- Matching results are recomputed because `MATCHING_RULES_VERSION` is now
  4d21.3. Saved AI insights made with 4d21.2 are shown as outdated, never
  regenerated.
- One migration test assertion checks the matching rules version of an
  upgraded database (now 4d21.3).

## Phase 4D.2.4: no schema change

- No table, column or index was added or changed.
- Matching results are recomputed because `MATCHING_RULES_VERSION` is now
  4d21.4 (and career areas 3g.4). Saved AI insights made with 4d21.3 are
  shown as outdated, never regenerated.
- The migration test assertion on an upgraded database's matching rules
  version now checks 4d21.4.

## Phase 4D FINAL: no schema change

- No table, column or index was added or changed.
- Matching results are recomputed because `MATCHING_RULES_VERSION` is now
  4d21.5 (career areas still 3g.4). Saved AI insights made with 4d21.4 are
  shown as outdated, never regenerated.
- The migration test assertion on an upgraded database's matching rules
  version now checks 4d21.5.

## Phase 4D release preparation: no schema change

- No table, column or index was added or changed.
- Matching results are recomputed because `MATCHING_RULES_VERSION` is now
  4d21.6 (F1; the posting reader stays 4d21.5, career areas 3g.4). Saved AI
  insights made with 4d21.5 are shown as outdated, never regenerated.
- The migration test assertion on an upgraded database's matching rules
  version now checks 4d21.6.

## Rules for new migrations

- Add; don't change or remove. Never drop or rename a column that an
  older database might rely on.
- Make every step safe to run again.
- Keep the old code paths that read old data shapes.
- Test against a temporary database (see [TESTING.md](TESTING.md)),
  never against `backend/applications.db`.
