"""
Storage for interviews (Phase 2E). New tables only (CREATE TABLE IF NOT
EXISTS) - existing tables and rows are never changed by start-up.

- interview_rounds: one row per interview round of an application. Rounds
  are never renumbered or overwritten; rescheduling keeps the earlier
  dates in schedule_history. Cancelling keeps the row.
- interview_preparation: the interview readiness checklist of an
  application (item states only).
- interview_questions: practice questions with the user's own answer,
  an optional STAR breakdown and, separately, an AI suggestion.

applications.interview_date stays what the rest of the app reads
(dashboard, reminders, Applications): every round change updates it in
the SAME transaction, so the two never disagree after a write here.

Every write checks a revision (two tabs cannot silently overwrite each
other) and runs in one transaction (all or nothing). Every query is
scoped by application and row id.
"""

import json
import sqlite3
from datetime import datetime, timezone

from database.database import get_connection
from services import interviews as rules


class NotFound(Exception):
    pass


class Conflict(Exception):
    """The row changed since the revision the edit started from."""

    def __init__(self, revision):
        super().__init__(revision)
        self.revision = revision


class TooMany(Exception):
    pass


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect():
    connection = get_connection()
    # Rows here must point at a real application.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_interview_tables():
    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS interview_rounds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL REFERENCES applications (id),
                    round_number INTEGER NOT NULL,
                    round_label TEXT NOT NULL DEFAULT '',
                    interview_type TEXT NOT NULL DEFAULT 'other',
                    scheduled_at TEXT,
                    time_zone TEXT,
                    duration_minutes INTEGER,
                    location TEXT NOT NULL DEFAULT '',
                    meeting_link TEXT NOT NULL DEFAULT '',
                    interviewer_details TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    state TEXT NOT NULL DEFAULT 'scheduled',
                    outcome TEXT,
                    questions_asked TEXT NOT NULL DEFAULT '',
                    topics_to_improve TEXT NOT NULL DEFAULT '',
                    follow_up_date TEXT,
                    next_steps TEXT NOT NULL DEFAULT '',
                    thank_you_draft TEXT NOT NULL DEFAULT '',
                    schedule_history TEXT NOT NULL DEFAULT '[]',
                    revision INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (application_id, round_number)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_interview_rounds_application
                ON interview_rounds (application_id)
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS interview_preparation (
                    application_id INTEGER PRIMARY KEY REFERENCES applications (id),
                    checklist TEXT NOT NULL DEFAULT '{}',
                    revision INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS interview_questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL REFERENCES applications (id),
                    category TEXT NOT NULL,
                    question TEXT NOT NULL,
                    question_key TEXT NOT NULL,
                    source TEXT NOT NULL,
                    hint TEXT NOT NULL DEFAULT '',
                    ai_suggestion TEXT NOT NULL DEFAULT '',
                    ai_warnings TEXT NOT NULL DEFAULT '[]',
                    answer TEXT NOT NULL DEFAULT '',
                    star TEXT NOT NULL DEFAULT '{}',
                    practiced INTEGER NOT NULL DEFAULT 0,
                    practiced_at TEXT,
                    position INTEGER NOT NULL DEFAULT 0,
                    revision INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (application_id, category, question_key)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_interview_questions_application
                ON interview_questions (application_id)
            """)
            # Phase 2F.0: questions the candidate asks the interviewer.
            # ADD COLUMN only - existing rows keep everything.
            existing = {row[1] for row in connection.execute("PRAGMA table_info(interview_questions)")}
            for column, definition in ASK_COLUMNS:
                if column not in existing:
                    connection.execute(f"ALTER TABLE interview_questions ADD COLUMN {column} {definition}")
    finally:
        connection.close()


ASK_COLUMNS = (
    ("saved_for_interview", "INTEGER NOT NULL DEFAULT 0"),
    ("priority", "INTEGER NOT NULL DEFAULT 0"),
    ("asked", "INTEGER NOT NULL DEFAULT 0"),
    ("interviewer_response", "TEXT NOT NULL DEFAULT ''"),
)


# ---------------------------------------------------------------- rounds: reading

ROUND_COLUMNS = (
    "id", "application_id", "round_number", "round_label", "interview_type", "scheduled_at", "time_zone",
    "duration_minutes", "location", "meeting_link", "interviewer_details", "notes", "state", "outcome",
    "questions_asked", "topics_to_improve", "follow_up_date", "next_steps", "thank_you_draft",
    "schedule_history", "revision", "created_at", "updated_at",
)
_ROUND_SELECT = ", ".join(ROUND_COLUMNS)


def _round(row):
    item = dict(zip(ROUND_COLUMNS, row))
    item["schedule_history"] = rules.load_json(item["schedule_history"], [])
    return item


def _rounds_of(connection, application_id):
    rows = connection.execute(
        f"SELECT {_ROUND_SELECT} FROM interview_rounds WHERE application_id = ? ORDER BY round_number",
        (application_id,),
    ).fetchall()
    return [_round(row) for row in rows]


def list_rounds(application_ids=None):
    connection = get_connection()

    try:
        if application_ids is None:
            rows = connection.execute(f"SELECT {_ROUND_SELECT} FROM interview_rounds ORDER BY application_id, round_number").fetchall()
        else:
            ids = list(application_ids)
            if not ids:
                return []
            marks = ", ".join("?" for _ in ids)
            rows = connection.execute(
                f"SELECT {_ROUND_SELECT} FROM interview_rounds WHERE application_id IN ({marks}) ORDER BY application_id, round_number",
                ids,
            ).fetchall()
        return [_round(row) for row in rows]
    finally:
        connection.close()


def rounds_for(application_id):
    connection = get_connection()

    try:
        return _rounds_of(connection, application_id)
    finally:
        connection.close()


def application_ids_with_rounds():
    connection = get_connection()

    try:
        return {row[0] for row in connection.execute("SELECT DISTINCT application_id FROM interview_rounds").fetchall()}
    finally:
        connection.close()


def get_round(round_id):
    connection = get_connection()

    try:
        row = connection.execute(f"SELECT {_ROUND_SELECT} FROM interview_rounds WHERE id = ?", (round_id,)).fetchone()
    finally:
        connection.close()

    if row is None:
        raise NotFound()

    return _round(row)


# ---------------------------------------------------------------- rounds: writing

def _application_date(connection, application_id):
    row = connection.execute("SELECT interview_date, status FROM applications WHERE id = ?", (application_id,)).fetchone()
    if row is None:
        raise NotFound()
    return row[0], row[1]


def _sync_application(connection, application_id, previous_rounds, set_status=None, forget_date=None):
    """
    Keep applications.interview_date in step with the rounds, inside the
    caller's transaction. A date that did not come from a round (email
    update, older record) is only replaced when a round now gives one;
    it is never cleared - unless the user chose to replace it
    (forget_date). Returns (before, after).
    """
    before, _ = _application_date(connection, application_id)
    rounds = _rounds_of(connection, application_id)
    after = rules.application_date_for(rounds)

    if after is None:
        known = [
            rules.local_wall_time(item["scheduled_at"], item.get("time_zone"))
            for item in previous_rounds + rounds
            if item.get("scheduled_at")
        ]
        came_from_round = before is not None and any(rules.same_moment(before, value) for value in known)
        replaced = forget_date is not None and before == forget_date
        after = None if came_from_round or replaced else before

    changes = {}
    if after != before:
        changes["interview_date"] = after
    if set_status:
        changes["status"] = set_status

    if changes:
        assignments = ", ".join(f"{column} = ?" for column in changes)
        connection.execute(f"UPDATE applications SET {assignments} WHERE id = ?", (*changes.values(), application_id))

    return before, after


def create_round(application_id, values, *, set_status=None, keep_existing=None, forget_date=None):
    """
    Add a round (numbered after every existing round, also cancelled
    ones). keep_existing: a legacy date (stored format) to keep as its own
    earlier round first. Returns (round_id, before, after).
    """
    connection = _connect()
    stamp = now_iso()

    try:
        with connection:
            previous = _rounds_of(connection, application_id)
            number = max([item["round_number"] for item in previous] or [0]) + 1

            if keep_existing:
                connection.execute(
                    """
                    INSERT INTO interview_rounds (application_id, round_number, interview_type, scheduled_at, state, created_at, updated_at)
                    VALUES (?, ?, 'other', ?, 'scheduled', ?, ?)
                    """,
                    (application_id, number, keep_existing, stamp, stamp),
                )
                number += 1

            columns = ["application_id", "round_number", "created_at", "updated_at", *values.keys()]
            cursor = connection.execute(
                f"INSERT INTO interview_rounds ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
                (application_id, number, stamp, stamp, *values.values()),
            )
            round_id = cursor.lastrowid
            before, after = _sync_application(connection, application_id, previous, set_status=set_status, forget_date=forget_date)
            return round_id, before, after
    except sqlite3.IntegrityError:
        raise NotFound()
    finally:
        connection.close()


def _require_round(connection, round_id):
    row = connection.execute(f"SELECT {_ROUND_SELECT} FROM interview_rounds WHERE id = ?", (round_id,)).fetchone()
    if row is None:
        raise NotFound()
    return _round(row)


def update_round(round_id, expected_revision, changes):
    """
    Apply changes (column -> value) if the round still has
    expected_revision. A new date or time zone is added to the schedule
    history. Returns (round, before, after).
    """
    connection = _connect()
    stamp = now_iso()

    try:
        with connection:
            current = _require_round(connection, round_id)

            if current["revision"] != expected_revision:
                raise Conflict(current["revision"])

            changes = {key: value for key, value in changes.items() if current.get(key) != value}
            moved = "scheduled_at" in changes or "time_zone" in changes

            if moved and (current.get("scheduled_at") or changes.get("scheduled_at")):
                history = list(current["schedule_history"])
                history.append(rules.history_entry(
                    current.get("scheduled_at"),
                    changes.get("scheduled_at", current.get("scheduled_at")),
                    changes.get("time_zone", current.get("time_zone")),
                    stamp,
                    previous_time_zone=current.get("time_zone"),
                ))
                changes["schedule_history"] = json.dumps(history[-rules.HISTORY_LIMIT:])

            if changes:
                assignments = ", ".join([f"{column} = ?" for column in changes] + ["revision = revision + 1", "updated_at = ?"])
                cursor = connection.execute(
                    f"UPDATE interview_rounds SET {assignments} WHERE id = ? AND revision = ?",
                    (*changes.values(), stamp, round_id, expected_revision),
                )
                if cursor.rowcount == 0:
                    raise Conflict(current["revision"])

            previous = _rounds_of(connection, current["application_id"])
            previous = [current if item["id"] == round_id else item for item in previous]
            before, after = _sync_application(connection, current["application_id"], previous)
            return _require_round(connection, round_id), before, after
    finally:
        connection.close()


def delete_round(round_id, expected_revision):
    connection = _connect()

    try:
        with connection:
            current = _require_round(connection, round_id)

            if current["revision"] != expected_revision:
                raise Conflict(current["revision"])

            previous = _rounds_of(connection, current["application_id"])
            connection.execute("DELETE FROM interview_rounds WHERE id = ? AND revision = ?", (round_id, expected_revision))
            before, after = _sync_application(connection, current["application_id"], previous)
            return current, before, after
    finally:
        connection.close()


def sync_application_date(application_id):
    """Set applications.interview_date from the rounds (user confirmed)."""
    connection = _connect()

    try:
        with connection:
            before, _ = _application_date(connection, application_id)
            after = rules.application_date_for(_rounds_of(connection, application_id))
            if after != before:
                connection.execute("UPDATE applications SET interview_date = ? WHERE id = ?", (after, application_id))
            return before, after
    finally:
        connection.close()


def sent_reminders(application_ids):
    """
    The email reminders already sent (read-only, from the existing
    interview_reminders table): {application_id: [{interview_date,
    reminder_type, sent_at}]}. Nothing about the email itself is stored.
    """
    ids = list(application_ids)
    if not ids:
        return {}
    connection = get_connection()

    try:
        if not _table_exists(connection, "interview_reminders"):
            return {}
        marks = ", ".join("?" for _ in ids)
        rows = connection.execute(
            f"SELECT application_id, interview_date, reminder_type, sent_at FROM interview_reminders WHERE application_id IN ({marks}) ORDER BY sent_at",
            ids,
        ).fetchall()
    finally:
        connection.close()

    result = {}
    for application_id, interview_date, reminder_type, sent_at in rows:
        result.setdefault(application_id, []).append({"interview_date": interview_date, "reminder_type": reminder_type, "sent_at": sent_at})
    return result


# ---------------------------------------------------------------- checklist

def get_checklist(application_id):
    connection = get_connection()

    try:
        row = connection.execute(
            "SELECT checklist, revision, updated_at FROM interview_preparation WHERE application_id = ?",
            (application_id,),
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        return {"checklist": {}, "revision": 0, "updated_at": None}

    return {"checklist": rules.load_json(row[0], {}), "revision": row[1], "updated_at": row[2]}


def checklist_values(application_ids):
    ids = list(application_ids)
    if not ids:
        return {}
    connection = get_connection()

    try:
        marks = ", ".join("?" for _ in ids)
        rows = connection.execute(
            f"SELECT application_id, checklist FROM interview_preparation WHERE application_id IN ({marks})", ids
        ).fetchall()
    finally:
        connection.close()

    return {row[0]: rules.load_json(row[1], {}) for row in rows}


def save_checklist(application_id, checklist, expected_revision):
    connection = _connect()
    stamp = now_iso()

    try:
        with connection:
            row = connection.execute(
                "SELECT revision FROM interview_preparation WHERE application_id = ?", (application_id,)
            ).fetchone()
            current = row[0] if row else 0

            if expected_revision != current:
                raise Conflict(current)

            if row is None:
                connection.execute(
                    "INSERT INTO interview_preparation (application_id, checklist, revision, updated_at) VALUES (?, ?, 1, ?)",
                    (application_id, json.dumps(checklist, sort_keys=True), stamp),
                )
            else:
                cursor = connection.execute(
                    "UPDATE interview_preparation SET checklist = ?, revision = revision + 1, updated_at = ? WHERE application_id = ? AND revision = ?",
                    (json.dumps(checklist, sort_keys=True), stamp, application_id, current),
                )
                if cursor.rowcount == 0:
                    raise Conflict(current)
    except sqlite3.IntegrityError:
        raise NotFound()
    finally:
        connection.close()


# ---------------------------------------------------------------- questions

QUESTION_COLUMNS = (
    "id", "application_id", "category", "question", "source", "hint", "ai_suggestion", "ai_warnings",
    "answer", "star", "practiced", "practiced_at", "position", "revision", "created_at", "updated_at",
    "saved_for_interview", "priority", "asked", "interviewer_response",
)
_QUESTION_SELECT = ", ".join(QUESTION_COLUMNS)


def _question(row):
    item = dict(zip(QUESTION_COLUMNS, row))
    item["ai_warnings"] = rules.load_json(item["ai_warnings"], [])
    item["star"] = rules.load_json(item["star"], {})
    item["practiced"] = bool(item["practiced"])
    for flag in ("saved_for_interview", "priority", "asked"):
        item[flag] = bool(item[flag])
    item["interviewer_response"] = item["interviewer_response"] or ""
    return item


def list_questions(application_id):
    connection = get_connection()

    try:
        rows = connection.execute(
            f"SELECT {_QUESTION_SELECT} FROM interview_questions WHERE application_id = ? ORDER BY position, id",
            (application_id,),
        ).fetchall()
        return [_question(row) for row in rows]
    finally:
        connection.close()


def question_counts(application_ids):
    """Practice-question progress per application: total, answered and
    practiced. Questions for the interviewer ("ask") are not practice
    questions, so they are left out - the same rule as the preparation
    workspace (frontend questionStats), so both show the same numbers."""
    ids = list(application_ids)
    if not ids:
        return {}
    connection = get_connection()

    try:
        marks = ", ".join("?" for _ in ids)
        rows = connection.execute(
            f"""
            SELECT application_id, COUNT(*), SUM(practiced), SUM(CASE WHEN TRIM(answer) <> '' OR star <> '{{}}' THEN 1 ELSE 0 END)
            FROM interview_questions WHERE application_id IN ({marks}) AND category <> 'ask' GROUP BY application_id
            """,
            ids,
        ).fetchall()
    finally:
        connection.close()

    return {row[0]: {"total": row[1], "practiced": row[2] or 0, "answered": row[3] or 0} for row in rows}


def _require_question(connection, question_id):
    row = connection.execute(f"SELECT {_QUESTION_SELECT} FROM interview_questions WHERE id = ?", (question_id,)).fetchone()
    if row is None:
        raise NotFound()
    return _question(row)


def get_question(question_id):
    connection = get_connection()

    try:
        return _require_question(connection, question_id)
    finally:
        connection.close()


def add_questions(application_id, items):
    """
    Insert questions (dicts with category, question, source and optional
    hint / ai_suggestion / ai_warnings). One that already exists for this
    application (same category and wording) is skipped, never changed -
    so a saved answer is never overwritten. Returns (added_ids, skipped).
    """
    connection = _connect()
    stamp = now_iso()
    added = []
    skipped = 0

    try:
        with connection:
            count, position = connection.execute(
                "SELECT COUNT(*), COALESCE(MAX(position), 0) FROM interview_questions WHERE application_id = ?",
                (application_id,),
            ).fetchone()

            for item in items:
                if count + len(added) >= rules.QUESTIONS_PER_APPLICATION:
                    raise TooMany()
                key = rules.question_key(item["question"])
                exists = connection.execute(
                    "SELECT 1 FROM interview_questions WHERE application_id = ? AND category = ? AND question_key = ?",
                    (application_id, item["category"], key),
                ).fetchone()
                if exists:
                    skipped += 1
                    continue
                position += 1
                cursor = connection.execute(
                    """
                    INSERT INTO interview_questions
                        (application_id, category, question, question_key, source, hint, ai_suggestion, ai_warnings, position, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        application_id, item["category"], item["question"], key, item["source"], item.get("hint", ""),
                        item.get("ai_suggestion", ""), json.dumps(item.get("ai_warnings", [])), position, stamp, stamp,
                    ),
                )
                added.append(cursor.lastrowid)
    except sqlite3.IntegrityError:
        raise NotFound()
    finally:
        connection.close()

    return added, skipped


def update_question(question_id, expected_revision, changes):
    connection = _connect()
    stamp = now_iso()

    try:
        with connection:
            current = _require_question(connection, question_id)

            if current["revision"] != expected_revision:
                raise Conflict(current["revision"])

            if "star" in changes:
                changes["star"] = json.dumps(changes["star"], sort_keys=True)
            if "question" in changes:
                changes["question_key"] = rules.question_key(changes["question"])
            if "practiced" in changes:
                changes["practiced_at"] = stamp if changes["practiced"] else None
                changes["practiced"] = 1 if changes["practiced"] else 0
            for flag in ("saved_for_interview", "priority", "asked"):
                if flag in changes:
                    changes[flag] = 1 if changes[flag] else 0

            if changes:
                assignments = ", ".join([f"{column} = ?" for column in changes] + ["revision = revision + 1", "updated_at = ?"])
                try:
                    cursor = connection.execute(
                        f"UPDATE interview_questions SET {assignments} WHERE id = ? AND revision = ?",
                        (*changes.values(), stamp, question_id, expected_revision),
                    )
                except sqlite3.IntegrityError:
                    raise Conflict(current["revision"])
                if cursor.rowcount == 0:
                    raise Conflict(current["revision"])

            return _require_question(connection, question_id)
    finally:
        connection.close()


def delete_question(question_id, expected_revision):
    connection = _connect()

    try:
        with connection:
            current = _require_question(connection, question_id)
            if current["revision"] != expected_revision:
                raise Conflict(current["revision"])
            connection.execute("DELETE FROM interview_questions WHERE id = ?", (question_id,))
            return current
    finally:
        connection.close()


# ---------------------------------------------------------------- deleting an application

def _table_exists(connection, name):
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone() is not None


def delete_interviews_in(connection, application_id):
    """
    Inside the caller's transaction: remove an application's rounds,
    checklist and questions. Returns the number of rounds removed.
    """
    removed = 0

    if _table_exists(connection, "interview_rounds"):
        removed = connection.execute("DELETE FROM interview_rounds WHERE application_id = ?", (application_id,)).rowcount

    for table in ("interview_preparation", "interview_questions"):
        if _table_exists(connection, table):
            connection.execute(f"DELETE FROM {table} WHERE application_id = ?", (application_id,))

    return removed


def count_rounds(application_id):
    connection = get_connection()

    try:
        if not _table_exists(connection, "interview_rounds"):
            return 0
        return connection.execute("SELECT COUNT(*) FROM interview_rounds WHERE application_id = ?", (application_id,)).fetchone()[0]
    finally:
        connection.close()
