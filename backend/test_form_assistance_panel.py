"""
Phase 1, step 6: the Form Assistance panel on the Applications page.

Backend guarantees the panel relies on:
- Drafts are made only by POST /applications/{id}/form-assistance;
  no read-only page (profile, applications, dashboard...) calls the AI.
- Generating drafts never changes the application (stays Saved /
  Preparing, no applied date) and never submits anything.
- Sensitive questions are always USER INPUT REQUIRED; anything the
  user (or anyone) sends in a request body is ignored and never
  reaches the AI.
- Malformed or empty AI replies give a safe 502, never raw AI text.
"""

import json
from types import SimpleNamespace

import pytest

from database import database
from services import ai_service
from services.ai_service import (
    DRAFTABLE_FORM_FIELDS,
    SENSITIVE_FORM_FIELDS,
    USER_INPUT_REQUIRED,
    enforce_form_answer_safety,
)


PROFILE = {
    "name": "Jordan Sample",
    "email": "jordan.sample@example.org",
    "phone": "(410) 555-0142",
    "linkedin_url": "https://linkedin.com/in/jordan-sample-test",
    "github_url": "https://github.com/jordan-sample-test",
    "portfolio_url": None,
    "education": "BS Computer Science",
    "skills": ["Python", "FastAPI"],
    "resume_text": (
        "Jordan Sample\njordan.sample@example.org | (410) 555-0142\n"
        "linkedin.com/in/jordan-sample-test\n"
        "Built a FastAPI job tracker in Python."
    ),
}

GOOD_DRAFTS = {
    "short_professional_summary": "CS student who builds Python tools.",
    "why_this_role": "I enjoy backend development with FastAPI.",
    "why_this_company": "Example Tech builds developer tools.",
    "relevant_experience": "Built a FastAPI job tracker.",
    "projects_to_highlight": ["Job tracker"],
    "skills_to_highlight": ["Python", "FastAPI"],
    "strengths": ["Learns new frameworks quickly"],
    "additional_information": "I documented and tested my projects.",
}


class FakeAI:
    """Records every prompt; returns the given text."""

    def __init__(self, reply):
        self.reply = reply
        self.prompts = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.prompts.append(kwargs["input"])
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(output_text=self.reply, model="test-model")


@pytest.fixture
def fake_ai(monkeypatch):
    def install(reply):
        ai = FakeAI(reply if isinstance(reply, (str, Exception)) else json.dumps(reply))
        monkeypatch.setattr(ai_service, "_get_client", lambda: ai)
        return ai

    return install


@pytest.fixture
def with_profile(main_module, monkeypatch):
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: dict(PROFILE))


def add_application(status="Saved", **changes):
    values = {
        "title": "Backend Intern",
        "company": "Example Tech",
        "description": "Python, FastAPI and SQL.",
        "status": status,
        "job_url": "https://example.org/jobs/1",
    }
    values.update(changes)
    return database.save_application_to_db(**values)


def row(application_id):
    return dict(database.get_application_by_id(application_id))


def generate(client, application_id, **kwargs):
    return client.post(f"/applications/{application_id}/form-assistance?confirm=true", **kwargs)


# ---------------------------------------------------------
# Generating drafts never changes the application
# ---------------------------------------------------------

@pytest.mark.parametrize("status", ["Saved", "Preparing"])
def test_generating_drafts_does_not_change_the_application(
    client, with_profile, fake_ai, status
):
    application_id = add_application(status=status)
    before = row(application_id)
    ai = fake_ai(GOOD_DRAFTS)

    response = generate(client, application_id)

    assert response.status_code == 200
    assert row(application_id) == before
    assert row(application_id)["status"] == status
    assert row(application_id)["date_applied"] is None
    assert len(ai.prompts) == 1


def test_generating_drafts_twice_still_changes_nothing(client, with_profile, fake_ai):
    application_id = add_application()
    before = row(application_id)
    ai = fake_ai(GOOD_DRAFTS)

    generate(client, application_id)
    generate(client, application_id)

    assert row(application_id) == before
    assert len(ai.prompts) == 2  # one request per explicit click


def test_response_has_every_panel_field(client, with_profile, fake_ai):
    fake_ai(GOOD_DRAFTS)

    answers = generate(client, add_application()).json()["answers"]

    for field, value in GOOD_DRAFTS.items():
        assert answers[field] == value
    for field in SENSITIVE_FORM_FIELDS:
        assert answers[field] == USER_INPUT_REQUIRED
    assert answers["review_warnings"] == []


# ---------------------------------------------------------
# Read-only pages never call the AI
# ---------------------------------------------------------

def test_opening_pages_never_calls_the_ai(client, with_profile, fake_ai):
    application_id = add_application()
    ai = fake_ai(GOOD_DRAFTS)

    for path in [
        "/profile",
        "/applications",
        f"/applications/{application_id}/analysis",
        "/applications/status-review",
        "/dashboard",
    ]:
        assert client.get(path).status_code in (200, 404), path

    assert ai.prompts == []


# ---------------------------------------------------------
# Sensitive-field protection
# ---------------------------------------------------------

def test_answers_in_the_request_body_are_ignored(client, with_profile, fake_ai):
    ai = fake_ai(GOOD_DRAFTS)
    secret_answers = {
        "work_authorization": "Yes - citizen-zx81",
        "visa_sponsorship": "Never-zx82",
        "salary_expectations": "$77-zx83",
        "relocation_willingness": "Yes-zx84",
        "demographic_questions": "Declined-zx85",
        "legal_attestations": "I agree-zx86",
    }

    response = generate(client, add_application(), json=secret_answers)

    assert response.status_code == 200
    body = json.dumps(response.json())
    prompt = ai.prompts[0]
    for value in secret_answers.values():
        assert value not in prompt
        assert value not in body
    for field in SENSITIVE_FORM_FIELDS:
        assert response.json()["answers"][field] == USER_INPUT_REQUIRED


def test_ai_guesses_for_sensitive_fields_are_replaced(client, with_profile, fake_ai):
    fake_ai({
        **GOOD_DRAFTS,
        "work_authorization": "Yes, authorized-q1",
        "visa_sponsorship": "No-q2",
        "salary_expectations": "$40/hour-q3",
        "legal_attestations": "I agree-q4",
        "gender": "q5",
    })

    response = generate(client, add_application())

    body = json.dumps(response.json())
    for marker in ["-q1", "-q2", "-q3", "-q4", "q5"]:
        assert marker not in body
    assert "gender" not in response.json()["answers"]


def test_contact_details_are_not_sent_to_the_ai(client, with_profile, fake_ai):
    ai = fake_ai(GOOD_DRAFTS)

    generate(client, add_application())

    prompt = ai.prompts[0]
    for value in ["Jordan Sample", "jordan.sample@example.org", "555-0142",
                  "jordan-sample-test"]:
        assert value not in prompt
    assert "Built a FastAPI job tracker" in prompt


@pytest.mark.parametrize("field, text, topic", [
    ("strengths", ["Willing to relocate anywhere"], "relocation"),
    ("additional_information", "I will not need visa sponsorship.", "visa sponsorship"),
    ("why_this_role", "As a US citizen I can start now.", "work authorization / citizenship"),
])
def test_sensitive_topics_in_drafts_create_review_warnings(
    client, with_profile, fake_ai, field, text, topic
):
    fake_ai({**GOOD_DRAFTS, field: text})

    warnings = generate(client, add_application()).json()["answers"]["review_warnings"]

    assert {"field": field, "topic": topic} in [
        {"field": w["field"], "topic": w["topic"]} for w in warnings
    ]


def test_new_draft_fields_are_type_checked():
    result = enforce_form_answer_safety({
        "strengths": "not a list",
        "additional_information": ["not", "text"],
    })

    assert result["strengths"] == []
    assert result["additional_information"] == ""
    assert set(DRAFTABLE_FORM_FIELDS) >= {"strengths", "additional_information"}


def test_prompt_lists_the_new_fields_and_keeps_the_rules(client, with_profile, fake_ai):
    ai = fake_ai(GOOD_DRAFTS)

    generate(client, add_application())

    prompt = ai.prompts[0]
    assert '"strengths": []' in prompt
    assert '"additional_information": ""' in prompt
    assert '"work_authorization": "USER INPUT REQUIRED"' in prompt
    assert "Never invent" in prompt


# ---------------------------------------------------------
# Malformed AI replies
# ---------------------------------------------------------

@pytest.mark.parametrize("reply", [
    "Sure! Work authorization: Yes-m1. Here are your answers.",
    json.dumps(["Yes-m1"]),
    json.dumps("Yes-m1"),
    json.dumps({}),
    json.dumps({"work_authorization": "Yes-m1", "salary_expectations": "$1-m1"}),
    json.dumps({field: 123 for field in DRAFTABLE_FORM_FIELDS}),
    json.dumps({"why_this_role": "", "strengths": [], "skills_to_highlight": ["", " "]}),
    "",
])
def test_malformed_ai_replies_are_a_safe_502(client, with_profile, fake_ai, reply):
    application_id = add_application()
    before = row(application_id)
    fake_ai(reply)

    response = generate(client, application_id)

    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "ai_response_invalid"
    assert "m1" not in json.dumps(response.json())
    assert row(application_id) == before


def test_partial_but_usable_reply_is_accepted(client, with_profile, fake_ai):
    fake_ai({"why_this_role": "I like APIs.", "strengths": "wrong type"})

    response = generate(client, add_application())

    assert response.status_code == 200
    answers = response.json()["answers"]
    assert answers["why_this_role"] == "I like APIs."
    assert answers["strengths"] == []
    assert answers["additional_information"] == ""


def test_ai_crash_does_not_leak_details(client, with_profile, fake_ai):
    application_id = add_application()
    before = row(application_id)
    fake_ai(RuntimeError("secret-internal-detail sk-test-123"))

    response = client.post(f"/applications/{application_id}/form-assistance?confirm=true")

    assert response.status_code == 500
    assert "secret-internal-detail" not in response.text
    assert "sk-test" not in response.text
    assert row(application_id) == before


# ---------------------------------------------------------
# Missing data
# ---------------------------------------------------------

def test_unknown_application_is_404_without_ai(client, with_profile, fake_ai):
    ai = fake_ai(GOOD_DRAFTS)

    response = generate(client, 99999)

    assert response.status_code == 404
    assert ai.prompts == []


def test_no_resume_is_an_error_without_ai(client, main_module, monkeypatch, fake_ai):
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: None)
    ai = fake_ai(GOOD_DRAFTS)

    response = generate(client, add_application())

    assert response.status_code == 400
    assert ai.prompts == []


def test_missing_profile_fields_stay_missing(client, with_profile, fake_ai):
    fake_ai({
        **GOOD_DRAFTS,
        "additional_information": "GitHub: [GitHub]. Site: [website].",
    })

    response = generate(client, add_application()).json()

    # GitHub is saved, so it is filled in; no portfolio is saved, so
    # the placeholder stays for the user to see - nothing is invented.
    assert response["answers"]["additional_information"] == (
        "GitHub: https://github.com/jordan-sample-test. Site: [website]."
    )
    assert "portfolio_url" in response["missing_contact_fields"]


# ---------------------------------------------------------
# The server enforces the Saved / Preparing rule too
# ---------------------------------------------------------

@pytest.mark.parametrize("status", ["Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn"])
def test_form_assistance_is_refused_after_preparation(client, monkeypatch, status):
    calls = []
    monkeypatch.setattr(
        ai_service, "_get_client",
        lambda: calls.append("AI") or (_ for _ in ()).throw(AssertionError("AI called")),
    )
    application_id = database.save_application_to_db(
        title="Backend Intern", company="Example Tech",
        description="Python", status=status,
    )

    response = client.post(f"/applications/{application_id}/form-assistance?confirm=true")

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "form_assistance_not_available"
    assert status in error["message"]
    assert calls == []  # refused before any AI request
    assert database.get_application_by_id(application_id)["status"] == status


@pytest.mark.parametrize("status", ["Saved", "Preparing"])
def test_form_assistance_status_check_allows_preparation(client, status):
    application_id = database.save_application_to_db(
        title="Backend Intern", company="Example Tech",
        description="Python", status=status,
    )

    # No resume yet: the status check passes and the next check answers.
    response = client.post(f"/applications/{application_id}/form-assistance?confirm=true")

    assert response.json()["error"]["code"] == "resume_required"
