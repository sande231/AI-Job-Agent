"""
Regression tests for the persistent candidate profile (Phase 1, Step 3).

Covers:
- backend restart and profile recovery
- partial and incomplete profiles
- existing (older) database compatibility
- resume re-upload (missing values never overwrite saved ones)
- missing optional fields (GitHub, portfolio)
- the same profile across every endpoint
- personal details kept out of AI requests and logs

Safety:
- Each test uses a brand-new SQLite database in a temp folder.
- OpenAI, Adzuna and Gmail are blocked (conftest.py); tests use fakes.
- All personal data below is made up (example.org, 555 numbers).
"""

import io
import json
import logging
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from database import database
from models.resume_profile import ResumeProfile
from services import ai_service
from services.candidate_profile import (
    load_candidate_profile,
    merge_profiles,
    normalize_profile,
)
from services.contact_extractor import (
    extract_contact_info,
    extract_github_url,
    extract_portfolio_url,
)
from services.privacy import (
    private_values_for,
    redact_personal_details,
    restore_personal_details,
)


BACKEND_DIR = Path(__file__).resolve().parent

NAME = "Jane Q Doe"
EMAIL = "jane.doe@example.org"
PHONE = "(410) 555-0199"
LINKEDIN = "https://linkedin.com/in/jane-doe-dev"
GITHUB = "https://github.com/janedoe-dev"
PORTFOLIO = "https://janedoe.dev"
ADDRESS = "12 Harbor Street"
EDUCATION = (
    "Bachelor of Science in Computer Science, Example State University"
)

FULL_RESUME = [
    NAME,
    f"{ADDRESS}, Baltimore, MD | {PHONE} | {EMAIL} | "
    "linkedin.com/in/jane-doe-dev",
    "github.com/janedoe-dev | Portfolio: janedoe.dev",
    EDUCATION,
    "Skills: Python, React, SQL, Machine Learning",
    "Experience: Software Engineering Intern at Example Corp",
    "Projects: Built an AI resume project with FastAPI",
    "Jane Doe led a team of four students.",
]

PERSONAL_VALUES = [
    NAME,
    "Jane Doe",
    EMAIL,
    PHONE,
    "555-0199",
    "jane-doe-dev",
    "janedoe-dev",
    "janedoe.dev",
    ADDRESS,
]

AI_REPLY = json.dumps({
    "match_score": 85,
    "score_breakdown": {
        "technical_skills": 35,
        "experience_projects": 20,
        "education": 10,
        # 10 is the maximum; until Phase 3B this fixture used 15, which
        # was silently clamped. Out-of-range parts are now rejected.
        "role_relevance": 10,
        "preferred_qualifications": 5,
    },
    "matched_skills": ["Python"],
    "missing_skills": [],
    "strengths": ["Python"],
    "gaps": [],
    "recommendation": "Apply",
    "summary": "Good match",
    "resume_bullets": ["Built an AI resume project"],
    "cover_letter": "Dear team,\nThank you.\n[Candidate Name]\n[GitHub]",
    "why_this_role": "I enjoy backend work.",
    "short_professional_summary": "Student developer.",
    "technical_questions": ["Explain REST"],
    "behavioral_questions": ["Tell me about a team"],
    "questions_to_ask": ["What does a day look like?"],
})


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------


# Phase 3B: a posting must say enough about the job to be analyzed
# ("Python" alone is now "not enough information", with no AI call).
REALISTIC_JOB_TEXT = "Build Python services and SQL reports for the analytics group, write tests and document the APIs."


def make_pdf(lines):
    """A real PDF with one text line per item."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })

    def escape(text):
        return (
            text.replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )

    body = "BT /F1 10 Tf 40 750 Td " + " 0 -14 Td ".join(
        f"({escape(line)}) Tj" for line in lines
    ) + " ET"

    stream = DecodedStreamObject()
    stream.set_data(body.encode())
    page[NameObject("/Contents")] = writer._add_object(stream)

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def upload(client, lines):
    return client.post(
        "/upload-resume",
        files={
            "file": ("resume.pdf", make_pdf(lines), "application/pdf"),
        },
    )


def version_of(client):
    """The profile version an edit must name (GET /profile "version")."""
    return client.get("/profile").json().get("version") or 0


def accept_all_changes(client, response):
    """A re-upload now waits for review: accept every proposed change."""
    body = response.json()

    if not body.get("review_required"):
        return response

    return client.post(
        f"/profile/resume-import/{body['import_id']}/apply?expected_version={version_of(client)}",
        json={
            "accept_fields": [c["field"] for c in body["changes"]["fields"]],
            "accept_skills": [
                {"skill": c["skill"], "action": c["action"]}
                for c in body["changes"]["skills"]
            ],
        },
    )


def reupload(client, lines):
    """Upload again and accept every change (the old behaviour)."""
    response = upload(client, lines)
    assert response.status_code == 200
    applied = accept_all_changes(client, response)
    assert applied.status_code == 200
    return response


def recording_ai(monkeypatch, reply=AI_REPLY):
    """Fake OpenAI client that records every prompt it receives."""
    prompts = []

    def create(**kwargs):
        prompts.append(kwargs["input"])
        return SimpleNamespace(output_text=reply)

    monkeypatch.setattr(
        ai_service,
        "_get_client",
        lambda: SimpleNamespace(
            responses=SimpleNamespace(create=create)
        ),
    )

    return prompts


def add_application():
    return database.save_application_to_db(
        title="Backend Intern",
        company="Example Tech",
        description="Python, FastAPI",
        status="Saved",  # AI preparation is for applications not yet sent
    )


def add_greenhouse_job():
    return database.save_discovered_job_to_db(
        title="Backend Intern",
        company="Example Tech",
        description=REALISTIC_JOB_TEXT,
        location="Remote",
        job_url="https://boards.greenhouse.io/example/jobs/1",
        source="Test",
        match_score=80,
        status="Discovered",
    )


def stored_row():
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute(
            "SELECT * FROM resume_profiles"
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def assert_no_personal_details(text):
    lowered = text.lower()

    for value in PERSONAL_VALUES:
        assert value.lower() not in lowered, f"{value!r} leaked"


# ---------------------------------------------------------
# Contact extraction (never guesses)
# ---------------------------------------------------------

def test_extracts_all_contact_details_from_a_full_resume():
    info = extract_contact_info("\n".join(FULL_RESUME))

    assert info == {
        "email": EMAIL,
        "phone": PHONE,
        "linkedin_url": LINKEDIN,
        "github_url": GITHUB,
        "portfolio_url": PORTFOLIO,
    }


def test_github_repository_link_is_not_a_profile():
    assert extract_github_url(
        "Projects: github.com/janedoe-dev/chess-engine"
    ) is None
    assert extract_github_url(
        "https://github.com/janedoe-dev"
    ) == GITHUB


@pytest.mark.parametrize("text", [
    "Jane Doe\njane@example.org | 555-555-5555\nSkills: Node.js, React.js",
    "Jane Doe\nBuilt chat apps with socket.io and Next.js\nx@example.org",
    "Jane Doe\njane@example.org\nWorked at example.com for two years"
    "\nline\nline\nline\nline",
    "Jane Doe | linkedin.com/in/jane | github.com/jane",
    "",
])
def test_no_portfolio_is_invented(text):
    assert extract_portfolio_url(text) is None


@pytest.mark.parametrize("text, expected", [
    ("Portfolio: janedoe.dev", "https://janedoe.dev"),
    ("Website - https://www.janedoe.com/work.", "https://www.janedoe.com/work"),
    ("jane@example.org | 555-555-5555 | janedoe.io", "https://janedoe.io"),
    ("Site\nProjects at https://janedoe.github.io", "https://janedoe.github.io"),
])
def test_portfolio_is_found_only_when_clearly_given(text, expected):
    assert extract_portfolio_url(text) == expected


# ---------------------------------------------------------
# Profile cleaning and merging (unit level)
# ---------------------------------------------------------

def test_placeholders_and_blanks_count_as_missing():
    profile = normalize_profile({
        "name": "Unknown",
        "education": "Not detected",
        "email": "   ",
        "skills": ["Python", "", None, "  SQL "],
        "experience": None,
    })

    assert profile["name"] is None
    assert profile["education"] is None
    assert profile["email"] is None
    assert profile["skills"] == ["Python", "SQL"]
    assert profile["experience"] == []
    assert profile["github_url"] is None


def test_contact_line_is_never_used_as_the_name():
    assert normalize_profile({"name": EMAIL})["name"] is None
    assert normalize_profile({"name": "555-555-5555"})["name"] is None
    assert normalize_profile({"name": NAME})["name"] == NAME


def test_merge_keeps_saved_values_the_new_resume_lacks():
    saved = normalize_profile({
        "name": NAME, "email": EMAIL, "phone": PHONE,
        "skills": ["Python"], "github_url": GITHUB,
    })
    new = normalize_profile({
        "name": NAME, "email": "new@example.org", "skills": [],
    })

    merged, kept = merge_profiles(new, saved)

    assert merged["email"] == "new@example.org"
    assert merged["phone"] == PHONE
    assert merged["github_url"] == GITHUB
    assert merged["skills"] == ["Python"]
    assert sorted(kept) == ["github_url", "phone", "skills"]


def test_merge_with_no_saved_profile_changes_nothing():
    new = normalize_profile({"name": NAME})

    merged, kept = merge_profiles(new, None)

    assert merged["name"] == NAME
    assert merged["email"] is None
    assert kept == []


# ---------------------------------------------------------
# Backend restart and profile recovery
# ---------------------------------------------------------

def test_profile_survives_a_real_backend_restart(client, tmp_path):
    """
    Upload in this process, then start a NEW Python process (a real
    restart: nothing in memory) and read the profile there.
    """
    assert upload(client, FULL_RESUME).status_code == 200
    add_greenhouse_job()

    script = """
import json
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)
print(json.dumps({
    "profile": client.get("/profile").json(),
    "prepared": client.post(
        "/discovered-jobs/1/prepare-application"
    ).json(),
}))
"""
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("OPENAI", "ADZUNA"))
    }
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr[-2000:]
    data = json.loads(result.stdout.strip().splitlines()[-1])

    assert data["profile"]["name"] == NAME
    assert data["profile"]["email"] == EMAIL
    assert data["profile"]["phone"] == PHONE
    assert data["profile"]["linkedin_url"] == LINKEDIN
    assert data["profile"]["github_url"] == GITHUB
    assert data["profile"]["portfolio_url"] == PORTFOLIO
    assert data["profile"]["education"] == EDUCATION
    assert "Python" in data["profile"]["skills"]

    assert data["prepared"]["missing_fields"] == []
    assert data["prepared"]["fields"]["email"] == EMAIL
    assert data["prepared"]["fields"]["github_url"] == GITHUB


def test_ai_match_after_restart_no_longer_drops_contact_details(
    client, monkeypatch
):
    """
    The old bug: /ai-match (and both discovery routes) rebuilt the
    profile from the database WITHOUT email/phone/LinkedIn, so
    prepare-application then reported them missing.
    """
    assert upload(client, FULL_RESUME).status_code == 200
    job_id = add_greenhouse_job()
    recording_ai(monkeypatch)

    assert client.post("/ai-match?confirm=true", json={
        "title": "Intern", "company": "Example", "description": REALISTIC_JOB_TEXT,
    }).status_code == 200
    assert client.post("/jobs/discover-and-save").status_code == 200

    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    assert prepared["missing_fields"] == []
    assert prepared["fields"]["email"] == EMAIL
    assert prepared["fields"]["phone"] == PHONE
    assert prepared["fields"]["linkedin_url"] == LINKEDIN


def test_no_profile_anywhere_is_still_a_clear_error(client):
    assert client.get("/profile").status_code == 404

    job_id = add_greenhouse_job()
    response = client.post(f"/discovered-jobs/{job_id}/prepare-application")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "resume_required"


# ---------------------------------------------------------
# Partial and incomplete profiles
# ---------------------------------------------------------

def test_partial_resume_reports_missing_values_without_inventing(client):
    response = upload(client, [
        "Sam Lee",
        "Skills: Python, SQL",
    ])

    assert response.status_code == 200

    profile = client.get("/profile").json()

    assert profile["name"] == "Sam Lee"
    assert profile["education"] is None
    for field in (
        "email", "phone", "linkedin_url", "github_url", "portfolio_url",
    ):
        assert profile[field] is None

    job_id = add_greenhouse_job()
    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    assert sorted(prepared["missing_fields"]) == [
        "email", "linkedin_url", "phone",
    ]
    assert "github_url" not in prepared["fields"]
    assert "portfolio_url" not in prepared["fields"]


def test_resume_starting_with_contact_line_has_no_made_up_name(client):
    upload(client, [f"{EMAIL} | {PHONE}", "Skills: Python"])

    profile = client.get("/profile").json()

    assert profile["name"] is None
    assert profile["email"] == EMAIL

    job_id = add_greenhouse_job()
    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    assert "name" in prepared["missing_fields"]
    assert "first_name" not in prepared["fields"]


def test_form_assistance_marks_missing_contact_details_for_the_user(
    client, monkeypatch
):
    upload(client, ["Sam Lee", "sam@example.org", "Skills: Python"])
    application_id = add_application()
    recording_ai(monkeypatch)

    data = client.post(
        f"/applications/{application_id}/form-assistance?confirm=true"
    ).json()

    assert data["contact_fields"]["name"] == "Sam Lee"
    assert data["contact_fields"]["email"] == "sam@example.org"
    assert data["contact_fields"]["phone"] == "USER INPUT REQUIRED"
    assert data["contact_fields"]["github_url"] == "USER INPUT REQUIRED"
    assert sorted(data["missing_contact_fields"]) == [
        "github_url", "linkedin_url", "phone", "portfolio_url",
    ]


# ---------------------------------------------------------
# Existing database compatibility
# ---------------------------------------------------------

OLD_SCHEMA = """
    CREATE TABLE resume_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        education TEXT NOT NULL,
        career_goal TEXT NOT NULL,
        skills TEXT NOT NULL,
        experience TEXT NOT NULL,
        projects TEXT NOT NULL,
        resume_text TEXT NOT NULL
    )
"""


def make_old_database(with_contact_columns):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(OLD_SCHEMA)

    if with_contact_columns:
        for column in ("email", "phone", "linkedin_url"):
            connection.execute(
                f"ALTER TABLE resume_profiles ADD COLUMN {column} TEXT"
            )

    connection.execute(
        "INSERT INTO resume_profiles "
        "(name, education, career_goal, skills, experience, projects, "
        "resume_text) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            NAME, EDUCATION, "Internship",
            json.dumps(["Python"]), json.dumps(["Intern"]),
            json.dumps(["AI project"]), "\n".join(FULL_RESUME),
        ),
    )
    connection.commit()
    connection.close()


@pytest.mark.parametrize("with_contact_columns", [False, True])
def test_migration_adds_columns_and_keeps_existing_rows(
    tmp_path, monkeypatch, with_contact_columns
):
    monkeypatch.chdir(tmp_path)
    make_old_database(with_contact_columns)
    before = stored_row()

    database.create_resume_profile_table()
    database.create_resume_profile_table()  # running twice is safe

    after = stored_row()

    for column, value in before.items():
        assert after[column] == value

    for column in (
        "email", "phone", "linkedin_url", "github_url", "portfolio_url",
    ):
        assert column in after
        assert after[column] is None


def test_old_profile_is_completed_from_its_saved_resume_text(
    tmp_path, monkeypatch
):
    """
    A profile saved before the contact columns existed: the contact
    details are read from the saved resume text on load - and the
    stored row itself is not changed by reading.
    """
    monkeypatch.chdir(tmp_path)
    make_old_database(with_contact_columns=False)
    database.create_resume_profile_table()
    before = stored_row()

    profile = load_candidate_profile()

    assert profile["email"] == EMAIL
    assert profile["phone"] == PHONE
    assert profile["linkedin_url"] == LINKEDIN
    assert profile["github_url"] == GITHUB
    assert profile["portfolio_url"] == PORTFOLIO
    assert profile["skills"] == ["Python"]
    assert stored_row() == before


def test_saved_values_beat_values_found_in_resume_text(client):
    database.save_resume_profile_to_db(
        ResumeProfile(
            name=NAME, education=EDUCATION, career_goal="Internship",
            skills=["Python"], experience=[], projects=[],
            email="saved@example.org",
        ),
        "\n".join(FULL_RESUME),
    )

    profile = client.get("/profile").json()

    assert profile["email"] == "saved@example.org"
    assert profile["github_url"] == GITHUB


def test_damaged_list_data_does_not_break_the_profile(client):
    database.save_resume_profile_to_db(
        ResumeProfile(
            name=NAME, education=EDUCATION, career_goal="Internship",
            skills=["Python"], experience=[], projects=[],
        ),
        "resume",
    )
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(
        "UPDATE resume_profiles SET skills = 'not json', projects = '{}'"
    )
    connection.commit()
    connection.close()

    response = client.get("/profile")

    assert response.status_code == 200
    assert response.json()["skills"] == []
    assert response.json()["projects"] == []


def test_migration_leaves_other_tables_alone(client):
    application_id = add_application()

    database.create_resume_profile_table()

    assert client.get(f"/applications/{application_id}").status_code in (
        200, 404, 405,
    )
    connection = sqlite3.connect(database.DATABASE_NAME)
    count = connection.execute(
        "SELECT COUNT(*) FROM applications"
    ).fetchone()[0]
    connection.close()

    assert count == 1


def test_failed_save_keeps_the_previous_profile(client):
    upload(client, FULL_RESUME)
    before = stored_row()

    broken = SimpleNamespace(
        name=None,  # NOT NULL column -> the INSERT fails
        education="x", career_goal="x", skills=[], experience=[],
        projects=[], email=None, phone=None, linkedin_url=None,
        github_url=None, portfolio_url=None,
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.save_resume_profile_to_db(broken, "text")

    assert stored_row() == before


# ---------------------------------------------------------
# Resume re-upload
# ---------------------------------------------------------

def test_reupload_keeps_saved_values_the_new_resume_lacks(client):
    assert upload(client, FULL_RESUME).status_code == 200

    response = reupload(client, [
        NAME,
        "new.address@example.org",
        "Skills: Docker",
    ])

    kept = response.json()["kept_from_previous_profile"]

    profile = client.get("/profile").json()

    # New values replace old ones ...
    assert profile["email"] == "new.address@example.org"
    assert profile["skills"] == ["Docker"]
    # ... and missing ones keep their saved values.
    assert profile["phone"] == PHONE
    assert profile["linkedin_url"] == LINKEDIN
    assert profile["github_url"] == GITHUB
    assert profile["portfolio_url"] == PORTFOLIO
    assert profile["education"] == EDUCATION
    assert {
        "phone", "linkedin_url", "github_url", "portfolio_url",
        "education",
    } <= set(kept)
    assert "email" not in kept

    # The upload itself changed nothing until the changes were accepted.
    assert response.json()["review_required"] is True
    assert response.json()["profile"]["email"] == EMAIL


def test_reupload_with_only_a_contact_line_keeps_the_saved_name(client):
    upload(client, FULL_RESUME)

    reupload(client, [f"{EMAIL} | {PHONE}", "Skills: Python"])

    assert client.get("/profile").json()["name"] == NAME


def test_reupload_saves_the_new_resume_text(client):
    upload(client, FULL_RESUME)
    reupload(client, [NAME, "Skills: Docker"])

    assert "Docker" in stored_row()["resume_text"]
    assert "Example Corp" not in stored_row()["resume_text"]


def test_rejected_upload_does_not_change_the_saved_profile(client):
    upload(client, FULL_RESUME)
    before = stored_row()

    response = client.post(
        "/upload-resume",
        files={"file": ("resume.pdf", make_pdf([]), "application/pdf")},
    )

    assert response.status_code == 400
    assert stored_row() == before


def test_first_upload_reports_nothing_kept(client):
    response = upload(client, FULL_RESUME)

    assert response.json()["kept_from_previous_profile"] == []


# ---------------------------------------------------------
# Missing optional fields
# ---------------------------------------------------------

def test_optional_links_are_filled_when_known(client):
    upload(client, FULL_RESUME)
    job_id = add_greenhouse_job()

    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    assert prepared["fields"]["github_url"] == GITHUB
    assert prepared["fields"]["portfolio_url"] == PORTFOLIO
    assert prepared["fields"]["first_name"] == "Jane"
    assert prepared["fields"]["last_name"] == "Q Doe"


def test_missing_optional_links_do_not_block_an_application(client):
    upload(client, [
        NAME, f"{EMAIL} | {PHONE} | linkedin.com/in/jane-doe-dev",
        "Skills: Python",
    ])
    job_id = add_greenhouse_job()

    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    assert prepared["missing_fields"] == []
    assert "github_url" not in prepared["fields"]
    assert "portfolio_url" not in prepared["fields"]


def test_profile_always_has_every_field(client):
    upload(client, ["Sam Lee"])

    profile = client.get("/profile").json()

    assert set(profile) == {
        "name", "education", "career_goal", "skills", "experience",
        "projects", "email", "phone", "linkedin_url", "github_url",
        "portfolio_url",
        # Phase 1, step 7: editable profile.
        "location", "headline", "expected_graduation", "certifications",
        "languages", "preferred_job_titles", "employment_types",
        "preferred_locations", "work_arrangements", "preferred_industries",
        "sources", "skill_details", "completeness", "has_resume",
        "updated_at", "pending_resume_import", "version",
        # Phase 2F: profile redesign.
        "preferred_name", "city", "region", "country", "website_url",
        "experience_level", "preferred_technologies", "excluded_keywords",
        "career_areas", "education_entries", "experience_entries",
        "project_entries", "certification_entries", "records_saved",
        "location_parts", "skill_categories", "language_details", "resume",
        # Phase 3E: skills left out of local job matching.
        "matching_exclusions",
        # Phase 3F: flexible or strict preferences (defaults: flexible).
        "preference_modes",
    }
    assert profile["skills"] == []
    assert profile["matching_exclusions"] == []
    assert profile["preference_modes"] == {"work_arrangements": "prefer", "employment_types": "prefer",
                                           "preferred_locations": "prefer", "excluded_keywords": "exclude"}
    assert "resume_text" not in profile


# ---------------------------------------------------------
# The same profile across endpoints
# ---------------------------------------------------------

def test_every_endpoint_sees_the_same_profile(
    client, main_module, monkeypatch
):
    uploaded = upload(client, FULL_RESUME).json()["profile"]
    recording_ai(monkeypatch)
    job_id = add_greenhouse_job()
    application_id = add_application()

    profile = client.get("/profile").json()

    matched = client.post("/ai-match?confirm=true", json={
        "title": "Intern", "company": "Example", "description": REALISTIC_JOB_TEXT,
    }).json()

    discovered = client.post("/jobs/discover-and-save").json()

    monkeypatch.setattr(
        main_module,
        "search_multiple_internship_categories",
        lambda results_per_category, **search: [{
            "title": "AI Intern", "company": "New Co",
            "description": REALISTIC_JOB_TEXT, "location": "Remote",
            "job_url": "https://www.adzuna.com/details/9",
            "source": "Adzuna",
        }],
    )
    live = client.post("/jobs/live-discover-and-save").json()

    prepared = client.post(
        f"/discovered-jobs/{job_id}/prepare-application"
    ).json()

    form = client.post(
        f"/applications/{application_id}/form-assistance?confirm=true"
    ).json()

    assert uploaded == profile
    assert matched["profile"] == profile
    assert matched["candidate"] == NAME
    assert discovered["candidate"] == NAME
    assert live["candidate"] == NAME

    for field in ("email", "phone", "linkedin_url"):
        assert prepared["fields"][field] == profile[field]

    for field in (
        "name", "email", "phone", "linkedin_url", "github_url",
        "portfolio_url",
    ):
        assert form["contact_fields"][field] == profile[field]


# ---------------------------------------------------------
# Privacy: personal details never reach the AI or the logs
# ---------------------------------------------------------

def test_ai_requests_never_contain_personal_details(
    client, main_module, monkeypatch
):
    upload(client, FULL_RESUME)
    prompts = recording_ai(monkeypatch)
    application_id = add_application()
    job_id = add_greenhouse_job()

    monkeypatch.setattr(
        main_module,
        "search_multiple_internship_categories",
        lambda results_per_category, **search: [{
            "title": "AI Intern", "company": "New Co",
            "description": REALISTIC_JOB_TEXT, "location": "Remote",
            "job_url": "https://www.adzuna.com/details/9",
            "source": "Adzuna",
        }],
    )

    calls = [
        ("post", "/ai-match?confirm=true", {
            "title": "Intern", "company": "Example",
            "description": REALISTIC_JOB_TEXT,
        }),
        ("post", f"/applications/{application_id}/generate-materials?confirm=true", None),
        ("post", f"/applications/{application_id}/interview-prep?confirm=true", None),
        ("post", f"/applications/{application_id}/form-assistance?confirm=true", None),
        ("post", f"/discovered-jobs/{job_id}/reanalyze?confirm=true", None),
    ]

    for method, path, body in calls:
        before = len(prompts)
        response = getattr(client, method)(path, json=body)

        assert response.status_code == 200, (path, response.text)
        assert len(prompts) > before, f"{path} made no AI call"
        if path.endswith("/interview-prep"):
            # Deprecated in Phase 2G (the UI uses the workspace instead).
            assert response.headers.get("Deprecation") == "true"

    # Phase 3E: discovery saves and matches jobs locally - no AI request.
    for path in ("/jobs/discover-and-save", "/jobs/live-discover-and-save"):
        before = len(prompts)
        assert client.post(path).status_code == 200, path
        assert len(prompts) == before, f"{path} called the AI"

    for prompt in prompts:
        assert_no_personal_details(prompt)
        # The AI still gets what it needs to do its job.
        assert "Python" in prompt
        assert "Example Corp" in prompt


def test_ai_service_redacts_even_raw_resume_text(monkeypatch):
    """Safety net inside ai_service, for any future caller."""
    prompts = recording_ai(monkeypatch)
    resume = "\n".join(FULL_RESUME)

    ai_service.analyze_resume_and_job(resume, "Python")
    ai_service.generate_application_materials(resume, "Intern", "Co", "Py")
    ai_service.generate_interview_preparation(resume, "Intern", "Co", "Py")
    ai_service.generate_application_form_answers(resume, "Intern", "Co", "Py")

    assert len(prompts) == 4

    for prompt in prompts:
        for value in (EMAIL, PHONE, "jane-doe-dev", "janedoe-dev", ADDRESS):
            assert value not in prompt


def test_saved_details_are_put_back_locally_after_the_ai_call(
    client, monkeypatch
):
    upload(client, FULL_RESUME)
    recording_ai(monkeypatch)
    application_id = add_application()

    materials = client.post(
        f"/applications/{application_id}/generate-materials?confirm=true"
    ).json()["materials"]

    assert NAME in materials["cover_letter"]
    assert GITHUB in materials["cover_letter"]
    assert "[Candidate Name]" not in materials["cover_letter"]


def test_placeholders_without_saved_values_stay_visible():
    draft = {"text": ["Regards, [Candidate Name] [phone]"]}

    restored = restore_personal_details(draft, {"name": "Sam Lee"})

    assert restored == {"text": ["Regards, Sam Lee [phone]"]}


def test_redaction_removes_contact_lines_and_names_only():
    profile = normalize_profile({"name": NAME, "portfolio_url": PORTFOLIO})
    text = redact_personal_details(
        "\n".join(FULL_RESUME) + "\nAnnual award; see janedoe.dev",
        private_values_for(profile),
    )

    assert_no_personal_details(text)
    assert "[Candidate Name]" in text
    assert "[contact details removed]" in text
    assert "Annual award" in text
    assert "Python, React, SQL" in text


def test_very_long_lines_are_only_partly_redacted():
    line = "Python " * 60 + EMAIL

    text = redact_personal_details(line)

    assert EMAIL not in text
    assert text.count("Python") == 60


def test_profile_work_does_not_log_personal_details(
    client, monkeypatch, caplog, capsys
):
    caplog.set_level(logging.DEBUG)
    recording_ai(monkeypatch)
    job_id = add_greenhouse_job()
    application_id = add_application()

    upload(client, FULL_RESUME)
    upload(client, [NAME, "Skills: Docker"])
    client.get("/profile")
    client.post("/ai-match?confirm=true", json={
        "title": "Intern", "company": "Example", "description": "Python",
    })
    client.post(f"/discovered-jobs/{job_id}/prepare-application")
    client.post(f"/applications/{application_id}/form-assistance?confirm=true")

    printed = capsys.readouterr()
    logged = "\n".join(record.getMessage() for record in caplog.records)

    for output in (logged, printed.out, printed.err):
        assert_no_personal_details(output)


def test_name_is_redacted_only_as_whole_words():
    profile = normalize_profile({"name": "Sam Ng"})

    text = redact_personal_details(
        "Sam Ng\nMentored by Sam Nguyen. sam ng presented.",
        private_values_for(profile),
    )

    assert "Sam Nguyen" in text
    assert "sam ng" not in text.lower().replace("sam nguyen", "")
    assert text.count("[Candidate Name]") == 2
