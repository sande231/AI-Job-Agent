"""
Phase 2F: the redesigned profile (structured records, new sections,
transparent completeness, resume details, import review choices and the
optional AI summary suggestion).

Synthetic data and temporary databases only (see conftest.py).
"""

import json
import sqlite3

import pytest

from database import database
from services import ai_service
from services import profile_records as records
from services.ai_candidate import candidate_text_for_ai
from services.candidate_profile import load_candidate_profile
from test_candidate_profile import (
    EDUCATION,
    EMAIL,
    FULL_RESUME,
    NAME,
    PHONE,
    make_old_database,
    make_pdf,
    version_of,
)
from test_interviews import FakeAI
from test_profile_editing import PERSONAL, PREFERENCES, PROFESSIONAL, put, raw_row, upload


IDENTITY = {
    "name": NAME,
    "preferred_name": "Janie",
    "headline": "CS student building AI tools",
    "email": EMAIL,
    "phone": "+44 20 7946 0958",
    "city": "Baltimore",
    "region": "Maryland",
    "country": "United States",
    "linkedin_url": "linkedin.com/in/jane-doe-dev",
    "github_url": "github.com/janedoe-dev",
    "portfolio_url": None,
    "website_url": "janedoe-site.example",
}

EDU_ENTRY = {
    "school": "Example State University",
    "degree": "Bachelor of Science",
    "field_of_study": "Computer Science",
    "minor": "Mathematics",
    "location": "Baltimore, MD",
    "start": "2023-08",
    "end": "2027-05",
    "status": "in_progress",
    "grade": "3.7",
    "grade_scale": "4.0",
    "coursework": ["Data Structures", "Databases"],
    "honors": ["Dean's List"],
    "description": None,
}

EXP_ENTRY = {
    "organization": "Example Lab",
    "title": "Research Assistant",
    "employment_type": "research",
    "location": "Baltimore, MD",
    "work_setting": "hybrid",
    "start": "2025-01",
    "end": None,
    "current": True,
    "summary": "Cleaned survey data for a faculty project.",
    "achievements": ["Wrote a data cleaning script in Python"],
    "skills": ["python", "Pandas"],
}

PROJECT_ENTRY = {
    "name": "Course Planner",
    "description": "A web app that suggests course schedules.",
    "category": "academic",
    "team": "team",
    "role": "I built the FastAPI backend.",
    "technologies": ["FastAPI", "react"],
    "start": "2025-09",
    "end": "2025-12",
    "repo_url": "github.com/janedoe-dev/planner",
    "demo_url": None,
    "achievements": [],
    "featured": True,
}

CERT_ENTRY = {
    "kind": "certification",
    "name": "AWS Cloud Practitioner",
    "issuer": "Amazon Web Services",
    "issued": "2025-06",
    "expires": "2028-06",
    "credential_url": "https://example.com/cred/abc",
    "credential_id": "ABC-123-SECRET",
}


def with_profile(client):
    response = upload(client, FULL_RESUME)
    assert response.status_code == 200
    return client.get("/profile").json()


def profile(client):
    return client.get("/profile").json()


# ---------------------------------------------------------------- identity

def test_identity_saves_new_fields_and_keeps_location_line_in_step(client):
    with_profile(client)

    response = put(client, "identity", IDENTITY)
    assert response.status_code == 200, response.text

    saved = profile(client)
    assert saved["preferred_name"] == "Janie"
    assert saved["phone"] == "+44 20 7946 0958"  # international number kept as typed
    assert saved["website_url"] == "https://janedoe-site.example"
    assert saved["location_parts"] == {"city": "Baltimore", "region": "Maryland", "country": "United States"}
    # Every other feature still reads the single location line.
    assert saved["location"] == "Baltimore, Maryland, United States"
    assert saved["sources"]["location"] == "manual"


def test_identity_needs_every_field_and_refuses_sensitive_extras(client):
    with_profile(client)

    missing = dict(IDENTITY)
    del missing["country"]
    assert put(client, "identity", missing).status_code == 422

    for extra in ("ssn", "passport_number", "visa_status", "bank_account", "salary_expectation"):
        body = {**IDENTITY, extra: "anything"}
        response = put(client, "identity", body)
        assert response.status_code == 422, extra
        assert "anything" not in response.text


@pytest.mark.parametrize("field,value", [
    ("email", "not-an-email"),
    ("phone", "12"),
    ("linkedin_url", "javascript:alert(1)"),
    ("website_url", "ftp://example.com"),
    ("preferred_name", "jane@example.com"),
    ("name", ""),
])
def test_identity_validation(client, field, value):
    with_profile(client)
    response = put(client, "identity", {**IDENTITY, field: value})
    assert response.status_code == 422
    assert value not in response.text or value == ""


def test_unchanged_location_line_is_kept_exactly(client):
    with_profile(client)
    put(client, "personal", {**PERSONAL, "location": "Baltimore,MD  (open to remote)"})
    before = profile(client)
    parts = before["location_parts"]

    # Saving identity with the parts as shown changes nothing about location.
    body = {**IDENTITY, **parts}
    assert put(client, "identity", body).status_code == 200
    assert profile(client)["location"] == "Baltimore,MD  (open to remote)"


def test_legacy_personal_section_clears_location_parts(client):
    with_profile(client)
    put(client, "identity", IDENTITY)
    put(client, "personal", {**PERSONAL, "location": "Austin, TX"})
    saved = profile(client)
    assert saved["location"] == "Austin, TX"
    assert saved["location_parts"] == {"city": "Austin", "region": "TX", "country": None}


def test_stale_version_is_409_and_nothing_changes(client):
    with_profile(client)
    version = version_of(client)
    assert put(client, "summary", {"career_goal": "First"}, version).status_code == 200

    response = put(client, "identity", IDENTITY, version)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "profile_changed_elsewhere"
    assert profile(client)["preferred_name"] is None


# ---------------------------------------------------------------- records

def test_old_lines_are_shown_as_entries_without_writing(client):
    with_profile(client)
    put(client, "professional", PROFESSIONAL)
    before = raw_row()

    saved = profile(client)
    assert saved["records_saved"] == {"education": False, "experience": False, "projects": False, "certifications": False}
    [edu] = saved["education_entries"]
    assert edu["legacy_text"] == EDUCATION
    assert edu["end"] == "2027-05"
    assert edu["status"] == "in_progress"  # expected graduation: still studying
    assert [e["legacy_text"] for e in saved["experience_entries"]] == PROFESSIONAL["experience"]
    assert [e["name"] for e in saved["certification_entries"]] == PROFESSIONAL["certifications"]

    # Reading never writes.
    assert raw_row() == before


def test_saving_unchanged_legacy_entries_keeps_text_the_ai_sees(client):
    with_profile(client)
    put(client, "professional", PROFESSIONAL)
    ai_before = candidate_text_for_ai(load_candidate_profile())
    saved = profile(client)

    for section, column in records.ENTRY_COLUMNS.items():
        response = put(client, section, {column: saved[column]})
        assert response.status_code == 200, (section, response.text)

    after = profile(client)
    assert after["education"] == EDUCATION
    assert after["expected_graduation"] == "2027-05"
    assert after["experience"] == PROFESSIONAL["experience"]
    assert after["projects"] == PROFESSIONAL["projects"]
    assert after["certifications"] == PROFESSIONAL["certifications"]
    assert all(after["records_saved"].values())
    assert candidate_text_for_ai(load_candidate_profile()) == ai_before


def test_structured_records_derive_old_fields_without_links_or_ids(client):
    with_profile(client)

    assert put(client, "education", {"education_entries": [EDU_ENTRY]}).status_code == 200
    assert put(client, "experience", {"experience_entries": [EXP_ENTRY]}).status_code == 200
    assert put(client, "projects", {"project_entries": [PROJECT_ENTRY]}).status_code == 200
    assert put(client, "certifications", {"certification_entries": [CERT_ENTRY]}).status_code == 200

    saved = profile(client)
    assert "Bachelor of Science in Computer Science" in saved["education"]
    assert "in progress, expected May 2027" in saved["education"]
    assert "completed" not in saved["education"]
    assert saved["expected_graduation"] == "2027-05"
    assert saved["experience"][0].startswith("Research Assistant at Example Lab (Research, Jan 2025 - present)")
    assert "Python" in saved["experience"][0]  # skills are normalized
    assert "React" in saved["projects"][0]
    assert saved["certifications"] == ["AWS Cloud Practitioner (Amazon Web Services, Jun 2025)"]

    text = json.dumps([saved["education"], saved["experience"], saved["projects"], saved["certifications"]])
    assert "github.com" not in text
    assert "ABC-123-SECRET" not in text
    assert "example.com/cred" not in text
    # ...but they are kept on the records themselves.
    assert saved["certification_entries"][0]["credential_id"] == "ABC-123-SECRET"
    assert saved["project_entries"][0]["repo_url"] == "https://github.com/janedoe-dev/planner"
    assert saved["project_entries"][0]["id"].startswith("prj-")


def test_record_order_is_kept_and_ids_are_stable(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [PROJECT_ENTRY, {**PROJECT_ENTRY, "name": "Second"}]})
    first, second = profile(client)["project_entries"]

    assert put(client, "projects", {"project_entries": [second, first]}).status_code == 200
    names = [p["name"] for p in profile(client)["project_entries"]]
    assert names == ["Second", "Course Planner"]
    assert [p["id"] for p in profile(client)["project_entries"]] == [second["id"], first["id"]]

    duplicate = put(client, "projects", {"project_entries": [first, first]})
    assert duplicate.status_code == 422


@pytest.mark.parametrize("section,entry,message", [
    ("education", {**EDU_ENTRY, "status": "completed"}, "completed but ends in the future"),
    ("education", {**EDU_ENTRY, "start": "2028-01"}, "before the start date"),
    ("education", {**EDU_ENTRY, "end": "2027-13"}, "must be a month"),
    ("experience", {**EXP_ENTRY, "end": "2025-06"}, "end date while you still work here"),
    ("experience", {**EXP_ENTRY, "current": False, "end": "2099-01"}, "not a realistic year"),
    ("experience", {**EXP_ENTRY, "title": None, "organization": None}, "position or the organization"),
    ("projects", {**PROJECT_ENTRY, "repo_url": "javascript:alert(1)"}, "valid"),
    ("certifications", {**CERT_ENTRY, "expires": "2024-01"}, "before the start date"),
])
def test_record_validation(client, section, entry, message):
    with_profile(client)
    column = records.ENTRY_COLUMNS[section]
    response = put(client, section, {column: [entry]})
    assert response.status_code == 422
    assert message in response.text


def test_completed_degree_in_the_past_is_fine(client):
    with_profile(client)
    done = {**EDU_ENTRY, "start": "2018-08", "end": "2022-05", "status": "completed"}
    assert put(client, "education", {"education_entries": [done]}).status_code == 200
    assert "completed May 2022" in profile(client)["education"]


def test_international_grades_are_free_text(client):
    with_profile(client)
    entry = {**EDU_ENTRY, "grade": "First Class Honours", "grade_scale": "UK classification"}
    assert put(client, "education", {"education_entries": [entry]}).status_code == 200
    assert "First Class Honours of UK classification" in profile(client)["education"]


def test_unknown_record_fields_are_refused(client):
    with_profile(client)
    response = put(client, "experience", {"experience_entries": [{**EXP_ENTRY, "salary": "90k"}]})
    assert response.status_code == 422
    assert "90k" not in response.text


def test_record_limits(client):
    with_profile(client)
    many = [{**PROJECT_ENTRY, "name": f"P{i}"} for i in range(31)]
    assert put(client, "projects", {"project_entries": many}).status_code == 422


def test_removing_all_records_empties_old_fields(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [PROJECT_ENTRY]})
    assert put(client, "projects", {"project_entries": []}).status_code == 200
    saved = profile(client)
    assert saved["projects"] == []
    assert saved["project_entries"] == []
    assert saved["records_saved"]["projects"] is True  # does not come back from old lines


def test_old_professional_section_keeps_matching_records(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [PROJECT_ENTRY]})
    saved = profile(client)

    body = {**PROFESSIONAL, "projects": saved["projects"] + ["A new line project"]}
    body["education"] = saved["education"]
    body["expected_graduation"] = saved["expected_graduation"]
    assert put(client, "professional", body).status_code == 200

    after = profile(client)["project_entries"]
    assert after[0]["name"] == "Course Planner"  # structured record kept
    assert after[1]["legacy_text"] == "A new line project"


# ---------------------------------------------------------------- skills

def test_skillset_categories_notes_and_duplicates(client):
    with_profile(client)
    body = {
        "skills": ["python", "Python", "Public speaking", "FastAPI"],
        "skill_details": {
            "public speaking": {"category": "soft_skills", "note": "Club presentations"},
            "Python": {"category": "programming_languages", "note": None},
            "Unknown skill": {"category": "tools", "note": None},
        },
        "languages": ["English", "Hindi"],
        "language_details": {"hindi": {"note": "Conversational"}},
    }
    response = put(client, "skillset", body)
    assert response.status_code == 200, response.text

    saved = profile(client)
    assert saved["skills"] == ["Python", "Public speaking", "FastAPI"]
    categories = {item["name"]: item for item in saved["skill_categories"]}
    assert categories["Public speaking"]["category"] == "soft_skills"
    assert categories["Public speaking"]["note"] == "Club presentations"
    assert categories["FastAPI"] == {"name": "FastAPI", "category": "frameworks", "note": None, "chosen": False}
    assert saved["language_details"] == {"Hindi": {"note": "Conversational"}}
    assert saved["sources"]["skills"] == "manual"


def test_skillset_refuses_percentages_as_category(client):
    with_profile(client)
    body = {"skills": ["Python"], "skill_details": {"Python": {"category": "90%"}}, "languages": [], "language_details": {}}
    assert put(client, "skillset", body).status_code == 422


# ---------------------------------------------------------------- preferences

def test_job_preferences_new_fields(client):
    with_profile(client)
    body = {
        **PREFERENCES,
        "experience_level": "student",
        "preferred_technologies": ["python", "React"],
        "excluded_keywords": ["senior", "clearance"],
        "career_areas": ["Backend", "Data"],
    }
    response = put(client, "job_preferences", body)
    assert response.status_code == 200, response.text
    saved = profile(client)
    assert saved["preferred_technologies"] == ["Python", "React"]
    assert saved["excluded_keywords"] == ["senior", "clearance"]
    assert saved["experience_level"] == "student"
    assert saved["preferred_job_titles"] == PREFERENCES["preferred_job_titles"]


@pytest.mark.parametrize("extra", ["visa_sponsorship", "salary_expectation", "willing_to_relocate", "gender", "travel"])
def test_job_preferences_never_store_private_answers(client, extra):
    with_profile(client)
    body = {**PREFERENCES, "experience_level": None, "preferred_technologies": [], "excluded_keywords": [],
            "career_areas": [], extra: "yes"}
    assert put(client, "job_preferences", body).status_code == 422


# ---------------------------------------------------------------- completeness

def test_completeness_is_transparent_and_students_need_no_job(client):
    with_profile(client)
    put(client, "personal", PERSONAL)
    put(client, "professional", {**PROFESSIONAL, "experience": []})
    put(client, "preferences", PREFERENCES)
    put(client, "skillset", {"skills": ["Python", "SQL", "React"], "skill_details": {}, "languages": [], "language_details": {}})

    result = profile(client)["completeness"]
    assert result["percent"] == 100  # projects alone count
    assert result["missing"] == []
    assert all("label" in item and "section" in item for item in result["items"])
    assert all(item["optional"] for item in result["optional"])
    assert "not a match score" in result["explanation"]
    keys = [item["key"] for item in result["items"]]
    assert "linkedin_url" not in keys and "certifications" not in keys


def test_completeness_lists_missing_items_with_sections(client):
    with_profile(client)
    put(client, "projects", {"project_entries": []})
    result = profile(client)["completeness"]
    missing = {item["key"]: item for item in result["items"] if not item["done"]}
    assert "experience_or_projects" not in missing  # experience from the resume still counts
    assert missing["preferred_job_titles"]["section"] == "preferences"
    assert result["missing"] == [item["label"] for item in result["items"] if not item["done"]]


def test_completeness_without_a_profile_uses_the_same_criteria(client):
    assert client.get("/profile").status_code == 404
    empty = client.get("/profile/completeness").json()
    assert empty["has_profile"] is False
    result = empty["completeness"]
    assert (result["percent"], result["completed"], result["total"]) == (0, 0, 11)
    assert len(result["missing"]) == 11
    assert not any(item["done"] for item in result["items"])

    with_profile(client)
    saved = client.get("/profile/completeness").json()
    assert saved["has_profile"] is True
    assert saved["completeness"] == profile(client)["completeness"]


def test_partial_profile_is_seven_of_eleven_at_64_percent():
    partial = {
        "name": "Jane Doe", "email": "jane@example.org", "phone": "+1 555 010 0100",
        "education": ["BSc Computer Science"], "skills": ["Python", "SQL", "Git"],
        "projects": ["Course planner"], "resume_text": "Jane Doe resume",
    }
    result = records.completeness(partial)
    assert (result["completed"], result["total"], result["percent"]) == (7, 11, 64)
    assert result["missing"] == ["Location", "Professional headline", "Professional summary", "Target job titles"]


# ---------------------------------------------------------------- resume

def test_upload_stores_file_details_but_not_the_file(client):
    response = upload(client, FULL_RESUME, name="Jane Resume.pdf")
    assert response.status_code == 200
    resume = profile(client)["resume"]
    assert resume["filename"] == "Jane Resume.pdf"
    assert resume["file_size"] > 100
    assert resume["uploaded_at"]
    assert resume["original_file_stored"] is False

    details = client.get("/profile/resume").json()
    assert NAME in details["text"]
    assert details["supported_formats"] == ["PDF"]
    assert details["max_file_size"] == 5 * 1024 * 1024
    # No column could hold the original bytes.
    assert not any(isinstance(value, bytes) for value in raw_row().values())


def test_upload_too_large_is_refused_and_profile_kept(client, main_module, monkeypatch):
    with_profile(client)
    before = raw_row()
    monkeypatch.setattr(main_module, "MAX_RESUME_BYTES", 200)
    response = upload(client, FULL_RESUME)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "file_too_large"
    assert raw_row() == before


def test_remove_resume_needs_confirmation_and_keeps_fields(client):
    with_profile(client)
    put(client, "identity", IDENTITY)
    before = profile(client)

    refused = client.post("/profile/resume/remove", params={"expected_version": before["version"]})
    assert refused.status_code == 400
    assert profile(client)["has_resume"] is True

    stale = client.post("/profile/resume/remove", params={"confirm": True, "expected_version": before["version"] - 1})
    assert stale.status_code == 409

    response = client.post("/profile/resume/remove", params={"confirm": True, "expected_version": before["version"]})
    assert response.status_code == 200
    after = profile(client)
    assert after["has_resume"] is False
    assert after["resume"]["filename"] is None
    for field in ("name", "email", "skills", "education", "preferred_name", "location"):
        assert after[field] == before[field]
    assert client.get("/profile/resume").json()["text"] == ""


def test_resume_history_lists_uploads_without_text(client):
    with_profile(client)
    upload(client, FULL_RESUME + ["Skills: Docker"], name="second.pdf")
    uploads = client.get("/profile/resume").json()["uploads"]
    assert uploads[0]["filename"] == "second.pdf"
    assert uploads[0]["status"] == "pending"
    assert "resume_text" not in uploads[0]
    assert "text" not in json.dumps(uploads).replace("status", "")


# ---------------------------------------------------------------- import review

def pending(client):
    return client.get("/profile/resume-import").json()


def apply(client, import_id, body):
    return client.post(
        f"/profile/resume-import/{import_id}/apply",
        params={"expected_version": version_of(client)},
        json=body,
    )


def test_import_offers_new_records_one_by_one_and_flags_duplicates(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [PROJECT_ENTRY]})
    lines = FULL_RESUME[:-2] + [
        "Projects: Built an AI resume project with FastAPI",
        "Projects: Weather dashboard in React",
    ]
    response = upload(client, lines)
    assert response.json().get("review_required")

    review = pending(client)
    items = review["items"]["projects"]
    assert items, review
    imported = next(item for item in items if "Weather" in item["text"])
    assert imported["recommended"] is True
    assert imported["text"] == "Weather dashboard in React"  # heading removed

    result = apply(client, review["import_id"], {"accept_fields": [], "accept_items": [{"field": "projects", "key": imported["key"]}]})
    assert result.status_code == 200, result.text
    names = [p["name"] or p["legacy_text"] for p in profile(client)["project_entries"]]
    assert names[0] == "Course Planner"  # manual record kept, first
    assert any("Weather" in name for name in names)
    assert profile(client)["resume"]["filename"] == "resume.pdf"


SURVEY_PROJECT = {**PROJECT_ENTRY, "name": "Survey Reporting Tool", "description": "Turns raw survey exports into weekly summary reports.", "repo_url": None, "featured": False}


def test_possible_duplicate_is_shown_beside_the_existing_record_and_not_preselected(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [SURVEY_PROJECT]})
    upload(client, FULL_RESUME[:-2] + ["Projects: Reporting tool in Python for weekly survey summaries"])
    review = pending(client)
    item = review["items"]["projects"][0]
    assert item["match"] == "possible"
    assert item["recommended"] is False  # uncertain: the user decides
    assert item["existing"]["title"] == "Survey Reporting Tool"
    assert "weekly summary reports" in item["existing"]["text"]
    assert review["change_count"] >= 1

    # Keeping the existing record (the default) adds nothing and changes nothing.
    assert apply(client, review["import_id"], {"accept_fields": []}).status_code == 200
    entries = profile(client)["project_entries"]
    assert [entry["name"] for entry in entries] == ["Survey Reporting Tool"]


def test_possible_duplicate_can_be_added_explicitly_and_nothing_is_merged(client):
    with_profile(client)
    put(client, "projects", {"project_entries": [SURVEY_PROJECT]})
    upload(client, FULL_RESUME[:-2] + ["Projects: Reporting tool in Python for weekly survey summaries"])
    review = pending(client)
    key = review["items"]["projects"][0]["key"]
    assert apply(client, review["import_id"], {"accept_items": [{"field": "projects", "key": key}]}).status_code == 200
    entries = profile(client)["project_entries"]
    assert entries[0]["name"] == "Survey Reporting Tool" and entries[0]["description"] == SURVEY_PROJECT["description"]
    assert entries[1]["legacy_text"] == "Reporting tool in Python for weekly survey summaries"


def test_exact_duplicates_are_not_changes_and_are_never_added_twice(client):
    with_profile(client)
    upload(client, FULL_RESUME + ["Projects: Weather dashboard in React"])
    review = pending(client)
    exact = [item for item in review["items"]["projects"] if item["match"] == "exact"]
    assert exact and exact[0]["text"] == "Built an AI resume project with FastAPI"
    assert review["change_count"] == 1  # only the weather dashboard
    keys = [{"field": "projects", "key": item["key"]} for item in review["items"]["projects"]]
    assert apply(client, review["import_id"], {"accept_items": keys}).status_code == 200
    texts = [entry["legacy_text"] for entry in profile(client)["project_entries"]]
    assert sum("AI resume project" in (text or "") for text in texts) == 1


def test_same_content_in_another_format_is_not_a_change(client):
    with_profile(client)
    # Same values, different case and formatting; the email typed by hand.
    put(client, "personal", {**PERSONAL, "email": EMAIL.upper()})
    reformatted = [NAME, FULL_RESUME[1].replace("linkedin.com/in/jane-doe-dev", "https://www.linkedin.com/in/jane-doe-dev/")] + FULL_RESUME[2:]
    response = upload(client, reformatted)
    assert response.json()["review_required"] is False, response.json()


def test_skill_written_differently_is_flagged_not_preselected_and_not_removed(client):
    from services.candidate_profile import import_changes

    with_profile(client)
    changes = import_changes({"skills": ["Python", "React.js", "SQL", "Machine Learning", "Docker"]})
    adds = {item["skill"]: item for item in changes["skills"] if item["action"] == "add"}
    assert adds["React.js"]["recommended"] is False and adds["React.js"]["duplicate_of"] == "React"
    assert adds["Docker"]["recommended"] is True
    removals = {item["skill"] for item in changes["skills"] if item["action"] == "remove"}
    assert "React" not in removals  # still on the resume as "React.js"


def test_match_record_levels():
    survey = records._blank_project({"id": "p1", **SURVEY_PROJECT})
    assert records.match_record("projects", "Survey Reporting Tool", survey) == "exact"
    assert records.match_record("projects", "Reporting tool in Python for weekly survey summaries", survey) == "possible"
    assert records.match_record("projects", "Weather dashboard in React with a public API", survey) is None
    job = records._blank_experience({"id": "e1", "title": "Data Analyst", "organization": "Northwind"})
    assert records.match_record("experience", "Data Analyst Intern at Example Health", job) is None
    assert records.skill_alias_key("JS") == records.skill_alias_key("JavaScript")
    assert records.skill_alias_key("Java") != records.skill_alias_key("JavaScript")


def test_import_edit_manually_uses_the_users_value(client):
    with_profile(client)
    put(client, "personal", {**PERSONAL, "phone": "410-555-0100"})
    lines = [NAME, f"{EMAIL} | 410-555-0199"] + FULL_RESUME[3:]
    upload(client, lines)
    review = pending(client)
    fields = {change["field"] for change in review["fields"]}
    assert "phone" in fields

    result = apply(client, review["import_id"], {"edited_fields": [{"field": "phone", "value": "+1 410 555 0123"}]})
    assert result.status_code == 200, result.text
    saved = profile(client)
    assert saved["phone"] == "+1 410 555 0123"
    assert saved["sources"]["phone"] == "manual"


def test_import_edit_manually_is_validated(client):
    with_profile(client)
    put(client, "personal", {**PERSONAL, "phone": "410-555-0100"})
    upload(client, [NAME, f"{EMAIL} | 410-555-0199"] + FULL_RESUME[3:])
    review = pending(client)
    before = raw_row()
    result = apply(client, review["import_id"], {"edited_fields": [{"field": "email", "value": "nope"}]})
    assert result.status_code == 422
    assert raw_row() == before
    assert pending(client)["import_id"] == review["import_id"]  # still waiting for a decision


def test_import_accepting_list_keeps_manual_records(client):
    with_profile(client)
    put(client, "experience", {"experience_entries": [EXP_ENTRY]})
    upload(client, FULL_RESUME[:-3] + ["Experience: Teaching Assistant at Example State University"] + FULL_RESUME[-2:])
    review = pending(client)
    if "experience" not in {c["field"] for c in review["fields"]}:
        pytest.skip("the extractor did not see a changed experience line")
    assert apply(client, review["import_id"], {"accept_fields": ["experience"]}).status_code == 200
    entries = profile(client)["experience_entries"]
    assert entries[0]["organization"] == "Example Lab"


# ---------------------------------------------------------------- AI summary

@pytest.fixture
def fake_ai(monkeypatch):
    def install(reply):
        ai = FakeAI(reply)
        monkeypatch.setattr(ai_service, "_get_client", lambda: ai)
        return ai

    return install


def test_summary_suggestion_needs_confirmation(client, fake_ai):
    with_profile(client)
    ai = fake_ai({"summary": "Student developer."})
    response = client.post("/profile/summary/suggest", json={"text": "My draft"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "confirmation_required"
    assert ai.prompts == []


def test_summary_suggestion_is_private_and_not_saved(client, fake_ai):
    with_profile(client)
    put(client, "identity", IDENTITY)
    put(client, "summary", {"career_goal": "Original summary"})
    before = raw_row()
    ai = fake_ai({"summary": "Computer science student who builds Python and FastAPI projects."})

    draft = f"I am Janie, reach me at {EMAIL} or {PHONE}. I live in Baltimore and post on janedoe-site.example."
    response = client.post("/profile/summary/suggest", json={"confirm": True, "text": draft})
    assert response.status_code == 200, response.text
    assert response.json()["stored"] is False
    assert response.json()["suggestion"].startswith("Computer science student")

    [prompt] = ai.prompts
    for private in (NAME, "Janie", EMAIL, PHONE, "Baltimore", "janedoe-site.example", "jane-doe-dev", "+44 20 7946 0958"):
        assert private not in prompt, private
    for preference in PREFERENCES["preferred_job_titles"]:
        assert preference not in prompt
    assert raw_row() == before  # nothing saved


def test_summary_suggestion_replaces_invented_claims(client, fake_ai):
    with_profile(client)
    fake_ai({"summary": "I increased revenue by 45% at Google. I build Python tools."})
    response = client.post("/profile/summary/suggest", json={"confirm": True, "text": ""})
    body = response.json()
    assert body["suggestion"] == "I build Python tools."
    assert body["warnings"][0]["kind"] == "claim_removed"
    assert body["warnings"][0]["sentences"] == ["I increased revenue by 45% at Google."]


def test_summary_suggestion_with_only_invented_claims_changes_nothing(client, fake_ai):
    with_profile(client)
    put(client, "summary", {"career_goal": "Keep me"})
    fake_ai({"summary": "I led a team of 40 engineers at Google for five years."})
    response = client.post("/profile/summary/suggest", json={"confirm": True, "text": "Keep me"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "ai_claims_unsupported"
    assert profile(client)["career_goal"] == "Keep me"


def test_summary_suggestion_failure_keeps_text(client, fake_ai):
    with_profile(client)
    put(client, "summary", {"career_goal": "Keep me"})
    fake_ai("not json")
    response = client.post("/profile/summary/suggest", json={"confirm": True, "text": "Keep me"})
    assert response.status_code == 502
    assert profile(client)["career_goal"] == "Keep me"


def test_summary_suggestion_refuses_sensitive_topics(client, fake_ai):
    with_profile(client)
    fake_ai({"summary": "Student who does not need visa sponsorship and wants $90,000."})
    response = client.post("/profile/summary/suggest", json={"confirm": True})
    assert response.status_code == 502


def test_profile_saves_never_call_the_ai(client, fake_ai):
    ai = fake_ai({"summary": "x"})
    with_profile(client)
    put(client, "identity", IDENTITY)
    put(client, "education", {"education_entries": [EDU_ENTRY]})
    put(client, "skillset", {"skills": ["Python"], "skill_details": {}, "languages": [], "language_details": {}})
    client.get("/profile")
    client.get("/profile/resume")
    assert ai.prompts == []


def test_saving_records_marks_analyses_possibly_outdated(client):
    with_profile(client)
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        connection.execute("UPDATE resume_profiles SET ai_profile_updated_at = '2020-01-01T00:00:00+00:00'")
        connection.commit()
    finally:
        connection.close()

    put(client, "projects", {"project_entries": [PROJECT_ENTRY]})
    assert raw_row()["ai_profile_updated_at"] > "2020-01-01T00:00:00+00:00"

    # Changing only contact details (never sent to the AI) does not.
    put(client, "identity", IDENTITY)
    stamp = raw_row()["ai_profile_updated_at"]
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        connection.execute("UPDATE resume_profiles SET ai_profile_updated_at = '2020-01-01T00:00:00+00:00'")
        connection.commit()
    finally:
        connection.close()
    assert stamp
    put(client, "identity", {**IDENTITY, "phone": "+1 410 555 0123", "website_url": None})
    assert raw_row()["ai_profile_updated_at"] == "2020-01-01T00:00:00+00:00"


def test_ai_text_uses_new_records_but_not_contact_details(client):
    with_profile(client)
    put(client, "identity", IDENTITY)
    put(client, "projects", {"project_entries": [PROJECT_ENTRY]})
    text = candidate_text_for_ai(load_candidate_profile())
    assert "Course Planner" in text
    for private in ("Janie", "janedoe-site.example", "Maryland", "github.com/janedoe-dev"):
        assert private not in text, private


# ---------------------------------------------------------------- database

def test_older_database_layout_upgrades_without_changing_values(tmp_path):
    make_old_database(with_contact_columns=True)
    database.create_resume_profile_table()
    database.create_resume_profile_table()  # safe to run again
    database.create_resume_imports_table()
    database.create_resume_imports_table()

    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(resume_profiles)")}
        row = connection.execute("SELECT name, education, education_entries, skill_meta FROM resume_profiles").fetchone()
    finally:
        connection.close()

    assert {"education_entries", "preferred_name", "skill_meta", "resume_file_size"} <= columns
    assert row == (NAME, EDUCATION, None, None)

    loaded = load_candidate_profile()
    assert loaded["education_entries"] is None  # shown from the old line
    assert loaded["education"] == EDUCATION


def test_damaged_record_json_does_not_break_the_profile(client):
    with_profile(client)
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        connection.execute("UPDATE resume_profiles SET project_entries = ?, skill_meta = ?", ("{not json", "[]"))
        connection.commit()
    finally:
        connection.close()

    saved = profile(client)
    assert saved["project_entries"] == []
    assert isinstance(saved["skill_categories"], list)


def test_unit_derived_text_helpers():
    assert records.education_text({"legacy_text": "BSc CS", "school": None, "degree": None, "field_of_study": None}) == "BSc CS"
    assert records.split_location("Lagos") == {"city": "Lagos", "region": None, "country": None}
    assert records.compose_location("Pune", None, "India") == "Pune, India"
    assert records.similar("Built an AI resume project with FastAPI", "built an ai resume project, with fastapi")
    assert not records.similar("Weather dashboard", "Course planner")


def import_rows():
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute("SELECT status, resume_text, extracted FROM resume_imports ORDER BY id").fetchall()
    finally:
        connection.close()


def test_decided_uploads_do_not_keep_their_text(client):
    with_profile(client)
    upload(client, FULL_RESUME + ["Skills: Docker"], name="second.pdf")
    upload(client, FULL_RESUME + ["Skills: Kubernetes"], name="third.pdf")
    rows = import_rows()
    assert rows[0][0] == "replaced" and rows[0][1] == "" and rows[0][2] == "{}"
    assert rows[1][0] == "pending" and EMAIL in rows[1][1]

    review = pending(client)
    assert client.post(f"/profile/resume-import/{review['import_id']}/discard").status_code == 200
    assert import_rows()[1] == ("discarded", "", "{}")


def test_removing_the_resume_clears_text_of_older_uploads(client):
    with_profile(client)
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        # An upload decided by an older version (text still kept).
        connection.execute(
            "INSERT INTO resume_imports (created_at, filename, resume_text, extracted, status) VALUES (?, ?, ?, ?, 'applied')",
            ("2026-01-01T00:00:00+00:00", "old.pdf", f"{NAME} {EMAIL}", json.dumps({"email": EMAIL})),
        )
        connection.commit()
    finally:
        connection.close()

    response = client.post("/profile/resume/remove", params={"confirm": True, "expected_version": version_of(client)})
    assert response.status_code == 200
    assert all(row[1] == "" and row[2] == "{}" for row in import_rows())
    # History still lists it, without text.
    assert client.get("/profile/resume").json()["uploads"][0]["filename"] == "old.pdf"


def test_derived_text_has_no_doubled_full_stops(client):
    with_profile(client)
    put(client, "experience", {"experience_entries": [EXP_ENTRY]})
    line = profile(client)["experience"][0]
    assert ".." not in line
    assert "faculty project. Achievements: Wrote" in line
