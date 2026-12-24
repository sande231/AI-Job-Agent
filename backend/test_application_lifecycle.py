"""
Regression tests for the application lifecycle (Phase 1, Step 5).

Covers:
- "Move to Applications" saves (status Saved, no applied date)
- the explicit "Mark as Applied" action and date corrections
- duplicate prevention (route checks + database unique index)
- allowed status transitions
- dashboard statistics (Saved/Preparing never count as submitted)
- Gmail processing and interview reminders ignore unsubmitted jobs
- persistence across a real restart, older databases, and the
  read-only review of historical statuses

Safety:
- Each test uses a brand-new SQLite database in a temp folder.
- OpenAI, Adzuna and Gmail are blocked (conftest.py). Gmail emails
  are fakes passed in directly; no email is sent.
- Nothing here submits an application anywhere.
"""

import json
import os
import sqlite3
import subprocess
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from database import database
from services import scheduler_service
from services.application_lifecycle import (
    application_statistics,
    email_status_change,
    review_application,
    review_applications,
)
from services.email_service import build_application_report


BACKEND_DIR = Path(__file__).resolve().parent

# Phase 4D.2.3: a fixed clock. TODAY, YESTERDAY and TOMORROW were taken from the real date when this module was
# imported, and the app read the real date again during each test, so a run that crossed midnight compared dates a
# day apart (the "today"/"future date" checks failed). The app's date (main.py and the lifecycle rules) now comes
# from this one fixed day in every test here; the assertions are unchanged. The fixed day is deliberately not the
# real one, so these tests can no longer depend on when they run.
FIXED_TODAY = date(2026, 12, 15)
TODAY = FIXED_TODAY.strftime("%Y-%m-%d")
YESTERDAY = (FIXED_TODAY - timedelta(days=1)).strftime("%Y-%m-%d")
TOMORROW = (FIXED_TODAY + timedelta(days=1)).strftime("%Y-%m-%d")


class _FixedDate(date):
    @classmethod
    def today(cls):
        return FIXED_TODAY


class _FixedDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime.combine(FIXED_TODAY, time(12, 0), tzinfo=tz)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    """The fixed day for the app's date checks (main.py is imported first by the module-scoped fixture)."""
    import services.application_lifecycle as lifecycle

    monkeypatch.setattr(lifecycle, "date", _FixedDate)
    monkeypatch.setattr(lifecycle, "datetime", _FixedDateTime)
    if "main" in sys.modules:
        monkeypatch.setattr(sys.modules["main"], "date", _FixedDate)


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------

def add_discovered_job(**changes):
    values = {
        "title": "Backend Intern",
        "company": "Example Tech",
        "description": "Python, FastAPI and SQL.",
        "location": "Remote",
        "job_url": "https://boards.greenhouse.io/example/jobs/1",
        "source": "Adzuna",
        "match_score": 82,
        "status": "Discovered",
        "score_breakdown": {
            "technical_skills": 35, "experience_projects": 20,
            "education": 12, "role_relevance": 10,
            "preferred_qualifications": 5,
        },
        "matching_skills": ["Python"],
        "missing_skills": [],
        "strengths": ["Python projects"],
        "gaps": [],
        "recommendation": "Apply",
        "explanation": "Good Python match.",
    }
    values.update(changes)
    return database.save_discovered_job_to_db(**values)


def add_application(status="Applied", **changes):
    values = {
        "title": "Data Intern",
        "company": "Other Co",
        "description": "SQL",
        "status": status,
    }
    values.update(changes)
    return database.save_application_to_db(**values)


def move(client, job_id):
    return client.post(f"/discovered-jobs/{job_id}/apply")


def application(application_id):
    return database.get_application_by_id(application_id)


def raw_rows(table):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row) for row in
            connection.execute(f"SELECT * FROM {table} ORDER BY id")
        ]
    finally:
        connection.close()


def set_status_raw(application_id, status):
    """Write a status directly, e.g. an old value no longer allowed."""
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(
        "UPDATE applications SET status = ? WHERE id = ?",
        (status, application_id),
    )
    connection.commit()
    connection.close()


# ---------------------------------------------------------
# Move to Applications = Saved
# ---------------------------------------------------------

def test_move_saves_the_job_without_applying(client):
    job_id = add_discovered_job()

    response = move(client, job_id)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "Saved"
    assert body["date_applied"] is None
    assert "Mark as Applied" in body["message"]

    saved = application(body["application_id"])
    job = database.get_discovered_job_by_id(job_id)

    assert saved["status"] == "Saved"
    assert saved["date_applied"] is None
    assert saved["job_url"] == job["job_url"]
    assert saved["description"] == job["description"]
    assert saved["match_score"] == 82
    assert saved["discovered_job_id"] == job_id
    assert job["status"] == "Saved"


def test_moved_job_keeps_its_complete_analysis(client):
    job_id = add_discovered_job()
    application_id = move(client, job_id).json()["application_id"]

    analysis = client.get(f"/applications/{application_id}/analysis").json()

    assert analysis["discovered_job_id"] == job_id
    assert analysis["job"]["analysis_status"] == "complete"
    assert analysis["job"]["explanation"] == "Good Python match."


def test_moved_job_leaves_the_discover_list_but_not_the_database(client):
    job_id = add_discovered_job()
    move(client, job_id)

    jobs = client.get("/discovered-jobs").json()["jobs"]

    assert [job["id"] for job in jobs] == [job_id]
    assert jobs[0]["status"] == "Saved"


def test_moving_twice_is_409_and_creates_one_application(client):
    job_id = add_discovered_job()

    assert move(client, job_id).status_code == 200
    second = move(client, job_id)

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "job_already_moved"
    assert len(raw_rows("applications")) == 1


def test_moving_a_job_already_tracked_manually_is_409(client):
    existing_id = add_application(
        status="Saved",
        title="Backend Intern",
        company="Example Tech",
        job_url="https://boards.greenhouse.io/example/jobs/1",
    )
    job_id = add_discovered_job()

    response = move(client, job_id)

    assert response.status_code == 409
    assert f"#{existing_id}" in response.json()["error"]["message"]
    assert len(raw_rows("applications")) == 1


def test_moving_same_title_company_location_is_409(client):
    add_application(
        status="Applied", title="backend intern ",
        company="EXAMPLE TECH", location="remote",
    )
    job_id = add_discovered_job(job_url=None)

    assert move(client, job_id).status_code == 409


def test_job_moved_by_an_older_version_is_409(client):
    job_id = add_discovered_job(status="Applied")

    assert move(client, job_id).status_code == 409
    assert raw_rows("applications") == []


def test_database_refuses_a_second_application_for_one_job(client):
    job_id = add_discovered_job()
    add_application(status="Saved", discovered_job_id=job_id)

    with pytest.raises(sqlite3.IntegrityError):
        add_application(status="Saved", discovered_job_id=job_id)

    # Manual applications (no link) are not limited.
    add_application(status="Saved")
    add_application(status="Saved")


def test_simultaneous_move_is_still_one_application(
    client, main_module, monkeypatch
):
    """Two requests at once: both pass the checks, the index wins."""
    job_id = add_discovered_job()
    move(client, job_id)
    database.update_discovered_job_status(job_id, "Discovered")
    monkeypatch.setattr(main_module, "find_application_for_job", lambda job: None)

    response = move(client, job_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "job_already_moved"
    assert len(raw_rows("applications")) == 1


# ---------------------------------------------------------
# Mark as Applied (explicit user action)
# ---------------------------------------------------------

def test_mark_as_applied_records_the_chosen_date(client):
    application_id = move(client, add_discovered_job()).json()["application_id"]

    response = client.post(
        f"/applications/{application_id}/mark-applied",
        json={"date_applied": YESTERDAY},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Applied"
    assert response.json()["previous_status"] == "Saved"
    assert "Nothing was submitted" in response.json()["message"]
    assert application(application_id)["status"] == "Applied"
    assert application(application_id)["date_applied"] == YESTERDAY


@pytest.mark.parametrize("body", [None, {}, {"date_applied": ""}])
def test_mark_as_applied_defaults_to_today(client, body):
    application_id = add_application(status="Saved")

    kwargs = {} if body is None else {"json": body}
    response = client.post(
        f"/applications/{application_id}/mark-applied", **kwargs
    )

    assert response.status_code == 200
    assert application(application_id)["date_applied"] == TODAY


def test_preparing_can_be_marked_as_applied(client):
    application_id = add_application(status="Preparing")

    response = client.post(f"/applications/{application_id}/mark-applied")

    assert response.status_code == 200
    assert application(application_id)["status"] == "Applied"


def test_marking_twice_is_409_and_keeps_the_first_date(client):
    application_id = add_application(status="Saved")
    url = f"/applications/{application_id}/mark-applied"

    client.post(url, json={"date_applied": YESTERDAY})
    second = client.post(url, json={"date_applied": TODAY})

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "already_applied"
    assert application(application_id)["date_applied"] == YESTERDAY


@pytest.mark.parametrize("status", [
    "Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn",
])
def test_only_unsubmitted_jobs_can_be_marked_as_applied(client, status):
    application_id = add_application(status=status, date_applied="2026-01-02")
    before = application(application_id)

    response = client.post(f"/applications/{application_id}/mark-applied")

    assert response.status_code == 409
    assert application(application_id) == before


def test_mark_applied_update_is_conditional(client):
    application_id = add_application(status="Saved")

    assert database.mark_application_applied(application_id, YESTERDAY) == 1
    assert database.mark_application_applied(application_id, TODAY) == 0
    assert application(application_id)["date_applied"] == YESTERDAY


@pytest.mark.parametrize("bad_date", [
    TOMORROW, "15/12/2026", "2026-13-01", "yesterday", "1999-01-01",
])
def test_invalid_applied_dates_are_422_and_change_nothing(client, bad_date):
    application_id = add_application(status="Saved")

    response = client.post(
        f"/applications/{application_id}/mark-applied",
        json={"date_applied": bad_date},
    )

    assert response.status_code == 422
    assert application(application_id)["status"] == "Saved"
    assert application(application_id)["date_applied"] is None


def test_mark_applied_on_unknown_application_is_404(client):
    response = client.post("/applications/999/mark-applied")

    assert response.status_code == 404


def test_mark_applied_never_contacts_an_employer(client, main_module, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("tried to use an apply adapter")

    monkeypatch.setattr(main_module, "get_adapter_for_url", forbidden)
    application_id = move(client, add_discovered_job()).json()["application_id"]

    client.post(f"/applications/{application_id}/mark-applied")

    saved = application(application_id)
    assert saved["applied_via"] == "manual"
    assert saved["submission_status"] is None


# ---------------------------------------------------------
# Correcting the application date
# ---------------------------------------------------------

def test_applied_date_can_be_corrected(client):
    application_id = add_application(status="Interview", date_applied=TODAY)

    response = client.put(
        f"/applications/{application_id}/applied-date",
        json={"date_applied": "2026-01-15"},
    )

    assert response.status_code == 200
    assert response.json()["previous_date_applied"] == TODAY
    assert application(application_id)["date_applied"] == "2026-01-15"
    assert application(application_id)["status"] == "Interview"


def test_missing_applied_date_can_be_added(client):
    application_id = add_application(status="Applied")

    client.put(
        f"/applications/{application_id}/applied-date",
        json={"date_applied": YESTERDAY},
    )

    assert application(application_id)["date_applied"] == YESTERDAY


def test_date_of_an_unsubmitted_job_cannot_be_set(client):
    application_id = add_application(status="Saved")

    response = client.put(
        f"/applications/{application_id}/applied-date",
        json={"date_applied": YESTERDAY},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "not_applied_yet"
    assert application(application_id)["date_applied"] is None


def test_corrected_date_cannot_be_in_the_future(client):
    application_id = add_application(status="Applied", date_applied=TODAY)

    response = client.put(
        f"/applications/{application_id}/applied-date",
        json={"date_applied": TOMORROW},
    )

    assert response.status_code == 422
    assert application(application_id)["date_applied"] == TODAY


# ---------------------------------------------------------
# Status transitions
# ---------------------------------------------------------

def change_status(client, application_id, status):
    return client.put(
        f"/applications/{application_id}/status", json={"status": status}
    )


@pytest.mark.parametrize("current", ["Saved", "Preparing"])
@pytest.mark.parametrize("target", [
    "Applied", "Assessment", "Interview", "Offer", "Rejected",
])
def test_unsubmitted_jobs_need_mark_as_applied_first(client, current, target):
    application_id = add_application(status=current)

    response = change_status(client, application_id, target)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "mark_as_applied_first"
    assert application(application_id)["status"] == current


@pytest.mark.parametrize("current, target", [
    ("Saved", "Preparing"),
    ("Preparing", "Saved"),
    ("Saved", "Withdrawn"),
    ("Applied", "Assessment"),
    ("Assessment", "Interview"),
    ("Interview", "Offer"),
    ("Interview", "Rejected"),
    ("Applied", "Withdrawn"),
    ("Rejected", "Interview"),  # the user may correct a mistake
])
def test_allowed_status_changes(client, current, target):
    application_id = add_application(status=current)

    response = change_status(client, application_id, target)

    assert response.status_code == 200
    assert response.json()["previous_status"] == current
    assert application(application_id)["status"] == target


def test_back_to_saved_clears_the_applied_date_visibly(client):
    application_id = add_application(status="Applied", date_applied=YESTERDAY)

    response = change_status(client, application_id, "Saved")

    assert response.json()["cleared_date_applied"] == YESTERDAY
    assert application(application_id)["date_applied"] is None


def test_withdrawing_keeps_the_applied_date(client):
    application_id = add_application(status="Applied", date_applied=YESTERDAY)

    change_status(client, application_id, "Withdrawn")

    assert application(application_id)["date_applied"] == YESTERDAY


def test_setting_the_same_status_again_changes_nothing(client):
    application_id = add_application(status="Applied", date_applied=YESTERDAY)

    response = change_status(client, application_id, "Applied")

    assert response.status_code == 200
    assert response.json()["unchanged"] is True
    assert application(application_id)["date_applied"] == YESTERDAY


@pytest.mark.parametrize("status", [
    "Saved", "Preparing", "Applied", "Assessment",
    "Interview", "Offer", "Rejected", "Withdrawn",
])
def test_all_eight_statuses_are_accepted(client, status):
    response = client.post("/applications", json={
        "title": "Intern", "company": "Co", "description": "x",
        "status": status,
    })

    assert response.status_code == 200


def test_unknown_status_is_still_422(client):
    application_id = add_application(status="Applied")

    response = change_status(client, application_id, "Ghosted")

    assert response.status_code == 422
    assert "Withdrawn" in response.json()["error"]["details"][0]["message"]


@pytest.mark.parametrize("status", ["Saved", "Preparing"])
def test_interview_needs_mark_as_applied_first(client, status):
    application_id = add_application(status=status)

    response = client.put(
        f"/applications/{application_id}/interview",
        json={"interview_date": "2099-01-01 10:00"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "mark_as_applied_first"
    assert application(application_id)["interview_date"] is None


def test_full_lifecycle_from_discover_to_offer(client):
    application_id = move(client, add_discovered_job()).json()["application_id"]

    assert change_status(client, application_id, "Preparing").status_code == 200
    assert client.post(
        f"/applications/{application_id}/mark-applied",
        json={"date_applied": YESTERDAY},
    ).status_code == 200
    assert change_status(client, application_id, "Assessment").status_code == 200
    assert client.put(
        f"/applications/{application_id}/interview",
        json={"interview_date": "2099-01-01 10:00"},
    ).status_code == 200
    assert change_status(client, application_id, "Offer").status_code == 200

    final = application(application_id)
    assert final["status"] == "Offer"
    assert final["date_applied"] == YESTERDAY
    assert final["interview_date"] == "2099-01-01 10:00:00"


# ---------------------------------------------------------
# Dashboard statistics
# ---------------------------------------------------------

def test_statistics_never_count_saved_jobs_as_submitted():
    apps = [
        {"status": "Saved"}, {"status": "Saved"}, {"status": "Preparing"},
        {"status": "Applied"}, {"status": "Applied"},
        {"status": "Assessment"}, {"status": "Interview"},
        {"status": "Offer"}, {"status": "Rejected"},
        {"status": "Withdrawn", "date_applied": "2026-01-01"},
        {"status": "Withdrawn"},
        {"status": "Pending"},  # older, unknown status
    ]

    stats = application_statistics(apps)

    assert stats["total_tracked"] == 12
    assert stats["saved_jobs"] == 2
    assert stats["preparing"] == 1
    assert stats["not_yet_applied"] == 3
    assert stats["applications_submitted"] == 7
    assert stats["awaiting_response"] == 2
    assert stats["assessments"] == 1
    assert stats["interviews"] == 1
    assert stats["offers"] == 1
    assert stats["rejections"] == 1
    assert stats["withdrawn"] == 2
    assert stats["other_status"] == 1
    # 4 responses (Assessment, Interview, Offer, Rejected) of 7
    assert stats["response_rate"] == 57.1


def test_response_rate_is_none_before_anything_is_submitted():
    stats = application_statistics([{"status": "Saved"}])

    assert stats["applications_submitted"] == 0
    assert stats["response_rate"] is None


def test_dashboard_uses_the_new_statistics(client):
    move(client, add_discovered_job())
    add_application(status="Applied", date_applied=YESTERDAY)
    add_application(status="Rejected", date_applied=YESTERDAY)

    dashboard = client.get("/dashboard").json()
    stats = dashboard["application_stats"]

    assert stats["saved_jobs"] == 1
    assert stats["applications_submitted"] == 2
    assert stats["rejections"] == 1
    assert stats["response_rate"] == 50.0
    # The older per-status summary is still there, with all statuses.
    assert dashboard["application_summary"]["Saved"] == 1
    assert dashboard["application_summary"]["Withdrawn"] == 0


def test_moving_then_marking_applied_moves_the_numbers(client):
    application_id = move(client, add_discovered_job()).json()["application_id"]

    before = client.get("/dashboard").json()["application_stats"]
    client.post(f"/applications/{application_id}/mark-applied")
    after = client.get("/dashboard").json()["application_stats"]

    assert (before["saved_jobs"], before["applications_submitted"]) == (1, 0)
    assert (after["saved_jobs"], after["applications_submitted"]) == (0, 1)


def test_summary_lists_every_status(client):
    add_application(status="Preparing")
    add_application(status="Withdrawn")

    summary = database.get_application_summary()

    assert summary["total"] == 2
    assert summary["Preparing"] == 1
    assert summary["Withdrawn"] == 1
    assert summary["Saved"] == 0


def test_daily_report_shows_new_statuses_and_accepts_old_summaries():
    report = build_application_report(
        {"total": 3, "Saved": 1, "Preparing": 1, "Applied": 1,
         "Assessment": 0, "Interview": 0, "Rejected": 0, "Offer": 0,
         "Withdrawn": 0},
        [],
    )

    assert "Preparing: 1" in report
    assert "Saved (not applied yet): 1" in report

    old_style = build_application_report({"total": 0, "Applied": 0}, [])
    assert "Withdrawn: 0" in old_style


# ---------------------------------------------------------
# Gmail processing never treats Saved jobs as submitted
# ---------------------------------------------------------

@pytest.mark.parametrize("current, detected, allowed", [
    ("Saved", "Applied", False),
    ("Saved", "Interview", False),
    ("Preparing", "Offer", False),
    ("Withdrawn", "Interview", False),
    ("Applied", "Interview", True),
    ("Applied", "Assessment", True),
    ("Assessment", "Offer", True),
    ("Interview", "Rejected", True),
    ("Interview", "Applied", False),     # backwards
    ("Offer", "Interview", False),       # backwards
    ("Offer", "Rejected", False),        # both final
    ("Applied", "Applied", False),       # no change
    ("Applied", "Other", False),
    ("Pending", "Interview", False),     # unknown current status
])
def test_email_status_rules(current, detected, allowed):
    result, reason = email_status_change({"status": current}, detected)

    assert result is allowed
    assert (reason is None) is allowed


def interview_email(email_id, company, title):
    return {
        "id": email_id,
        "subject": f"Interview invitation - {title} at {company}",
        "snippet": (
            f"We would like to schedule an interview with you for the "
            f"{title} role at {company}."
        ),
        "from": f"recruiting@{company.lower().replace(' ', '')}.example",
    }


def test_gmail_processing_skips_saved_jobs_and_updates_applied_ones(
    client, main_module, monkeypatch
):
    saved_id = add_application(
        status="Saved", title="Backend Intern", company="Saved Company",
    )
    applied_id = add_application(
        status="Applied", title="Data Intern", company="Applied Company",
        date_applied=YESTERDAY,
    )
    emails = [
        interview_email("m1", "Saved Company", "Backend Intern"),
        interview_email("m2", "Applied Company", "Data Intern"),
    ]
    monkeypatch.setattr(
        main_module, "get_recent_emails", lambda max_results=50: emails
    )

    result = client.post("/emails/process").json()

    assert application(saved_id)["status"] == "Saved"
    assert application(applied_id)["status"] == "Interview"
    assert [item["application_id"] for item in result["processed"]] == [applied_id]

    skipped = [item for item in result["skipped"] if item["email_id"] == "m1"]
    assert "not marked as applied" in skipped[0]["reason"]
    # Not marked as processed: it is checked again after Mark as Applied.
    assert database.is_email_processed("m1") is False
    assert database.is_email_processed("m2") is True


def test_gmail_processing_never_moves_a_status_backwards(
    client, main_module, monkeypatch
):
    offer_id = add_application(
        status="Offer", title="Data Intern", company="Applied Company",
        date_applied=YESTERDAY,
    )
    monkeypatch.setattr(
        main_module, "get_recent_emails",
        lambda max_results=50: [
            interview_email("m3", "Applied Company", "Data Intern")
        ],
    )

    result = client.post("/emails/process").json()

    assert application(offer_id)["status"] == "Offer"
    assert "backwards" in result["skipped"][0]["reason"]


# ---------------------------------------------------------
# Interview reminders ignore jobs that were not applied to
# ---------------------------------------------------------

def test_reminders_only_use_real_interviews(client, monkeypatch):
    soon = (datetime.now() + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S")
    interview_id = add_application(
        status="Interview", interview_date=soon, date_applied=YESTERDAY,
    )
    # A Saved job with an interview date (e.g. from older data).
    add_application(status="Saved", interview_date=soon)

    upcoming = database.get_upcoming_interviews()
    assert [item["id"] for item in upcoming] == [interview_id]

    sent = []
    monkeypatch.setenv("NOTIFICATION_EMAIL", "reminders@example.org")
    monkeypatch.setattr(
        scheduler_service, "send_email",
        lambda **kwargs: sent.append(kwargs),
    )

    scheduler_service.check_interview_reminders()

    assert len(sent) == 1


# ---------------------------------------------------------
# Persistence across a real backend restart
# ---------------------------------------------------------

def test_lifecycle_survives_a_real_backend_restart(client, tmp_path):
    saved_id = move(client, add_discovered_job()).json()["application_id"]
    applied_id = move(
        client, add_discovered_job(title="ML Intern", job_url="https://x/2")
    ).json()["application_id"]
    client.post(
        f"/applications/{applied_id}/mark-applied",
        json={"date_applied": YESTERDAY},
    )

    script = """
import json
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)
print(json.dumps({
    "applications": client.get("/applications").json()["applications"],
    "stats": client.get("/dashboard").json()["application_stats"],
}))
"""
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("OPENAI", "ADZUNA"))
    }
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    result = subprocess.run(
        [sys.executable, "-c", script], cwd=tmp_path, env=env,
        capture_output=True, text=True, timeout=60,
    )

    assert result.returncode == 0, result.stderr[-2000:]
    data = json.loads(result.stdout.strip().splitlines()[-1])
    by_id = {item["id"]: item for item in data["applications"]}

    assert by_id[saved_id]["status"] == "Saved"
    assert by_id[saved_id]["date_applied"] is None
    assert by_id[applied_id]["status"] == "Applied"
    assert by_id[applied_id]["date_applied"] == YESTERDAY
    assert data["stats"]["saved_jobs"] == 1
    assert data["stats"]["applications_submitted"] == 1


# ---------------------------------------------------------
# Older databases: nothing is changed automatically
# ---------------------------------------------------------

def make_old_applications_table():
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.executescript("""
        CREATE TABLE applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL,
            job_url TEXT,
            match_score INTEGER,
            location TEXT,
            date_applied TEXT,
            interview_date TEXT,
            deadline TEXT,
            notes TEXT
        );
        INSERT INTO applications
            (title, company, description, status, date_applied, notes)
        VALUES
            ('Intern A', 'Co A', 'x', 'Applied', '2025-09-01',
             'Moved from discovered jobs. Source: Adzuna'),
            ('Intern B', 'Co B', 'x', 'Interview', NULL, NULL),
            ('Intern C', 'Co C', 'x', 'Pending', NULL, NULL);
    """)
    connection.commit()
    connection.close()


def test_migration_keeps_historical_statuses_unchanged(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_old_applications_table()
    before = raw_rows("applications")

    database.create_database()
    database.create_database()

    after = raw_rows("applications")

    for old, new in zip(before, after):
        for column, value in old.items():
            assert new[column] == value

    assert [row["status"] for row in after] == ["Applied", "Interview", "Pending"]


def test_unique_index_is_skipped_when_old_data_has_duplicates(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.executescript("""
        CREATE TABLE applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, company TEXT NOT NULL,
            description TEXT NOT NULL, status TEXT NOT NULL,
            discovered_job_id INTEGER
        );
        INSERT INTO applications (title, company, description, status,
                                  discovered_job_id)
        VALUES ('A', 'Co', 'x', 'Applied', 7), ('A', 'Co', 'x', 'Saved', 7);
    """)
    connection.commit()
    connection.close()

    database.create_database()  # must not fail

    assert len(raw_rows("applications")) == 2


def test_older_records_are_listed_with_their_unknown_status(client):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(
        "INSERT INTO applications (title, company, description, status) "
        "VALUES ('Old', 'Co', 'x', 'Pending')"
    )
    connection.commit()
    connection.close()

    response = client.get("/applications")

    assert response.status_code == 200
    assert response.json()["applications"][0]["status"] == "Pending"
    assert client.get("/dashboard").json()["application_stats"]["other_status"] == 1


# ---------------------------------------------------------
# Review of historical statuses (read-only)
# ---------------------------------------------------------

NOW = datetime(2026, 12, 15, 12, 0, 0)


def codes(application, linked_job=None):
    return {
        issue["code"]
        for issue in review_application(application, linked_job, NOW)
    }


def test_review_flags_jobs_an_older_version_marked_applied():
    legacy = {
        "id": 1, "status": "Applied", "date_applied": "2026-09-01",
        "notes": "Moved from discovered jobs. Source: Adzuna",
        "discovered_job_id": None,
    }

    assert "auto_marked_applied" in codes(legacy)
    # Matched through the job link fallback, notes edited by the user:
    assert "auto_marked_applied" in codes(
        {**legacy, "notes": "my notes"}, {"source": "Adzuna"}
    )


def test_review_does_not_flag_jobs_marked_applied_by_the_user():
    current = {
        "id": 1, "status": "Applied", "date_applied": "2026-12-01",
        "notes": "Saved from Discover Jobs. Source: Adzuna",
        "discovered_job_id": 4,
    }

    assert codes(current) == set()


@pytest.mark.parametrize("record, code", [
    ({"status": "Applied"}, "missing_applied_date"),
    ({"status": "Applied", "date_applied": "next week"}, "invalid_applied_date"),
    ({"status": "Applied", "date_applied": "2027-01-01"}, "applied_date_in_future"),
    ({"status": "Saved", "date_applied": "2026-01-01"}, "saved_with_applied_date"),
    ({"status": "Interview", "date_applied": "2026-01-01"}, "interview_without_date"),
    ({"status": "Interview", "date_applied": "2026-01-01",
      "interview_date": "2026-09-01 10:00:00"}, "interview_date_passed"),
    ({"status": "Pending"}, "unknown_status"),
    ({"status": "Saved", "notes": "Moved from discovered jobs. Source: Sample Jobs"},
     "sample_or_test_data"),
])
def test_review_finds_each_kind_of_problem(record, code):
    assert code in codes({"id": 1, **record})


def test_review_of_clean_records_is_empty():
    report = review_applications([
        {"id": 1, "status": "Saved"},
        {"id": 2, "status": "Applied", "date_applied": "2026-12-01"},
        {"id": 3, "status": "Interview", "date_applied": "2026-12-01",
         "interview_date": "2026-12-20 10:00:00"},
    ], now=NOW)

    assert report == {
        "checked": 3, "flagged": 0, "changes_made": 0, "items": [],
    }


def test_review_endpoint_reports_without_changing_anything(client):
    job_id = add_discovered_job(status="Applied", source="Sample Jobs")
    legacy_id = add_application(
        status="Applied", title="Backend Intern", company="Example Tech",
        location="Remote", date_applied="2026-09-01",
        job_url="https://boards.greenhouse.io/example/jobs/1",
        notes="Moved from discovered jobs. Source: Sample Jobs",
    )
    add_application(status="Saved")
    applications_before = raw_rows("applications")
    jobs_before = raw_rows("discovered_jobs")

    report = client.get("/applications/status-review").json()

    assert report["checked"] == 2
    assert report["flagged"] == 1
    assert report["changes_made"] == 0
    item = report["items"][0]
    assert item["application_id"] == legacy_id
    assert {issue["code"] for issue in item["issues"]} >= {
        "auto_marked_applied", "sample_or_test_data",
    }
    assert all(issue["suggestion"] for issue in item["issues"])

    assert raw_rows("applications") == applications_before
    assert raw_rows("discovered_jobs") == jobs_before
    assert job_id
