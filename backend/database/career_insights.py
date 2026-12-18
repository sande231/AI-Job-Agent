"""
Saved AI career insights (Phase 3F): at most one per saved job.

What is stored: the validated insight as shown (accepted advice, the
facts assembled on this server, and a short summary of what was left
out), fingerprints that say when it was made, the rules and matching
versions and the model name. The request sent to the AI is never stored.

A row goes with its job (ON DELETE CASCADE, and delete_for_job), and
every row is removed when the resume is removed (delete_all), so no
derived evidence outlives the information it came from.
"""

import json

from database.database import get_connection


def _connect():
    connection = get_connection()
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_career_insights_table():
    connection = get_connection()
    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS career_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    discovered_job_id INTEGER NOT NULL UNIQUE
                        REFERENCES discovered_jobs (id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    candidate_fingerprint TEXT NOT NULL,
                    job_fingerprint TEXT NOT NULL,
                    rules_version TEXT NOT NULL,
                    matching_version TEXT NOT NULL,
                    model TEXT,
                    created_at TEXT NOT NULL
                )
            """)
    finally:
        connection.close()


def _row(row):
    if row is None:
        return None
    keys = ("id", "discovered_job_id", "content", "candidate_fingerprint", "job_fingerprint", "rules_version",
            "matching_version", "model", "created_at")
    item = dict(zip(keys, row))
    try:
        item["content"] = json.loads(item["content"])
    except (TypeError, ValueError):
        item["content"] = None  # unreadable: shown as "none", never sent anywhere
    return item


_COLUMNS = ("id, discovered_job_id, content, candidate_fingerprint, job_fingerprint, rules_version, "
            "matching_version, model, created_at")


def get_for_job(job_id):
    connection = _connect()
    try:
        row = connection.execute(f"SELECT {_COLUMNS} FROM career_insights WHERE discovered_job_id = ?",
                                 (job_id,)).fetchone()
    finally:
        connection.close()
    return _row(row)


def save_for_job(job_id, content, candidate_fingerprint, job_fingerprint, rules_version, matching_version, model,
                 created_at):
    """Replace the job's insight in one transaction (a failed write keeps the old one)."""
    connection = _connect()
    try:
        with connection:
            connection.execute("DELETE FROM career_insights WHERE discovered_job_id = ?", (job_id,))
            connection.execute(
                "INSERT INTO career_insights (discovered_job_id, content, candidate_fingerprint, job_fingerprint, "
                "rules_version, matching_version, model, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, json.dumps(content, ensure_ascii=False), candidate_fingerprint, job_fingerprint,
                 rules_version, matching_version, model, created_at))
    finally:
        connection.close()
    return get_for_job(job_id)


def delete_for_job(job_id):
    connection = _connect()
    try:
        with connection:
            deleted = connection.execute("DELETE FROM career_insights WHERE discovered_job_id = ?", (job_id,)).rowcount
    finally:
        connection.close()
    return deleted


def delete_all():
    connection = _connect()
    try:
        with connection:
            deleted = connection.execute("DELETE FROM career_insights").rowcount
    finally:
        connection.close()
    return deleted


def count():
    connection = _connect()
    try:
        return connection.execute("SELECT COUNT(*) FROM career_insights").fetchone()[0]
    finally:
        connection.close()
