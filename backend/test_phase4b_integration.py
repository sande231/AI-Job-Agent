"""
Phase 4B: duplicate detection inside the app - the database upgrade, the
indexed lookups, saving several sources of one opportunity, the person's
decisions, applications, trends and matching integrity.

Temporary databases only (conftest.py); synthetic postings; fake
providers; sockets blocked; no AI.
"""

import json
import random
import socket
import sqlite3
import threading
from pathlib import Path

import pytest

from database import database
from services.discovery.base import SearchQuery
from services.discovery.orchestrator import run_discovery
from services.discovery.providers.fake import FakeProvider, fake_job
from services.duplicates import normalize as n
from services.duplicates import service as duplicates
from test_candidate_profile import FULL_RESUME
from test_profile_editing import upload

SCHEMA_DIR = Path(__file__).parent / "test_data" / "legacy_schemas"
PHASE_4A_SCHEMA = SCHEMA_DIR / "12_4ed9540.sql"

LONG = ("The Payments team builds the services that move money for our customers. As an intern you will "
        "design and test REST APIs in Python, write unit and integration tests, review pull requests with "
        "a mentor, improve slow database queries, and add logging and metrics to production services. "
        "You will present your project to the engineering group at the end of the summer. Experience with "
        "Python, Java or Go and comfort with SQL and Git are expected; cloud experience is a plus.")


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a network connection was attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def student(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


def use_providers(monkeypatch, main_module, *providers):
    """Find & Save runs these fake providers instead of Adzuna."""
    def search(results_per_category=1, plan=None, report=None, keywords=None):
        result = run_discovery(list(providers), [SearchQuery("software intern")], page_size=10)
        if report is not None:
            report.update(result.summary())
        return result.jobs

    monkeypatch.setattr(main_module, "search_multiple_internship_categories", search)


def board(provider_id, jobs, source_type="aggregator"):
    return FakeProvider(provider_id, provider_id.replace("_", " ").title(), jobs=jobs, source_type=source_type)


def payments_intern(**fields):
    return fake_job(1, **{"title": "Software Engineering Intern - Payments", "company": "Example Payments Inc.",
                          "location": "Baltimore, MD", "description": LONG, **fields})


def two_sources(monkeypatch, main_module):
    """The same opening from an employer feed and a job board (same requisition)."""
    feed = board("employer_feed", [payments_intern(id="g-1", requisition="R-1001",
                                                   url="https://jobs.example.com/payments/jobs/123456")],
                 source_type="employer_feed")
    other = board("board_b", [payments_intern(id="b-77", requisition="r1001", company="Example Payments",
                                              url="https://board.example.com/view/990077", partial=True,
                                              description=LONG[:240])])
    use_providers(monkeypatch, main_module, feed, other)


# ---------------------------------------------------------------- database upgrade

def _legacy_database():
    connection = sqlite3.connect("applications.db")
    connection.executescript(PHASE_4A_SCHEMA.read_text())
    rows = [
        # Saved before providers were recorded (no source_record).
        (1, "Data Analyst Intern", "Northwind Health", "Clean data.", "Baltimore, MD",
         "https://www.adzuna.com/land/ad/4400001?se=x", "Adzuna", None),
        # The same job saved twice by older versions (title case differs).
        (2, "DATA ANALYST INTERN ", "northwind health", "Clean data.", "baltimore, md", "", "Manual", None),
        (3, "École Intern", "Café Lumière", "Texte.", "Montréal", "https://jobs.example.com/p/77", "Adzuna",
         json.dumps({"keyword": "x", "source_record": {"provider": "adzuna", "provider_job_id": "77"}})),
        (4, "Store Associate", "Sample Store", "Sample.", "Remote", "", "Sample Jobs", None),
        (5, "Broken", "Broken Co", "x", None, None, None, "{not json"),
    ]
    connection.executemany(
        "INSERT INTO discovered_jobs (id, title, company, description, location, job_url, source, status, "
        "search_details) VALUES (?, ?, ?, ?, ?, ?, ?, 'Discovered', ?)", rows)
    connection.execute(
        "INSERT INTO applications (id, title, company, description, status, discovered_job_id) "
        "VALUES (9, 'Data Analyst Intern', 'Northwind Health', 'Clean data.', 'Applied', 1)")
    connection.commit()
    before = connection.execute("SELECT * FROM discovered_jobs ORDER BY id").fetchall()
    connection.close()
    return before


def test_upgrade_from_phase_4a_fills_keys_and_keeps_every_row(monkeypatch, tmp_path):
    before = _legacy_database()
    from conftest import create_all_tables

    for _ in range(3):
        create_all_tables()

    connection = sqlite3.connect("applications.db")
    columns = [row[1] for row in connection.execute("PRAGMA table_info(discovered_jobs)")]
    original = len(before[0])
    after = connection.execute(f"SELECT {', '.join(columns[:original])} FROM discovered_jobs ORDER BY id").fetchall()
    assert after == before                                     # every original value unchanged
    keys = dict(connection.execute("SELECT id, identity_key FROM discovered_jobs").fetchall())
    assert keys[1] == keys[2] == n.legacy_identity_key("Data Analyst Intern", "Northwind Health", "Baltimore, MD")
    providers = dict(connection.execute("SELECT id, provider FROM discovered_jobs").fetchall())
    assert providers == {1: "adzuna", 2: None, 3: "adzuna", 4: "sample", 5: None}
    ids = dict(connection.execute("SELECT id, provider_job_id FROM discovered_jobs").fetchall())
    assert ids[3] == "77" and ids[1] is None                   # never invented
    assert connection.execute("SELECT COUNT(*) FROM discovered_jobs WHERE requisition_id IS NOT NULL").fetchone() == (0,)
    assert connection.execute("SELECT COUNT(*) FROM applications").fetchone() == (1,)
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    indexes = {row[1] for row in connection.execute("PRAGMA index_list(discovered_jobs)")}
    assert {"idx_discovered_identity", "idx_discovered_legacy_url", "idx_discovered_provider_job"} <= indexes
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"duplicate_actions", "duplicate_pair_decisions"} <= tables
    connection.close()


def test_an_interrupted_upgrade_leaves_no_half_filled_rows_and_finishes_next_time(monkeypatch):
    _legacy_database()
    calls = {"n": 0}
    real = database._identity_values

    def failing(*args):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("simulated crash")
        return real(*args)

    monkeypatch.setattr(database, "_identity_values", failing)
    with pytest.raises(RuntimeError):
        database.migrate_discovered_job_identity()
    connection = sqlite3.connect("applications.db")
    # The columns exist; no row was filled (one transaction, rolled back).
    assert connection.execute("SELECT COUNT(*) FROM discovered_jobs WHERE identity_version IS NOT NULL").fetchone() == (0,)
    connection.close()

    monkeypatch.setattr(database, "_identity_values", real)
    database.migrate_discovered_job_identity()
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT COUNT(*) FROM discovered_jobs WHERE identity_version = ?",
                              (n.NORMALIZATION_VERSION,)).fetchone() == (5,)
    connection.close()


def test_two_upgrades_at_once_are_safe():
    _legacy_database()
    errors = []

    def upgrade():
        try:
            database.migrate_discovered_job_identity()
            database.create_duplicate_decision_tables()
        except Exception as error:  # pragma: no cover - reported below
            errors.append(error)

    threads = [threading.Thread(target=upgrade) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT COUNT(*) FROM discovered_jobs WHERE identity_version IS NOT NULL").fetchone() == (5,)
    connection.close()


# ---------------------------------------------------------------- indexed lookups

def _plan(sql, params):
    connection = sqlite3.connect("applications.db")
    plan = " ".join(row[-1] for row in connection.execute("EXPLAIN QUERY PLAN " + sql, params))
    connection.close()
    return plan


def test_duplicate_lookups_use_indexes(client):
    for sql, params, index in (
            ("SELECT * FROM discovered_jobs WHERE identity_key = ? ORDER BY id LIMIT 1", ("x",),
             "idx_discovered_identity"),
            ("SELECT * FROM discovered_jobs WHERE legacy_url_key = ? ORDER BY id LIMIT 1", ("x",),
             "idx_discovered_legacy_url"),
            ("SELECT * FROM discovered_jobs WHERE provider = ? AND provider_job_id = ? ORDER BY id", ("a", "1"),
             "idx_discovered_provider_job")):
        plan = _plan(sql, params)
        assert plan.startswith("SEARCH discovered_jobs USING") and index in plan, plan
        assert "SCAN" not in plan, plan


OLD_IDENTITY = """SELECT id FROM discovered_jobs WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))
    AND LOWER(TRIM(company)) = LOWER(TRIM(?)) AND LOWER(TRIM(COALESCE(location, ''))) = LOWER(TRIM(COALESCE(?, '')))
    ORDER BY id LIMIT 1"""
OLD_URL = """SELECT id FROM discovered_jobs WHERE LOWER(job_url) = LOWER(?) OR LOWER(job_url) LIKE LOWER(?) ESCAPE '\\'
    ORDER BY id LIMIT 1"""


def test_indexed_lookups_answer_exactly_like_the_phase_4a_queries(client):
    """Random titles, cases, spaces, accents and links: the indexed lookup
    finds the same saved row as the old full-scan query, every time."""
    rng = random.Random(7)
    words = ["Data", "DATA", " data ", "École", "école", "Analyst", "analyst ", "Intern", "Ⅱ", "straße", "STRASSE"]
    links = ["https://jobs.example.com/p/1", "HTTPS://JOBS.EXAMPLE.COM/P/1?se=2", "https://jobs.example.com/p/1/",
             "https://jobs.example.com/P/1", " https://jobs.example.com/p/1", "https://jobs.example.com/p_1",
             "https://jobs.example.com/p%1", "", None, "https://jobs.example.com/p/1#top"]
    for index in range(150):
        database.save_discovered_job_to_db(
            " ".join(rng.choice(words) for _ in range(2)), rng.choice(["Example", "EXAMPLE ", "Exämple"]), "x",
            rng.choice([None, "", "Remote", "remote ", "Baltimore, MD"]), rng.choice(links), "Manual", None,
            "Discovered")
    connection = sqlite3.connect("applications.db")
    for _ in range(300):
        title = " ".join(rng.choice(words) for _ in range(2))
        company = rng.choice(["Example", "EXAMPLE ", "Exämple", "example"])
        location = rng.choice([None, "", "Remote", "REMOTE", "Baltimore, MD"])
        old = connection.execute(OLD_IDENTITY, (title, company, location)).fetchone()
        new = database.find_discovered_job(title, company, location)
        assert (old[0] if old else None) == (new["id"] if new else None), (title, company, location)
        assert database.discovered_job_exists(title, company, location) == (old is not None)
        link = rng.choice(links[:-2])
        base = (link or "").split("?")[0].split("#")[0].rstrip("/")
        if base:
            escaped = base.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            old = connection.execute(OLD_URL, (base, escaped + "?%")).fetchone()
            new = database.find_discovered_job_by_url(link)
            assert (old[0] if old else None) == (new["id"] if new else None), link
    connection.close()


# ---------------------------------------------------------------- saving sources

def test_two_providers_with_one_opening_keep_both_sources_as_one_opportunity(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    saved = student.post("/jobs/live-discover-and-save").json()
    assert saved["saved_count"] == 2 and saved["skipped_count"] == 0

    listed = student.get("/discovered-jobs").json()
    assert listed["total_jobs"] == 2
    first, second = listed["jobs"]
    assert first["duplicates"]["opportunity_id"] == second["duplicates"]["opportunity_id"]
    assert first["duplicates"]["sources"] == 2
    assert listed["duplicate_summary"] == {"postings": 2, "opportunities": 1, "grouped_opportunities": 1,
                                           "extra_sources": 1, "opportunities_to_review": 0,
                                           "automatic_grouping": True}
    # The employer's own system is shown for the opportunity.
    representative = first["duplicates"]["opportunity_id"]
    detail = student.get(f"/discovered-jobs/{representative}").json()["job"]["duplicates"]
    assert detail["sources_detail"][0]["source_type"] == "Employer's job system"
    assert [s["representative"] for s in detail["sources_detail"]] == [True, False]
    assert detail["sources_detail"][1]["why"] == ["Same employer requisition ID."]

    # Found again: nothing new is saved from either source.
    again = student.post("/jobs/live-discover-and-save").json()
    assert again["saved_count"] == 0 and again["skipped_count"] == 2
    assert len(database.get_discovered_jobs_from_db()) == 2


def test_a_posting_saved_before_4b_is_still_found_again(student, monkeypatch, main_module):
    # An Adzuna row saved before Phase 4A (no provider job id recorded).
    database.save_discovered_job_to_db("Software Engineering Intern - Payments", "Example Payments Inc.", LONG,
                                       "Baltimore, MD", "https://board.example.com/view/990077?se=1", "Adzuna",
                                       None, "Discovered")
    use_providers(monkeypatch, main_module, FakeProvider("adzuna", "Adzuna", jobs=[
        payments_intern(id="555", url="https://board.example.com/view/990077?se=2")]))
    result = student.post("/jobs/live-discover-and-save").json()
    assert result["saved_count"] == 0 and result["skipped_count"] == 1


def test_manual_and_sample_saves_keep_their_rules(student):
    job = {"title": "Data Analyst", "company": "Example Co", "description": "SQL.", "location": "Remote",
           "job_url": "https://jobs.example.com/p/1", "source": "Manual", "status": "Discovered"}
    assert student.post("/discovered-jobs", json=job).status_code == 200
    again = student.post("/discovered-jobs", json={**job, "title": " DATA ANALYST "})
    assert again.status_code == 409 and again.json()["error"]["code"] == "duplicate_discovered_job"
    first = student.post("/jobs/discover-and-save").json()
    second = student.post("/jobs/discover-and-save").json()
    assert first["saved_count"] > 0 and second["saved_count"] == 0


# ---------------------------------------------------------------- decisions

def _ids(client):
    return [job["id"] for job in client.get("/discovered-jobs").json()["jobs"]]


def _possible_pair(client):
    """Same title, company and location from two boards, nothing else: possible only."""
    a = database.save_discovered_job_to_db("Data Analyst", "Example Co", "", "Remote",
                                           "https://board-a.example.com/view/1000001", "Board A", None, "Discovered")
    b = database.save_discovered_job_to_db("Data Analyst", "Example Co", "", "Remote",
                                           "https://board-b.example.com/view/2000002", "Board B", None, "Discovered")
    return a, b


def test_group_separate_different_representative_and_undo_persist(student, main_module):
    a, b = _possible_pair(student)
    listed = student.get("/discovered-jobs").json()
    assert listed["duplicate_summary"]["opportunities_to_review"] == 2
    review = student.get("/duplicates/review").json()["review"]
    assert review["total"] == 1 and {j["id"] for j in review["items"][0]["jobs"]} == {a, b}
    assert "Same job title at the same employer." in review["items"][0]["why"]

    grouped = student.post("/duplicates/group", json={"job_ids": [a, b]})
    assert grouped.status_code == 200
    action = grouped.json()["action_id"]
    assert grouped.json()["duplicates"]["sources"] == 2 and grouped.json()["duplicates"]["grouped_by_you"]

    # Persisted: a new client (a restart re-reads the database) sees the group.
    from fastapi.testclient import TestClient
    fresh = TestClient(main_module.app)
    assert fresh.get(f"/discovered-jobs/{a}").json()["job"]["duplicates"]["sources"] == 2

    chosen = student.post("/duplicates/representative", json={"job_id": b})
    assert chosen.json()["duplicates"]["opportunity_id"] == b
    assert student.post(f"/duplicates/actions/{chosen.json()['action_id']}/undo").status_code == 200
    assert student.get(f"/discovered-jobs/{a}").json()["job"]["duplicates"]["opportunity_id"] == a

    separated = student.post("/duplicates/separate", json={"job_id": b})
    assert separated.json()["duplicates"]["sources"] == 1
    # Separated postings are not suggested again.
    assert student.get("/duplicates/review").json()["review"]["total"] == 0
    assert student.post(f"/duplicates/actions/{separated.json()['action_id']}/undo").status_code == 200
    assert student.get(f"/discovered-jobs/{a}").json()["job"]["duplicates"]["sources"] == 2

    assert student.post(f"/duplicates/actions/{action}/undo").status_code == 200
    assert student.post(f"/duplicates/actions/{action}/undo").status_code == 409
    assert student.get(f"/discovered-jobs/{a}").json()["job"]["duplicates"]["sources"] == 1
    assert student.get("/duplicates/review").json()["review"]["total"] == 1

    different = student.post("/duplicates/different", json={"job_ids": [a, b]})
    assert different.status_code == 200
    assert student.get("/duplicates/review").json()["review"]["total"] == 0
    history = student.get("/duplicates/actions").json()["actions"]
    assert [h["kind"] for h in history] == ["different", "separate", "representative", "group"]
    assert history[1]["undone_at"] and not history[0]["undone_at"]
    # The postings themselves never changed.
    assert {j["id"] for j in database.get_discovered_jobs_from_db()} == {a, b}


def test_automatic_groups_can_be_separated_and_the_person_wins(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    first, second = _ids(student)
    assert student.post("/duplicates/separate", json={"job_id": second}).status_code == 200
    assert student.get(f"/discovered-jobs/{first}").json()["job"]["duplicates"]["sources"] == 1
    assert student.post("/duplicates/separate", json={"job_id": second}).json()["error"]["code"] == \
        "duplicate_not_grouped"


def test_sample_and_live_are_never_grouped(student):
    student.post("/jobs/discover-and-save")
    sample = database.get_discovered_jobs_from_db()[0]
    live = database.save_discovered_job_to_db(sample["title"], sample["company"], sample["description"],
                                              sample["location"], "https://jobs.example.com/p/123456", "Board A",
                                              None, "Discovered")
    response = student.post("/duplicates/group", json={"job_ids": [sample["id"], live]})
    assert response.status_code == 409 and response.json()["error"]["code"] == "duplicate_group_refused"
    assert student.get(f"/discovered-jobs/{live}").json()["job"]["duplicates"]["sources"] == 1


def test_postings_with_two_applications_cannot_be_grouped(student):
    a, b = _possible_pair(student)
    # Two applications, one linked to each posting (as an older version
    # could have saved them).
    for job_id in (a, b):
        database.save_application_to_db(title="Data Analyst", company="Example Co", description="", status="Saved",
                                        job_url=None, match_score=None, location="Remote", date_applied=None,
                                        interview_date=None, deadline=None, notes="", discovered_job_id=job_id)
    response = student.post("/duplicates/group", json={"job_ids": [a, b]})
    assert response.status_code == 409
    assert "different applications" in response.json()["error"]["message"]


@pytest.mark.parametrize("body", [
    {"job_ids": [1]}, {"job_ids": []}, {"job_ids": [1, 1]}, {"job_ids": [0, 1]}, {"job_ids": [-1, 2]},
    {"job_ids": list(range(1, 23))}, {"job_ids": ["1; DROP TABLE x", 2]}, {"job_ids": [1, 2], "extra": True},
    {"job_ids": "1,2"}, {},
])
def test_invalid_decision_requests_are_refused(student, body):
    _possible_pair(student)
    assert student.post("/duplicates/group", json=body).status_code == 422
    assert student.post("/duplicates/different", json=body).status_code == 422
    assert database.duplicate_actions(include_undone=True) == []


def test_unknown_jobs_and_actions_are_404(student):
    a, _ = _possible_pair(student)
    assert student.post("/duplicates/group", json={"job_ids": [a, 999]}).status_code == 404
    assert student.post("/duplicates/separate", json={"job_id": 999}).status_code == 404
    assert student.post("/duplicates/actions/999/undo").status_code == 404
    assert student.post("/duplicates/separate", json={"job_id": "x"}).status_code == 422


def test_simultaneous_decisions_are_all_kept(student):
    a, b = _possible_pair(student)
    c = database.save_discovered_job_to_db("Data Analyst", "Example Co", "", "Remote",
                                           "https://board-c.example.com/view/3000003", "Board C", None, "Discovered")
    results = []

    def decide(ids):
        results.append(database.record_duplicate_action("different", ids, duplicates.plan_different(ids)))

    threads = [threading.Thread(target=decide, args=(ids,)) for ids in ([a, b], [b, c], [a, c]) * 3]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(set(results)) == 9
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT COUNT(*) FROM duplicate_pair_decisions").fetchone() == (9,)
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()


# ---------------------------------------------------------------- applications

def test_another_source_of_an_opportunity_shows_the_existing_application(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    first, second = _ids(student)
    moved = student.post(f"/discovered-jobs/{first}/apply").json()
    response = student.post(f"/discovered-jobs/{second}/apply")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "opportunity_already_in_applications"
    assert f"#{moved['application_id']}" in error["message"]
    assert len(database.get_applications_from_db()) == 1
    detail = student.get(f"/discovered-jobs/{second}").json()["job"]["duplicates"]
    assert detail["application_in_opportunity"]["id"] == moved["application_id"]


def test_grouping_never_changes_an_application(student, monkeypatch, main_module):
    a, b = _possible_pair(student)
    application_id = student.post(f"/discovered-jobs/{a}/apply").json()["application_id"]
    student.put(f"/applications/{application_id}/notes", json={"notes": "Private note."})
    before = [dict(x) for x in database.get_applications_from_db()]
    action = student.post("/duplicates/group", json={"job_ids": [a, b]}).json()["action_id"]
    student.post("/duplicates/representative", json={"job_id": b})
    student.post(f"/duplicates/actions/{action}/undo")
    assert [dict(x) for x in database.get_applications_from_db()] == before


def test_removing_a_source_keeps_the_opportunity_and_the_application(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    first, second = _ids(student)
    application_id = student.post(f"/discovered-jobs/{second}/apply").json()["application_id"]
    student.post("/duplicates/representative", json={"job_id": second})
    assert database.remove_discovered_job(second) is True
    # The other source is still saved, the application is still there.
    assert student.get(f"/discovered-jobs/{first}").json()["job"]["duplicates"]["sources"] == 1
    applications = database.get_applications_from_db()
    assert [a["id"] for a in applications] == [application_id]
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT COUNT(*) FROM duplicate_pair_decisions WHERE job_a = ? OR job_b = ?",
                              (second, second)).fetchone() == (0,)
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()
    assert database.remove_discovered_job(second) is False


def test_deleting_an_application_leaves_the_sources(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    first, second = _ids(student)
    application_id = student.post(f"/discovered-jobs/{first}/apply").json()["application_id"]
    assert student.delete(f"/applications/{application_id}").status_code == 200
    assert student.get(f"/discovered-jobs/{first}").json()["job"]["duplicates"]["sources"] == 2


# ---------------------------------------------------------------- matching and trends

def test_grouping_never_changes_a_match_or_its_rank(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    for number in range(2, 6):
        database.save_discovered_job_to_db(f"Backend Intern {number}", f"Example {number}", LONG, "Remote",
                                           f"https://jobs.example.com/p/{number}00000", "Manual", None,
                                           "Discovered")
    grouped = {j["id"]: j["local_match"] for j in student.get("/discovered-jobs").json()["jobs"]}
    monkeypatch.setenv("JOB_AGENT_AUTOMATIC_GROUPING", "0")
    listed = student.get("/discovered-jobs").json()
    assert listed["duplicate_summary"]["automatic_grouping"] is False
    assert listed["duplicate_summary"]["grouped_opportunities"] == 0
    assert listed["duplicate_summary"]["opportunities_to_review"] == 2  # shown as possible instead
    assert {j["id"]: j["local_match"] for j in listed["jobs"]} == grouped


def test_trends_count_one_opportunity_once(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    trends = student.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert trends["postings"] == 1 and trends["sources_grouped"] == 1 and trends["reposts_merged"] == 1
    monkeypatch.setenv("JOB_AGENT_AUTOMATIC_GROUPING", "0")
    trends = student.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert trends["postings"] == 2 and trends["sources_grouped"] == 0


def test_no_ai_and_no_provider_request_for_duplicates(student, monkeypatch, main_module):
    from services import ai_service

    def refuse(*args, **kwargs):
        raise AssertionError("no AI here")

    monkeypatch.setattr(ai_service, "_get_client", refuse)
    a, b = _possible_pair(student)
    student.get("/discovered-jobs")
    student.get(f"/discovered-jobs/{a}")
    student.get("/duplicates/review")
    student.post("/duplicates/group", json={"job_ids": [a, b]})
    student.get("/duplicates/actions")


def test_dashboard_counts_one_opportunity_once(student, monkeypatch, main_module):
    two_sources(monkeypatch, main_module)
    student.post("/jobs/live-discover-and-save")
    monkeypatch.setenv("JOB_AGENT_AUTOMATIC_GROUPING", "0")
    separate = student.get("/dashboard").json()
    monkeypatch.delenv("JOB_AGENT_AUTOMATIC_GROUPING")
    grouped = student.get("/dashboard").json()
    separate_total = sum(separate["local_match_counts"].values())
    grouped_total = sum(grouped["local_match_counts"].values())
    assert separate_total == 2 and grouped_total == 1
    assert grouped["duplicate_summary"]["opportunities"] == 1
    ids = [job["id"] for job in grouped["top_discovered_jobs"]]
    assert len(ids) == len(set(ids)) and len(ids) <= 1
    # In Applications through one source: the opportunity is not an open job.
    first = student.get("/discovered-jobs").json()["jobs"][0]["duplicates"]["opportunity_id"]
    student.post(f"/discovered-jobs/{first}/apply")
    after = student.get("/dashboard").json()
    assert sum(after["local_match_counts"].values()) == 0 and after["top_discovered_jobs"] == []


def test_the_grouping_cache_recomputes_after_every_change_and_never_answers_differently(student, monkeypatch):
    """The last grouping is reused only for exactly the same inputs."""
    from services.duplicates import grouping

    calls = []
    real = grouping.group_postings

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(grouping, "group_postings", counted)

    def state():
        o = duplicates.current_opportunities()
        return ({k: tuple(v) for k, v in o.result.groups.items()}, dict(o.representative_of),
                {k: sorted(v) for k, v in o.result.possible_links.items()}, o.summary())

    def fresh():
        duplicates.clear_cache()
        return state()

    a, b = _possible_pair(student)
    c = database.save_discovered_job_to_db("Data Analyst", "Example Co", "", "Remote",
                                           "https://board-c.example.com/view/3000003", "Board C", None, "Discovered")
    first = state()
    assert state() == first and len(calls) == 1          # same inputs: reused
    assert student.get("/discovered-jobs").status_code == 200
    assert len(calls) == 1

    def changed(step):
        before = len(calls)
        step()
        now = state()
        # (An API decision computes the new groups itself, for its answer.)
        assert len(calls) > before, "a change must compute the groups again"
        assert now == fresh(), "the cached answer must equal a fresh one"
        return now

    group = student.post("/duplicates/group", json={"job_ids": [a, b]}).json()["action_id"]
    after_group = state()
    assert after_group[0] != first[0] and after_group == fresh()
    def ok(response):
        assert response.status_code == 200, response.text

    changed(lambda: ok(student.post(f"/duplicates/actions/{group}/undo")))
    changed(lambda: ok(student.post("/duplicates/different", json={"job_ids": [a, c]})))
    changed(lambda: ok(student.post("/duplicates/group", json={"job_ids": [a, b]})))
    shown = changed(lambda: ok(student.post("/duplicates/representative", json={"job_id": b})))
    assert b in shown[1].values()
    # A refused request changes nothing, so nothing is computed again.
    before = len(calls)
    assert student.post("/duplicates/representative", json={"job_id": c}).status_code == 409
    assert state() == shown and len(calls) == before
    changed(lambda: database.save_discovered_job_to_db(
        "Data Analyst", "Example Co", "", "Remote", "https://board-d.example.com/view/4000004", "Board D", None,
        "Discovered"))

    # An edit of a posting's text (any write path, here plain SQL) is seen.
    def edit():
        connection = sqlite3.connect("applications.db")
        connection.execute("UPDATE discovered_jobs SET title = 'Data Engineer' WHERE id = ?", (c,))
        connection.commit()
        connection.close()
    edited = changed(edit)
    assert not edited[2].get(c), "the edited posting no longer looks like the others"

    # An application changes which posting is shown (the person's own
    # choice of b is undone first, so the application decides).
    latest = student.get("/duplicates/actions").json()["actions"]
    chosen = next(x["id"] for x in latest if x["kind"] == "representative" and not x["undone_at"])
    changed(lambda: ok(student.post(f"/duplicates/actions/{chosen}/undo")))
    without = state()
    assert a in without[1].values() and b not in without[1].values()  # the lower id, all else equal
    with_application = changed(lambda: student.post(f"/discovered-jobs/{b}/apply"))
    assert b in with_application[1].values() and a not in with_application[1].values()
    # The automatic switch is part of the inputs.
    changed(lambda: monkeypatch.setenv("JOB_AGENT_AUTOMATIC_GROUPING", "0"))
    # Removing a source.
    changed(lambda: database.remove_discovered_job(c))


def test_one_lookup_connection_sees_postings_saved_during_the_run(client):
    """Find & Save shares one read connection for its lookups: a posting
    saved after it was opened (through another connection) is found."""
    job = {"title": "QA Intern", "company": "Example Labs", "location": "Remote",
           "job_url": "https://jobs.example.com/qa/1", "source": "Adzuna",
           "search_details": {"source_record": {"provider": "adzuna", "provider_job_id": "q-1"}}}
    with database.lookup_connection() as lookup:
        assert duplicates.existing_source_posting(job, lookup) is None
        saved = database.save_discovered_job_to_db(job["title"], job["company"], "", job["location"], job["job_url"],
                                                   "Adzuna", None, "Discovered", search_details=job["search_details"])
        assert duplicates.existing_source_posting(job, lookup)["id"] == saved
        without_id = {**job, "search_details": {"source_record": {"provider": "adzuna"}}}
        assert duplicates.existing_source_posting(without_id, lookup)["id"] == saved  # the same link
        assert duplicates.existing_source_posting(without_id, None)["id"] == saved
