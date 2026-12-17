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

## Rules for new migrations

- Add; don't change or remove. Never drop or rename a column that an
  older database might rely on.
- Make every step safe to run again.
- Keep the old code paths that read old data shapes.
- Test against a temporary database (see [TESTING.md](TESTING.md)),
  never against `backend/applications.db`.
