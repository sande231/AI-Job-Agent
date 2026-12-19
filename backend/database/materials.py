"""
Storage for application materials (Phase 2D): documents, their versions,
and the preparation checklist. New tables only (CREATE TABLE IF NOT
EXISTS) - nothing existing is changed.

- application_documents: one row per document of an application
  (cover letter, resume suggestions, one per professional answer).
  `revision` grows with every write: an edit based on an older revision
  is refused (two tabs cannot silently overwrite each other).
- application_document_versions: every version of a document. Versions
  are only added (or the latest user draft updated in place); an AI
  version is never overwritten, so the original AI text stays available.
- application_preparation: checklist item states for an application.

Every query is scoped by application_id AND document id, so one
application can never read or change another's materials. Writes run in
a single transaction (all or nothing).
"""

import json
import sqlite3
from datetime import datetime, timezone

from database.database import get_connection


class DocumentNotFound(Exception):
    pass


class DocumentExists(Exception):
    def __init__(self, document_id):
        super().__init__(document_id)
        self.document_id = document_id


class DocumentConflict(Exception):
    """The document changed since the revision the edit started from."""

    def __init__(self, revision, updated_at):
        super().__init__(revision)
        self.revision = revision
        self.updated_at = updated_at


class ChecklistConflict(Exception):
    def __init__(self, revision):
        super().__init__(revision)
        self.revision = revision


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_application_materials_tables():
    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL,
                    doc_type TEXT NOT NULL,
                    slot TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    review_state TEXT NOT NULL DEFAULT 'draft',
                    current_version INTEGER NOT NULL DEFAULT 1,
                    revision INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (application_id, doc_type, slot)
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_document_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL,
                    version INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    restored_from INTEGER,
                    profile_fingerprint TEXT,
                    job_fingerprint TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (document_id, version)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_document_versions_document
                ON application_document_versions (document_id)
            """)
            # Phase 3G.1: the privacy choices (skills left out, evidence
            # ignored) an AI version was written with. ADD COLUMN only -
            # existing rows keep everything and get NULL (unknown, never
            # flagged).
            existing = {row[1] for row in connection.execute("PRAGMA table_info(application_document_versions)")}
            if "privacy_fingerprint" not in existing:
                connection.execute("ALTER TABLE application_document_versions ADD COLUMN privacy_fingerprint TEXT")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_preparation (
                    application_id INTEGER PRIMARY KEY,
                    checklist TEXT NOT NULL DEFAULT '{}',
                    revision INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT
                )
            """)
    finally:
        connection.close()


# ---------------------------------------------------------------- reading

_DOC_COLUMNS = "id, application_id, doc_type, slot, title, review_state, current_version, revision, created_at, updated_at"
_VERSION_COLUMNS = ("version, content, source, restored_from, profile_fingerprint, job_fingerprint, created_at, updated_at, "
                    "privacy_fingerprint")


def _document(row):
    keys = [column.strip() for column in _DOC_COLUMNS.split(",")]
    return dict(zip(keys, row))


def _version(row):
    keys = [column.strip() for column in _VERSION_COLUMNS.split(",")]
    return dict(zip(keys, row))


def _current_version(connection, document):
    row = connection.execute(
        f"SELECT {_VERSION_COLUMNS} FROM application_document_versions WHERE document_id = ? AND version = ?",
        (document["id"], document["current_version"]),
    ).fetchone()
    return _version(row) if row else None


def _with_current(connection, document):
    current = _current_version(connection, document)
    count = connection.execute(
        "SELECT COUNT(*) FROM application_document_versions WHERE document_id = ?",
        (document["id"],),
    ).fetchone()[0]
    return {**document, "current": current, "version_count": count}


def list_documents(application_id):
    connection = get_connection()

    try:
        rows = connection.execute(
            f"SELECT {_DOC_COLUMNS} FROM application_documents WHERE application_id = ? ORDER BY doc_type, slot",
            (application_id,),
        ).fetchall()
        return [_with_current(connection, _document(row)) for row in rows]
    finally:
        connection.close()


def _require_document(connection, application_id, document_id):
    row = connection.execute(
        f"SELECT {_DOC_COLUMNS} FROM application_documents WHERE id = ? AND application_id = ?",
        (document_id, application_id),
    ).fetchone()

    if row is None:
        raise DocumentNotFound()

    return _document(row)


def get_document(application_id, document_id):
    """The document with its current version and every version (newest first)."""
    connection = get_connection()

    try:
        document = _with_current(connection, _require_document(connection, application_id, document_id))
        rows = connection.execute(
            f"SELECT {_VERSION_COLUMNS} FROM application_document_versions WHERE document_id = ? ORDER BY version DESC",
            (document_id,),
        ).fetchall()
        return {**document, "versions": [_version(row) for row in rows]}
    finally:
        connection.close()


def count_documents(application_id):
    connection = get_connection()

    try:
        if not _table_exists(connection, "application_documents"):
            return 0
        return connection.execute(
            "SELECT COUNT(*) FROM application_documents WHERE application_id = ?",
            (application_id,),
        ).fetchone()[0]
    finally:
        connection.close()


# ---------------------------------------------------------------- writing

def _insert_version(connection, document_id, version, content, source, fingerprints, restored_from=None, stamp=None):
    stamp = stamp or now_iso()
    connection.execute(
        """
        INSERT INTO application_document_versions
            (document_id, version, content, source, restored_from, profile_fingerprint, job_fingerprint, created_at, updated_at,
             privacy_fingerprint)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (document_id, version, content, source, restored_from, fingerprints.get("profile"), fingerprints.get("job"), stamp, stamp,
         # Only an AI version depends on what the AI was allowed to see.
         fingerprints.get("privacy") if source == "ai" else None),
    )


def _create(connection, application_id, doc_type, slot, title, versions, review_state, fingerprints):
    """versions: [(content, source), ...] oldest first."""
    stamp = now_iso()

    try:
        cursor = connection.execute(
            """
            INSERT INTO application_documents
                (application_id, doc_type, slot, title, review_state, current_version, revision, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (application_id, doc_type, slot, title, review_state, len(versions), stamp, stamp),
        )
    except sqlite3.IntegrityError:
        existing = connection.execute(
            "SELECT id FROM application_documents WHERE application_id = ? AND doc_type = ? AND slot = ?",
            (application_id, doc_type, slot),
        ).fetchone()
        raise DocumentExists(existing[0] if existing else None)

    document_id = cursor.lastrowid

    for number, (content, source) in enumerate(versions, start=1):
        _insert_version(connection, document_id, number, content, source, fingerprints, stamp=stamp)

    return document_id


def create_document(application_id, doc_type, slot, title, versions, review_state, fingerprints):
    connection = get_connection()

    try:
        with connection:
            return _create(connection, application_id, doc_type, slot, title, versions, review_state, fingerprints)
    finally:
        connection.close()


def _bump(connection, document, expected_revision, **changes):
    """Update the document row only if it still has expected_revision."""
    assignments = ", ".join([f"{column} = ?" for column in changes] + ["revision = revision + 1", "updated_at = ?"])
    parameters = [*changes.values(), now_iso(), document["id"], document["application_id"]]
    condition = "id = ? AND application_id = ?"

    if expected_revision is not None:
        condition += " AND revision = ?"
        parameters.append(expected_revision)

    cursor = connection.execute(f"UPDATE application_documents SET {assignments} WHERE {condition}", parameters)

    if cursor.rowcount == 0:
        raise DocumentConflict(document["revision"], document["updated_at"])


def update_document(application_id, document_id, expected_revision, *, content=None, review_state=None, new_version=False, fingerprints=None):
    """
    Save a user edit and/or a review state.

    - New text goes into a NEW version when asked to (Save as new version)
      or when the current version is not the user's own draft (so AI and
      restored versions are never overwritten); otherwise it updates the
      current user draft in place.
    - Changing the text makes the document a draft again unless a review
      state is given with it.
    """
    fingerprints = fingerprints or {}
    connection = get_connection()

    try:
        with connection:
            document = _require_document(connection, application_id, document_id)

            if expected_revision is not None and document["revision"] != expected_revision:
                raise DocumentConflict(document["revision"], document["updated_at"])

            changes = {}
            current = _current_version(connection, document)

            if content is not None and (current is None or content != current["content"]):
                if new_version or current is None or current["source"] != "user":
                    number = _next_version(connection, document_id)
                    _insert_version(connection, document_id, number, content, "user", fingerprints)
                    changes["current_version"] = number
                else:
                    connection.execute(
                        """
                        UPDATE application_document_versions
                        SET content = ?, profile_fingerprint = ?, job_fingerprint = ?, updated_at = ?
                        WHERE document_id = ? AND version = ?
                        """,
                        (content, fingerprints.get("profile"), fingerprints.get("job"), now_iso(), document_id, document["current_version"]),
                    )
                changes["review_state"] = review_state or "draft"
            elif review_state is not None:
                changes["review_state"] = review_state

            if changes:
                _bump(connection, document, expected_revision, **changes)
    finally:
        connection.close()


def _next_version(connection, document_id):
    return connection.execute(
        "SELECT COALESCE(MAX(version), 0) + 1 FROM application_document_versions WHERE document_id = ?",
        (document_id,),
    ).fetchone()[0]


def restore_version(application_id, document_id, version, expected_revision):
    """A new version with the text of an older one (history is kept)."""
    connection = get_connection()

    try:
        with connection:
            document = _require_document(connection, application_id, document_id)

            if expected_revision is not None and document["revision"] != expected_revision:
                raise DocumentConflict(document["revision"], document["updated_at"])

            row = connection.execute(
                f"SELECT {_VERSION_COLUMNS} FROM application_document_versions WHERE document_id = ? AND version = ?",
                (document_id, version),
            ).fetchone()

            if row is None:
                raise DocumentNotFound()

            old = _version(row)
            number = _next_version(connection, document_id)
            # The restored text keeps the fingerprints it was written
            # against, so an outdated old version is still flagged.
            _insert_version(
                connection, document_id, number, old["content"], "restored",
                {"profile": old["profile_fingerprint"], "job": old["job_fingerprint"]},
                restored_from=version,
            )
            _bump(connection, document, expected_revision, current_version=number, review_state="draft")
    finally:
        connection.close()


def save_generated(application_id, items, fingerprints, expected_revisions=None):
    """
    Store freshly generated AI texts, all in one transaction: each item
    (doc_type, slot, title, content) becomes a new version of its
    document (or a new document). Nothing existing is overwritten.
    Returns {doc_type: document_id}.
    """
    expected_revisions = expected_revisions or {}
    connection = get_connection()
    saved = {}

    try:
        with connection:
            for doc_type, slot, title, content in items:
                row = connection.execute(
                    f"SELECT {_DOC_COLUMNS} FROM application_documents WHERE application_id = ? AND doc_type = ? AND slot = ?",
                    (application_id, doc_type, slot),
                ).fetchone()

                if row is None:
                    saved[doc_type] = _create(connection, application_id, doc_type, slot, title, [(content, "ai")], "draft", fingerprints)
                    continue

                document = _document(row)
                expected = expected_revisions.get(doc_type)

                if expected is not None and document["revision"] != expected:
                    raise DocumentConflict(document["revision"], document["updated_at"])

                number = _next_version(connection, document["id"])
                _insert_version(connection, document["id"], number, content, "ai", fingerprints)
                _bump(connection, document, expected, current_version=number, review_state="draft")
                saved[doc_type] = document["id"]

        return saved
    finally:
        connection.close()


def delete_document(application_id, document_id):
    connection = get_connection()

    try:
        with connection:
            _require_document(connection, application_id, document_id)
            connection.execute("DELETE FROM application_document_versions WHERE document_id = ?", (document_id,))
            connection.execute("DELETE FROM application_documents WHERE id = ? AND application_id = ?", (document_id, application_id))
    finally:
        connection.close()


def _table_exists(connection, name):
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone() is not None


def delete_materials_in(connection, application_id):
    """
    Inside the caller's transaction: remove an application's documents,
    versions and checklist (used when the application itself is deleted).
    Returns the number of documents removed.
    """
    if not _table_exists(connection, "application_documents"):
        return 0

    ids = [row[0] for row in connection.execute(
        "SELECT id FROM application_documents WHERE application_id = ?", (application_id,)
    ).fetchall()]

    for document_id in ids:
        connection.execute("DELETE FROM application_document_versions WHERE document_id = ?", (document_id,))

    connection.execute("DELETE FROM application_documents WHERE application_id = ?", (application_id,))

    if _table_exists(connection, "application_preparation"):
        connection.execute("DELETE FROM application_preparation WHERE application_id = ?", (application_id,))

    return len(ids)


# ---------------------------------------------------------------- checklist

def get_checklist(application_id):
    connection = get_connection()

    try:
        row = connection.execute(
            "SELECT checklist, revision, updated_at FROM application_preparation WHERE application_id = ?",
            (application_id,),
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        return {"checklist": {}, "revision": 0, "updated_at": None}

    try:
        values = json.loads(row[0])
    except (TypeError, ValueError):
        values = {}

    return {"checklist": values if isinstance(values, dict) else {}, "revision": row[1], "updated_at": row[2]}


def save_checklist(application_id, checklist, expected_revision):
    connection = get_connection()
    stamp = now_iso()

    try:
        with connection:
            row = connection.execute(
                "SELECT revision FROM application_preparation WHERE application_id = ?", (application_id,)
            ).fetchone()
            current = row[0] if row else 0

            if expected_revision is not None and expected_revision != current:
                raise ChecklistConflict(current)

            if row is None:
                connection.execute(
                    "INSERT INTO application_preparation (application_id, checklist, revision, updated_at) VALUES (?, ?, 1, ?)",
                    (application_id, json.dumps(checklist, sort_keys=True), stamp),
                )
            else:
                cursor = connection.execute(
                    "UPDATE application_preparation SET checklist = ?, revision = revision + 1, updated_at = ? WHERE application_id = ? AND revision = ?",
                    (json.dumps(checklist, sort_keys=True), stamp, application_id, current),
                )
                if cursor.rowcount == 0:
                    raise ChecklistConflict(current)
    finally:
        connection.close()
