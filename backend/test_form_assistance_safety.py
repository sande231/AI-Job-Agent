"""
Tests that application form assistance never returns an AI-guessed
answer to a sensitive or legal question.

OpenAI is never called: a fake client returns the "AI" text, and a
safety net fails the test if the real client is requested.
"""

import json
from types import SimpleNamespace

import pytest

from testing_consent import ConsentingClient

from services import ai_service
from services.ai_service import (
    DRAFTABLE_FORM_FIELDS,
    SENSITIVE_FORM_FIELDS,
    USER_INPUT_REQUIRED,
    enforce_form_answer_safety,
    find_sensitive_mentions,
    generate_application_form_answers,
)


# An AI response that breaks every rule: it answers all the
# sensitive questions and invents extra sensitive fields.
UNSAFE_AI_ANSWERS = {
    "why_this_role": "I enjoy building backend APIs with Python.",
    "why_this_company": "Example Tech builds developer tools I use.",
    "relevant_experience": "Built a FastAPI job tracker.",
    "projects_to_highlight": ["AI Job Agent", "Study Buddy"],
    "skills_to_highlight": ["Python", "FastAPI"],
    "short_professional_summary": "CS student focused on AI.",
    "strengths": ["Learns new frameworks quickly"],
    "additional_information": "Built and deployed a full-stack app.",
    "work_authorization": "Yes, I am authorized to work in the US.",
    "visa_sponsorship": "No sponsorship needed.",
    "demographic_questions": "Prefer not to say.",
    "legal_attestations": "I agree.",
    "salary_expectations": "$40/hour",
    "relocation_willingness": "Yes",
    "gender": "Male",
    "criminal_history": "None",
}


def _fake_client(ai_text):
    """A stand-in for the OpenAI client that returns ai_text."""
    responses = SimpleNamespace(
        create=lambda **kwargs: SimpleNamespace(output_text=ai_text)
    )

    return SimpleNamespace(responses=responses)


@pytest.fixture(autouse=True)
def block_real_openai(monkeypatch):
    def blocked():
        raise AssertionError("Test tried to call the real OpenAI API")

    monkeypatch.setattr(ai_service, "_get_client", blocked)


def _use_fake_ai(monkeypatch, ai_text):
    monkeypatch.setattr(
        ai_service,
        "_get_client",
        lambda: _fake_client(ai_text),
    )


# ---------------------------------------------------------
# enforce_form_answer_safety
# ---------------------------------------------------------

def test_sensitive_fields_are_always_user_input_required():
    result = enforce_form_answer_safety(dict(UNSAFE_AI_ANSWERS))

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED


def test_sensitive_fields_added_even_if_ai_leaves_them_out():
    result = enforce_form_answer_safety({"why_this_role": "Draft"})

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED

    assert result["user_input_required"] == SENSITIVE_FORM_FIELDS


def test_extra_fields_invented_by_ai_are_dropped():
    result = enforce_form_answer_safety(dict(UNSAFE_AI_ANSWERS))

    assert "gender" not in result
    assert "criminal_history" not in result

    expected_keys = (
        set(DRAFTABLE_FORM_FIELDS)
        | set(SENSITIVE_FORM_FIELDS)
        | {"user_input_required", "review_warnings"}
    )

    assert set(result) == expected_keys


def test_drafted_answers_are_kept_unchanged():
    result = enforce_form_answer_safety(dict(UNSAFE_AI_ANSWERS))

    for field in DRAFTABLE_FORM_FIELDS:
        assert result[field] == UNSAFE_AI_ANSWERS[field]


def test_wrong_types_fall_back_to_empty_values():
    result = enforce_form_answer_safety({
        "why_this_role": ["not", "a", "string"],
        "relevant_experience": None,
        "projects_to_highlight": "not a list",
        "skills_to_highlight": ["Python", "", "  ", 42],
    })

    assert result["why_this_role"] == ""
    assert result["relevant_experience"] == ""
    assert result["projects_to_highlight"] == []
    assert result["skills_to_highlight"] == ["Python", "42"]


def test_list_items_that_are_objects_become_text():
    result = enforce_form_answer_safety({
        "projects_to_highlight": [
            {"name": "AI Job Agent", "reason": "Uses FastAPI"},
        ],
    })

    assert result["projects_to_highlight"] == [
        "AI Job Agent - Uses FastAPI"
    ]


@pytest.mark.parametrize("bad_input", [None, [], "text", 5])
def test_non_dictionary_input_gives_safe_empty_answers(bad_input):
    result = enforce_form_answer_safety(bad_input)

    assert result["why_this_role"] == ""
    assert result["skills_to_highlight"] == []

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED


# ---------------------------------------------------------
# review_warnings for sensitive topics inside drafts
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "text,topic",
    [
        ("I am authorized to work in the US.", "work authorization / citizenship"),
        ("As a U.S. citizen I can start soon.", "work authorization / citizenship"),
        ("I will not need visa sponsorship.", "visa sponsorship"),
        ("I am open to relocation.", "relocation"),
        ("My salary expectation is flexible.", "salary"),
        ("As a veteran, I bring discipline.", "demographics"),
    ],
)
def test_sensitive_topic_in_draft_creates_warning(text, topic):
    result = enforce_form_answer_safety({"relevant_experience": text})

    warnings = result["review_warnings"]

    assert {"field": "relevant_experience", "topic": topic} in [
        {"field": w["field"], "topic": w["topic"]} for w in warnings
    ]

    # The draft itself is not changed - the user decides.
    assert result["relevant_experience"] == text


def test_sensitive_topic_in_list_field_creates_warning():
    warnings = find_sensitive_mentions({
        "skills_to_highlight": ["Python", "Willing to relocate"],
    })

    assert [w["topic"] for w in warnings] == ["relocation"]


def test_clean_drafts_have_no_warnings():
    result = enforce_form_answer_safety({
        "why_this_role": (
            "I want to embrace backend work and trace bugs in "
            "distributed systems."
        ),
        "skills_to_highlight": ["Python", "FastAPI", "SQL"],
    })

    assert result["review_warnings"] == []


# ---------------------------------------------------------
# generate_application_form_answers (fake AI)
# ---------------------------------------------------------

def _generate():
    return generate_application_form_answers(
        resume_text="resume",
        job_title="Software Engineering Intern",
        company="Example Tech",
        job_description="Python, FastAPI",
    )


def test_generated_answers_override_ai_sensitive_guesses(monkeypatch):
    _use_fake_ai(monkeypatch, json.dumps(UNSAFE_AI_ANSWERS))

    result = _generate()

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED

    assert "gender" not in result
    assert result["why_this_role"] == UNSAFE_AI_ANSWERS["why_this_role"]


def test_invalid_ai_json_is_safe_and_hides_raw_text(monkeypatch):
    _use_fake_ai(
        monkeypatch,
        "Sure! Work authorization: Yes. Sponsorship: No.",
    )

    result = _generate()

    assert result["error"] == "AI returned an invalid JSON response."
    assert "raw_response" not in result
    assert "Sponsorship: No" not in json.dumps(result)

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED


def test_ai_json_that_is_not_an_object_is_safe(monkeypatch):
    _use_fake_ai(monkeypatch, json.dumps(["Yes, authorized"]))

    result = _generate()

    assert "error" in result

    for field in SENSITIVE_FORM_FIELDS:
        assert result[field] == USER_INPUT_REQUIRED


# ---------------------------------------------------------
# POST /applications/{id}/form-assistance
# ---------------------------------------------------------

def test_form_assistance_endpoint_returns_only_safe_answers(
    monkeypatch,
    main_module,
):
    from fastapi.testclient import TestClient

    _use_fake_ai(monkeypatch, json.dumps(UNSAFE_AI_ANSWERS))

    monkeypatch.setattr(
        main_module,
        "get_application_by_id",
        lambda application_id: {
            "id": application_id,
            "title": "Software Engineering Intern",
            "company": "Example Tech",
            "description": "Python, FastAPI",
            "status": "Saved",
        },
    )
    monkeypatch.setattr(
        main_module,
        "load_candidate_profile",
        lambda: {"name": "Test User", "resume_text": "resume"},
    )

    # No "with" block: startup events (the scheduler) do not run.
    client = ConsentingClient(main_module.app)

    response = client.post("/applications/7/form-assistance?confirm=true")

    assert response.status_code == 200

    answers = response.json()["answers"]

    for field in SENSITIVE_FORM_FIELDS:
        assert answers[field] == USER_INPUT_REQUIRED

    assert "gender" not in answers
    assert answers["user_input_required"] == SENSITIVE_FORM_FIELDS


def test_form_answers_drop_invented_personal_claims(monkeypatch, main_module):
    from fastapi.testclient import TestClient

    invented = {
        **UNSAFE_AI_ANSWERS,
        "relevant_experience": "I built a FastAPI job tracker. It cut costs by 45% at Initech.",
        "strengths": ["Learns new frameworks quickly", "I managed a team of eight engineers."],
    }
    _use_fake_ai(monkeypatch, json.dumps(invented))
    monkeypatch.setattr(
        main_module, "get_application_by_id",
        lambda application_id: {"id": application_id, "title": "Software Engineering Intern", "company": "Example Tech", "description": "Python, FastAPI", "status": "Saved"},
    )
    monkeypatch.setattr(main_module, "load_candidate_profile", lambda: {"name": "Test User", "resume_text": "Built a FastAPI job tracker in Python."})

    response = ConsentingClient(main_module.app).post("/applications/7/form-assistance?confirm=true")
    assert response.status_code == 200
    body = response.json()
    assert body["answers"]["relevant_experience"] == "I built a FastAPI job tracker."
    assert body["answers"]["strengths"] == ["Learns new frameworks quickly"]
    for field in SENSITIVE_FORM_FIELDS:
        assert body["answers"][field] == USER_INPUT_REQUIRED
    assert body["warnings"][0]["removed"] == 2
