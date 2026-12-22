"""
Phase 4D: the person's source visibility settings and the outcome of each
provider's part of a Find & Save run. Both additive, created at start-up.

source_settings: one row per source the person hid or restored
    (source_key = the provider id, e.g. "adzuna"; hidden 0/1; when it last
    changed). Display only: hiding never deletes or changes a saved posting,
    an application or any other record, and never stops a search.
provider_runs: one row per provider per user-started Find & Save run,
    including a run that ended in an error (every provider failed), so the
    source's search history can be counted. What it holds: when the run
    started for that provider (the same time its Phase 4C search records
    carry), the provider id and name, the outcome (complete / partial /
    failed), the failure kind, and counts (requests, results, planned
    searches by outcome). Nothing about the person, no credential, no URL,
    no provider error text. Phase 4C freshness never reads this table: a
    run that ended in an error still records no search and no observation.
"""

from database.database import get_connection
from services import clock

SOURCE_TABLES = ("source_settings", "provider_runs")


def create_source_tables():
    connection = get_connection()
    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS source_settings (
                    source_key TEXT PRIMARY KEY,
                    hidden INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS provider_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    provider_name TEXT,
                    status TEXT NOT NULL,
                    failure TEXT,
                    ended_in_error INTEGER NOT NULL DEFAULT 0,
                    requests INTEGER NOT NULL DEFAULT 0,
                    received INTEGER NOT NULL DEFAULT 0,
                    usable INTEGER NOT NULL DEFAULT 0,
                    unusable INTEGER NOT NULL DEFAULT 0,
                    without_link INTEGER NOT NULL DEFAULT 0,
                    searches_planned INTEGER NOT NULL DEFAULT 0,
                    searches_complete INTEGER NOT NULL DEFAULT 0,
                    searches_failed INTEGER NOT NULL DEFAULT 0,
                    searches_not_tried INTEGER NOT NULL DEFAULT 0
                )
            """)
            connection.execute("CREATE INDEX IF NOT EXISTS idx_provider_runs_provider "
                               "ON provider_runs (provider, started_at)")
    finally:
        connection.close()


# ---------------------------------------------------------------- visibility

def hidden_sources():
    """The keys of the sources the person hid."""
    connection = get_connection()
    try:
        return {row[0] for row in connection.execute("SELECT source_key FROM source_settings WHERE hidden = 1")}
    finally:
        connection.close()


def set_hidden(source_key, hidden):
    """Hide or restore one source. Returns True when the setting changed."""
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT hidden FROM source_settings WHERE source_key = ?", (source_key,)).fetchone()
        changed = (bool(row[0]) if row else False) != bool(hidden)
        if changed:
            connection.execute(
                "INSERT INTO source_settings (source_key, hidden, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(source_key) DO UPDATE SET hidden = excluded.hidden, updated_at = excluded.updated_at",
                (source_key, int(bool(hidden)), clock.utc_iso()))
        connection.commit()
        return changed
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def restore_all():
    """Show every source again. Returns how many were hidden."""
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute("UPDATE source_settings SET hidden = 0, updated_at = ? WHERE hidden = 1",
                                    (clock.utc_iso(),))
        connection.commit()
        return cursor.rowcount
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# ---------------------------------------------------------------- provider runs

def record_provider_runs(outcomes, ended_in_error=False):
    """
    One row per provider of a Find & Save run. "outcomes" are the
    orchestrator's provider outcomes as dictionaries (server side: they
    carry the search records and the link counts), in one transaction.
    """
    rows = []
    recorded_at = clock.utc_iso()
    for outcome in outcomes:
        searches = outcome.get("search_outcomes") or []
        started = outcome.get("started_at") or (searches[0].get("searched_at") if searches else None) or recorded_at
        complete = sum(1 for s in searches if s.get("status") == "complete")
        failed = sum(1 for s in searches if s.get("status") == "failed")
        not_tried = sum(1 for s in searches if s.get("status") == "not_tried")
        planned = max(int(outcome.get("searches_planned") or 0), len(searches))
        if complete and (failed or not_tried or outcome.get("failure")):
            status = "partial"
        elif complete:
            status = "complete"
        elif outcome.get("failure") or failed or not_tried:
            status = "failed"
        else:
            status = "complete"     # nothing was planned: nothing failed either
        rows.append((started, recorded_at, outcome["provider"], outcome.get("name"), status, outcome.get("failure"),
                     int(bool(ended_in_error)), int(outcome.get("requests") or 0), int(outcome.get("received") or 0),
                     int(outcome.get("results") or 0), int(outcome.get("unusable_results") or 0),
                     int(outcome.get("without_link") or 0), planned, complete, failed, not_tried))
    if not rows:
        return 0
    connection = get_connection()
    try:
        with connection:
            connection.executemany(
                "INSERT INTO provider_runs (started_at, recorded_at, provider, provider_name, status, failure, "
                "ended_in_error, requests, received, usable, unusable, without_link, searches_planned, "
                "searches_complete, searches_failed, searches_not_tried) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    finally:
        connection.close()
    return len(rows)


def provider_runs():
    connection = get_connection()
    try:
        connection.row_factory = None
        columns = ("id", "started_at", "recorded_at", "provider", "provider_name", "status", "failure",
                   "ended_in_error", "requests", "received", "usable", "unusable", "without_link",
                   "searches_planned", "searches_complete", "searches_failed", "searches_not_tried")
        return [dict(zip(columns, row)) for row in connection.execute(
            f"SELECT {', '.join(columns)} FROM provider_runs ORDER BY started_at, id")]
    finally:
        connection.close()


def search_records():
    """Phase 4C search records, for runs known only from them."""
    connection = get_connection()
    try:
        return [{"provider": p, "searched_at": at, "status": status} for p, at, status in connection.execute(
            "SELECT provider, searched_at, status FROM discovery_searches ORDER BY searched_at, id")]
    finally:
        connection.close()


def observation_times():
    """{saved job id: latest observation time}."""
    connection = get_connection()
    try:
        return dict(connection.execute(
            "SELECT discovered_job_id, MAX(observed_at) FROM posting_observations GROUP BY discovered_job_id"))
    finally:
        connection.close()


def stated_posted_history():
    """{saved job id: [stated posting values in observation order]} (Phase 4C observations)."""
    connection = get_connection()
    try:
        history = {}
        for job_id, stated in connection.execute(
                "SELECT discovered_job_id, stated_posted FROM posting_observations "
                "WHERE stated_posted IS NOT NULL ORDER BY observed_at, id"):
            history.setdefault(job_id, []).append(stated)
        return history
    finally:
        connection.close()
