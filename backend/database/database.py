import json
import os
import sqlite3
from contextlib import contextmanager

from datetime import datetime
from pathlib import Path

from services.application_lifecycle import (
    LIFECYCLE,
    NOT_SUBMITTED_STATUSES,
)
from services.interview_dates import (
    is_upcoming,
    parse_interview_date,
)


DATABASE_NAME = "applications.db"

# The real database: backend/applications.db (the backend runs from
# backend/). Automated tests set JOB_AGENT_TESTING=1 (conftest.py) and
# are then refused access to it, whatever their working folder is.
REAL_DATABASE_PATH = Path(__file__).resolve().parent.parent / "applications.db"
TESTING_ENV_VAR = "JOB_AGENT_TESTING"


class RealDatabaseAccessError(RuntimeError):
    """A test tried to open the real database."""


def get_connection():
    """Open the database. Every query in this module goes through here."""
    if (
        os.environ.get(TESTING_ENV_VAR) == "1"
        and Path(DATABASE_NAME).resolve() == REAL_DATABASE_PATH.resolve()
    ):
        raise RealDatabaseAccessError(
            "Automated tests must never open the real database "
            "(backend/applications.db). Use a temporary folder."
        )

    connection = sqlite3.connect(DATABASE_NAME)
    # Phase 3G: deleted rows (an insight, a note, a resume's derived data)
    # are overwritten in the file, not left in free pages.
    connection.execute("PRAGMA secure_delete = ON")
    return connection


# =========================================================
# APPLICATIONS
# =========================================================

def create_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

    # Add newer columns safely if they do not already exist
    new_columns = [
        ("job_url", "TEXT"),
        ("match_score", "INTEGER"),
        ("location", "TEXT"),
        ("date_applied", "TEXT"),
        ("interview_date", "TEXT"),
        ("deadline", "TEXT"),
        ("notes", "TEXT"),
        ("applied_via", "TEXT"),
        ("ats_platform", "TEXT"),
        ("submission_status", "TEXT"),
        # The discovered job this application was moved from, so its
        # saved AI analysis stays available (NULL = added manually or
        # moved before this column existed).
        ("discovered_job_id", "INTEGER"),
    ]

    for column_name, column_type in new_columns:
        try:
            cursor.execute(
                f"""
                ALTER TABLE applications
                ADD COLUMN {column_name} {column_type}
                """
            )
        except sqlite3.OperationalError:
            # Column already exists
            pass

    # A discovered job can become at most ONE application (stops
    # double-clicks or two tabs from creating duplicates). Partial
    # index: manual applications (NULL) are not affected.
    try:
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
                idx_applications_discovered_job
            ON applications (discovered_job_id)
            WHERE discovered_job_id IS NOT NULL
        """)
    except sqlite3.IntegrityError:
        # Older data already has duplicates: keep them, skip the index.
        pass

    connection.commit()
    connection.close()


def save_application_to_db(
    title,
    company,
    description,
    status,
    job_url=None,
    match_score=None,
    location=None,
    date_applied=None,
    interview_date=None,
    deadline=None,
    notes=None,
    applied_via="manual",
    ats_platform=None,
    submission_status=None,
    discovered_job_id=None,
):
    connection = get_connection()

    try:
        # "with connection" commits, or rolls back if the INSERT fails
        # (e.g. the unique index refuses a duplicate), and the
        # connection is always closed - so a failed insert never leaves
        # the database locked.
        with connection:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO applications (
                    title,
                    company,
                    description,
                    status,
                    job_url,
                    match_score,
                    location,
                    date_applied,
                    interview_date,
                    deadline,
                    notes,
                    applied_via,
                    ats_platform,
                    submission_status,
                    discovered_job_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                title,
                company,
                description,
                status,
                job_url,
                match_score,
                location,
                date_applied,
                interview_date,
                deadline,
                notes,
                applied_via,
                ats_platform,
                submission_status,
                discovered_job_id,
            ))

            application_id = cursor.lastrowid
    finally:
        connection.close()

    return application_id


def get_applications_from_db():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            title,
            company,
            description,
            status,
            job_url,
            match_score,
            location,
            date_applied,
            interview_date,
            deadline,
            notes,
            applied_via,
            ats_platform,
            submission_status,
            discovered_job_id
        FROM applications
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()

    connection.close()

    applications = []

    for row in rows:
        applications.append({
            "id": row[0],
            "title": row[1],
            "company": row[2],
            "description": row[3],
            "status": row[4],
            "job_url": row[5],
            "match_score": row[6],
            "location": row[7],
            "date_applied": row[8],
            "interview_date": row[9],
            "deadline": row[10],
            "notes": row[11],
            "applied_via": row[12],
            "ats_platform": row[13],
            "submission_status": row[14],
            "discovered_job_id": row[15],
        })

    return applications



def get_application_by_id(application_id):
    """
    Return one application as a dictionary, or None if no
    application has this id.
    """
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            title,
            company,
            description,
            status,
            job_url,
            match_score,
            location,
            date_applied,
            interview_date,
            deadline,
            notes,
            applied_via,
            ats_platform,
            submission_status,
            discovered_job_id
        FROM applications
        WHERE id = ?
        LIMIT 1
    """, (application_id,))

    row = cursor.fetchone()
    connection.close()

    if row is None:
        return None

    return {
        "id": row[0],
        "title": row[1],
        "company": row[2],
        "description": row[3],
        "status": row[4],
        "job_url": row[5],
        "match_score": row[6],
        "location": row[7],
        "date_applied": row[8],
        "interview_date": row[9],
        "deadline": row[10],
        "notes": row[11],
        "applied_via": row[12],
        "ats_platform": row[13],
        "submission_status": row[14],
        "discovered_job_id": row[15],
    }

def update_application_status(
    application_id,
    new_status,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
    """, (
        new_status,
        application_id,
    ))

    connection.commit()

    updated_rows = cursor.rowcount

    connection.close()

    return updated_rows


def mark_application_applied(application_id, date_applied):
    """
    Saved/Preparing -> Applied with the given date. The status check is
    part of the UPDATE, so a second click (or a second tab) changes
    nothing and returns 0.
    """
    connection = get_connection()
    cursor = connection.cursor()

    placeholders = ", ".join("?" for _ in NOT_SUBMITTED_STATUSES)

    cursor.execute(f"""
        UPDATE applications
        SET status = 'Applied',
            date_applied = ?
        WHERE id = ?
          AND status IN ({placeholders})
    """, (date_applied, application_id, *NOT_SUBMITTED_STATUSES))

    connection.commit()
    updated_rows = cursor.rowcount
    connection.close()

    return updated_rows


def update_application_applied_date(application_id, date_applied):
    """Set or clear (None) the date an application was submitted."""
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE applications
        SET date_applied = ?
        WHERE id = ?
    """, (date_applied, application_id))

    connection.commit()
    updated_rows = cursor.rowcount
    connection.close()

    return updated_rows


def update_application_interview_date(
    application_id,
    interview_date,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE applications
        SET interview_date = ?
        WHERE id = ?
    """, (
        interview_date,
        application_id,
    ))

    connection.commit()

    updated_rows = cursor.rowcount

    connection.close()

    return updated_rows


def update_application_notes(
    application_id,
    notes,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE applications
        SET notes = ?
        WHERE id = ?
    """, (
        notes,
        application_id,
    ))

    connection.commit()

    updated_rows = cursor.rowcount

    connection.close()

    return updated_rows



def delete_application_from_db(
    application_id,
):
    """
    Delete one application row. Its stored materials (documents, their
    versions and the preparation checklist, Phase 2D) and its interviews
    (rounds, interview checklist and practice questions, Phase 2E) are
    removed in the same transaction, so nothing is left behind and
    nothing half-deleted. Nothing else (e.g. the saved job analysis) is
    touched.
    """
    from database.interviews import delete_interviews_in
    from database.materials import delete_materials_in

    connection = get_connection()

    try:
        with connection:
            cursor = connection.execute("""
                DELETE FROM applications
                WHERE id = ?
            """, (
                application_id,
            ))
            deleted_rows = cursor.rowcount

            if deleted_rows:
                delete_materials_in(connection, application_id)
                delete_interviews_in(connection, application_id)
    finally:
        connection.close()

    return deleted_rows


# =========================================================
# RESUME PROFILE
# =========================================================

# Single-value text columns of resume_profiles.
PROFILE_TEXT_COLUMNS = (
    "name", "education", "career_goal", "email", "phone",
    "linkedin_url", "github_url", "portfolio_url",
    "location", "headline", "expected_graduation",
    "updated_at", "ai_profile_updated_at",
    # Phase 2F
    "preferred_name", "city", "region", "country", "website_url",
    "experience_level", "resume_filename", "resume_uploaded_at",
)

# Integer columns (Phase 2F).
PROFILE_INT_COLUMNS = ("resume_file_size",)

# Structured records (Phase 2F), JSON lists. NULL means "never saved as
# records": the old text fields are shown as entries instead.
PROFILE_ENTRY_COLUMNS = (
    "education_entries", "experience_entries", "project_entries",
    "certification_entries",
)

# Columns stored as JSON lists.
PROFILE_LIST_COLUMNS = (
    "skills", "experience", "projects",
    "certifications", "languages",
    "preferred_job_titles", "employment_types", "preferred_locations",
    "work_arrangements", "preferred_industries",
    # Phase 2F
    "preferred_technologies", "excluded_keywords", "career_areas",
    # Phase 3E
    "matching_exclusions",
)

# Columns stored as JSON objects.
PROFILE_DICT_COLUMNS = ("field_sources", "skill_sources", "skill_meta", "evidence_review", "preference_modes")

# Added in Phase 1, step 7 (ADD COLUMN only - old rows keep their data).
PROFILE_EXTRA_COLUMNS = (
    "location", "headline", "expected_graduation",
    "certifications", "languages",
    "preferred_job_titles", "employment_types", "preferred_locations",
    "work_arrangements", "preferred_industries",
    "field_sources", "skill_sources",
    "updated_at", "ai_profile_updated_at",
)

# Added in Phase 2F (ADD COLUMN only).
PROFILE_2F_COLUMNS = (
    ("preferred_name", "TEXT"), ("city", "TEXT"), ("region", "TEXT"),
    ("country", "TEXT"), ("website_url", "TEXT"), ("experience_level", "TEXT"),
    ("resume_filename", "TEXT"), ("resume_uploaded_at", "TEXT"),
    ("resume_file_size", "INTEGER"),
    ("education_entries", "TEXT"), ("experience_entries", "TEXT"),
    ("project_entries", "TEXT"), ("certification_entries", "TEXT"),
    ("preferred_technologies", "TEXT"), ("excluded_keywords", "TEXT"),
    ("career_areas", "TEXT"), ("skill_meta", "TEXT"),
)

# Added in Phase 3D (ADD COLUMN only): the user's confirm/ignore choices
# in the Resume understanding view, as item ids without resume text.
PROFILE_3D_COLUMNS = (
    ("evidence_review", "TEXT"),
)

# Added in Phase 3E (ADD COLUMN only): skills the user chose to leave out
# of local job matching, as a list of skill names. The skills themselves
# stay in the profile; restoring one removes it from this list.
PROFILE_3E_COLUMNS = (
    ("matching_exclusions", "TEXT"),
)

# Added in Phase 3F (ADD COLUMN only): how each preference is used -
# flexible ("prefer") or strict ("only"); excluded keywords "exclude" or
# "warn". NULL (every existing profile) means the defaults: flexible, and
# excluded keywords left out of the main list as in Phase 3E.
PROFILE_3F_COLUMNS = (
    ("preference_modes", "TEXT"),
)

# NOT NULL columns of the original table and their empty value.
PROFILE_NOT_NULL_DEFAULTS = {
    "name": "",
    "education": "",
    "career_goal": "",
    "skills": "[]",
    "experience": "[]",
    "projects": "[]",
    "resume_text": "",
}

def create_resume_profile_table():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS resume_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            education TEXT NOT NULL,
            career_goal TEXT NOT NULL,
            skills TEXT NOT NULL,
            experience TEXT NOT NULL,
            projects TEXT NOT NULL,
            resume_text TEXT NOT NULL
        )
    """)

    # Add newer columns safely if they do not already exist.
    # Only ADD COLUMN is used: existing rows keep all their data and
    # the new columns start as NULL (= "not provided").
    new_columns = [
        ("email", "TEXT"),
        ("phone", "TEXT"),
        ("linkedin_url", "TEXT"),
        ("github_url", "TEXT"),
        ("portfolio_url", "TEXT"),
    ] + [
        # Phase 1, step 7: editable profile.
        (column, "TEXT")
        for column in PROFILE_EXTRA_COLUMNS
    ] + [
        # Raised by every profile write; edits must name the version
        # they started from (two tabs cannot overwrite each other).
        ("profile_version", "INTEGER NOT NULL DEFAULT 0"),
    ] + list(PROFILE_2F_COLUMNS) + list(PROFILE_3D_COLUMNS) + list(PROFILE_3E_COLUMNS) + list(PROFILE_3F_COLUMNS)

    for column_name, column_type in new_columns:
        try:
            cursor.execute(
                f"""
                ALTER TABLE resume_profiles
                ADD COLUMN {column_name} {column_type}
                """
            )
        except sqlite3.OperationalError:
            # Column already exists
            pass

    connection.commit()
    connection.close()


def save_resume_profile_to_db(
    profile,
    resume_text,
):
    connection = get_connection()

    try:
        # "with connection" commits the DELETE and INSERT together, or
        # rolls both back if anything fails - so a failed insert never
        # leaves the table without a profile.
        with connection:
            cursor = connection.cursor()

            # Keep only the latest/current resume profile
            cursor.execute("""
                DELETE FROM resume_profiles
            """)

            cursor.execute("""
                INSERT INTO resume_profiles (
                    name,
                    education,
                    career_goal,
                    skills,
                    experience,
                    projects,
                    resume_text,
                    email,
                    phone,
                    linkedin_url,
                    github_url,
                    portfolio_url
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                profile.name,
                profile.education,
                profile.career_goal,
                json.dumps(profile.skills),
                json.dumps(profile.experience),
                json.dumps(profile.projects),
                resume_text,
                profile.email,
                profile.phone,
                profile.linkedin_url,
                profile.github_url,
                profile.portfolio_url,
            ))
    finally:
        connection.close()


def get_resume_profile_from_db():
    """
    The current profile row as a dict (lists and dicts decoded), or
    None. Columns missing from an old database read as None.
    """
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute("""
            SELECT *
            FROM resume_profiles
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()
    finally:
        connection.close()

    if row is None:
        return None

    stored = dict(row)
    profile = {"id": stored.get("id"), "resume_text": stored.get("resume_text") or ""}

    for column in PROFILE_TEXT_COLUMNS:
        profile[column] = stored.get(column)

    for column in PROFILE_LIST_COLUMNS:
        profile[column] = _load_json_list(stored.get(column))

    for column in PROFILE_DICT_COLUMNS:
        profile[column] = _load_json_dict(stored.get(column))

    for column in PROFILE_INT_COLUMNS:
        value = stored.get(column)
        profile[column] = value if isinstance(value, int) else None

    for column in PROFILE_ENTRY_COLUMNS:
        value = stored.get(column)
        profile[column] = None if value is None else _load_json_list(value)

    profile["version"] = stored.get("profile_version") or 0

    return profile


class ProfileVersionConflict(Exception):
    """The profile changed since the version the edit started from."""


def upsert_resume_profile(values, expected_version=None):
    """
    Write profile values to the single current profile row - an UPDATE
    in place (the row is never deleted), or an INSERT if there is no
    profile yet. Only known columns are written; lists/dicts are stored
    as JSON. Every write raises profile_version by one. Returns the row id.

    expected_version: the version the caller's edit is based on. The
    UPDATE only happens if the row still has that version (checked in
    the same statement, so two requests cannot both win); otherwise
    ProfileVersionConflict is raised and nothing is written.
    """
    allowed = (
        set(PROFILE_TEXT_COLUMNS) | set(PROFILE_LIST_COLUMNS)
        | set(PROFILE_DICT_COLUMNS) | set(PROFILE_INT_COLUMNS)
        | set(PROFILE_ENTRY_COLUMNS) | {"resume_text"}
    )
    unknown = set(values) - allowed

    if unknown:
        raise ValueError(f"Unknown profile columns: {sorted(unknown)}")

    encoded = {}

    for column, value in values.items():
        if column in PROFILE_ENTRY_COLUMNS:
            # None is stored as NULL: "show the old text fields as entries".
            value = None if value is None else json.dumps(value)
        elif column in PROFILE_LIST_COLUMNS or column in PROFILE_DICT_COLUMNS:
            value = json.dumps(value if value is not None else (
                [] if column in PROFILE_LIST_COLUMNS else {}
            ))
        elif column in PROFILE_NOT_NULL_DEFAULTS and value is None:
            value = PROFILE_NOT_NULL_DEFAULTS[column]

        encoded[column] = value

    connection = get_connection()

    try:
        with connection:
            row = connection.execute(
                "SELECT id FROM resume_profiles ORDER BY id DESC LIMIT 1"
            ).fetchone()

            if row is not None:
                assignments = ", ".join(
                    [f"{column} = ?" for column in encoded]
                    + ["profile_version = COALESCE(profile_version, 0) + 1"]
                )
                condition = "id = ?"
                parameters = [*encoded.values(), row[0]]

                if expected_version is not None:
                    condition += " AND COALESCE(profile_version, 0) = ?"
                    parameters.append(expected_version)

                cursor = connection.execute(
                    f"UPDATE resume_profiles SET {assignments} WHERE {condition}",
                    parameters,
                )

                if cursor.rowcount == 0:
                    raise ProfileVersionConflict()

                return row[0]

            if expected_version not in (None, 0):
                raise ProfileVersionConflict()

            insert = {**PROFILE_NOT_NULL_DEFAULTS, **encoded, "profile_version": 1}
            columns = ", ".join(insert)
            marks = ", ".join("?" for _ in insert)
            cursor = connection.execute(
                f"INSERT INTO resume_profiles ({columns}) VALUES ({marks})",
                tuple(insert.values()),
            )
            return cursor.lastrowid
    finally:
        connection.close()


def _load_json_dict(value):
    """A stored JSON object, or {} if missing or damaged."""
    try:
        result = json.loads(value) if value else {}
    except (TypeError, ValueError):
        return {}

    return result if isinstance(result, dict) else {}


# =========================================================
# RESUME IMPORTS (a re-uploaded resume waiting for review)
# =========================================================

def create_resume_imports_table():
    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS resume_imports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    filename TEXT,
                    resume_text TEXT NOT NULL,
                    extracted TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    resolved_at TEXT
                )
            """)
            # Phase 2F: the uploaded file's size (ADD COLUMN only).
            columns = {row[1] for row in connection.execute("PRAGMA table_info(resume_imports)")}
            if "file_size" not in columns:
                connection.execute("ALTER TABLE resume_imports ADD COLUMN file_size INTEGER")
    finally:
        connection.close()


def save_resume_import(resume_text, extracted, filename, created_at, file_size=None):
    """
    Store a newly uploaded resume for review. An older import still
    pending is marked 'replaced' (kept, not deleted).
    """
    connection = get_connection()

    try:
        with connection:
            # A replaced upload is never used again: its text (which
            # includes contact details) is not kept.
            connection.execute("""
                UPDATE resume_imports
                SET status = 'replaced', resolved_at = ?,
                    resume_text = '', extracted = '{}'
                WHERE status = 'pending'
            """, (created_at,))

            cursor = connection.execute("""
                INSERT INTO resume_imports
                    (created_at, filename, resume_text, extracted, status, file_size)
                VALUES (?, ?, ?, ?, 'pending', ?)
            """, (created_at, filename, resume_text, json.dumps(extracted), file_size))

            return cursor.lastrowid
    finally:
        connection.close()


def get_pending_resume_import():
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute("""
            SELECT * FROM resume_imports
            WHERE status = 'pending'
            ORDER BY id DESC LIMIT 1
        """).fetchone()
    finally:
        connection.close()

    if row is None:
        return None

    pending = dict(row)
    pending["extracted"] = _load_json_dict(pending["extracted"])
    return pending


def list_resume_imports(limit=20):
    """Earlier uploads waiting for review or decided (no resume text)."""
    connection = get_connection()

    try:
        rows = connection.execute("""
            SELECT id, created_at, filename, status, resolved_at, file_size
            FROM resume_imports ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()
    finally:
        connection.close()

    keys = ("id", "created_at", "filename", "status", "resolved_at", "file_size")
    return [dict(zip(keys, row)) for row in rows]


def resolve_resume_import(import_id, status, resolved_at):
    """Mark a pending import applied/discarded. Returns rows changed."""
    connection = get_connection()

    try:
        with connection:
            # Once decided, the upload's text is not needed any more (the
            # applied text is in the profile): only name, date and decision
            # stay for the history.
            cursor = connection.execute("""
                UPDATE resume_imports
                SET status = ?, resolved_at = ?, resume_text = '', extracted = '{}'
                WHERE id = ? AND status = 'pending'
            """, (status, resolved_at, import_id))
            return cursor.rowcount
    finally:
        connection.close()


def clear_resolved_import_texts():
    """Delete the text kept from earlier, already decided uploads."""
    connection = get_connection()

    try:
        with connection:
            return connection.execute("""
                UPDATE resume_imports SET resume_text = '', extracted = '{}'
                WHERE status != 'pending' AND (resume_text != '' OR extracted != '{}')
            """).rowcount
    finally:
        connection.close()


def _load_json_list(value):
    """A stored JSON list, or [] if the value is missing or damaged."""
    try:
        result = json.loads(value) if value else []
    except (TypeError, ValueError):
        return []

    return result if isinstance(result, list) else []


# =========================================================
# APPLICATION SUMMARY / EVENTS
# =========================================================

def get_application_summary():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT status, COUNT(*)
        FROM applications
        GROUP BY status
    """)

    rows = cursor.fetchall()

    connection.close()

    summary = {"total": 0}
    summary.update({status: 0 for status in LIFECYCLE})

    for status, count in rows:
        summary["total"] += count

        if status in summary:
            summary[status] = count

    return summary


def get_upcoming_events():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            title,
            company,
            status,
            interview_date,
            deadline
        FROM applications
        WHERE interview_date IS NOT NULL
           OR deadline IS NOT NULL
        ORDER BY
            CASE
                WHEN interview_date IS NOT NULL
                THEN interview_date
                ELSE deadline
            END
    """)

    rows = cursor.fetchall()

    connection.close()

    events = []

    for row in rows:
        events.append({
            "id": row[0],
            "title": row[1],
            "company": row[2],
            "status": row[3],
            "interview_date": row[4],
            "deadline": row[5],
        })

    return events





def get_upcoming_interviews():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            title,
            company,
            status,
            interview_date
        FROM applications
        WHERE interview_date IS NOT NULL
          AND status = 'Interview'
    """)

    rows = cursor.fetchall()

    connection.close()

    # Dates are parsed in Python (several stored formats are accepted)
    # and sorted by their real time, not by their text.
    upcoming = []
    now = datetime.now()

    for row in rows:
        moment = parse_interview_date(row[4])

        if moment is None or not is_upcoming(moment, now):
            continue

        upcoming.append((moment.when, row))

    upcoming.sort(key=lambda item: (item[0], item[1][0]))

    return [
        {
            "id": row[0],
            "title": row[1],
            "company": row[2],
            "status": row[3],
            "interview_date": row[4],
        }
        for _, row in upcoming
    ]


# =========================================================
# PROCESSED EMAILS
# =========================================================

def create_processed_emails_table():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS processed_emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gmail_message_id TEXT UNIQUE NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def is_email_processed(
    gmail_message_id,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT 1
        FROM processed_emails
        WHERE gmail_message_id = ?
        LIMIT 1
    """, (
        gmail_message_id,
    ))

    row = cursor.fetchone()

    connection.close()

    return row is not None


def mark_email_as_processed(
    gmail_message_id,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO processed_emails (
            gmail_message_id
        )
        VALUES (?)
    """, (
        gmail_message_id,
    ))

    connection.commit()
    connection.close()


# =========================================================
# INTERVIEW REMINDERS
# =========================================================

def create_interview_reminders_table():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS interview_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            interview_date TEXT NOT NULL,
            reminder_type TEXT NOT NULL,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (
                application_id,
                interview_date,
                reminder_type
            )
        )
    """)

    connection.commit()
    connection.close()


def is_interview_reminder_sent(
    application_id,
    interview_date,
    reminder_type="24_hour",
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT 1
        FROM interview_reminders
        WHERE application_id = ?
          AND interview_date = ?
          AND reminder_type = ?
        LIMIT 1
    """, (
        application_id,
        interview_date,
        reminder_type,
    ))

    row = cursor.fetchone()

    connection.close()

    return row is not None


def mark_interview_reminder_sent(
    application_id,
    interview_date,
    reminder_type="24_hour",
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO interview_reminders (
            application_id,
            interview_date,
            reminder_type
        )
        VALUES (?, ?, ?)
    """, (
        application_id,
        interview_date,
        reminder_type,
    ))

    connection.commit()
    connection.close()


# =========================================================
# DISCOVERED JOBS
# =========================================================

# Columns that hold the saved AI analysis of a discovered job.
# JSON columns hold a list (or the score_breakdown dict).
DISCOVERED_JOB_JSON_LIST_COLUMNS = (
    "matching_skills",
    "missing_skills",
    "strengths",
    "gaps",
    "improvement_suggestions",
)

DISCOVERED_JOB_COLUMNS = (
    "id",
    "title",
    "company",
    "description",
    "location",
    "job_url",
    "source",
    "match_score",
    "status",
    "score_breakdown",
    "matching_skills",
    "missing_skills",
    "strengths",
    "gaps",
    "recommendation",
    "improvement_suggestions",
    "explanation",
    "analyzed_at",
    "analysis_model",
    "analysis_resume_hash",
    "analysis_job_hash",
    "analysis_profile_hash",
    "search_details",
    "analysis_version",
    "analysis_checks",
    "analysis_issue",
    "analysis_revision",
)

ANALYSIS_COLUMNS = (
    "match_score",
    "score_breakdown",
    "matching_skills",
    "missing_skills",
    "strengths",
    "gaps",
    "recommendation",
    "improvement_suggestions",
    "explanation",
    "analyzed_at",
    "analysis_model",
    "analysis_resume_hash",
    "analysis_job_hash",
    "analysis_profile_hash",
    "analysis_version",
    "analysis_checks",
    "analysis_issue",
)

# Discovered-job statuses the application sets itself. A status the user
# chose (Saved, Applied, ...) is never replaced by an analysis.
SYSTEM_DISCOVERED_STATUSES = ("Discovered", "Review", "Needs review", "Low match")


def create_discovered_jobs_table():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS discovered_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT,
            job_url TEXT,
            source TEXT,
            match_score INTEGER,
            status TEXT NOT NULL DEFAULT 'Discovered'
        )
    """)

    # Only ADD COLUMN: existing jobs keep every value, and the new
    # columns start as NULL (= "not saved for this job").
    new_columns = [
        ("score_breakdown", "TEXT"),
        ("matching_skills", "TEXT"),
        ("missing_skills", "TEXT"),
        ("strengths", "TEXT"),
        ("gaps", "TEXT"),
        ("recommendation", "TEXT"),
        ("improvement_suggestions", "TEXT"),
        ("explanation", "TEXT"),
        ("analyzed_at", "TEXT"),
        ("analysis_model", "TEXT"),
        # SHA-256 fingerprints of the resume text and job description
        # the analysis was based on (used to spot outdated analyses;
        # the text itself is not copied here).
        ("analysis_resume_hash", "TEXT"),
        ("analysis_job_hash", "TEXT"),
        # Fingerprint of the profile facts the AI saw (skills, headline,
        # experience...), so profile edits mark the analysis outdated.
        ("analysis_profile_hash", "TEXT"),
        # How live discovery found the job (search, location, Adzuna
        # category / contract) - JSON, used for preference matching.
        ("search_details", "TEXT"),
        # Phase 3B. Version of the matching rules the analysis was made
        # with (services/match_policy.py ANALYSIS_VERSION; NULL = older).
        ("analysis_version", "TEXT"),
        # Results of the evidence checks (JSON: claim statuses, removed
        # items, injection flag) - skill names only, no resume text.
        ("analysis_checks", "TEXT"),
        # Why there is no analysis: not enough information in the
        # posting (JSON {kind, reason, at}).
        ("analysis_issue", "TEXT"),
        # Bumped by every analysis write, so an older AI answer that
        # arrives late can never replace a newer one.
        ("analysis_revision", "INTEGER NOT NULL DEFAULT 0"),
    ]

    for column_name, column_type in new_columns:
        try:
            cursor.execute(
                f"""
                ALTER TABLE discovered_jobs
                ADD COLUMN {column_name} {column_type}
                """
            )
        except sqlite3.OperationalError:
            pass

    connection.commit()
    connection.close()

    migrate_discovered_job_identity()
    create_duplicate_decision_tables()

    # Phase 4C: the app's own search and observation records (additive).
    from database.freshness import create_freshness_tables
    create_freshness_tables()

    # Phase 4D: source visibility settings and provider run outcomes (additive).
    from database.source_settings import create_source_tables
    create_source_tables()


# ---------------------------------------------------------------------------
# Phase 4B: identity columns (indexed duplicate lookups) and the person's
# own duplicate decisions. Additive only: no row is deleted or rewritten
# apart from filling the new columns, which are derived from the row's own
# title, company, location, link and provider record.
# ---------------------------------------------------------------------------

IDENTITY_COLUMN_TYPES = (
    ("identity_key", "TEXT"),       # the pre-4B title/company/location lookup, LOWER(TRIM()) form
    ("legacy_url_key", "TEXT"),     # the pre-4B link lookup
    ("link_key", "TEXT"),           # job-specific link, comparison form (Phase 4B)
    ("provider", "TEXT"),
    ("provider_job_id", "TEXT"),
    ("requisition_id", "TEXT"),     # only when the source states one
    ("employer_key", "TEXT"),
    ("title_key", "TEXT"),
    ("identity_version", "TEXT"),
)

IDENTITY_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_discovered_identity ON discovered_jobs (identity_key)",
    "CREATE INDEX IF NOT EXISTS idx_discovered_legacy_url ON discovered_jobs (legacy_url_key)",
    "CREATE INDEX IF NOT EXISTS idx_discovered_link ON discovered_jobs (link_key) WHERE link_key IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_discovered_provider_job ON discovered_jobs (provider, provider_job_id) "
    "WHERE provider_job_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_discovered_requisition ON discovered_jobs (employer_key, requisition_id) "
    "WHERE requisition_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS idx_discovered_employer_title ON discovered_jobs (employer_key, title_key)",
)


def _identity_values(title, company, location, job_url, source, search_details):
    from services.duplicates.identity import IDENTITY_COLUMNS, identity_columns

    values = identity_columns(title, company, location, job_url, source, search_details)
    return [values[name] for name in IDENTITY_COLUMNS]


def migrate_discovered_job_identity():
    """
    Add and fill the identity columns. One transaction: an interrupted
    run leaves no half-filled rows and the next start finishes it. Rows
    already filled by this normalization version are not touched again.
    """
    from services.duplicates.identity import IDENTITY_COLUMNS
    from services.duplicates.normalize import NORMALIZATION_VERSION

    connection = get_connection()
    try:
        existing = {row[1] for row in connection.execute("PRAGMA table_info(discovered_jobs)")}
        for name, kind in IDENTITY_COLUMN_TYPES:
            if name not in existing:
                try:
                    connection.execute(f"ALTER TABLE discovered_jobs ADD COLUMN {name} {kind}")
                except sqlite3.OperationalError as error:
                    # Another start-up added it a moment ago.
                    if "duplicate column" not in str(error):
                        raise
        connection.commit()

        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute("""
            SELECT id, title, company, location, job_url, source, search_details
            FROM discovered_jobs
            WHERE identity_version IS NULL OR identity_version != ?
        """, (NORMALIZATION_VERSION,)).fetchall()
        assignments = ", ".join(f"{name} = ?" for name in IDENTITY_COLUMNS)
        for row in rows:
            connection.execute(f"UPDATE discovered_jobs SET {assignments} WHERE id = ?",
                               (*_identity_values(*row[1:]), row[0]))
        for statement in IDENTITY_INDEXES:
            connection.execute(statement)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_duplicate_decision_tables():
    """The person's duplicate decisions: grouping, separating, marking two
    jobs different, choosing the posting used for matching. An undo marks
    the action undone (kept for the record); nothing else is changed."""
    connection = get_connection()
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS duplicate_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL CHECK (kind IN ('group', 'separate', 'different', 'representative')),
            job_ids TEXT NOT NULL,
            created_at TEXT NOT NULL,
            undone_at TEXT
        );
        CREATE TABLE IF NOT EXISTS duplicate_pair_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_id INTEGER NOT NULL REFERENCES duplicate_actions (id) ON DELETE CASCADE,
            job_a INTEGER NOT NULL,
            job_b INTEGER NOT NULL,
            decision TEXT NOT NULL CHECK (decision IN ('same', 'different')),
            CHECK (job_a < job_b)
        );
        CREATE INDEX IF NOT EXISTS idx_duplicate_pairs_action ON duplicate_pair_decisions (action_id);
        CREATE INDEX IF NOT EXISTS idx_duplicate_pairs_a ON duplicate_pair_decisions (job_a);
        CREATE INDEX IF NOT EXISTS idx_duplicate_pairs_b ON duplicate_pair_decisions (job_b);
    """)
    connection.commit()
    connection.close()


def _to_json(value):
    return json.dumps(value) if value is not None else None


def _discovered_job_from_row(row):
    job = dict(zip(DISCOVERED_JOB_COLUMNS, row))

    job["score_breakdown"] = _load_json_dict(job["score_breakdown"])
    job["search_details"] = _load_json_dict(job.get("search_details"))
    job["analysis_checks"] = _load_json_dict(job.get("analysis_checks")) or None
    job["analysis_issue"] = _load_json_dict(job.get("analysis_issue")) or None
    job["analysis_revision"] = job.get("analysis_revision") or 0

    for column in DISCOVERED_JOB_JSON_LIST_COLUMNS:
        job[column] = _load_json_list(job[column])

    return job


def save_discovered_job_to_db(
    title,
    company,
    description,
    location=None,
    job_url=None,
    source=None,
    match_score=None,
    status="Discovered",
    score_breakdown=None,
    matching_skills=None,
    missing_skills=None,
    strengths=None,
    gaps=None,
    recommendation=None,
    improvement_suggestions=None,
    explanation=None,
    analyzed_at=None,
    analysis_model=None,
    analysis_resume_hash=None,
    analysis_job_hash=None,
    analysis_profile_hash=None,
    search_details=None,
    analysis_version=None,
    analysis_checks=None,
    analysis_issue=None,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO discovered_jobs (
            title,
            company,
            description,
            location,
            job_url,
            source,
            match_score,
            status,
            score_breakdown,
            matching_skills,
            missing_skills,
            strengths,
            gaps,
            recommendation,
            improvement_suggestions,
            explanation,
            analyzed_at,
            analysis_model,
            analysis_resume_hash,
            analysis_job_hash,
            analysis_profile_hash,
            search_details,
            analysis_version,
            analysis_checks,
            analysis_issue,
            identity_key,
            legacy_url_key,
            link_key,
            provider,
            provider_job_id,
            requisition_id,
            employer_key,
            title_key,
            identity_version
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        title,
        company,
        description,
        location,
        job_url,
        source,
        match_score,
        status,
        _to_json(score_breakdown),
        _to_json(matching_skills),
        _to_json(missing_skills),
        _to_json(strengths),
        _to_json(gaps),
        recommendation,
        _to_json(improvement_suggestions),
        explanation,
        analyzed_at,
        analysis_model,
        analysis_resume_hash,
        analysis_job_hash,
        analysis_profile_hash,
        _to_json(search_details) if search_details else None,
        analysis_version,
        _to_json(analysis_checks),
        _to_json(analysis_issue),
        *_identity_values(title, company, location, job_url, source, search_details),
    ))

    connection.commit()
    discovered_job_id = cursor.lastrowid
    connection.close()

    return discovered_job_id


def get_discovered_jobs_from_db():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(f"""
        SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}
        FROM discovered_jobs
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()
    connection.close()

    return [_discovered_job_from_row(row) for row in rows]


def get_discovered_job_by_id(job_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(f"""
        SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}
        FROM discovered_jobs
        WHERE id = ?
        LIMIT 1
    """, (job_id,))

    row = cursor.fetchone()
    connection.close()

    if row is None:
        return None

    return _discovered_job_from_row(row)


def update_discovered_job_status(
    job_id,
    new_status,
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE discovered_jobs
        SET status = ?
        WHERE id = ?
    """, (
        new_status,
        job_id,
    ))

    connection.commit()
    updated_rows = cursor.rowcount
    connection.close()

    return updated_rows


class AnalysisConflict(Exception):
    """The job's analysis changed after this request read it."""


def update_discovered_job_analysis(
    job_id,
    match_score,
    score_breakdown,
    matching_skills,
    missing_skills,
    strengths,
    gaps,
    recommendation,
    improvement_suggestions=None,
    explanation=None,
    analyzed_at=None,
    analysis_model=None,
    analysis_resume_hash=None,
    analysis_job_hash=None,
    analysis_profile_hash=None,
    analysis_version=None,
    analysis_checks=None,
    analysis_issue=None,
    expected_revision=None,
    system_status=None,
):
    """
    Replace the saved analysis of one job (all analysis columns at
    once). Callers must only pass a validated, successful analysis -
    see services/job_analysis.py.

    expected_revision: the analysis_revision the caller read before the
    AI call. If another analysis was saved meanwhile, nothing is written
    and AnalysisConflict is raised (a late, older answer never replaces
    a newer one).

    system_status: the new recommendation status. It is applied only
    while the job still has a system status (Discovered, Review, Needs
    review, Low match); a status the user chose is never changed.
    """
    connection = get_connection()
    cursor = connection.cursor()

    placeholders = ", ".join("?" for _ in SYSTEM_DISCOVERED_STATUSES)

    cursor.execute(f"""
        UPDATE discovered_jobs
        SET
            match_score = ?,
            score_breakdown = ?,
            matching_skills = ?,
            missing_skills = ?,
            strengths = ?,
            gaps = ?,
            recommendation = ?,
            improvement_suggestions = ?,
            explanation = ?,
            analyzed_at = ?,
            analysis_model = ?,
            analysis_resume_hash = ?,
            analysis_job_hash = ?,
            analysis_profile_hash = ?,
            analysis_version = ?,
            analysis_checks = ?,
            analysis_issue = ?,
            analysis_revision = COALESCE(analysis_revision, 0) + 1,
            status = CASE
                WHEN ? IS NOT NULL AND status IN ({placeholders}) THEN ?
                ELSE status
            END
        WHERE id = ?
          AND (? IS NULL OR COALESCE(analysis_revision, 0) = ?)
    """, (
        match_score,
        _to_json(score_breakdown),
        _to_json(matching_skills),
        _to_json(missing_skills),
        _to_json(strengths),
        _to_json(gaps),
        recommendation,
        _to_json(improvement_suggestions),
        explanation,
        analyzed_at,
        analysis_model,
        analysis_resume_hash,
        analysis_job_hash,
        analysis_profile_hash,
        analysis_version,
        _to_json(analysis_checks),
        _to_json(analysis_issue),
        system_status,
        *SYSTEM_DISCOVERED_STATUSES,
        system_status,
        job_id,
        expected_revision,
        expected_revision,
    ))

    connection.commit()
    updated_rows = cursor.rowcount
    connection.close()

    if updated_rows == 0 and expected_revision is not None:
        raise AnalysisConflict(job_id)

    return updated_rows


def update_discovered_job_description(job_id, description):
    """
    Store a newer description for a job found again by discovery.
    The saved analysis is kept; it is then shown as possibly outdated
    because it was based on the old description.
    """
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE discovered_jobs
        SET description = ?
        WHERE id = ?
    """, (
        description,
        job_id,
    ))

    connection.commit()
    updated_rows = cursor.rowcount
    connection.close()

    return updated_rows


# =========================================================
# DUPLICATE JOB CHECK
# =========================================================

def find_discovered_job_by_url(job_url):
    """
    The saved job with the same link (tracking parameters after "?"
    ignored), or None. Never matches an empty link. Phase 4B: the same
    rule as before (LOWER(link) = LOWER(base) or LIKE base + "?%"),
    through an index (legacy_url_key) instead of a scan of every row.
    """
    from services.duplicates.normalize import legacy_url_base

    base = legacy_url_base(job_url)

    if not base:
        return None

    connection = get_connection()

    try:
        row = connection.execute(f"""
            SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}
            FROM discovered_jobs
            WHERE legacy_url_key = ?
            ORDER BY id
            LIMIT 1
        """, (base,)).fetchone()
    finally:
        connection.close()

    return _discovered_job_from_row(row) if row else None


def find_discovered_job(
    title,
    company,
    location=None,
):
    """The saved job with the same title, company and location, or None.
    Phase 4B: the same LOWER(TRIM()) rule, through an index."""
    from services.duplicates.normalize import legacy_identity_key

    connection = get_connection()

    try:
        row = connection.execute(f"""
            SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}
            FROM discovered_jobs
            WHERE identity_key = ?
            ORDER BY id
            LIMIT 1
        """, (legacy_identity_key(title, company, location),)).fetchone()
    finally:
        connection.close()

    return _discovered_job_from_row(row) if row else None


def discovered_job_exists(
    title,
    company,
    location=None,
):
    from services.duplicates.normalize import legacy_identity_key

    connection = get_connection()

    try:
        row = connection.execute("""
            SELECT 1
            FROM discovered_jobs
            WHERE identity_key = ?
            LIMIT 1
        """, (legacy_identity_key(title, company, location),)).fetchone()
    finally:
        connection.close()

    return row is not None


@contextmanager
def lookup_connection():
    """One read connection for many duplicate lookups (Phase 4B: Find &
    Save looks up every posting it found). Each lookup is a single SELECT
    in autocommit mode, so it sees every write committed before it,
    including postings saved earlier in the same run."""
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()


def _lookup(connection, sql, params):
    if connection is not None:
        return connection.execute(sql, params).fetchall()
    with lookup_connection() as own:
        return own.execute(sql, params).fetchall()


def find_discovered_jobs_by_provider_job(provider, provider_job_id, connection=None):
    """Saved postings with this provider's job id (Phase 4B, indexed)."""
    if not provider or not provider_job_id:
        return []
    rows = _lookup(connection, f"""
        SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}
        FROM discovered_jobs
        WHERE provider = ? AND provider_job_id = ?
        ORDER BY id
    """, (provider, provider_job_id))
    return [_discovered_job_from_row(row) for row in rows]


def _discovered_jobs_where(column, value, connection=None):
    """Saved postings whose indexed identity column equals value, with
    their provider and provider job id (Phase 4B)."""
    if not value:
        return []
    rows = _lookup(connection, f"""
        SELECT {", ".join(DISCOVERED_JOB_COLUMNS)}, provider, provider_job_id
        FROM discovered_jobs
        WHERE {column} = ?
        ORDER BY id
        LIMIT 200
    """, (value,))
    out = []
    for row in rows:
        job = _discovered_job_from_row(row[:len(DISCOVERED_JOB_COLUMNS)])
        job["_provider"], job["_provider_job_id"] = row[-2], row[-1]
        out.append(job)
    return out


def find_discovered_jobs_by_link_key(link_key):
    """Saved postings with this job-specific link (indexed)."""
    return _discovered_jobs_where("link_key", link_key)


def find_discovered_jobs_by_legacy_url(job_url, connection=None):
    """Saved postings with the same link by the pre-4B rule (indexed)."""
    from services.duplicates.normalize import legacy_url_base

    return _discovered_jobs_where("legacy_url_key", legacy_url_base(job_url), connection)


def find_discovered_jobs_by_identity(identity_key, connection=None):
    """Saved postings with the same LOWER(TRIM()) title/company/location (indexed)."""
    return _discovered_jobs_where("identity_key", identity_key, connection)


def identity_of_discovered_job(job_id):
    """The identity columns of one saved posting (Phase 4B)."""
    from services.duplicates.identity import IDENTITY_COLUMNS

    connection = get_connection()
    try:
        row = connection.execute(f"SELECT {', '.join(IDENTITY_COLUMNS)} FROM discovered_jobs WHERE id = ?",
                                 (job_id,)).fetchone()
    finally:
        connection.close()
    return dict(zip(IDENTITY_COLUMNS, row)) if row else None


# ---------------------------------------------------------------------------
# Phase 4B: the person's duplicate decisions
# ---------------------------------------------------------------------------

def record_duplicate_action(kind, job_ids, pairs):
    """
    One action of the person (group / separate / different /
    representative) with its pair decisions [(job_a, job_b, decision)].
    One transaction. Returns the action id.
    """
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            "INSERT INTO duplicate_actions (kind, job_ids, created_at) VALUES (?, ?, ?)",
            (kind, json.dumps([int(j) for j in job_ids]), datetime.now().isoformat(timespec="seconds")),
        )
        action_id = cursor.lastrowid
        for a, b, decision in pairs:
            a, b = sorted((int(a), int(b)))
            connection.execute(
                "INSERT INTO duplicate_pair_decisions (action_id, job_a, job_b, decision) VALUES (?, ?, ?, ?)",
                (action_id, a, b, decision),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return action_id


def duplicate_actions(include_undone=False):
    connection = get_connection()
    try:
        rows = connection.execute(f"""
            SELECT id, kind, job_ids, created_at, undone_at
            FROM duplicate_actions
            {"" if include_undone else "WHERE undone_at IS NULL"}
            ORDER BY id
        """).fetchall()
    finally:
        connection.close()
    return [{"id": r[0], "kind": r[1], "job_ids": _load_json_list(r[2]), "created_at": r[3], "undone_at": r[4]}
            for r in rows]


def active_duplicate_decisions():
    """[(job_a, job_b, decision)] of actions not undone, oldest first: a
    later decision on the same pair replaces an earlier one."""
    connection = get_connection()
    try:
        rows = connection.execute("""
            SELECT d.job_a, d.job_b, d.decision
            FROM duplicate_pair_decisions d
            JOIN duplicate_actions a ON a.id = d.action_id
            WHERE a.undone_at IS NULL
            ORDER BY a.id, d.id
        """).fetchall()
    finally:
        connection.close()
    latest = {}
    for a, b, decision in rows:
        latest[(a, b)] = decision
    return [(a, b, decision) for (a, b), decision in latest.items()]


def undo_duplicate_action(action_id):
    """Mark an action undone. Returns False when it does not exist or was
    already undone. Nothing else changes."""
    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE duplicate_actions SET undone_at = ? WHERE id = ? AND undone_at IS NULL",
            (datetime.now().isoformat(timespec="seconds"), action_id),
        )
        connection.commit()
        return cursor.rowcount == 1
    finally:
        connection.close()


def remove_discovered_job(job_id):
    """
    Remove one saved posting (a source that is no longer wanted) and the
    duplicate decisions that name it. Applications are never deleted: an
    application keeps its own copy of the job's title, company,
    description and link. Other postings of the same opportunity are not
    touched. Returns whether a posting was removed.
    """
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM duplicate_pair_decisions WHERE job_a = ? OR job_b = ?", (job_id, job_id))
        connection.execute("DELETE FROM posting_observations WHERE discovered_job_id = ?", (job_id,))
        cursor = connection.execute("DELETE FROM discovered_jobs WHERE id = ?", (job_id,))
        connection.commit()
        return cursor.rowcount == 1
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
