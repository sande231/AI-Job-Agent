"""
Phase 4C: what this app observed in its own searches - kept locally, so
availability can be said only on evidence (services/freshness.py).

discovery_searches: one row per planned search of a Find & Save run
    (when, provider, signature, complete / failed / not tried, whether it
    was exhaustive, how many results came back). The signature holds the
    person's own search words and place (as saved job search details
    always did); nothing else about the person.
posting_observations: one row per saved posting returned by a search,
    with what the source stated at that moment (posting date and closing
    date as written, open/closed status).

Only a user-initiated Find & Save run writes here, in one transaction; a
run that ends in an error writes nothing, and a preview never writes.
Existing rows are never given observations they did not have: a saved
job from before Phase 4C has none until a search returns it again.
Additive: two new tables and their indexes, nothing else changes.
"""

from collections import defaultdict

from database.database import get_connection

FRESHNESS_TABLES = ("discovery_searches", "posting_observations")


def create_freshness_tables():
    connection = get_connection()
    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS discovery_searches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    searched_at TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    status TEXT NOT NULL,
                    exhaustive INTEGER NOT NULL DEFAULT 0,
                    received INTEGER NOT NULL DEFAULT 0,
                    page_size INTEGER
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS posting_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    discovered_job_id INTEGER NOT NULL REFERENCES discovered_jobs (id) ON DELETE CASCADE,
                    search_id INTEGER REFERENCES discovery_searches (id) ON DELETE SET NULL,
                    signature TEXT,
                    observed_at TEXT NOT NULL,
                    stated_posted TEXT,
                    stated_closes TEXT,
                    stated_status TEXT
                )
            """)
            connection.execute("CREATE INDEX IF NOT EXISTS idx_discovery_searches_signature "
                               "ON discovery_searches (signature, searched_at)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_posting_observations_job "
                               "ON posting_observations (discovered_job_id, observed_at)")
    finally:
        connection.close()


def record_run(searches, observations, observed_at):
    """
    Store one Find & Save run: "searches" are the orchestrator's search
    records, "observations" (saved job id, job dictionary) the postings
    the run returned and saved or found again. One transaction.
    """
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        search_ids = {}
        for search in searches:
            cursor = connection.execute(
                "INSERT INTO discovery_searches (searched_at, provider, signature, status, exhaustive, received, "
                "page_size) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (search["searched_at"], search["provider"], search["signature"], search["status"],
                 int(bool(search["exhaustive"])), int(search.get("received") or 0), search.get("page_size")))
            search_ids.setdefault(search["signature"], cursor.lastrowid)
        rows = []
        for job_id, job in observations:
            record = ((job.get("search_details") or {}).get("source_record") or {})
            for signature in job.get("_observed_in") or [None]:
                rows.append((job_id, search_ids.get(signature), signature, record.get("retrieved_at") or observed_at,
                             record.get("posted_text") or record.get("posted_at"),
                             record.get("expires_text") or record.get("expires_at"), record.get("status")))
        connection.executemany(
            "INSERT INTO posting_observations (discovered_job_id, search_id, signature, observed_at, stated_posted, "
            "stated_closes, stated_status) VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def observation_facts(job_ids=None):
    """
    {job id: {"first_observed_at", "last_observed_at", "latest": {stated
    values of the latest observation, "observed_at"}, "signatures": set}}
    for postings with at least one observation (all, or only job_ids).
    """
    connection = get_connection()
    try:
        where, params = "", ()
        if job_ids is not None:
            job_ids = list(job_ids)
            if not job_ids:
                return {}
            where = f"WHERE discovered_job_id IN ({', '.join('?' for _ in job_ids)})"
            params = tuple(job_ids)
        facts = {}
        for job_id, first, last in connection.execute(
                f"SELECT discovered_job_id, MIN(observed_at), MAX(observed_at) FROM posting_observations {where} "
                f"GROUP BY discovered_job_id", params):
            facts[job_id] = {"first_observed_at": first, "last_observed_at": last, "latest": None,
                             "signatures": set()}
        for job_id, observed_at, posted, closes, status in connection.execute(f"""
                SELECT discovered_job_id, observed_at, stated_posted, stated_closes, stated_status FROM (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY discovered_job_id
                                                 ORDER BY observed_at DESC, id DESC) AS position
                    FROM posting_observations {where}
                ) WHERE position = 1""", params):
            facts[job_id]["latest"] = {"observed_at": observed_at, "posted": posted, "closes": closes,
                                       "status": status}
        for job_id, signature in connection.execute(
                f"SELECT DISTINCT discovered_job_id, signature FROM posting_observations {where}", params):
            if signature:
                facts[job_id]["signatures"].add(signature)
        return facts
    finally:
        connection.close()


def exhaustive_searches(signatures=None):
    """{signature: sorted search times} of complete, exhaustive searches."""
    connection = get_connection()
    try:
        times = defaultdict(list)
        for signature, searched_at in connection.execute(
                "SELECT signature, searched_at FROM discovery_searches "
                "WHERE status = 'complete' AND exhaustive = 1 ORDER BY searched_at"):
            if signatures is None or signature in signatures:
                times[signature].append(searched_at)
        return dict(times)
    finally:
        connection.close()

