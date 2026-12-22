"""
Phase 4D: source facts, hiding and restoring sources, the compact list -
the rules, what is stored, the upgrade from Phase 4C.1, concurrency and
restarts, and negative tests: each forbidden behaviour is put into the
app on purpose and the frozen evaluation matrix must catch it.

Temporary databases only (conftest.py); synthetic postings; fake
providers; sockets blocked; a fixed clock; no AI.
"""

import json
import os
import socket
import sqlite3
import subprocess
import sys
import textwrap
import threading
from datetime import datetime
from pathlib import Path

import pytest

from conftest import create_all_tables
from database import database
from database import source_settings as sources_db
from services import clock
from services import compact_list
from services import source_reliability as reliability
from services.discovery.base import SearchQuery
from services.discovery.orchestrator import RETRY_TIMES, run_discovery
from services.discovery.providers.fake import FakeProvider, fake_job
from test_candidate_profile import FULL_RESUME
from test_profile_editing import upload

BACKEND = Path(__file__).parent
SCHEMA_4C1 = BACKEND / "test_data" / "legacy_schemas" / "14_c3bc26c.sql"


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


def use(monkeypatch, main_module, providers, queries=None):
    from services.job_discovery_service import raise_for_failure

    def search(results_per_category=1, plan=None, report=None, keywords=None):
        result = run_discovery(list(providers), queries or [SearchQuery("analyst")], page_size=5)
        if report is not None:
            report.update(result.summary())
        raise_for_failure(result)
        return result.jobs
    monkeypatch.setattr(main_module, "search_multiple_internship_categories", search)


def analyst(number, **fields):
    return fake_job(number, title=f"Data Analyst Intern {number}", company=f"Example Analytics {number}", **fields)


def find_and_save(client):
    return client.post("/jobs/live-discover-and-save")


def source(client, key):
    body = client.get("/sources").json()
    return next(entry for entry in body["sources"] if entry["key"] == key)


def tables(path="applications.db"):
    connection = sqlite3.connect(path)
    try:
        names = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {name: connection.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall() for name in names}
    finally:
        connection.close()


# ---------------------------------------------------------------- links: structure only

@pytest.mark.parametrize("value, kind", [
    ("https://jobs.example.com/1", "valid"),
    ("http://jobs.example.com/1", "valid"),
    ("javascript:alert(1)", "unsafe"),
    ("data:text/html,hello", "unsafe"),
    ("https://user:secret@jobs.example.com/1", "unsafe"),
    ("jobs.example.com/1", "invalid"),
    ("https://", "invalid"),
    ("", None),
    (None, None),
])
def test_a_link_is_judged_by_its_form_and_never_called_broken(value, kind):
    assert reliability.link_kind(value) == kind
    detail = reliability.link_detail(kind, value)
    assert "broken" not in detail.lower()
    assert "secret" not in detail and "alert" not in detail     # a link is never repeated


# ---------------------------------------------------------------- counting

def test_a_posting_found_again_is_not_a_new_posting(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1), analyst(2)])])
    assert find_and_save(student).status_code == 200
    now("2026-12-02T15:00:00Z")
    assert find_and_save(student).status_code == 200
    facts = source(student, "board_a")
    assert facts["postings"]["saved"] == 2
    assert facts["postings"]["opportunities"] == 2
    assert facts["searches"]["runs"] == {"recorded": 2, "complete": 2, "partial": 0, "failed": 0,
                                         "rate_limited": 0, "outcome_not_recorded": 0}
    assert facts["searches"]["results"]["received"] == 4                     # results, not postings
    assert facts["searches"]["last_observed_posting"] == "2026-12-02T15:00:00Z"
    assert "score" not in json.dumps(facts) and "%" not in json.dumps(facts)


def test_unknown_stays_unknown_for_a_source_without_runs(student, now):
    response = student.post("/discovered-jobs", json={
        "title": "Data Analyst Intern", "company": "Example Analytics", "location": "Baltimore, MD",
        "description": "SQL and Python every day, with a mentor.", "job_url": "https://jobs.example.com/manual/1"})
    assert response.status_code in (200, 201)
    facts = source(student, "manual")
    assert facts["type"] == "manual"
    assert facts["searches"]["requests"]["sent"] is None
    assert facts["searches"]["results"] == {"received": None, "unusable": None, "without_link": None}
    assert facts["searches"]["last_successful_search"] is None
    assert facts["postings"]["links"]["confirmed_broken"] == 0
    assert facts["postings"]["links"]["not_checked"] == 1


def test_a_run_that_ends_in_an_error_is_a_failed_run_without_searches_or_observations(student, now, monkeypatch,
                                                                                    main_module):
    from services.discovery import errors
    use(monkeypatch, main_module, [board("board_a", [analyst(1)], failures={1: errors.UNAVAILABLE})])
    assert find_and_save(student).status_code == 502
    facts = source(student, "board_a")
    assert facts["searches"]["runs"]["failed"] == 1
    assert facts["searches"]["last_failure"] == {"at": "2026-12-01T15:00:00Z", "kind": "unavailable"}
    connection = sqlite3.connect("applications.db")
    assert connection.execute("SELECT COUNT(*) FROM discovery_searches").fetchone()[0] == 0   # Phase 4C unchanged
    assert connection.execute("SELECT COUNT(*) FROM posting_observations").fetchone()[0] == 0
    assert connection.execute("SELECT ended_in_error FROM provider_runs").fetchall() == [(1,)]
    connection.close()


def test_a_provider_run_record_holds_no_text_from_the_provider(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1, url="javascript:alert(1)"), analyst(2)])])
    assert find_and_save(student).status_code == 200
    (row,) = sources_db.provider_runs()
    assert row["without_link"] == 1
    assert set(row) == {"id", "started_at", "recorded_at", "provider", "provider_name", "status", "failure",
                        "ended_in_error", "requests", "received", "usable", "unusable", "without_link",
                        "searches_planned", "searches_complete", "searches_failed", "searches_not_tried"}
    assert "javascript" not in json.dumps(row)


def test_reading_sources_and_evidence_contacts_no_provider(student, now, monkeypatch, main_module):
    use(monkeypatch, main_module, [board("board_a", [analyst(1)])])
    assert find_and_save(student).status_code == 200

    def refuse(*args, **kwargs):
        raise AssertionError("a provider was contacted")
    monkeypatch.setattr(main_module, "search_multiple_internship_categories", refuse)
    import services.discovery.orchestrator as orchestrator
    monkeypatch.setattr(orchestrator, "_run_provider", refuse)
    assert student.get("/sources").status_code == 200
    evidence = student.get("/sources/board_a/evidence", params={"fact": "links.not_checked"}).json()
    assert evidence["total"] == 1
    assert "http" not in json.dumps(evidence["items"])        # described, never offered as a link
    assert student.get("/sources/board_a/evidence", params={"fact": "score"}).status_code == 400
    assert student.get("/sources/nowhere/evidence", params={"fact": "links.valid"}).status_code == 404


# ---------------------------------------------------------------- hiding

def two_sources(student, monkeypatch, main_module):
    use(monkeypatch, main_module, [
        board("board_a", [analyst(1, url="https://jobs.example.com/board_a/1", requisition="REQ-1"),
                          analyst(2, url="https://jobs.example.com/board_a/2")]),
        board("board_b", [analyst(1, id="fake-b9", url="https://jobs.example.com/board_b/9", requisition="REQ-1")]),
    ])
    assert find_and_save(student).status_code == 200


def test_hiding_changes_only_the_setting_and_restoring_brings_everything_back(student, now, monkeypatch,
                                                                            main_module):
    two_sources(student, monkeypatch, main_module)
    before = tables()
    full_before = student.get("/discovered-jobs").json()
    effect = source(student, "board_a")["hide_effect"]
    assert effect["postings"] == 2
    response = student.post("/sources/board_a/hide")
    assert response.status_code == 200 and response.json()["changed"] is True
    assert student.post("/sources/board_a/hide").json()["changed"] is False      # repeated: no change
    after = tables()
    assert {name: rows for name, rows in after.items() if name != "source_settings"} == \
           {name: rows for name, rows in before.items() if name != "source_settings"}
    student.post("/sources/board_a/restore")
    assert student.get("/discovered-jobs").json()["jobs"] == full_before["jobs"]


def test_a_hidden_source_leaves_nothing_on_the_cards(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    for view in ("", "?view=compact"):
        body = student.get(f"/discovered-jobs{view}")
        assert "Board A" not in body.text and "board_a" not in body.text
        assert body.json()["visibility"]["hidden_postings"] == 2
    dashboard = student.get("/dashboard")
    assert "Board A" not in dashboard.text and "board_a" not in dashboard.text
    (row,) = student.get("/discovered-jobs").json()["jobs"]
    assert row["duplicates"]["sources"] == 1
    details = student.get(f"/discovered-jobs/{row['id']}").json()["job"]
    assert details["duplicates"]["hidden_sources"] == 1           # how many, never which
    assert "Board A" not in json.dumps(details["duplicates"]) and "board_a" not in json.dumps(details)


def test_ranks_do_not_move_when_a_source_is_hidden(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    ranks = {row["id"]: row["local_match"]["rank"] for row in student.get("/discovered-jobs").json()["jobs"]}
    student.post("/sources/board_a/hide")
    shown = {row["id"]: row["local_match"]["rank"] for row in student.get("/discovered-jobs").json()["jobs"]}
    assert shown and all(ranks[job_id] == rank for job_id, rank in shown.items())


def test_applications_stay_whole_when_their_source_is_hidden(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    job_id = next(row["id"] for row in student.get("/discovered-jobs").json()["jobs"]
                  if row["source"] == "Board A" and row["title"].endswith("2"))
    assert student.post(f"/discovered-jobs/{job_id}/apply").status_code == 200
    before = student.get("/applications").json()
    student.post("/sources/board_a/hide")
    assert student.get("/applications").json() == before
    assert student.get(f"/discovered-jobs/{job_id}").status_code == 200


def test_every_source_hidden_says_so_and_restore_all_brings_them_back(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    student.post("/sources/board_b/hide")
    body = student.get("/discovered-jobs?view=compact").json()
    assert body["jobs"] == [] and body["visibility"]["all_hidden"] is True
    assert student.get("/sources").json()["all_hidden"] is True
    assert student.post("/sources/restore-all").json()["restored"] == 2
    assert len(student.get("/discovered-jobs").json()["jobs"]) == 3


def test_a_new_posting_of_a_hidden_source_is_saved_and_counted_in_the_run_summary(student, now, monkeypatch,
                                                                                 main_module):
    two_sources(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    use(monkeypatch, main_module, [board("board_a", [analyst(3)])])
    response = find_and_save(student).json()
    assert response["run_summary"]["hidden"] == {"saved_postings": 1}


def test_an_unknown_source_cannot_be_hidden(student, now):
    assert student.post("/sources/board_z/hide").status_code == 404
    assert student.get("/discovered-jobs?view=everything").status_code == 400


def test_concurrent_hides_and_restores_leave_one_consistent_setting(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    errors = []

    def flip(hidden):
        try:
            for _ in range(20):
                sources_db.set_hidden("board_a", hidden)
                sources_db.set_hidden("board_b", not hidden)
        except Exception as error:           # noqa: BLE001 - collected and asserted below
            errors.append(error)
    threads = [threading.Thread(target=flip, args=(index % 2 == 0,)) for index in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    connection = sqlite3.connect("applications.db")
    rows = connection.execute("SELECT source_key, hidden FROM source_settings ORDER BY source_key").fetchall()
    connection.close()
    assert [key for key, _ in rows] == ["board_a", "board_b"]          # one row each, never two
    sources_db.restore_all()
    assert sources_db.hidden_sources() == set()


def test_a_hidden_source_stays_hidden_after_a_restart(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    student.post("/sources/board_a/hide")
    for _ in range(3):
        create_all_tables()
    assert sources_db.hidden_sources() == {"board_a"}
    assert source(student, "board_a")["hidden"] is True


# ---------------------------------------------------------------- the upgrade from Phase 4C.1

def test_a_phase_4c1_database_upgrades_and_keeps_every_row(tmp_path, monkeypatch, main_module, now):
    monkeypatch.chdir(tmp_path)
    connection = sqlite3.connect("applications.db")
    connection.executescript(SCHEMA_4C1.read_text())
    record = {"provider": "board_a", "kind": "test", "provider_job_id": "j1", "posted_at": "2026-11-28T00:00:00Z",
              "retrieved_at": "2026-11-29T12:00:00Z"}
    connection.execute("INSERT INTO discovered_jobs (title, company, description, location, job_url, source, "
                       "search_details, provider) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       ("Data Analyst Intern", "Example Analytics", "SQL and Python every day.", "Baltimore, MD",
                        "https://jobs.example.com/j1", "Board A",
                        json.dumps({"keyword": "analyst", "source_record": record}), "board_a"))
    connection.execute("INSERT INTO discovery_searches (searched_at, provider, signature, status, exhaustive, "
                       "received, page_size) VALUES ('2026-11-29T12:00:00Z', 'board_a', 'sig', 'complete', 1, 1, 5)")
    connection.execute("INSERT INTO applications (title, company, description, status, discovered_job_id) "
                       "VALUES ('Data Analyst Intern', 'Example Analytics', 'SQL.', 'Saved', 1)")
    connection.commit()
    connection.close()
    database.migrate_discovered_job_identity()   # as Phase 4B's own start-up leaves the row
    before = tables()
    for _ in range(3):
        create_all_tables()      # idempotent, additive
    after = tables()
    assert {name: rows for name, rows in after.items() if name in before} == before
    assert after["source_settings"] == [] and after["provider_runs"] == []
    (job,) = database.get_discovered_jobs_from_db()
    from services.duplicates.service import current_opportunities
    view = reliability.sources_view([job], current_opportunities([job]), set())
    (facts,) = view["sources"]
    assert facts["searches"]["runs"]["outcome_not_recorded"] == 1          # known only from its search records
    assert facts["searches"]["requests"]["sent"] is None


# ---------------------------------------------------------------- the compact list

def test_the_compact_list_is_the_full_lists_cards_with_fewer_fields(student, now, monkeypatch, main_module):
    two_sources(student, monkeypatch, main_module)
    full = student.get("/discovered-jobs").json()
    compact = student.get("/discovered-jobs?view=compact").json()
    assert full["list_contract"] == "full-1" and compact["list_contract"] == "compact-1"
    cards = [row for row in full["jobs"] if row["duplicates"]["representative"]]
    assert [row["id"] for row in compact["jobs"]] == [row["id"] for row in cards]
    for small, whole in zip(compact["jobs"], cards):
        assert small == compact_list.compact_row(whole)
        for key, value in small.items():
            assert_subset(value, whole[key], key)
    assert compact["duplicate_summary"] == full["duplicate_summary"]


def assert_subset(small, whole, path):
    if isinstance(small, dict):
        assert isinstance(whole, dict), path
        for key, value in small.items():
            assert key in whole, f"{path}.{key}"
            assert_subset(value, whole[key], f"{path}.{key}")
    else:
        assert small == whole, path


# ---------------------------------------------------------------- negative tests: the matrix catches each

MUTATIONS = {
    # Postings found again counted as new saved postings.
    "found_again_counted_as_new": """
        from services import source_reliability as r
        import sqlite3
        original = r.Facts.posting_counts
        def mutated(self, key):
            out = original(self, key)
            connection = sqlite3.connect("applications.db")
            ids = self.postings_of(key)
            if ids:
                out["saved"] = connection.execute(
                    "SELECT COUNT(*) FROM posting_observations WHERE discovered_job_id IN (%s)"
                    % ",".join("?" * len(ids)), ids).fetchone()[0] or out["saved"]
            connection.close()
            return out
        r.Facts.posting_counts = mutated
    """,
    # A link that is missing called broken.
    "missing_link_called_broken": """
        from services import source_reliability as r
        original = r.Facts.posting_counts
        def mutated(self, key):
            out = original(self, key)
            out["links"]["confirmed_broken"] = out["links"]["missing"]
            return out
        r.Facts.posting_counts = mutated
    """,
    # Hiding deletes the source's saved postings.
    "hiding_deletes": """
        from database import source_settings as s
        from database.database import get_connection
        original = s.set_hidden
        def mutated(key, hidden):
            changed = original(key, hidden)
            if hidden:
                connection = get_connection()
                connection.execute("DELETE FROM discovered_jobs WHERE provider = ? AND id NOT IN "
                                   "(SELECT discovered_job_id FROM applications WHERE discovered_job_id IS NOT NULL)",
                                   (key,))
                connection.commit()
                connection.close()
            return changed
        s.set_hidden = mutated
    """,
    # A hidden source's postings still shown.
    "hidden_source_leaks": """
        from services import source_visibility as v
        v.Visibility.visible = lambda self, job_id: True
    """,
    # Applications of a hidden source hidden too.
    "applications_hidden": """
        import main
        from database import source_settings as s
        from services.source_visibility import source_key_of
        original = main.get_applications_from_db
        def mutated():
            hidden = s.hidden_sources()
            rows = {j["id"]: j for j in main.get_discovered_jobs_from_db()}
            return [a for a in original() if not (a.get("discovered_job_id") in rows and
                    source_key_of(rows[a["discovered_job_id"]]) in hidden)]
        main.get_applications_from_db = mutated
    """,
    # Unknown shown as zero.
    "unknown_as_zero": """
        from services import source_reliability as r
        original = r._empty_searches
        def mutated():
            out = original()
            out["requests"]["sent"] = 0
            out["results"] = {"received": 0, "unusable": 0, "without_link": 0}
            return out
        r._empty_searches = mutated
    """,
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_the_frozen_matrix_catches_a_forbidden_behaviour(name, tmp_path):
    script = textwrap.dedent(f"""
        import json, sys
        sys.path.insert(0, {str(BACKEND)!r})
        from evaluation import phase4d_reliability as runner
        from evaluation.phase4c_freshness import App
        original_load = runner.load_app
        def load(workdir):
            app = original_load(workdir)
{textwrap.indent(textwrap.dedent(MUTATIONS[name]), " " * 12)}
            return app
        runner.load_app = load
        report = runner.evaluate()
        print(json.dumps({{"failed": [o["id"] for o in report["results"] if o["problems"]],
                          "acceptance": report["acceptance"]}}))
    """)
    environment = {key: value for key, value in os.environ.items() if not key.startswith("OPENAI")}
    environment.update(JOB_AGENT_TESTING="1", PYTHONPATH=str(BACKEND))
    done = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=environment, capture_output=True,
                          text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    outcome = json.loads(done.stdout.strip().splitlines()[-1])
    assert outcome["failed"], f"the matrix did not catch {name}"


# ---------------------------------------------------------------- the frontend's fixture

FIXTURE_PATH = BACKEND.parent / "frontend" / "src" / "testing" / "fixtures" / "phase4d_lists.json"


def test_frontend_fixture_is_this_backends_real_lists(student, now, monkeypatch, main_module):
    """The full and compact lists and /sources the frontend tests read, from this backend."""
    from services import job_analysis
    monkeypatch.setattr(job_analysis, "now_utc", lambda: "2026-12-02T15:00:00+00:00")   # a Phase 3 wall-clock field
    two_sources(student, monkeypatch, main_module)
    use(monkeypatch, main_module, [board("employer_feed", [
        analyst(4, url="https://jobs.example.com/feed/4", posted="2026-10-01", closes="2026-11-15"),
        analyst(5, url="https://jobs.example.com/feed/5", description="Short."),
    ])])
    now("2026-12-02T15:00:00Z")
    assert find_and_save(student).status_code == 200
    built = {
        "note": "Generated by backend/test_phase4d_sources.py (UPDATE_FIXTURES=1 to regenerate).",
        "full": student.get("/discovered-jobs").json(),
        "compact": student.get("/discovered-jobs?view=compact").json(),
        "sources": student.get("/sources").json(),
    }
    student.post("/sources/board_a/hide")
    built["compact_hidden"] = student.get("/discovered-jobs?view=compact").json()
    built["sources_hidden"] = student.get("/sources").json()
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "The lists changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
