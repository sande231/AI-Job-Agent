"""
Regression tests for HTTP status codes and the standard error format.

Every error response must look like:

    {"error": {"status": ..., "code": ..., "message": ..., ["details"]}}

and must never contain internal details (exception text, API keys,
file paths).

Safety:
- Each test runs against a brand-new SQLite database in a temp folder.
- OpenAI, Adzuna and Gmail are blocked; tests use fakes instead.
- The email scheduler never starts (no "with TestClient(...)").
"""

import io
import json
import logging
from types import SimpleNamespace

import openai
import pytest
import requests
from fastapi.testclient import TestClient
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError as GmailHttpError
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from database import database
from errors import ServiceNotConfiguredError
from models.resume_profile import ResumeProfile
from services import ai_service, email_service, job_discovery_service


ORIGINAL_GET_CLIENT = ai_service._get_client
ORIGINAL_GET_GMAIL_SERVICE = email_service.get_gmail_service

FRONTEND_ORIGIN = "http://localhost:5173"

GOOD_ANALYSIS = {
    "match_score": 0,
    "score_breakdown": {
        "technical_skills": 30,
        "experience_projects": 20,
        "education": 10,
        "role_relevance": 8,
        "preferred_qualifications": 5,
    },
    "matching_skills": ["Python"],
    "missing_skills": ["Go"],
    "strengths": ["APIs"],
    "gaps": ["Cloud"],
    "recommendation": "Apply",
}


# ---------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------

# block_external_services (autouse) and client come from conftest.py.



# Phase 3B: a posting must say enough about the job to be analyzed
# ("Python" alone is now "not enough information", with no AI call).
REALISTIC_JOB_TEXT = "Build Python services and SQL reports for the analytics group, write tests and document the APIs."


def fake_ai(monkeypatch, ai_text):
    responses = SimpleNamespace(
        create=lambda **kwargs: SimpleNamespace(output_text=ai_text)
    )

    monkeypatch.setattr(
        ai_service,
        "_get_client",
        lambda: SimpleNamespace(responses=responses),
    )


def failing_ai(monkeypatch, exception):
    def create(**kwargs):
        raise exception

    responses = SimpleNamespace(create=create)

    monkeypatch.setattr(
        ai_service,
        "_get_client",
        lambda: SimpleNamespace(responses=responses),
    )


def make_exception(cls, message="internal detail sk-secret-123"):
    """Create a library exception without its complex constructor."""
    exception = cls.__new__(cls)
    Exception.__init__(exception, message)
    return exception


def save_resume():
    database.save_resume_profile_to_db(
        ResumeProfile(
            name="Test User",
            education="BS Computer Science",
            career_goal="Software internship",
            skills=["Python"],
            experience=[],
            projects=[],
            email="test@example.org",
            phone="555-555-5555",
            linkedin_url="https://linkedin.com/in/test",
        ),
        "Test User resume text with Python and FastAPI",
    )


def add_application(status="Applied"):
    return database.save_application_to_db(
        title="Software Engineering Intern",
        company="Example Tech",
        description="Python, FastAPI",
        status=status,
    )


def add_discovered_job(
    status="Discovered",
    job_url="https://boards.greenhouse.io/example/jobs/1",
    **analysis,
):
    return database.save_discovered_job_to_db(
        title="Backend Intern",
        company="Example Tech",
        # Phase 3B: enough text to be analyzed ("Python, FastAPI" alone is
        # now "not enough information", with no AI call).
        description="Build Python and FastAPI services, write tests and document the endpoints for the platform group.",
        location="Remote",
        job_url=job_url,
        source="Test",
        match_score=80,
        status=status,
        **analysis,
    )


def make_pdf(text=None):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): font,
            }),
        })

        stream = DecodedStreamObject()
        stream.set_data(
            f"BT /F1 12 Tf 72 712 Td ({text}) Tj ET".encode()
        )
        page[NameObject("/Contents")] = writer._add_object(stream)

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def assert_error(response, status, code):
    """Check the standard error shape, status and code."""
    assert response.status_code == status, response.text

    body = response.json()

    assert set(body) == {"error"}
    assert body["error"]["status"] == status
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]

    return body["error"]


# ---------------------------------------------------------
# Generic errors: unknown route, wrong method, bad input, crashes
# ---------------------------------------------------------

def test_unknown_route_returns_standard_404(client):
    assert_error(client.get("/does-not-exist"), 404, "route_not_found")


def test_wrong_method_returns_standard_405(client):
    response = client.get("/applications/1/status")

    assert_error(response, 405, "method_not_allowed")
    assert "PUT" in response.headers.get("allow", "")


def test_non_numeric_id_returns_422_with_field(client):
    error = assert_error(
        client.put("/applications/abc/notes", json={"notes": "x"}),
        422,
        "validation_error",
    )

    assert {"field": "application_id"}.items() <= error["details"][0].items()


def test_malformed_json_body_returns_422(client):
    response = client.put(
        "/applications/1/notes",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )

    assert_error(response, 422, "validation_error")


def test_validation_error_does_not_echo_submitted_values(client):
    response = client.post("/applications", json={
        "title": "Intern",
        "company": "Example",
        "description": "Python",
        "status": "my-private-value-12345",
    })

    assert_error(response, 422, "validation_error")
    assert "my-private-value-12345" not in response.text


def test_unexpected_error_returns_generic_500(
    client,
    main_module,
    monkeypatch,
    caplog,
):
    def crash():
        raise RuntimeError(
            "db at /Users/someone/secret.db token=sk-secret-123"
        )

    monkeypatch.setattr(main_module, "get_applications_from_db", crash)

    with caplog.at_level(logging.ERROR, logger="ai_job_agent"):
        response = client.get("/applications")

    error = assert_error(response, 500, "internal_error")

    assert "secret" not in response.text
    assert "RuntimeError" not in response.text
    assert "Traceback" not in response.text
    assert "try again" in error["message"]

    # The details are kept for the developer in the server log.
    assert "Unexpected error on GET /applications" in caplog.text


def test_error_responses_keep_cors_headers(
    client,
    main_module,
    monkeypatch,
):
    headers = {"Origin": FRONTEND_ORIGIN}

    not_found = client.delete("/applications/999", headers=headers)

    assert not_found.status_code == 404
    assert (
        not_found.headers["access-control-allow-origin"]
        == FRONTEND_ORIGIN
    )

    def crash():
        raise RuntimeError("boom")

    monkeypatch.setattr(main_module, "get_applications_from_db", crash)

    server_error = client.get("/applications", headers=headers)

    assert server_error.status_code == 500
    assert (
        server_error.headers["access-control-allow-origin"]
        == FRONTEND_ORIGIN
    )


# ---------------------------------------------------------
# Applications
# ---------------------------------------------------------

def test_create_application_with_unknown_status_is_422(client):
    response = client.post("/applications", json={
        "title": "Intern",
        "company": "Example",
        "description": "Python",
        "status": "Hired",
    })

    error = assert_error(response, 422, "validation_error")

    assert error["details"][0]["field"] == "status"
    assert "Saved" in error["details"][0]["message"]
    assert database.get_applications_from_db() == []


def test_create_application_missing_field_is_422(client):
    error = assert_error(
        client.post("/applications", json={"company": "Example"}),
        422,
        "validation_error",
    )

    fields = {detail["field"] for detail in error["details"]}

    assert {"title", "description"} <= fields


def test_create_application_still_works(client):
    response = client.post("/applications", json={
        "title": "Intern",
        "company": "Example",
        "description": "Python",
        "status": " Applied ",
    })

    assert response.status_code == 200

    applications = database.get_applications_from_db()

    assert len(applications) == 1
    assert applications[0]["status"] == "Applied"


def test_update_status_of_missing_application_is_404(client):
    error = assert_error(
        client.put("/applications/999/status", json={"status": "Offer"}),
        404,
        "application_not_found",
    )

    assert "999" in error["message"]


def test_update_status_with_unknown_status_is_422(client):
    application_id = add_application()

    assert_error(
        client.put(
            f"/applications/{application_id}/status",
            json={"status": "Hired"},
        ),
        422,
        "validation_error",
    )

    assert (
        database.get_application_by_id(application_id)["status"]
        == "Applied"
    )


def test_update_status_still_works(client):
    application_id = add_application()

    response = client.put(
        f"/applications/{application_id}/status",
        json={"status": " Offer "},
    )

    assert response.status_code == 200
    assert response.json()["new_status"] == "Offer"
    assert (
        database.get_application_by_id(application_id)["status"]
        == "Offer"
    )


def test_update_notes_of_missing_application_is_404(client):
    assert_error(
        client.put("/applications/999/notes", json={"notes": "x"}),
        404,
        "application_not_found",
    )


def test_delete_missing_application_is_404(client):
    assert_error(
        client.delete("/applications/999"),
        404,
        "application_not_found",
    )


def test_delete_application_still_works(client):
    application_id = add_application()

    assert client.delete(f"/applications/{application_id}").status_code == 200
    assert database.get_application_by_id(application_id) is None


def test_schedule_interview_for_missing_application_is_404(client):
    assert_error(
        client.put(
            "/applications/999/interview",
            json={"interview_date": "2099-01-01 10:00"},
        ),
        404,
        "application_not_found",
    )


@pytest.mark.parametrize(
    "bad_date",
    ["tomorrow", "2099-13-01 10:00", "01/02/2099 10:00", ""],
)
def test_schedule_interview_with_bad_date_is_422(client, bad_date):
    application_id = add_application()

    assert_error(
        client.put(
            f"/applications/{application_id}/interview",
            json={"interview_date": bad_date},
        ),
        422,
        "validation_error",
    )

    # Nothing changed.
    application = database.get_application_by_id(application_id)

    assert application["status"] == "Applied"
    assert application["interview_date"] is None


def test_schedule_interview_normalizes_date(client):
    application_id = add_application()

    response = client.put(
        f"/applications/{application_id}/interview",
        json={"interview_date": "2099-01-01T10:30"},
    )

    assert response.status_code == 200
    assert response.json()["interview_date"] == "2099-01-01 10:30:00"

    upcoming = client.get("/interviews/upcoming").json()["interviews"]

    assert [item["id"] for item in upcoming] == [application_id]


# ---------------------------------------------------------
# AI features for an application
# ---------------------------------------------------------

AI_APPLICATION_ROUTES = [
    "generate-materials",
    "interview-prep",
    "form-assistance",
]


@pytest.mark.parametrize("route", AI_APPLICATION_ROUTES)
def test_ai_route_for_missing_application_is_404(client, route):
    save_resume()

    assert_error(
        client.post(f"/applications/999/{route}?confirm=true"),
        404,
        "application_not_found",
    )


@pytest.mark.parametrize("route", AI_APPLICATION_ROUTES)
def test_ai_route_without_resume_is_400(client, route):
    application_id = add_application("Preparing")

    error = assert_error(
        client.post(f"/applications/{application_id}/{route}?confirm=true"),
        400,
        "resume_required",
    )

    assert "Profile" in error["message"]


@pytest.mark.parametrize("route", AI_APPLICATION_ROUTES)
def test_ai_route_with_unusable_ai_answer_is_502(
    client,
    monkeypatch,
    route,
):
    save_resume()
    application_id = add_application("Preparing")
    fake_ai(monkeypatch, "Sorry, I cannot produce JSON today.")

    response = client.post(f"/applications/{application_id}/{route}?confirm=true")

    assert_error(response, 502, "ai_response_invalid")
    assert "Sorry, I cannot" not in response.text


@pytest.mark.parametrize(
    "route,ai_answer,result_key",
    [
        (
            "generate-materials",
            {"cover_letter": "Dear team", "resume_suggestions": [],
             "skills_to_emphasize": ["Python"]},
            "materials",
        ),
        (
            "interview-prep",
            {"likely_interview_questions": ["Why us?"]},
            "preparation",
        ),
        (
            "form-assistance",
            {"why_this_role": "I like APIs."},
            "answers",
        ),
    ],
)
def test_ai_route_still_works(
    client,
    monkeypatch,
    route,
    ai_answer,
    result_key,
):
    save_resume()
    application_id = add_application("Preparing")
    fake_ai(monkeypatch, json.dumps(ai_answer))

    response = client.post(f"/applications/{application_id}/{route}?confirm=true")

    assert response.status_code == 200
    assert result_key in response.json()


def test_missing_openai_key_is_503_without_naming_secrets(
    client,
    monkeypatch,
    caplog,
):
    save_resume()
    application_id = add_application()

    monkeypatch.setattr(ai_service, "_get_client", ORIGINAL_GET_CLIENT)
    monkeypatch.setattr(ai_service, "_client", None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with caplog.at_level(logging.ERROR, logger="ai_job_agent"):
        response = client.post(
            f"/applications/{application_id}/interview-prep?confirm=true"
        )

    assert_error(response, 503, "ai_service_not_configured")
    assert "OPENAI_API_KEY" not in response.text
    assert "OPENAI_API_KEY" in caplog.text


@pytest.mark.parametrize(
    "exception_class,status,code",
    [
        (openai.AuthenticationError, 503, "ai_service_not_configured"),
        (openai.PermissionDeniedError, 503, "ai_service_not_configured"),
        (openai.RateLimitError, 503, "ai_service_busy"),
        (openai.APIConnectionError, 503, "ai_service_unavailable"),
        # Phase 3G: a timeout is 504 (not 503) and says billing may be unknown.
        (openai.APITimeoutError, 504, "ai_service_timeout"),
        (openai.InternalServerError, 502, "ai_service_error"),
    ],
)
def test_openai_failures_map_to_friendly_errors(
    client,
    monkeypatch,
    exception_class,
    status,
    code,
):
    save_resume()
    application_id = add_application()
    failing_ai(monkeypatch, make_exception(exception_class))

    response = client.post(
        f"/applications/{application_id}/generate-materials?confirm=true"
    )

    assert_error(response, status, code)
    assert "sk-secret" not in response.text


def test_reanalyze_with_ai_answer_missing_breakdown_is_502_not_500(
    client, monkeypatch
):
    """
    Found in Step 3: a reply without score_breakdown crashed (500).
    Since Step 4 such a reply is an unusable analysis: 502, and the
    job's saved analysis is left unchanged.
    """
    save_resume()
    job_id = add_discovered_job()
    before = database.get_discovered_job_by_id(job_id)
    fake_ai(monkeypatch, json.dumps({"recommendation": "Apply"}))

    response = client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true")

    assert_error(response, 502, "ai_response_invalid")
    assert database.get_discovered_job_by_id(job_id) == before


def test_ai_match_without_resume_is_400(client):
    assert_error(
        client.post("/ai-match?confirm=true", json={
            "title": "Intern",
            "company": "Example",
            "description": "Python",
        }),
        400,
        "resume_required",
    )


def test_ai_match_with_unusable_ai_answer_is_502(client, monkeypatch):
    save_resume()
    fake_ai(monkeypatch, "not json")

    assert_error(
        client.post("/ai-match?confirm=true", json={
            "title": "Intern",
            "company": "Example",
            "description": REALISTIC_JOB_TEXT,
        }),
        502,
        "ai_response_invalid",
    )


def test_keyword_match_with_no_skills_is_422(client):
    error = assert_error(
        client.post("/match-job", json={
            "profile": {
                "name": "Test",
                "education": "BS",
                "career_goal": "Intern",
                "skills": [],
            },
            "job": {
                "title": "Intern",
                "company": "Example",
                "description": "Python",
            },
        }),
        422,
        "validation_error",
    )

    assert error["details"][0]["field"] == "profile.skills"


# ---------------------------------------------------------
# Discovered jobs
# ---------------------------------------------------------

def test_save_duplicate_discovered_job_is_409(client):
    job = {
        "title": "Backend Intern",
        "company": "Example Tech",
        "description": "Python",
        "location": "Remote",
    }

    first = client.post("/discovered-jobs", json=job)

    assert first.status_code == 200
    assert isinstance(first.json()["id"], int)

    assert_error(
        client.post("/discovered-jobs", json=job),
        409,
        "duplicate_discovered_job",
    )

    assert len(database.get_discovered_jobs_from_db()) == 1


def test_reanalyze_missing_job_is_404(client):
    save_resume()

    assert_error(
        client.post("/discovered-jobs/999/reanalyze?confirm=true"),
        404,
        "discovered_job_not_found",
    )


def test_reanalyze_without_resume_is_400(client):
    job_id = add_discovered_job()

    assert_error(
        client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true"),
        400,
        "resume_required",
    )


def test_failed_reanalysis_keeps_existing_analysis(client, monkeypatch):
    """Regression: a bad AI answer used to overwrite the job with zeros."""
    save_resume()
    job_id = add_discovered_job(
        score_breakdown=GOOD_ANALYSIS["score_breakdown"],
        matching_skills=["Python"],
        recommendation="Apply",
    )
    fake_ai(monkeypatch, "not json")

    assert_error(
        client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true"),
        502,
        "ai_response_invalid",
    )

    job = database.get_discovered_job_by_id(job_id)

    assert job["match_score"] == 80
    assert job["matching_skills"] == ["Python"]
    assert job["recommendation"] == "Apply"


def test_reanalyze_still_works(client, monkeypatch):
    save_resume()
    job_id = add_discovered_job()
    fake_ai(monkeypatch, json.dumps(GOOD_ANALYSIS))

    response = client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true")

    assert response.status_code == 200
    assert response.json()["job"]["match_score"] == 73
    assert "analysis_failed" not in json.dumps(
        database.get_discovered_job_by_id(job_id)
    )


def test_move_missing_job_to_applications_is_404(client):
    assert_error(
        client.post("/discovered-jobs/999/apply"),
        404,
        "discovered_job_not_found",
    )


def test_move_job_twice_is_409(client):
    job_id = add_discovered_job()

    first = client.post(f"/discovered-jobs/{job_id}/apply")

    assert first.status_code == 200

    assert_error(
        client.post(f"/discovered-jobs/{job_id}/apply"),
        409,
        "job_already_moved",
    )

    assert len(database.get_applications_from_db()) == 1


def test_prepare_application_for_missing_job_is_404(client):
    assert_error(
        client.post("/discovered-jobs/999/prepare-application"),
        404,
        "discovered_job_not_found",
    )


def test_prepare_application_without_resume_is_400(client):
    job_id = add_discovered_job()

    assert_error(
        client.post(f"/discovered-jobs/{job_id}/prepare-application"),
        400,
        "resume_required",
    )


def test_prepare_application_unsupported_platform_is_still_200(client):
    job_id = add_discovered_job(job_url="https://www.adzuna.com/details/1")

    response = client.post(f"/discovered-jobs/{job_id}/prepare-application")

    assert response.status_code == 200
    assert response.json()["supported"] is False


# ---------------------------------------------------------
# Resume / profile
# ---------------------------------------------------------

def test_profile_before_any_upload_is_404(client):
    assert_error(client.get("/profile"), 404, "profile_not_found")


def test_profile_after_saving_is_200(client):
    save_resume()

    response = client.get("/profile")

    assert response.status_code == 200
    assert response.json()["name"] == "Test User"


def test_upload_non_pdf_is_400(client):
    response = client.post(
        "/upload-resume",
        files={"file": ("resume.docx", b"hello", "application/msword")},
    )

    assert_error(response, 400, "invalid_file_type")


def test_upload_damaged_pdf_is_400(client):
    response = client.post(
        "/upload-resume",
        files={"file": ("resume.pdf", b"%PDF-1.4\nthis pdf is damaged", "application/pdf")},
    )

    assert_error(response, 400, "unreadable_pdf")


def test_upload_that_is_not_really_a_pdf_is_400(client):
    # Named and typed as a PDF, but the contents are not (checked on the server).
    response = client.post(
        "/upload-resume",
        files={"file": ("resume.pdf", b"not really a pdf", "application/pdf")},
    )

    assert_error(response, 400, "invalid_file_type")


def test_upload_pdf_without_text_keeps_existing_profile(client):
    save_resume()

    response = client.post(
        "/upload-resume",
        files={"file": ("scan.pdf", make_pdf(), "application/pdf")},
    )

    assert_error(response, 400, "empty_resume")
    assert database.get_resume_profile_from_db()["name"] == "Test User"


def test_upload_valid_pdf_still_works(client):
    response = client.post(
        "/upload-resume",
        files={"file": ("resume.pdf", make_pdf("Jane Doe"), "application/pdf")},
    )

    assert response.status_code == 200
    assert database.get_resume_profile_from_db()["name"] == "Jane Doe"


# ---------------------------------------------------------
# Live job discovery (Adzuna)
# ---------------------------------------------------------

def test_job_search_not_configured_is_503(client, monkeypatch):
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_ID", None)
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_KEY", None)

    response = client.get("/jobs/live-preview")

    assert_error(response, 503, "job_search_not_configured")
    assert "ADZUNA" not in response.text


def test_job_search_http_error_never_exposes_api_keys(
    client,
    monkeypatch,
    caplog,
):
    """Regression: this route used to return str(error), which
    contained the Adzuna URL with app_id and app_key."""
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_ID", "FAKE_ID_123")
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_KEY", "FAKE_KEY_456")

    def fake_get(url, params=None, timeout=None):
        response = requests.Response()
        response.status_code = 401
        response.reason = "Unauthorized"
        response.url = requests.Request(
            "GET",
            url,
            params=params,
        ).prepare().url
        return response

    monkeypatch.setattr(job_discovery_service.requests, "get", fake_get)

    with caplog.at_level(logging.ERROR, logger="ai_job_agent"):
        response = client.get("/jobs/live-preview")

    assert_error(response, 502, "job_search_error")

    for secret in ("FAKE_ID_123", "FAKE_KEY_456"):
        assert secret not in response.text
        assert secret not in caplog.text


def test_job_search_connection_error_is_502(client, monkeypatch):
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_ID", "id")
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_KEY", "key")

    def fake_get(*args, **kwargs):
        raise requests.ConnectionError("cannot connect to host")

    monkeypatch.setattr(job_discovery_service.requests, "get", fake_get)

    assert_error(client.get("/jobs/live-preview"), 502, "job_search_error")


def test_live_discovery_without_resume_is_400(client):
    assert_error(
        client.post("/jobs/live-discover-and-save"),
        400,
        "resume_required",
    )


def test_live_discovery_saves_jobs_even_when_the_ai_would_fail(
    client,
    main_module,
    monkeypatch,
):
    # Until Phase 3E discovery ran one AI analysis per job and skipped
    # the job when it failed. Discovery no longer calls the AI.
    save_resume()

    monkeypatch.setattr(
        main_module,
        "search_multiple_internship_categories",
        lambda results_per_category, **search: [{
            "title": "AI Intern",
            "company": "Example Tech",
            "description": REALISTIC_JOB_TEXT,
            "location": "Remote",
            "job_url": "https://www.adzuna.com/details/1",
            "source": "Adzuna",
        }],
    )
    fake_ai(monkeypatch, "not json")

    response = client.post("/jobs/live-discover-and-save")

    assert response.status_code == 200

    body = response.json()

    assert body["saved_count"] == 1 and body["skipped_count"] == 0
    [saved] = database.get_discovered_jobs_from_db()
    assert saved["match_score"] is None and saved["status"] == "Discovered"


# ---------------------------------------------------------
# Gmail and email notifications
# ---------------------------------------------------------

def test_gmail_not_connected_is_503(client, monkeypatch, tmp_path):
    # Real get_gmail_service in a folder with no credentials.json.
    monkeypatch.setattr(
        email_service,
        "get_gmail_service",
        ORIGINAL_GET_GMAIL_SERVICE,
    )

    assert_error(client.get("/emails/recent"), 503, "gmail_not_configured")


@pytest.mark.parametrize(
    "exception,status,code",
    [
        (RefreshError("token revoked"), 503, "gmail_authorization_expired"),
        (make_exception(GmailHttpError), 502, "gmail_error"),
        (
            ServiceNotConfiguredError("x", code="gmail_not_configured"),
            503,
            "gmail_not_configured",
        ),
    ],
)
def test_gmail_failures_map_to_friendly_errors(
    client,
    monkeypatch,
    exception,
    status,
    code,
):
    def raise_error():
        raise exception

    monkeypatch.setattr(email_service, "get_gmail_service", raise_error)

    for path in ("/emails/recent", "/emails/job-related"):
        response = client.get(path)

        assert_error(response, status, code)
        assert "token revoked" not in response.text

    assert_error(client.post("/emails/process"), status, code)


# ---------------------------------------------------------
# Routes that should keep working exactly as before
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/about",
        "/applications",
        "/applications/summary",
        "/applications/upcoming",
        "/discovered-jobs",
        "/interviews/upcoming",
        "/dashboard",
        "/reports/daily",
        "/scheduler/status",
        "/jobs/discover-preview",
    ],
)
def test_read_only_routes_still_return_200(client, path):
    assert client.get(path).status_code == 200
