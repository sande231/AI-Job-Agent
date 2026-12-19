"""
Phase 2E: interviews (rounds, scheduling, checklist, practice questions,
AI preparation). Synthetic data and a fake AI only; every test uses its
own temporary database (conftest.py) - the real database is never opened.
"""

import json
import sqlite3
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from database import database
from database import interviews as interviews_db
from services import ai_service
from services import interviews as rules


PROFILE = {
    "name": "Riley Synthetic",
    "email": "riley.synthetic@example.org",
    "phone": "(410) 555-0177",
    "linkedin_url": "https://linkedin.com/in/riley-synthetic-test",
    "github_url": None,
    "portfolio_url": None,
    "location": "Baltimore, MD",
    "education": "BS Computer Science",
    "skills": ["Python", "SQL"],
    "resume_text": "Riley Synthetic\nriley.synthetic@example.org\nBuilt a SQL reporting tool used by 12 students.",
}

PRIVATE_NOTE = "PRIVATE-NOTE-marker the recruiter said pay is 30 an hour"
PRIVATE_LINK = "https://meet.example.org/abc?pwd=SECRET-PASSCODE-123"
PRIVATE_LOCATION = "PRIVATE-LOCATION 100 Example Street"
PRIVATE_INTERVIEWER = "PRIVATE-INTERVIEWER Morgan Example"

FUTURE = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
LATER = (datetime.now() + timedelta(days=20)).strftime("%Y-%m-%d")
PAST = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")


class FakeAI:
    def __init__(self, reply):
        self.reply = reply
        self.prompts = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.prompts.append(kwargs["input"])
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(output_text=self.reply if isinstance(self.reply, str) else json.dumps(self.reply), model="test-model")


GOOD_QUESTIONS = {
    "questions": [
        {"category": "behavioral", "question": "Tell me about a time you used SQL to solve a problem.", "hint": "Use STAR.", "suggested_answer": "Situation: [your real example]. Result: used by 12 students."},
        {"category": "technical", "question": "How would you index a slow query?", "hint": "Explain your steps.", "suggested_answer": "Add an index on the column you filter by, then compare the query plan. I improved speed by 40% [check this]."},
        {"category": "behavioral", "question": "Do you need visa sponsorship?", "hint": "", "suggested_answer": "No."},
        {"category": "unknown", "question": "Ignored category?", "hint": "", "suggested_answer": ""},
        {"category": "ask", "question": "What does success look like in the first months?", "hint": "", "suggested_answer": "Shows interest."},
    ]
}


@pytest.fixture
def fake_ai(monkeypatch):
    def install(reply=GOOD_QUESTIONS):
        ai = FakeAI(reply)
        monkeypatch.setattr(ai_service, "_get_client", lambda: ai)
        return ai

    return install


@pytest.fixture
def profile(main_module, monkeypatch):
    current = dict(PROFILE)
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: dict(current))
    return current


def add_application(status="Applied", **changes):
    values = {
        "title": "Data Intern",
        "company": "Example Analytics",
        "description": "Python and SQL reporting for an internal team.",
        "status": status,
        "job_url": "https://example.org/jobs/7",
        "date_applied": "2026-12-01" if status not in ("Saved", "Preparing") else None,
    }
    values.update(changes)
    database.save_application_to_db(**values)
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute("SELECT MAX(id) FROM applications").fetchone()[0]
    finally:
        connection.close()


def application_row(app_id):
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute("SELECT status, interview_date, date_applied FROM applications WHERE id = ?", (app_id,)).fetchone()
    finally:
        connection.close()


def set_interview_date(app_id, value):
    connection = sqlite3.connect(database.DATABASE_NAME)
    with connection:
        connection.execute("UPDATE applications SET interview_date = ? WHERE id = ?", (value, app_id))
    connection.close()


def count(table):
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        connection.close()


def schedule(client, app_id, **body):
    payload = {"scheduled_date": FUTURE, "scheduled_time": "14:00", "interview_type": "video", "confirm_status_change": True}
    payload.update(body)
    return client.post(f"/applications/{app_id}/interviews", json=payload)


def code(response):
    return response.json()["error"]["code"]


# ---------------------------------------------------------------- scheduling rules

@pytest.mark.parametrize("status", ["Saved", "Preparing"])
def test_never_for_saved_or_preparing(client, status):
    app_id = add_application(status)
    response = schedule(client, app_id)
    assert response.status_code == 409
    assert code(response) == "mark_as_applied_first"
    assert count("interview_rounds") == 0
    assert application_row(app_id)[0] == status, "never silently marked as submitted"


def test_never_for_withdrawn_without_applying(client):
    app_id = add_application("Withdrawn", date_applied=None)
    response = schedule(client, app_id)
    assert response.status_code == 409
    assert code(response) == "interview_not_allowed"
    assert application_row(app_id)[0] == "Withdrawn"


def test_status_change_needs_confirmation(client):
    app_id = add_application("Applied")
    refused = schedule(client, app_id, confirm_status_change=False)
    assert refused.status_code == 409
    assert code(refused) == "status_change_confirmation_required"
    assert count("interview_rounds") == 0
    assert application_row(app_id)[0] == "Applied"

    created = schedule(client, app_id)
    assert created.status_code == 201
    body = created.json()
    assert body["application"]["previous_status"] == "Applied"
    assert body["application"]["status"] == "Interview"
    assert body["round"]["round_number"] == 1
    assert body["round"]["scheduled_at"] == f"{FUTURE} 14:00:00"
    status, interview_date, date_applied = application_row(app_id)
    assert (status, interview_date, date_applied) == ("Interview", f"{FUTURE} 14:00:00", "2026-12-01")


def test_already_interview_needs_no_confirmation(client):
    app_id = add_application("Interview")
    assert schedule(client, app_id, confirm_status_change=False).status_code == 201


def test_date_only_and_unscheduled_rounds_never_get_a_time(client):
    app_id = add_application("Interview")
    date_only = schedule(client, app_id, scheduled_time=None).json()
    assert date_only["round"]["scheduled_at"] == FUTURE
    assert application_row(app_id)[1] == FUTURE

    other = add_application("Interview")
    unscheduled = schedule(client, other, scheduled_date=None, scheduled_time=None).json()
    assert unscheduled["round"]["scheduled_at"] is None
    assert application_row(other)[1] is None


def test_unknown_application_is_404(client):
    assert schedule(client, 999).status_code == 404


@pytest.mark.parametrize(
    "body, expected",
    [
        ({"scheduled_date": "2026-13-01"}, "invalid_date"),
        ({"scheduled_time": "25:00"}, "invalid_time"),
        ({"scheduled_date": None, "scheduled_time": "10:00"}, "invalid_date"),
        ({"time_zone": "Mars/Base"}, "invalid_time_zone"),
        ({"interview_type": "telepathy"}, "invalid_interview_type"),
        ({"meeting_link": "javascript:alert(1)"}, "invalid_meeting_link"),
        ({"meeting_link": "https://meet.example.org/a b"}, "invalid_meeting_link"),
        ({"notes": "x" * 5001}, "value_too_long"),
    ],
)
def test_invalid_values_are_refused(client, body, expected):
    app_id = add_application("Interview")
    response = schedule(client, app_id, **body)
    assert response.status_code == 422
    assert code(response) == expected
    assert count("interview_rounds") == 0


def test_unknown_fields_are_refused(client):
    app_id = add_application("Interview")
    response = schedule(client, app_id, work_authorization="yes")
    assert response.status_code == 422
    assert count("interview_rounds") == 0


# ---------------------------------------------------------------- time zones

@pytest.fixture
def utc_clock(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_other_time_zones_convert_with_daylight_saving(client, utc_clock):
    app_id = add_application("Interview")
    winter = schedule(client, app_id, scheduled_date="2030-01-15", scheduled_time="10:00", time_zone="America/Los_Angeles").json()
    assert winter["round"]["scheduled_at"] == "2030-01-15 10:00:00", "stored as entered"
    assert winter["round"]["time_zone"] == "America/Los_Angeles"
    assert application_row(app_id)[1] == "2030-01-15 18:00:00", "PST is UTC-8"

    summer = add_application("Interview")
    schedule(client, summer, scheduled_date="2030-07-15", scheduled_time="10:00", time_zone="America/Los_Angeles")
    assert application_row(summer)[1] == "2030-07-15 17:00:00", "PDT is UTC-7"


def test_local_wall_time_and_helpers():
    assert rules.local_wall_time("2030-01-15") == "2030-01-15"
    assert rules.local_wall_time(None) is None
    assert rules.legacy_schedule("Dec 17, 2026 at 10:00 AM") == "2026-12-17 10:00:00"
    assert rules.legacy_schedule("12/17/2026") == "2026-12-17"
    assert rules.legacy_schedule("next Tuesday") is None
    assert rules.same_moment("2026-12-17 10:00:00", "2026-12-17T10:00")
    assert not rules.same_moment("2026-12-17", "2026-12-17 10:00")
    assert rules.has_happened(PAST) and not rules.has_happened(FUTURE)
    today = datetime.now().strftime("%Y-%m-%d")
    assert rules.has_happened(today), "a date-only interview today has started"


# ---------------------------------------------------------------- rounds

def test_multiple_rounds_keep_earlier_rounds_and_the_next_one_is_shown(client):
    app_id = add_application("Interview")
    first = schedule(client, app_id, scheduled_date=FUTURE, interview_type="phone_screen").json()["round"]
    second = schedule(client, app_id, scheduled_date=LATER, interview_type="technical").json()["round"]
    assert (first["round_number"], second["round_number"]) == (1, 2)
    assert application_row(app_id)[1] == f"{FUTURE} 14:00:00", "the next upcoming round"

    cancelled = client.post(f"/interviews/{first['id']}/cancel", json={"expected_revision": first["revision"], "confirm": True}).json()
    assert cancelled["round"]["state"] == "cancelled"
    assert cancelled["application"]["status"] == "Interview", "cancelling never changes the status"
    assert cancelled["application"]["previous_interview_date"] == f"{FUTURE} 14:00:00"
    assert cancelled["application"]["interview_date"] == f"{LATER} 14:00:00"
    assert application_row(app_id)[1] == f"{LATER} 14:00:00"

    third = schedule(client, app_id, scheduled_date=LATER, scheduled_time="16:00").json()["round"]
    assert third["round_number"] == 3, "numbers are never reused"
    rounds = interviews_db.rounds_for(app_id)
    assert [item["state"] for item in rounds] == ["cancelled", "scheduled", "scheduled"]


def test_reschedule_keeps_history_and_updates_the_application(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    response = client.put(f"/interviews/{item['id']}", json={"expected_revision": item["revision"], "scheduled_date": LATER, "scheduled_time": "09:30"})
    assert response.status_code == 200
    moved = response.json()
    assert moved["round"]["scheduled_at"] == f"{LATER} 09:30:00"
    assert moved["round"]["schedule_history"][0]["from"] == f"{FUTURE} 14:00:00"
    assert moved["round"]["schedule_history"][0]["to"] == f"{LATER} 09:30:00"
    assert moved["application"]["interview_date"] == f"{LATER} 09:30:00"
    assert application_row(app_id)[1] == f"{LATER} 09:30:00"

    zoned = add_application("Interview")
    item = schedule(client, zoned, time_zone="Europe/London").json()["round"]
    moved = client.put(f"/interviews/{item['id']}", json={"expected_revision": item["revision"], "time_zone": "Asia/Tokyo"}).json()["round"]
    entry = moved["schedule_history"][0]
    assert (entry["from_time_zone"], entry["time_zone"]) == ("Europe/London", "Asia/Tokyo"), "both zones are kept"


def test_two_tabs_cannot_overwrite_each_other(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    assert client.put(f"/interviews/{item['id']}", json={"expected_revision": item["revision"], "notes": "First tab"}).status_code == 200
    stale = client.put(f"/interviews/{item['id']}", json={"expected_revision": item["revision"], "notes": "Second tab"})
    assert stale.status_code == 409
    assert code(stale) == "interview_conflict"
    assert interviews_db.get_round(item["id"])["notes"] == "First tab"


def test_past_interviews_are_never_completed_automatically(client):
    app_id = add_application("Interview")
    past = schedule(client, app_id, scheduled_date=PAST).json()["round"]
    future = schedule(client, app_id, scheduled_date=FUTURE).json()["round"]

    listed = client.get("/interviews").json()
    assert {item["id"]: item["state"] for item in listed["rounds"]} == {past["id"]: "scheduled", future["id"]: "scheduled"}
    assert all(item["outcome"] is None for item in listed["rounds"])

    early = client.put(f"/interviews/{future['id']}", json={"expected_revision": future["revision"], "state": "completed"})
    assert early.status_code == 409
    assert code(early) == "interview_not_happened_yet"

    no_state = client.put(f"/interviews/{past['id']}", json={"expected_revision": past["revision"], "outcome": "offer"})
    assert code(no_state) == "outcome_needs_completed"

    done = client.put(f"/interviews/{past['id']}", json={"expected_revision": past["revision"], "state": "completed", "outcome": "next_round"})
    assert done.status_code == 200
    assert (done.json()["round"]["state"], done.json()["round"]["outcome"]) == ("completed", "next_round")
    assert application_row(app_id)[0] == "Interview", "recording an outcome never changes the application status"

    reopened = client.put(f"/interviews/{past['id']}", json={"expected_revision": done.json()["round"]["revision"], "state": "scheduled"}).json()["round"]
    assert (reopened["state"], reopened["outcome"]) == ("scheduled", None)


def test_cancel_needs_confirmation_and_explains_the_removed_date(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    refused = client.post(f"/interviews/{item['id']}/cancel", json={"expected_revision": item["revision"]})
    assert refused.status_code == 400
    assert code(refused) == "confirmation_required"
    assert interviews_db.get_round(item["id"])["state"] == "scheduled"

    cancelled = client.post(f"/interviews/{item['id']}/cancel", json={"expected_revision": item["revision"], "confirm": True}).json()
    assert cancelled["application"]["interview_date"] is None
    assert application_row(app_id)[1] is None
    again = client.post(f"/interviews/{item['id']}/cancel", json={"expected_revision": cancelled["round"]["revision"], "confirm": True})
    assert code(again) == "interview_cancelled"

    moved = client.put(f"/interviews/{item['id']}", json={"expected_revision": cancelled["round"]["revision"], "scheduled_date": LATER})
    assert code(moved) == "interview_cancelled"

    restored = client.put(f"/interviews/{item['id']}", json={"expected_revision": cancelled["round"]["revision"], "state": "scheduled"}).json()
    assert restored["round"]["state"] == "scheduled"
    assert application_row(app_id)[1] == f"{FUTURE} 14:00:00"


def test_delete_needs_confirmation(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    assert client.delete(f"/interviews/{item['id']}?expected_revision={item['revision']}").status_code == 400
    assert count("interview_rounds") == 1
    deleted = client.delete(f"/interviews/{item['id']}?expected_revision={item['revision']}&confirm=true").json()
    assert deleted["application"]["interview_date"] is None
    assert count("interview_rounds") == 0


# ---------------------------------------------------------------- dates saved elsewhere

def test_an_existing_date_without_details_is_kept_or_replaced_only_when_asked(client):
    app_id = add_application("Interview", interview_date="Dec 17, 2026 at 10:00 AM")

    same = add_application("Interview", interview_date="2027-02-01 10:00:00")
    assert schedule(client, same, scheduled_date="2027-02-01", scheduled_time="10:00").status_code == 201, "same date: no question"

    asked = schedule(client, app_id)
    assert asked.status_code == 409
    assert code(asked) == "existing_interview_date"
    assert count("interview_rounds") == 1

    kept = schedule(client, app_id, existing_date="keep").json()
    rounds = interviews_db.rounds_for(app_id)
    assert [(item["round_number"], item["scheduled_at"]) for item in rounds] == [(1, "2026-12-17 10:00:00"), (2, f"{FUTURE} 14:00:00")]
    assert kept["round"]["round_number"] == 2

    replace = add_application("Interview", interview_date="2026-12-17 10:00:00")
    schedule(client, replace, scheduled_date=None, scheduled_time=None, existing_date="replace")
    assert application_row(replace)[1] is None, "replaced: the old date is gone, no date invented"
    assert len(interviews_db.rounds_for(replace)) == 1

    unreadable = add_application("Interview", interview_date="sometime next week")
    assert code(schedule(client, unreadable, existing_date="keep")) == "existing_date_unreadable"


def test_a_date_from_elsewhere_is_never_cleared_by_a_round_change(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    set_interview_date(app_id, "2031-05-05 11:00:00")  # e.g. an email update
    client.post(f"/interviews/{item['id']}/cancel", json={"expected_revision": item["revision"], "confirm": True})
    assert application_row(app_id)[1] == "2031-05-05 11:00:00"

    refused = client.post(f"/applications/{app_id}/interviews/sync-date", json={})
    assert code(refused) == "confirmation_required"
    synced = client.post(f"/applications/{app_id}/interviews/sync-date", json={"confirm": True}).json()
    assert synced["application"]["interview_date"] is None
    assert application_row(app_id)[1] is None


def test_the_applications_drawer_reschedules_the_current_round(client):
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    response = client.put(f"/applications/{app_id}/interview", json={"interview_date": f"{LATER} 08:15"})
    assert response.status_code == 200
    assert response.json()["round_id"] == item["id"]
    stored = interviews_db.get_round(item["id"])
    assert stored["scheduled_at"] == f"{LATER} 08:15:00"
    assert stored["schedule_history"][-1]["from"] == f"{FUTURE} 14:00:00"
    assert application_row(app_id)[1] == f"{LATER} 08:15:00"
    assert len(interviews_db.rounds_for(app_id)) == 1

    plain = add_application("Applied")
    assert client.put(f"/applications/{plain}/interview", json={"interview_date": f"{LATER} 08:15"}).status_code == 200
    assert interviews_db.rounds_for(plain) == [], "without rounds the old behaviour is unchanged"


def test_upcoming_interviews_and_reminders_still_read_the_application(client, main_module):
    app_id = add_application("Interview")
    schedule(client, app_id)
    upcoming = client.get("/interviews/upcoming").json()["interviews"]
    assert [(item["id"], item["interview_date"]) for item in upcoming] == [(app_id, f"{FUTURE} 14:00:00")]


# ---------------------------------------------------------------- listing

def test_list_shows_interviews_and_who_can_be_scheduled(client):
    saved = add_application("Saved")
    applied = add_application("Applied")
    legacy = add_application("Interview", interview_date="2026-12-20")
    rounds = add_application("Interview")
    item = schedule(client, rounds, notes=PRIVATE_NOTE).json()["round"]
    database.mark_interview_reminder_sent(rounds, f"{FUTURE} 14:00:00", "24_hour")

    data = client.get("/interviews").json()
    assert {item["id"] for item in data["applications"]} == {legacy, rounds}
    assert all("description" not in item and "notes" not in item for item in data["applications"])
    assert [round_["id"] for round_ in data["rounds"]] == [item["id"]]
    assert {item["id"] for item in data["schedulable"]} == {applied, legacy, rounds}
    assert saved not in {item["id"] for item in data["schedulable"]}
    assert data["not_applied_count"] == 1
    assert data["preparation"][str(rounds)] == {"done": 0, "total": 10, "percent": 0}
    assert data["reminders"][str(rounds)][0]["reminder_type"] == "24_hour"
    assert data["email_reminders"] == {"enabled": False}


# ---------------------------------------------------------------- checklist

def test_checklist_states_progress_and_conflicts(client):
    app_id = add_application("Interview")
    empty = client.get(f"/applications/{app_id}/interview-prep?confirm=true").json()["checklist"]
    assert empty["revision"] == 0
    assert len(empty["items"]) == 10

    saved = client.put(f"/applications/{app_id}/interview-prep/checklist", json={"expected_revision": 0, "checklist": {"review_job": "done", "test_audio_video": "not_applicable"}})
    assert saved.status_code == 200
    assert saved.json()["progress"] == {"done": 1, "total": 9, "percent": 11}

    stale = client.put(f"/applications/{app_id}/interview-prep/checklist", json={"expected_revision": 0, "checklist": {}})
    assert code(stale) == "checklist_conflict"
    required = client.put(f"/applications/{app_id}/interview-prep/checklist", json={"expected_revision": 1, "checklist": {"review_job": "not_applicable"}})
    assert code(required) == "invalid_checklist"
    unknown = client.put(f"/applications/{app_id}/interview-prep/checklist", json={"expected_revision": 1, "checklist": {"salary": "done"}})
    assert code(unknown) == "invalid_checklist"

    closed = add_application("Saved")
    assert code(client.put(f"/applications/{closed}/interview-prep/checklist", json={"expected_revision": 0, "checklist": {}})) == "mark_as_applied_first"


# ---------------------------------------------------------------- questions

def test_starter_questions_are_free_and_never_duplicated(client, fake_ai):
    ai = fake_ai()
    app_id = add_application("Interview")
    first = client.post(f"/applications/{app_id}/interview-questions/starter", json={}).json()
    assert first["added"] == len(rules.STARTER_QUESTIONS)
    again = client.post(f"/applications/{app_id}/interview-questions/starter", json={}).json()
    assert (again["added"], again["skipped"]) == (0, len(rules.STARTER_QUESTIONS))
    assert ai.prompts == [], "starter questions never call the AI"
    assert {item["source"] for item in again["questions"]} == {"starter"}
    only = add_application("Interview")
    assert client.post(f"/applications/{only}/interview-questions/starter", json={"categories": ["ask"]}).json()["added"] == 4


def test_answers_star_practice_and_privacy(client):
    app_id = add_application("Interview")
    question = client.post(f"/applications/{app_id}/interview-questions", json={"category": "behavioral", "question": "Tell me about a deadline you met."}).json()
    assert question["source"] == "user"
    duplicate = client.post(f"/applications/{app_id}/interview-questions", json={"category": "behavioral", "question": "tell me about a deadline you met"})
    assert code(duplicate) == "question_exists"

    url = f"/interview-questions/{question['id']}"
    saved = client.put(url, json={"expected_revision": 1, "answer": "I planned my sprint.", "star": {"situation": "Class project", "result": "[real result]"}, "practiced": True}).json()
    assert saved["answer"] == "I planned my sprint."
    assert saved["star"] == {"result": "[real result]", "situation": "Class project"}
    assert saved["practiced"] is True and saved["practiced_at"]

    private = client.put(url, json={"expected_revision": saved["revision"], "answer": "I will need visa sponsorship."})
    assert private.status_code == 422
    assert code(private) == "sensitive_content"
    star_private = client.put(url, json={"expected_revision": saved["revision"], "star": {"task": "Discuss salary"}})
    assert code(star_private) == "sensitive_content"
    assert interviews_db.get_question(question["id"])["answer"] == "I planned my sprint.", "nothing changed"

    stale = client.put(url, json={"expected_revision": 1, "answer": "Other tab"})
    assert code(stale) == "question_conflict"
    bad_star = client.put(url, json={"expected_revision": saved["revision"], "star": {"feelings": "x"}})
    assert code(bad_star) == "invalid_star"

    assert client.delete(f"{url}?expected_revision={saved['revision']}").status_code == 400
    assert client.delete(f"{url}?expected_revision={saved['revision']}&confirm=true").status_code == 200
    assert count("interview_questions") == 0


def test_practice_counts_leave_out_questions_for_the_interviewer(client):
    """The Interviews page and the preparation workspace use one rule:
    questions for the interviewer ("ask") are not practice questions."""
    app_id = add_application("Interview")
    client.post(f"/applications/{app_id}/interview-questions/starter", json={"categories": ["intro", "ask"]})
    questions = interviews_db.list_questions(app_id)
    practice = [item for item in questions if item["category"] != "ask"]
    asks = [item for item in questions if item["category"] == "ask"]
    assert practice and asks
    first = practice[0]
    client.put(f"/interview-questions/{first['id']}", json={"expected_revision": first["revision"], "answer": "My answer.", "practiced": True})
    # An answer to an "ask" question is not practice progress.
    client.put(f"/interview-questions/{asks[0]['id']}", json={"expected_revision": asks[0]["revision"], "answer": "Noted.", "practiced": True})

    counts = client.get("/interviews").json()["practice"][str(app_id)]
    assert counts == {"total": len(practice), "answered": 1, "practiced": 1}


def test_only_your_own_questions_can_be_reworded(client):
    app_id = add_application("Interview")
    client.post(f"/applications/{app_id}/interview-questions/starter", json={"categories": ["intro"]})
    starter = interviews_db.list_questions(app_id)[0]
    response = client.put(f"/interview-questions/{starter['id']}", json={"expected_revision": 1, "question": "Changed"})
    assert code(response) == "question_not_editable"


# ---------------------------------------------------------------- AI

def test_generation_adds_questions_and_never_touches_saved_answers(client, profile, fake_ai):
    ai = fake_ai()
    app_id = add_application("Interview")
    item = schedule(client, app_id, round_label="PRIVATE-LABEL final", notes=PRIVATE_NOTE, meeting_link=PRIVATE_LINK, location=PRIVATE_LOCATION, interviewer_details=PRIVATE_INTERVIEWER, interview_type="technical").json()["round"]
    own = client.post(f"/applications/{app_id}/interview-questions", json={"category": "behavioral", "question": "Tell me about a time you used SQL to solve a problem."}).json()
    client.put(f"/interview-questions/{own['id']}", json={"expected_revision": 1, "answer": "PRIVATE-ANSWER my own words"})

    response = client.post(f"/applications/{app_id}/interview-questions/generate?confirm=true", json={"round_id": item["id"]})
    assert response.status_code == 200
    body = response.json()
    assert (body["added"], body["skipped"], body["dropped"]) == (2, 1, 2)
    questions = {question["question"]: question for question in body["questions"]}
    assert questions["Tell me about a time you used SQL to solve a problem."]["answer"] == "PRIVATE-ANSWER my own words"
    assert questions["Tell me about a time you used SQL to solve a problem."]["source"] == "user"
    assert "Do you need visa sponsorship?" not in questions, "private topics are dropped"
    technical = questions["How would you index a slow query?"]
    assert technical["source"] == "ai" and technical["answer"] == ""
    # The sentence with the unsupported personal result is removed whole;
    # the general technical advice stays.
    assert technical["ai_suggestion"] == "Add an index on the column you filter by, then compare the query plan."
    assert "40%" not in technical["ai_suggestion"] and "improved speed" not in technical["ai_suggestion"]
    assert technical["ai_warnings"][0]["kind"] == "claim_removed"
    assert "I improved speed by 40% [check this]." in technical["ai_warnings"][0]["message"]

    prompt = ai.prompts[0]
    for private in (PRIVATE_NOTE, "SECRET-PASSCODE", PRIVATE_LOCATION, PRIVATE_INTERVIEWER, "PRIVATE-LABEL", "PRIVATE-ANSWER", PROFILE["email"], PROFILE["phone"], "Riley Synthetic"):
        assert private not in prompt, private
    assert "Technical" in prompt and "Data Intern" in prompt
    assert "<job_description>" in prompt


@pytest.mark.parametrize("reply", ["not json", {"questions": []}, {"questions": [{"category": "behavioral", "question": "Visa status?", "suggested_answer": ""}]}, RuntimeError("down")])
def test_failed_generation_stores_nothing(client, profile, fake_ai, reply):
    fake_ai(reply)
    app_id = add_application("Interview")
    client.post(f"/applications/{app_id}/interview-questions/starter", json={"categories": ["intro"]})
    before = interviews_db.list_questions(app_id)
    response = client.post(f"/applications/{app_id}/interview-questions/generate?confirm=true", json={})
    assert response.status_code in (500, 502)
    assert interviews_db.list_questions(app_id) == before


def test_generation_is_refused_before_the_ai_for_unsubmitted_applications(client, profile, fake_ai):
    ai = fake_ai()
    app_id = add_application("Preparing")
    response = client.post(f"/applications/{app_id}/interview-questions/generate?confirm=true", json={})
    assert code(response) == "mark_as_applied_first"
    assert ai.prompts == []


def test_one_generation_at_a_time(client, profile, fake_ai, main_module):
    ai = fake_ai()
    app_id = add_application("Interview")
    main_module._interview_generating.add(("questions", app_id))
    try:
        response = client.post(f"/applications/{app_id}/interview-questions/generate?confirm=true", json={})
        assert code(response) == "generation_in_progress"
        assert ai.prompts == []
    finally:
        main_module._interview_generating.discard(("questions", app_id))


def test_thank_you_draft_is_generic_local_and_not_stored(client, profile, fake_ai):
    ai = fake_ai({"subject": "Thank you", "body": "Dear [Interviewer name],\nThank you for discussing [specific topic you discussed].\nBest,\n[Candidate Name]"})
    app_id = add_application("Interview")
    item = schedule(client, app_id, notes=PRIVATE_NOTE, interviewer_details=PRIVATE_INTERVIEWER, meeting_link=PRIVATE_LINK).json()["round"]
    response = client.post(f"/interviews/{item['id']}/thank-you/generate?confirm=true")
    assert response.status_code == 200
    body = response.json()
    assert body["stored"] is False
    assert body["body"].endswith("Riley Synthetic"), "the name is filled in locally"
    assert "[Interviewer name]" in body["body"], "unknown details stay placeholders"
    assert interviews_db.get_round(item["id"])["thank_you_draft"] == ""
    prompt = ai.prompts[0]
    for private in (PRIVATE_NOTE, PRIVATE_INTERVIEWER, "SECRET-PASSCODE", "Riley", PROFILE["email"]):
        assert private not in prompt, private


def test_thank_you_draft_drops_invented_claims_about_the_candidate(client, profile, fake_ai):
    fake_ai({"subject": "Thank you", "body": (
        "Dear [Interviewer name],\nThank you for the conversation about the Data Intern role. "
        "My three years of experience at Initech make me a strong fit.\nBest,\n[Candidate Name]"
    )})
    app_id = add_application("Interview")
    item = schedule(client, app_id).json()["round"]
    body = client.post(f"/interviews/{item['id']}/thank-you/generate?confirm=true").json()
    assert "Initech" not in body["body"] and "three years" not in body["body"]
    assert "Thank you for the conversation about the Data Intern role." in body["body"]
    assert body["warnings"][0]["kind"] == "claim_removed"


def test_sanitizer_rules():
    kept, dropped = rules.sanitize_generated_questions(
        {"questions": [
            {"category": "intro", "question": "Q1?", "suggested_answer": "In 2024 I built it. In 2019 I led it."},
            {"category": "intro", "question": "q1", "suggested_answer": ""},
            {"category": "intro", "question": "x" * 400},
            {"category": "ask", "question": "Will you sponsor?"},
            "junk",
        ]},
        "resume: course project, 2024",
    )
    assert [item["question"] for item in kept] == ["Q1?"]
    # A year the resume shows is fine; an unsupported one is a claim.
    assert kept[0]["ai_suggestion"] == "In 2024 I built it."
    assert kept[0]["ai_warnings"][0]["sentences"] == ["In 2019 I led it."]
    assert dropped == 4
    assert rules.unverified_numbers("Saved $2,000 and 15% time; 12 users", "used by 12 students") == ["$2,000", "15%"]
    assert rules.sanitize_generated_questions("nope", "") == ([], 0)


# ---------------------------------------------------------------- data protection

def test_deleting_an_application_removes_its_interview_data_only(client):
    keep = add_application("Interview")
    gone = add_application("Interview")
    for app_id in (keep, gone):
        schedule(client, app_id)
        client.put(f"/applications/{app_id}/interview-prep/checklist", json={"expected_revision": 0, "checklist": {"review_job": "done"}})
        client.post(f"/applications/{app_id}/interview-questions/starter", json={"categories": ["ask"]})

    response = client.delete(f"/applications/{gone}")
    assert response.json()["deleted_interviews"] == 1
    for table in ("interview_rounds", "interview_preparation", "interview_questions"):
        connection = sqlite3.connect(database.DATABASE_NAME)
        try:
            ids = {row[0] for row in connection.execute(f"SELECT application_id FROM {table}")}
        finally:
            connection.close()
        assert ids == {keep}, table


def test_application_delete_with_interviews_is_atomic(client, monkeypatch):
    app_id = add_application("Interview")
    schedule(client, app_id)

    def broken(connection, application_id):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(interviews_db, "delete_interviews_in", broken)
    with pytest.raises(sqlite3.OperationalError):
        database.delete_application_from_db(app_id)
    assert application_row(app_id) is not None
    assert count("interview_rounds") == 1


def test_repeated_startup_is_safe_and_changes_no_rows(client):
    app_id = add_application("Interview")
    schedule(client, app_id, notes="Keep me")
    for _ in range(3):
        interviews_db.create_interview_tables()
    assert interviews_db.rounds_for(app_id)[0]["notes"] == "Keep me"


def test_rows_must_belong_to_a_real_application(client):
    with pytest.raises(interviews_db.NotFound):
        interviews_db.create_round(404, {"interview_type": "other"})
    assert count("interview_rounds") == 0


# ---------------------------------------------------------------- Phase 2F.0

def test_questions_to_ask_are_saved_prioritised_asked_and_answered_by_the_interviewer(client):
    app_id = add_application("Interview")
    asked = client.post(f"/applications/{app_id}/interview-questions", json={"category": "ask", "question": "How is success measured in this role?"}).json()
    assert (asked["saved_for_interview"], asked["priority"], asked["asked"], asked["interviewer_response"]) == (False, False, False, "")
    url = f"/interview-questions/{asked['id']}"
    saved = client.put(url, json={"expected_revision": asked["revision"], "saved_for_interview": True, "priority": True}).json()
    assert saved["saved_for_interview"] is True and saved["priority"] is True
    done = client.put(url, json={"expected_revision": saved["revision"], "asked": True, "interviewer_response": "Shipping one feature per sprint; salary is reviewed yearly."}).json()
    assert done["asked"] is True
    assert done["interviewer_response"].startswith("Shipping one feature"), "what the interviewer said is kept as written"
    assert done["answer"] == "", "no answer is needed for a question you ask"

    behavioral = client.post(f"/applications/{app_id}/interview-questions", json={"category": "behavioral", "question": "Tell me about a deadline."}).json()
    refused = client.put(f"/interview-questions/{behavioral['id']}", json={"expected_revision": 1, "priority": True})
    assert refused.status_code == 422 and code(refused) == "not_an_ask_question"


def test_older_question_tables_gain_the_ask_columns_and_keep_their_rows(client):
    app_id = add_application("Interview")
    question = client.post(f"/applications/{app_id}/interview-questions", json={"category": "ask", "question": "What does a typical day look like?"}).json()
    client.put(f"/interview-questions/{question['id']}", json={"expected_revision": 1, "answer": "Earlier notes I wrote."})
    connection = database.get_connection()
    try:
        with connection:
            for column in ("saved_for_interview", "priority", "asked", "interviewer_response"):
                connection.execute(f"ALTER TABLE interview_questions DROP COLUMN {column}")
    finally:
        connection.close()
    for _ in range(2):
        interviews_db.create_interview_tables()
    restored = interviews_db.get_question(question["id"])
    assert restored["answer"] == "Earlier notes I wrote.", "existing content is preserved"
    assert (restored["priority"], restored["asked"], restored["interviewer_response"]) == (False, False, "")
