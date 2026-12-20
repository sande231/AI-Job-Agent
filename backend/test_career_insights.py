"""
Phase 3F optional AI career insights: what is sent (and never sent), one
request per confirmed action, reuse at no cost, states and freshness,
failures that save nothing and keep the earlier insight, and removal.
The AI is a fake that records requests; nothing real is called.
"""

import json
import sqlite3
import threading
from types import SimpleNamespace

import openai
import pytest

from database import career_insights as insights_db
from database import database
from services import ai_service, career_insights, job_matching
from test_candidate_profile import upload, version_of
from test_phase3e_api import RESUME, job_preferences, put_section

JOB_TEXT = ("Requirements:\n- Python\n- PostgreSQL\n- Docker\nPreferred:\n- React\n"
            "You will build internal tools with a small team and present your work to students and staff.")

GOOD = {
    "role_overview": "The role builds internal tools with a small team and presents the work to students and staff.",
    "fit": [{"text": "Your project work shows the Python and PostgreSQL this posting asks for.",
             "requirement_ids": ["R1", "R2"], "fact_ids": ["P1"]}],
    "relevant": [{"fact_id": "P1", "requirement_ids": ["R1"], "text": "It is the clearest example of the database work here."}],
    "requirements_to_review": [{"requirement_id": "R3", "text": "If you have used Docker, add a real example; otherwise review the basics."}],
    "resume_emphasis": [{"fact_id": "P1", "text": "Say clearly what you built and which parts were yours."}],
    "interview_topics": [{"topic": "Database design", "requirement_ids": ["R2"], "fact_ids": ["P1"],
                          "text": "Be ready to explain how you stored data in PostgreSQL."}],
    "next_steps": [{"text": "Review the basics of Docker before applying."}],
}


class FakeAI:
    """Records every request; answers with the given reply (or raises it)."""

    def __init__(self, reply=GOOD):
        self.reply = reply
        self.requests = []
        self.options = []
        self.responses = SimpleNamespace(create=self.create)

    def with_options(self, **options):
        self.options.append(options)
        return self

    def create(self, **kwargs):
        self.requests.append(kwargs)
        if isinstance(self.reply, Exception):
            raise self.reply
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return SimpleNamespace(output_text=text, model="fake-test-model")


@pytest.fixture
def ai(monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr(ai_service, "_get_client", lambda: fake)
    job_matching.clear_caches()
    yield fake
    job_matching.clear_caches()


def save_job(description=JOB_TEXT, title="Software Engineering Intern"):
    return database.save_discovered_job_to_db(
        title=title, company="Example Co", description=description, location="Remote",
        job_url=f"https://jobs.example.com/insights-{abs(hash(description)) % 10**8}", source="Synthetic")


def get_insight(client, job_id):
    return client.get(f"/discovered-jobs/{job_id}/career-insights").json()


def post_insight(client, job_id, **params):
    """Confirms like the page does (Phase 3G): with the consent key of what the dialog showed."""
    if "consent" not in params:
        params["consent"] = get_insight(client, job_id)["request"]["consent_key"]
    query = "&".join(f"{k}={v if k == 'consent' else str(v).lower()}" for k, v in {"confirm": True, **params}.items())
    return client.post(f"/discovered-jobs/{job_id}/career-insights?{query}")


def sent(fake, index=-1):
    """The structured payload of one recorded request."""
    text = fake.requests[index]["input"]
    return json.loads(text[text.index("{"):])


@pytest.fixture
def student(client):
    assert upload(client, RESUME).status_code == 200
    return client


# ---------------------------------------------------------------- consent and cost

def test_nothing_is_sent_without_confirmation_and_reading_is_free(student, ai, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    job_id = save_job()
    view = get_insight(student, job_id)
    assert view["state"] == "unavailable" and view["ai_configured"] is False  # no key in tests
    assert view["request"]["requests"] == 1 and view["request"]["never_sent"]
    assert student.post(f"/discovered-jobs/{job_id}/career-insights").status_code == 400
    student.get(f"/discovered-jobs/{job_id}")
    student.get("/discovered-jobs")
    assert ai.requests == []


def test_one_confirmed_action_is_one_request_never_retried_and_reuse_is_free(student, ai):
    job_id = save_job()
    first = post_insight(student, job_id)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["requests_made"] == 1 and body["reused"] is False and body["state"] == "available"
    # Never retried, bounded wait (Phase 3G: a timeout object with a short connect limit).
    assert len(ai.options) == 1 and ai.options[0]["max_retries"] == 0
    assert ai.options[0]["timeout"].read == ai_service.CAREER_INSIGHTS_TIMEOUT_SECONDS == 90
    assert ai.options[0]["timeout"].connect == ai_service.AI_CONNECT_TIMEOUT_SECONDS
    again = post_insight(student, job_id).json()
    assert again["requests_made"] == 0 and again["reused"] is True
    assert get_insight(student, job_id)["state"] == "available"
    assert len(ai.requests) == 1
    forced = post_insight(student, job_id, force=True).json()
    assert forced["requests_made"] == 1 and len(ai.requests) == 2


def test_a_second_click_while_one_is_running_is_refused_without_a_request(student, ai, monkeypatch):
    import main

    job_id = save_job()
    entered, release = threading.Event(), threading.Event()
    original = ai.create

    def slow(**kwargs):
        entered.set()
        release.wait(5)
        return original(**kwargs)

    ai.responses = SimpleNamespace(create=slow)
    results = []
    worker = threading.Thread(target=lambda: results.append(post_insight(student, job_id).status_code))
    worker.start()
    assert entered.wait(5)
    assert get_insight(student, job_id)["state"] == "pending"
    second = post_insight(student, job_id)
    assert second.status_code == 409 and second.json()["error"]["code"] == "insight_in_progress"
    release.set()
    worker.join(5)
    assert results == [200] and len(ai.requests) == 1
    assert main._insights_running == set()


# ---------------------------------------------------------------- what is sent

def test_excluded_skills_and_ignored_evidence_are_never_sent(student, ai):
    """Visual review item 4: no removed skill, no ignored sentence, no resume text."""
    client = student
    evidence = client.get("/profile/evidence").json()
    flask = next(s for s in evidence["skills"] if s["name"] == "Flask")
    project_item = next(item for item in flask["evidence"] if item["kind"] == "project")
    response = client.post(f"/profile/evidence/review?expected_version={version_of(client)}",
                           json={"item": project_item["id"], "decision": "ignored"})
    assert response.status_code == 200, response.text
    assert client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                       json={"skill": "HTML", "action": "exclude"}).status_code == 200
    job_id = save_job(JOB_TEXT + "\nAlso: HTML, Flask and Git.")
    assert post_insight(client, job_id).status_code == 200
    payload = json.dumps(sent(ai))
    assert "HTML" not in json.dumps(sent(ai)["candidate"])
    assert "Flask" not in json.dumps(sent(ai)["candidate"])
    # The excluded skill's requirement reads like any other without evidence.
    results = {r["text"]: r["this_app_result"] for r in sent(ai)["job"]["requirements"]}
    assert results.get("HTML") in (None, "no evidence found")
    for private in ("Course Planner", "Example State University", "Synthetic Candidate", "Expected May 2028",
                    "Built a Flask web app", "Do not claim"):
        assert private not in payload, private


def test_preferences_and_eligibility_sentences_are_never_sent(student, ai):
    assert put_section(student, "job_preferences", job_preferences(
        preferred_locations=["Glimmerport"], career_areas=["Software engineering"], excluded_keywords=["Kettlewhistle"],
    )).status_code == 200
    job_id = save_job(JOB_TEXT + "\nCandidates must be authorized to work without visa sponsorship.\n"
                                 "Salary: $40/hour.")
    assert post_insight(student, job_id).status_code == 200
    payload = json.dumps(sent(ai))
    for value in ("Glimmerport", "Kettlewhistle", "Software engineering", "sponsorship", "$40"):
        assert value not in payload, value


def test_the_api_key_never_reaches_a_response(student, ai, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key-123")
    job_id = save_job()
    view = get_insight(student, job_id)
    assert view["ai_configured"] is True and view["state"] == "none"
    body = post_insight(student, job_id).text + student.get(f"/discovered-jobs/{job_id}").text
    assert "sk-test" not in body


# ---------------------------------------------------------------- what is shown

def test_facts_are_assembled_locally_and_advice_is_kept_apart(student, ai):
    job_id = save_job()
    content = post_insight(student, job_id).json()["insight"]["content"]
    fit = content["sections"]["fit"][0]
    assert fit["facts"] == ["Course Planner (Academic project): PostgreSQL, Python, Flask"]
    assert fit["requirements"] == ["Python", "PostgreSQL"]
    # Phase 3G templates: a statement about you is never shown in the AI's
    # words - the app writes what the cited facts show, and keeps only the
    # AI's advice sentences (here there are none).
    assert fit["advice"] == "" and fit["statements_replaced"] == 1
    assert fit["evidence"] == ["Python: met through Python - Course Planner (Academic project)",
                               "PostgreSQL: met through PostgreSQL - Course Planner (Academic project)"]
    assert content["sections"]["role_overview"]["text"] == GOOD["role_overview"]
    assert content["sections"]["role_overview"]["posting_facts"].startswith("Software Engineering Intern at Example Co")
    # Phase 3G.2 (changed assertion): was 7. The next step "Review the basics
    # of Docker before applying." only repeats the Docker requirement's
    # learning advice, so it is not shown twice (and is not a rejection).
    assert content["rejected"] == [] and content["accepted_count"] == 6
    assert content["repeated_count"] == 1 and content["sections"]["next_steps"] == []


def test_unsupported_items_are_left_out_and_listed(student, ai):
    ai.reply = {**GOOD, "fit": GOOD["fit"] + [
        {"text": "You led a team of 12 engineers at Globex.", "requirement_ids": [], "fact_ids": ["P1"]},
        {"text": "Your Docker experience is strong.", "requirement_ids": ["R3"], "fact_ids": ["P1"]},
    ], "next_steps": [{"text": "You have a 90% chance of an interview."}]}
    job_id = save_job()
    content = post_insight(student, job_id).json()["insight"]["content"]
    reasons = sorted(item["reason"] for item in content["rejected"])
    assert reasons == ["contradicts_local_result", "guarantee", "unsupported_claim"]
    shown = json.dumps(content["sections"])
    assert "Globex" not in shown and "90%" not in shown and "Docker experience" not in shown


@pytest.mark.parametrize("reply, code", [
    ("not json at all", "ai_response_unusable"),
    ({"role_overview": "x"}, "ai_response_unusable"),
    ({**{k: [] for k in GOOD}, "role_overview": "Visit https://evil.example.com now."}, "ai_claims_unverified"),
])
def test_an_unusable_answer_saves_nothing_and_keeps_the_earlier_insight(student, ai, reply, code):
    job_id = save_job()
    assert post_insight(student, job_id).status_code == 200
    before = insights_db.get_for_job(job_id)
    ai.reply = reply
    response = post_insight(student, job_id, force=True)
    assert response.status_code == 502 and response.json()["error"]["code"] == code
    assert insights_db.get_for_job(job_id) == before
    assert len(ai.requests) == 2  # the failed one was not retried


@pytest.mark.parametrize("error, status, code", [
    (openai.RateLimitError("quota", response=SimpleNamespace(status_code=429, headers={}, request=None),
                           body={"code": "insufficient_quota"}), 503, "ai_credits_exhausted"),
    (openai.APITimeoutError(request=SimpleNamespace(method="POST", url="https://api.example.invalid")), 504,
     "ai_service_timeout"),
])
def test_provider_failures_are_explained_and_nothing_is_saved(student, ai, error, status, code):
    job_id = save_job()
    ai.reply = error
    response = post_insight(student, job_id)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert insights_db.get_for_job(job_id) is None and len(ai.requests) == 1


def test_no_request_without_a_profile_or_a_description(client, ai):
    job_id = save_job()
    response = post_insight(client, job_id)
    assert response.status_code == 400 and response.json()["error"]["code"] == "profile_needed"
    assert upload(client, RESUME).status_code == 200
    short = save_job("Python.")
    response = post_insight(client, short)
    assert response.status_code == 400 and response.json()["error"]["code"] == "job_description_too_short"
    assert ai.requests == []


# ---------------------------------------------------------------- freshness and removal

def test_an_insight_becomes_outdated_and_is_never_regenerated_by_itself(student, ai):
    job_id = save_job()
    assert post_insight(student, job_id).status_code == 200
    assert student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                        json={"skill": "PostgreSQL", "action": "exclude"}).status_code == 200
    view = get_insight(student, job_id)
    assert view["state"] == "outdated" and view["insight"]["outdated_reasons"] == ["profile_changed"]
    connection = sqlite3.connect(database.DATABASE_NAME)
    with connection:
        connection.execute("UPDATE discovered_jobs SET description = ? WHERE id = ?", (JOB_TEXT + "\nAlso Go.", job_id))
    connection.close()
    job_matching.clear_caches()
    view = get_insight(student, job_id)
    assert set(view["insight"]["outdated_reasons"]) == {"profile_changed", "job_description_changed"}
    assert len(ai.requests) == 1
    # Asking again with confirmation replaces it.
    assert post_insight(student, job_id).json()["requests_made"] == 1
    assert get_insight(student, job_id)["state"] == "available"


def test_insights_can_be_removed_and_go_with_the_resume_and_the_job(student, ai):
    first, second = save_job(), save_job(JOB_TEXT + "\nAlso Go.")
    assert post_insight(student, first).status_code == 200
    assert post_insight(student, second).status_code == 200
    assert student.delete(f"/discovered-jobs/{first}/career-insights").json() == {"deleted": 1}
    assert get_insight(student, first)["insight"] is None
    assert student.delete("/career-insights").status_code == 400
    assert post_insight(student, first).status_code == 200
    response = student.post(f"/profile/resume/remove?confirm=true&expected_version={version_of(student)}")
    assert response.status_code == 200, response.text
    assert insights_db.count() == 0
    # A job removed from the database takes its insight with it (foreign key).
    assert post_insight(student, first).status_code in (200, 400)
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("PRAGMA foreign_keys = ON")
    with connection:
        connection.execute("DELETE FROM discovered_jobs WHERE id = ?", (first,))
    connection.close()
    assert insights_db.get_for_job(first) is None


def test_saved_content_holds_no_request_payload(student, ai):
    job_id = save_job()
    assert post_insight(student, job_id).status_code == 200
    connection = sqlite3.connect(database.DATABASE_NAME)
    row = connection.execute("SELECT content FROM career_insights WHERE discovered_job_id = ?", (job_id,)).fetchone()
    connection.close()
    assert "this_app_result" not in row[0] and "description" not in row[0] and "Requirements:" not in row[0]


def test_build_request_limits_and_ids_are_request_scoped():
    prof = {"resume_text": "\n".join(RESUME), "skills": ["Python", "Git", "HTML"]}
    candidate = job_matching.build_candidate(prof, "2026-12-01")
    built = job_matching.build_job({"title": "Intern", "description": JOB_TEXT, "location": "Remote"})
    match = job_matching.match(candidate, built, detail=True)
    request = career_insights.build_request(candidate, match, built, {"title": "Intern", "description": JOB_TEXT})
    assert list(request["requirements"]) == ["R1", "R2", "R3", "R4"]
    assert all(fid[0] in "SPWE" for fid in request["facts"])
    assert set(request["facts"]["P1"]["skills"][:2]) == {"Python", "PostgreSQL"}  # the posting's skills first


# ---------------------------------------------------------------- frontend fixture

def build_insights_fixture(client, ai, monkeypatch):
    """The real responses the page renders: none, available (one item left
    out), outdated and unavailable. Times are fixed so the file is stable."""
    # Phase 4A: a fake key, so "AI configured" no longer depends on the
    # machine's backend/.env (test processes do not read it any more).
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key-123")
    job_id = save_job()
    views = {"none": get_insight(client, job_id)}
    ai.reply = {**GOOD, "next_steps": GOOD["next_steps"] + [{"text": "You have a 90% chance of an interview."}]}
    views["available"] = post_insight(client, job_id).json()
    assert client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                       json={"skill": "PostgreSQL", "action": "exclude"}).status_code == 200
    views["outdated"] = get_insight(client, job_id)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    other = save_job(JOB_TEXT + "\nAlso Go.", title="Backend Intern")
    views["unavailable"] = get_insight(client, other)
    for view in views.values():
        if view.get("insight"):
            view["insight"]["created_at"] = "2026-12-18T10:00:00"
    return views


def test_frontend_insights_fixture_is_this_backends_real_response(student, ai, monkeypatch):
    import os
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "insights_3f.json"
    built = json.loads(json.dumps(build_insights_fixture(student, ai, monkeypatch)))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        path.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    assert built == json.loads(path.read_text(encoding="utf-8")), "Regenerate with UPDATE_FIXTURES=1"
    assert [built[k]["state"] for k in ("none", "available", "outdated", "unavailable")] == \
        ["none", "available", "outdated", "unavailable"]
    assert built["available"]["insight"]["content"]["rejected"], "one item is left out and listed"
    assert "@" not in json.dumps(built) and "sk-" not in json.dumps(built)


def test_the_old_one_step_analysis_is_retired(client):
    # Phase 3F, Decision 3: retired from the pages. Phase 3G.1: retired
    # (410 Gone, nothing sent), still listed as deprecated so old scripts
    # get a clear answer naming the insights.
    for path in ("/discovered-jobs/{job_id}/reanalyze", "/ai-match"):
        operation = client.get("/openapi.json").json()["paths"][path]["post"]
        assert operation.get("deprecated") is True
    response = client.post("/discovered-jobs/999999/reanalyze")
    assert response.status_code == 410 and "career insights" in response.json()["error"]["message"]
    response = client.post("/ai-match?confirm=true", json={"title": "Analyst", "company": "Example", "description": "Python and SQL."})
    assert response.status_code == 410
