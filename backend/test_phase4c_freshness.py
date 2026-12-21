"""
Phase 4C: freshness, availability and salary inside the app - the rules,
the search records, what is stored (and what never is), the upgrade from
Phase 4B, and what the browser receives.

Temporary databases only (conftest.py); synthetic postings; fake
providers; sockets blocked; a fixed clock; no AI.
"""

import json
import socket
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from conftest import create_all_tables
from database import database
from database import freshness as freshness_db
from services import clock
from services import freshness as f
from services import salary
from services.discovery.base import ProviderLimits, SearchQuery
from services.discovery.orchestrator import OBSERVED_IN, RETRY_TIMES, run_discovery, search_signature
from services.discovery.providers.fake import FakeProvider, fake_job
from services.job_preferences import stated_period
from test_candidate_profile import FULL_RESUME
from test_profile_editing import upload

SCHEMA_4B = Path(__file__).parent / "test_data" / "legacy_schemas" / "13_c6ae6de.sql"


def at(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a network connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def now(monkeypatch):
    """Set the app's clock: now("2026-12-01T15:00:00Z")."""
    def set_now(text):
        monkeypatch.setattr(clock, "utc_now", lambda: at(text))
    set_now("2026-12-01T15:00:00Z")
    RETRY_TIMES.clear()
    yield set_now
    RETRY_TIMES.clear()


@pytest.fixture
def student(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


def board(provider_id, jobs, **kwargs):
    return FakeProvider(provider_id, provider_id.replace("_", " ").title(), jobs=jobs, **kwargs)


def use(monkeypatch, main_module, providers, queries=None, page_size=5):
    from services.job_discovery_service import raise_for_failure

    def search(results_per_category=1, plan=None, report=None, keywords=None):
        result = run_discovery(list(providers), queries or [SearchQuery("analyst")], page_size=page_size)
        if report is not None:
            report.update(result.summary())
        raise_for_failure(result)
        return result.jobs
    monkeypatch.setattr(main_module, "search_multiple_internship_categories", search)


def analyst(number, **fields):
    return fake_job(number, title=f"Data Analyst Intern {number}", company=f"Example Analytics {number}", **fields)


# ---------------------------------------------------------------- rules

@pytest.mark.parametrize("text, precision, day", [
    ("2026-11-30T23:30:00-08:00", "datetime", "2026-12-01"),
    ("2026-11-30T10:00:00Z", "datetime", "2026-11-30"),
    ("2026-11-30T10:00:00", "no_time_zone", "2026-11-30"),
    ("2026-11-30", "date", "2026-11-30"),
])
def test_stated_dates_keep_their_precision(text, precision, day):
    stated = f.stated_date(text)
    assert (stated["precision"], stated["date"].isoformat(), stated["text"]) == (precision, day, text)


@pytest.mark.parametrize("text", ["", "next week", "2026-13-01", "30/11/2026", None, "x" * 80])
def test_a_date_that_is_not_a_date_is_unknown(text):
    assert f.stated_date(text) is None


def test_a_date_only_closing_date_passes_once_it_has_ended_everywhere():
    closes = f.stated_date("2026-12-10")
    assert not f.has_passed(closes, at("2026-12-11T11:59:59Z"))
    assert f.has_passed(closes, at("2026-12-11T12:00:00Z"))
    exact = f.stated_date("2026-12-05T17:00:00-05:00")
    assert not f.has_passed(exact, at("2026-12-05T22:00:00Z"))
    assert f.has_passed(exact, at("2026-12-05T22:00:01Z"))


def test_posting_age_uses_utc_calendar_days_and_ignores_future_dates():
    day = f.stated_date("2026-11-01")["date"]
    assert f.age_of(day, at("2026-12-01T23:59:59Z")) == "recent"     # 30 days
    assert f.age_of(day, at("2026-12-02T00:00:00Z")) == "older"      # 31 days
    assert f.age_of(f.stated_date("2026-12-02")["date"], at("2026-12-01T12:00:00Z")) == "recent"  # time zones
    assert f.age_of(f.stated_date("2026-12-03")["date"], at("2026-12-01T12:00:00Z")) == "unknown"
    assert f.age_of(None, at("2026-12-01T12:00:00Z")) == "unknown"


def test_the_card_state_follows_the_policy_order():
    assert f.card_state("closed", "older") == "closed"
    assert f.card_state("possibly_closed", "older") == "possibly_closed"
    assert f.card_state("recently_observed", "older") == "older_posting"
    assert f.card_state("unknown", "older") == "older_posting"
    assert f.card_state("recently_observed", "recent") == "recently_observed"
    assert f.card_state("unknown", "recent") == "unknown"


def test_a_discovery_date_is_never_a_posting_date():
    facts = f.source_facts({"id": 1, "source": "Board A", "search_details": {"source_record": {
        "provider": "board_a", "retrieved_at": "2026-12-01T15:00:00Z"}}}, None)
    result = f.classify(facts, {}, at("2026-12-01T16:00:00Z"))
    assert result["posted"] is None and result["age"] == "unknown"
    assert result["first_seen_at"] == "2026-12-01T15:00:00Z" and result["last_seen_at"] is None
    assert result["availability"] == "unknown"   # a recorded retrieval is not an observation


def test_an_opportunity_is_closed_only_when_every_source_is():
    def fresh(availability, seen=None, evidence_at=None, posted=None, age="unknown"):
        return {"availability": availability, "last_seen_at": seen, "source": "S", "age": age,
                "evidence": {"at": evidence_at} if evidence_at else None,
                "posted": {"date": posted} if posted else None}
    now = at("2026-12-20T12:00:00Z")
    assert f.opportunity([1, 2], {1: fresh("closed", evidence_at="2026-12-01T00:00:00Z"),
                                  2: fresh("recently_observed", seen="2026-12-19T00:00:00Z")}, now)["supported_by"] == 2
    assert f.opportunity([1, 2], {1: fresh("closed"), 2: fresh("unknown")}, now)["availability"] == "unknown"
    both = f.opportunity([1, 2], {1: fresh("closed", evidence_at="2026-12-01T00:00:00Z"),
                                  2: fresh("closed", evidence_at="2026-12-03T00:00:00Z")}, now)
    assert (both["availability"], both["supported_by"]) == ("closed", 2)
    aged = f.opportunity([1, 2], {1: fresh("unknown", posted="2026-10-01", age="older"),
                                  2: fresh("unknown", posted="2026-12-10", age="recent")}, now)
    assert (aged["age"], aged["earliest_posted"]["job_id"]) == ("older", 1)


# ---------------------------------------------------------------- search records

def test_each_search_is_recorded_with_what_happened(now):
    jobs = [analyst(n) for n in range(1, 4)]
    complete = run_discovery([board("board_a", jobs)], [SearchQuery("analyst")], page_size=10)
    (record,) = complete.search_records()
    assert (record["status"], record["exhaustive"], record["received"]) == ("complete", True, 3)
    assert record["searched_at"] == "2026-12-01T15:00:00Z"
    limited = run_discovery([board("board_a", jobs)], [SearchQuery("analyst")], page_size=2)
    assert limited.search_records()[0]["exhaustive"] is False           # more pages exist
    failing = board("board_a", jobs, failures={1: "timeout"})
    records = run_discovery([failing], [SearchQuery("one"), SearchQuery("two")], page_size=10).search_records()
    assert [r["status"] for r in records] == ["failed", "not_tried"]
    assert not any(r["exhaustive"] for r in records)
    cut = board("board_a", jobs, limits=ProviderLimits(max_results_per_run=2))
    assert run_discovery([cut], [SearchQuery("analyst")], page_size=10).search_records()[0]["exhaustive"] is False


def test_a_provider_that_asked_to_wait_records_searches_not_tried(now):
    asks = board("board_a", [analyst(1)])

    def fetch(query, page, page_size, timeout):
        from services.discovery import errors
        raise errors.ProviderFailure("rate_limited", "Board A", retry_after=300)
    asks.fetch = fetch
    run_discovery([asks], [SearchQuery("analyst")], page_size=5)
    again = run_discovery([board("board_a", [analyst(1)])], [SearchQuery("analyst")], page_size=5)
    assert [r["status"] for r in again.search_records()] == ["not_tried"]


def test_signatures_ignore_case_spaces_and_filter_order():
    a = search_signature("board_a", SearchQuery("Data  Analyst", "Baltimore, MD", {"b": "1", "a": "2"}), 5)
    b = search_signature("board_a", SearchQuery("data analyst", "baltimore,  md", {"a": "2", "b": "1"}), 5)
    assert a == b
    assert a != search_signature("board_a", SearchQuery("data analyst", "Baltimore, MD", {"a": "2"}), 5)
    assert a != search_signature("board_a", SearchQuery("data analyst", "Baltimore, MD", {"b": "1", "a": "2"}), 10)


def test_a_posting_found_by_two_searches_names_both(now):
    jobs = [analyst(1)]
    result = run_discovery([board("board_a", jobs)], [SearchQuery("analyst"), SearchQuery("data")], page_size=5)
    assert len(result.jobs) == 1 and len(result.jobs[0][OBSERVED_IN]) == 2


# ---------------------------------------------------------------- the app

def test_find_and_save_records_observations_and_the_browser_never_sees_them(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1, posted="2026-11-20")])])
    first = student.post("/jobs/live-discover-and-save")
    now("2026-12-03T15:00:00Z")
    again = student.post("/jobs/live-discover-and-save")
    for response in (first, again):
        text = response.text
        assert OBSERVED_IN not in text and "search_records" not in text and "board_a|" not in text
    listed = student.get("/discovered-jobs").json()["jobs"]
    assert OBSERVED_IN not in json.dumps(listed) and "board_a|" not in json.dumps(listed)
    fresh = listed[0]["freshness"]
    assert (fresh["first_seen_at"], fresh["last_seen_at"]) == ("2026-12-01T15:00:00Z", "2026-12-03T15:00:00Z")
    assert fresh["posted"] == {"date": "2026-11-20", "precision": "date", "text": "2026-11-20", "source": "Board A",
                               "in_future": False}
    with sqlite3.connect("applications.db") as connection:
        assert connection.execute("SELECT COUNT(*) FROM posting_observations").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM discovery_searches").fetchone()[0] == 2


def test_a_run_that_ends_in_an_error_records_nothing(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1)], failures={1: "unavailable"})])
    assert student.post("/jobs/live-discover-and-save").status_code == 502
    with sqlite3.connect("applications.db") as connection:
        assert connection.execute("SELECT COUNT(*) FROM discovery_searches").fetchone()[0] == 0


def test_a_preview_changes_nothing(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1)])])
    student.post("/jobs/live-discover-and-save")

    def preview(keyword=None, results_per_page=10, where=None, extra_params=None, report=None):
        result = run_discovery([board("board_a", [analyst(1), analyst(2)])], [SearchQuery("analyst")],
                               page_size=10, dedupe=False, mark_search=False)
        report.update(result.summary())
        return result.jobs
    monkeypatch.setattr(main_module, "search_internships", preview)
    with sqlite3.connect("applications.db") as connection:
        before = [connection.execute(f"SELECT * FROM {t}").fetchall()
                  for t in ("discovered_jobs", "discovery_searches", "posting_observations")]
    now("2026-12-20T15:00:00Z")
    response = student.get("/jobs/live-preview")
    assert response.status_code == 200 and OBSERVED_IN not in response.text and "search_records" not in response.text
    with sqlite3.connect("applications.db") as connection:
        after = [connection.execute(f"SELECT * FROM {t}").fetchall()
                 for t in ("discovered_jobs", "discovery_searches", "posting_observations")]
    assert after == before


def test_removing_a_posting_removes_its_observations(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1)])])
    student.post("/jobs/live-discover-and-save")
    job_id = database.get_discovered_jobs_from_db()[0]["id"]
    assert database.remove_discovered_job(job_id)
    assert freshness_db.observation_facts() == {}


def test_salary_of_every_source_is_kept_and_differences_are_named(student, now, monkeypatch, main_module):
    common = {"title": "Pricing Analyst Intern", "company": "Example Retail", "requisition": "R-77"}
    feed = fake_job(1, id="e-1", salary_min=52000, salary_max=61000, currency="USD", period="year", **common)
    other = fake_job(2, id="b-1", salary_min=25, salary_max=25, currency="usd", period="per hour",
                     url="https://board.example.com/view/1", **common)
    use(monkeypatch, main_module, [board("feed_e", [feed], source_type="employer_feed"),
                                   board("board_b", [other], source_type="public_board")])
    student.post("/jobs/live-discover-and-save")
    job_id = next(job["id"] for job in database.get_discovered_jobs_from_db() if job["source"] == "Feed E")
    view = student.get(f"/discovered-jobs/{job_id}").json()["job"]["salary"]
    terms = sorted((s["min"], s["period"], s["currency"]) for s in view["opportunity"]["statements"])
    assert terms == [(25, "hour", "USD"), (52000, "year", "USD")]       # nothing converted
    assert view["opportunity"]["conflict"] == "periods_differ"
    listed = {job["id"]: job for job in student.get("/discovered-jobs").json()["jobs"]}
    assert listed[job_id]["posting_facts"]["salary"]["min"] == 52000     # the Phase 4A gap is closed


def test_currency_and_period_are_never_guessed():
    assert salary.currency_terms("$") == (None, "$")
    assert salary.currency_terms("€") == ("EUR", "€")
    assert salary.currency_terms("cad") == ("CAD", None)
    assert salary.currency_terms("dollars") == (None, None)
    assert [stated_period(v) for v in ("per hour", "Daily", "a week", "monthly", "per annum", "per project", None)] == \
        ["hour", "day", "week", "month", "year", None, None]
    statement = salary.provider_statement({"id": 1, "source": "Adzuna", "search_details": {
        "salary_min": 85000, "salary_max": 95000}})
    assert (statement["currency"], statement["period"]) == (None, None)


# ---------------------------------------------------------------- upgrade from Phase 4B

def test_a_phase_4b_database_upgrades_without_invented_observations(tmp_path, monkeypatch, main_module, now):
    monkeypatch.chdir(tmp_path)
    connection = sqlite3.connect("applications.db")
    connection.executescript(SCHEMA_4B.read_text())
    record = {"provider": "board_a", "kind": "test", "provider_job_id": "j1", "posted_at": "2026-09-28T00:00:00Z",
              "retrieved_at": "2026-10-01T12:00:00Z"}
    connection.execute("INSERT INTO discovered_jobs (title, company, description, location, job_url, source, "
                       "search_details) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       ("Data Analyst Intern", "Example Analytics", "SQL and Python every day.", "Baltimore, MD",
                        "https://jobs.example.com/j1", "Board A",
                        json.dumps({"keyword": "analyst", "source_record": record})))
    connection.execute("INSERT INTO applications (title, company, description, status, discovered_job_id) "
                       "VALUES ('Data Analyst Intern', 'Example Analytics', 'SQL.', 'Saved', 1)")
    connection.commit()
    connection.close()
    database.migrate_discovered_job_identity()   # as Phase 4B's own start-up left the row
    connection = sqlite3.connect("applications.db")
    before = connection.execute("SELECT * FROM discovered_jobs").fetchall()
    connection.close()
    for _ in range(3):
        create_all_tables()     # idempotent
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT * FROM discovered_jobs").fetchall() == before
    assert connection.execute("SELECT COUNT(*) FROM posting_observations").fetchone()[0] == 0
    assert connection.execute("SELECT COUNT(*) FROM discovery_searches").fetchone()[0] == 0
    assert connection.execute("SELECT status FROM applications").fetchone() == ("Saved",)
    connection.close()
    (job,) = database.get_discovered_jobs_from_db()
    fresh, _ = f.freshness_for([job], now=at("2026-12-01T12:00:00Z"))
    assert fresh[job["id"]]["first_seen_at"] == "2026-10-01T12:00:00Z"   # its own record
    assert fresh[job["id"]]["last_seen_at"] is None                      # never invented
    assert fresh[job["id"]]["availability"] == "unknown"
