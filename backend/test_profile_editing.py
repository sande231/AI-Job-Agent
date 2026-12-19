"""
Phase 1, step 7a: editable candidate profile.

- Editing and saving each section, validation and inline error details
- Intentionally clearing optional fields (they stay cleared)
- Resume re-upload never silently overwrites manual edits: differences
  are reviewed and only accepted changes are applied
- Manual skill management (canonical names, no duplicates, sources)
- Persistence across a real backend restart; old databases still work
- Sensitive answers can never be stored in the profile; no AI calls
"""

import json
import os
import sqlite3
import subprocess
import sys

import pytest

from database import database
from services.skill_catalog import (
    canonical_skill,
    catalog,
    dedupe_skills,
    detect_skills,
)
from test_candidate_profile import (
    version_of,
    BACKEND_DIR,
    EDUCATION,
    EMAIL,
    FULL_RESUME,
    GITHUB,
    LINKEDIN,
    NAME,
    PHONE,
    PORTFOLIO,
    make_pdf,
)


PERSONAL = {
    "name": NAME,
    "email": EMAIL,
    "phone": PHONE,
    "location": "Baltimore, MD",
    "linkedin_url": LINKEDIN,
    "github_url": GITHUB,
    "portfolio_url": PORTFOLIO,
}

PROFESSIONAL = {
    "headline": "CS student building AI tools",
    "career_goal": "Backend or ML internship for summer 2027.",
    "education": EDUCATION,
    "expected_graduation": "2027-05",
    "experience": ["Software Engineering Intern at Example Corp"],
    "projects": ["Built an AI resume project with FastAPI"],
    "certifications": ["AWS Cloud Practitioner"],
    "languages": ["English", "Spanish"],
}

PREFERENCES = {
    "preferred_job_titles": ["Backend Intern", "ML Intern"],
    "employment_types": ["Internship"],
    "preferred_locations": ["Baltimore, MD", "Remote"],
    "work_arrangements": ["Remote", "Hybrid"],
    "preferred_industries": ["Developer tools"],
}


def upload(client, lines, name="resume.pdf"):
    return client.post(
        "/upload-resume",
        files={"file": (name, make_pdf(lines), "application/pdf")},
    )


def put(client, section, body, version=None):
    """Save a section like the page does: naming the version it started from."""
    if version is None:
        version = version_of(client)

    return client.put(
        f"/profile/sections/{section}",
        params={"expected_version": version},
        json=body,
    )


def profile(client):
    return client.get("/profile").json()


def raw_row():
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    try:
        return dict(connection.execute("SELECT * FROM resume_profiles").fetchone())
    finally:
        connection.close()


def profile_rows():
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        return connection.execute("SELECT id FROM resume_profiles").fetchall()
    finally:
        connection.close()


def imports():
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in connection.execute(
            "SELECT id, status, filename FROM resume_imports ORDER BY id"
        )]
    finally:
        connection.close()


def error_fields(response):
    return {detail["field"] for detail in response.json()["error"]["details"]}


@pytest.fixture
def uploaded(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


# ---------------------------------------------------------
# Editing and saving
# ---------------------------------------------------------

def test_first_upload_saves_directly_with_resume_sources(client):
    response = upload(client, FULL_RESUME)

    assert response.status_code == 200
    body = response.json()
    assert body["review_required"] is False
    assert "resume_text" not in body  # the full text is not sent back
    assert body["profile"]["name"] == NAME
    assert body["profile"]["sources"]["email"] == "resume"
    assert body["profile"]["sources"]["headline"] is None
    assert body["profile"]["career_goal"] is None  # no invented goal


@pytest.mark.parametrize("section, body", [
    ("personal", PERSONAL),
    ("professional", PROFESSIONAL),
    ("preferences", PREFERENCES),
    ("skills", {"skills": ["Python", "Docker", "Kubernetes"]}),
])
def test_each_section_saves_and_reads_back(uploaded, section, body):
    response = put(uploaded, section, body)

    assert response.status_code == 200
    saved = profile(uploaded)
    for field, value in body.items():
        assert saved[field] == value, field
    assert response.json()["profile"] == saved


def test_only_changed_fields_become_manual(uploaded):
    body = {**PERSONAL, "location": "Baltimore, MD", "phone": "+1 410 555 0100"}

    response = put(uploaded, "personal", body)

    assert set(response.json()["changed_fields"]) == {"location", "phone"}
    sources = profile(uploaded)["sources"]
    assert sources["phone"] == "manual"
    assert sources["location"] == "manual"
    assert sources["email"] == "resume"
    assert sources["name"] == "resume"


def test_saving_unchanged_values_writes_nothing(uploaded):
    current = profile(uploaded)
    before = raw_row()

    response = put(uploaded, "personal", {key: current[key] for key in PERSONAL})

    assert response.json()["changed_fields"] == []
    assert response.json()["message"] == "No changes to save."
    assert raw_row() == before


def test_edits_update_the_row_in_place(uploaded):
    first_id = profile_rows()

    put(uploaded, "professional", PROFESSIONAL)
    put(uploaded, "preferences", PREFERENCES)

    assert profile_rows() == first_id  # same single row, never deleted


def test_a_profile_can_be_created_without_a_resume(client):
    response = put(client, "personal", {**PERSONAL})

    assert response.status_code == 200
    saved = profile(client)
    assert saved["name"] == NAME
    assert saved["has_resume"] is False
    assert "An uploaded resume" in saved["completeness"]["missing"]
    # AI features still need a resume (Phase 3G.1: checked on a live
    # feature; /ai-match is retired).
    assert client.post("/applications", json={"title": "x", "company": "y", "description": "z", "status": "Saved"}).status_code == 200
    application_id = client.get("/applications").json()["applications"][0]["id"]
    response = client.post(f"/applications/{application_id}/generate-materials?confirm=true")
    assert response.status_code == 400 and response.json()["error"]["code"] == "resume_required"


def test_completeness_counts_filled_sections(uploaded):
    before = profile(uploaded)["completeness"]

    put(uploaded, "personal", PERSONAL)
    put(uploaded, "professional", PROFESSIONAL)
    put(uploaded, "preferences", PREFERENCES)

    after = profile(uploaded)["completeness"]
    assert after["percent"] == 100
    assert after["missing"] == []
    assert before["percent"] < 100
    assert "Professional headline" in before["missing"]


# ---------------------------------------------------------
# Validation
# ---------------------------------------------------------

@pytest.mark.parametrize("field, value", [
    ("name", ""),
    ("name", None),
    ("name", "jane@example.org"),
    ("email", ""),
    ("email", "not-an-email"),
    ("phone", "call me"),
    ("phone", "123"),
    ("linkedin_url", "javascript:alert(1)"),
    ("linkedin_url", "https://example.org/in/jane"),
    ("github_url", "https://gitlab.com/jane"),
    ("portfolio_url", "ftp://jane.dev"),
    ("portfolio_url", "not a link"),
    ("location", "x" * 101),
    ("location", "Line one\nLine two"),
])
def test_invalid_personal_values_are_422_and_change_nothing(uploaded, field, value):
    before = raw_row()

    response = put(uploaded, "personal", {**PERSONAL, field: value})

    assert response.status_code == 422
    assert field in error_fields(response)
    assert raw_row() == before
    # The submitted value is never echoed back.
    if isinstance(value, str) and len(value) > 3:
        assert value not in response.text


@pytest.mark.parametrize("section, body, field", [
    ("professional", {**PROFESSIONAL, "expected_graduation": "May 2027"}, "expected_graduation"),
    ("professional", {**PROFESSIONAL, "expected_graduation": "1890-05"}, "expected_graduation"),
    ("professional", {**PROFESSIONAL, "expected_graduation": "2027-13"}, "expected_graduation"),
    ("professional", {**PROFESSIONAL, "headline": "h" * 121}, "headline"),
    ("professional", {**PROFESSIONAL, "projects": ["p" * 1001]}, "projects"),
    ("professional", {**PROFESSIONAL, "languages": [f"L{i}" for i in range(21)]}, "languages"),
    ("preferences", {**PREFERENCES, "employment_types": ["Contract"]}, "employment_types"),
    ("preferences", {**PREFERENCES, "work_arrangements": ["On the moon"]}, "work_arrangements"),
    ("skills", {"skills": ["s" * 51]}, "skills"),
    ("skills", {"skills": "Python"}, "skills"),
])
def test_invalid_values_in_other_sections_are_422(uploaded, section, body, field):
    before = raw_row()

    response = put(uploaded, section, body)

    assert response.status_code == 422
    assert field in error_fields(response)
    assert raw_row() == before


def test_a_missing_key_is_422_so_nothing_is_cleared_by_accident(uploaded):
    before = raw_row()
    body = dict(PERSONAL)
    del body["phone"]

    response = put(uploaded, "personal", body)

    assert response.status_code == 422
    assert "phone" in error_fields(response)
    assert raw_row() == before


@pytest.mark.parametrize("section", ["personal", "professional", "skills", "preferences"])
@pytest.mark.parametrize("sensitive", [
    "work_authorization", "visa_sponsorship", "citizenship", "gender",
    "race", "disability", "veteran_status", "legal_attestations",
    "salary_expectations",
])
def test_sensitive_fields_can_never_be_stored(uploaded, section, sensitive):
    body = {
        "personal": PERSONAL, "professional": PROFESSIONAL,
        "preferences": PREFERENCES, "skills": {"skills": ["Python"]},
    }[section]
    before = raw_row()

    response = put(uploaded, section, {**body, sensitive: "Yes-secret"})

    assert response.status_code == 422
    assert raw_row() == before
    assert "Yes-secret" not in json.dumps(profile(uploaded))


def test_unknown_section_is_404(uploaded):
    assert put(uploaded, "immigration", {"status": "x"}).status_code == 404


def test_values_are_normalized(uploaded):
    put(uploaded, "personal", {
        **PERSONAL,
        "name": "  Jane Q Doe  ",
        "linkedin_url": "linkedin.com/in/jane-doe-dev",
        "portfolio_url": "janedoe.dev",
    })
    put(uploaded, "preferences", {
        **PREFERENCES,
        "preferred_job_titles": [" Backend Intern ", "backend intern", "", "ML Intern"],
        "work_arrangements": ["Hybrid", "Remote"],
    })

    saved = profile(uploaded)
    assert saved["name"] == "Jane Q Doe"
    assert saved["linkedin_url"] == "https://linkedin.com/in/jane-doe-dev"
    assert saved["portfolio_url"] == "https://janedoe.dev"
    assert saved["preferred_job_titles"] == ["Backend Intern", "ML Intern"]
    assert saved["work_arrangements"] == ["Remote", "Hybrid"]


# ---------------------------------------------------------
# Intentionally clearing optional fields
# ---------------------------------------------------------

def test_cleared_contact_field_is_not_refilled_from_the_resume(uploaded):
    # The phone number is still in the saved resume text.
    put(uploaded, "personal", {**PERSONAL, "phone": "", "portfolio_url": None})

    saved = profile(uploaded)
    assert saved["phone"] is None
    assert saved["portfolio_url"] is None
    assert saved["sources"]["phone"] == "manual"  # cleared on purpose
    assert PHONE in raw_row()["resume_text"]


def test_lists_can_be_cleared(uploaded):
    put(uploaded, "professional", PROFESSIONAL)
    put(uploaded, "professional", {**PROFESSIONAL, "projects": [], "certifications": []})

    saved = profile(uploaded)
    assert saved["projects"] == []
    assert saved["certifications"] == []
    assert saved["sources"]["projects"] == "manual"


def test_cleared_field_survives_a_reupload_unless_accepted(uploaded):
    put(uploaded, "personal", {**PERSONAL, "phone": ""})

    response = upload(uploaded, FULL_RESUME + ["Extra line"])
    changes = response.json()["changes"]["fields"]
    phone = next(c for c in changes if c["field"] == "phone")

    assert phone["recommended"] is False
    assert phone["current"] is None
    assert phone["current_source"] == "manual"

    uploaded.post(
        f"/profile/resume-import/{response.json()['import_id']}/apply?expected_version={version_of(uploaded)}",
        json={"accept_fields": [], "accept_skills": []},
    )
    assert profile(uploaded)["phone"] is None


# ---------------------------------------------------------
# Resume re-upload review
# ---------------------------------------------------------

NEW_RESUME = [
    "Jane Doe",
    "new.address@example.org | (410) 555-0111",
    EDUCATION,
    "Skills: Python, Docker, Kubernetes",
    "Projects: Built a Docker deployment pipeline",
]


def test_reupload_changes_nothing_until_reviewed(uploaded):
    before = raw_row()

    response = upload(uploaded, NEW_RESUME, name="new.pdf")

    body = response.json()
    assert response.status_code == 200
    assert body["review_required"] is True
    assert raw_row() == before
    assert profile(uploaded)["pending_resume_import"] is True

    pending = uploaded.get("/profile/resume-import").json()
    assert pending["import_id"] == body["import_id"]
    assert pending["filename"] == "new.pdf"
    fields = {c["field"]: c for c in pending["fields"]}
    assert fields["email"]["current"] == EMAIL
    assert fields["email"]["proposed"] == "new.address@example.org"
    assert fields["name"]["proposed"] == "Jane Doe"
    skills = {(c["skill"], c["action"]) for c in pending["skills"]}
    assert ("Docker", "add") in skills
    assert ("React", "remove") in skills
    assert "linkedin_url" in pending["kept"]


def test_manual_edits_are_never_preselected(uploaded):
    put(uploaded, "personal", {**PERSONAL, "email": "my.choice@example.org"})

    changes = upload(uploaded, NEW_RESUME).json()["changes"]["fields"]
    email = next(c for c in changes if c["field"] == "email")
    name = next(c for c in changes if c["field"] == "name")

    assert email["current_source"] == "manual"
    assert email["recommended"] is False
    assert name["current_source"] == "resume"
    assert name["recommended"] is True


def test_only_accepted_changes_are_applied(uploaded):
    put(uploaded, "personal", {**PERSONAL, "email": "my.choice@example.org"})
    response = upload(uploaded, NEW_RESUME)

    applied = uploaded.post(
        f"/profile/resume-import/{response.json()['import_id']}/apply?expected_version={version_of(uploaded)}",
        json={
            "accept_fields": ["phone"],
            "accept_skills": [{"skill": "Docker", "action": "add"}],
        },
    )

    assert applied.status_code == 200
    saved = profile(uploaded)
    assert saved["email"] == "my.choice@example.org"   # manual edit kept
    assert saved["name"] == NAME                       # not accepted
    assert saved["phone"] == "(410) 555-0111"          # accepted
    assert saved["sources"]["phone"] == "resume"
    assert "Docker" in saved["skills"]
    assert "Kubernetes" not in saved["skills"]         # not accepted
    assert "React" in saved["skills"]                  # removal not accepted
    assert "Docker deployment" in raw_row()["resume_text"]
    assert saved["pending_resume_import"] is False
    assert imports()[-1]["status"] == "applied"


def test_accepting_a_manual_field_replaces_it(uploaded):
    put(uploaded, "personal", {**PERSONAL, "email": "my.choice@example.org"})
    response = upload(uploaded, NEW_RESUME)

    uploaded.post(
        f"/profile/resume-import/{response.json()['import_id']}/apply?expected_version={version_of(uploaded)}",
        json={"accept_fields": ["email"], "accept_skills": []},
    )

    saved = profile(uploaded)
    assert saved["email"] == "new.address@example.org"
    assert saved["sources"]["email"] == "resume"


def test_discarding_keeps_everything_and_the_record(uploaded):
    before = raw_row()
    response = upload(uploaded, NEW_RESUME)

    discarded = uploaded.post(
        f"/profile/resume-import/{response.json()['import_id']}/discard"
    )

    assert discarded.status_code == 200
    assert raw_row() == before
    assert imports()[-1]["status"] == "discarded"  # kept, not deleted
    assert uploaded.get("/profile/resume-import").status_code == 404


def test_a_newer_upload_replaces_the_pending_one(uploaded):
    first = upload(uploaded, NEW_RESUME).json()["import_id"]
    second = upload(uploaded, NEW_RESUME + ["Skills: Rust"]).json()["import_id"]

    statuses = {row["id"]: row["status"] for row in imports()}
    assert statuses == {first: "replaced", second: "pending"}

    stale = uploaded.post(
        f"/profile/resume-import/{first}/apply?expected_version={version_of(uploaded)}",
        json={"accept_fields": [], "accept_skills": []},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "resume_import_not_pending"


def test_an_import_cannot_be_applied_twice(uploaded):
    import_id = upload(uploaded, NEW_RESUME).json()["import_id"]
    decision = {"accept_fields": ["name"], "accept_skills": []}

    assert uploaded.post(f"/profile/resume-import/{import_id}/apply?expected_version={version_of(uploaded)}", json=decision).status_code == 200
    assert uploaded.post(f"/profile/resume-import/{import_id}/apply?expected_version={version_of(uploaded)}", json=decision).status_code == 409


@pytest.mark.parametrize("decision", [
    {"accept_fields": ["headline"], "accept_skills": []},
    {"accept_fields": ["work_authorization"], "accept_skills": []},
    {"accept_fields": [], "accept_skills": [{"skill": "Docker", "action": "keep"}]},
    {"accept_fields": [], "accept_skills": [], "extra": True},
])
def test_invalid_decisions_are_422(uploaded, decision):
    import_id = upload(uploaded, NEW_RESUME).json()["import_id"]

    response = uploaded.post(f"/profile/resume-import/{import_id}/apply?expected_version={version_of(uploaded)}", json=decision)

    assert response.status_code == 422
    assert profile(uploaded)["pending_resume_import"] is True


def test_identical_reupload_needs_no_review(uploaded):
    response = upload(uploaded, FULL_RESUME)

    assert response.json()["review_required"] is False
    assert profile(uploaded)["pending_resume_import"] is False


def test_profile_edited_after_upload_is_compared_again(uploaded):
    import_id = upload(uploaded, NEW_RESUME).json()["import_id"]
    # Meanwhile the user types the same email the new resume has.
    put(uploaded, "personal", {**PERSONAL, "email": "new.address@example.org"})

    pending = uploaded.get("/profile/resume-import").json()
    assert "email" not in {c["field"] for c in pending["fields"]}

    uploaded.post(
        f"/profile/resume-import/{import_id}/apply?expected_version={version_of(uploaded)}",
        json={"accept_fields": ["email"], "accept_skills": []},
    )
    assert profile(uploaded)["sources"]["email"] == "manual"


# ---------------------------------------------------------
# Skills
# ---------------------------------------------------------

def test_manual_skills_are_canonical_deduplicated_and_labelled(uploaded):
    response = put(uploaded, "skills", {
        "skills": ["Python", "python", "postgres", "PostgreSQL", "k8s", "Bevy Engine"],
    })

    saved = profile(uploaded)
    assert response.status_code == 200
    assert saved["skills"] == ["Python", "PostgreSQL", "Kubernetes", "Bevy Engine"]
    details = {d["name"]: d for d in saved["skill_details"]}
    assert details["Python"] == {"name": "Python", "source": "resume", "in_resume": True}
    assert details["PostgreSQL"]["source"] == "manual"
    assert details["PostgreSQL"]["in_resume"] is False
    assert details["Bevy Engine"]["source"] == "manual"


def test_manual_skills_are_never_proposed_for_removal(uploaded):
    put(uploaded, "skills", {"skills": ["Python", "React", "SQL", "Machine Learning", "Haskell"]})

    skills = upload(uploaded, NEW_RESUME).json()["changes"]["skills"]

    assert ("Haskell", "remove") not in {(c["skill"], c["action"]) for c in skills}


def test_removed_resume_skill_is_offered_again_but_not_preselected(uploaded):
    put(uploaded, "skills", {"skills": ["Python", "SQL", "Machine Learning"]})  # React removed

    skills = upload(uploaded, FULL_RESUME + ["Extra"]).json()["changes"]["skills"]
    react = next(c for c in skills if c["skill"] == "React")

    assert react["action"] == "add"
    assert react["recommended"] is False
    assert react["reason"] == "You removed this skill earlier."


def test_skill_catalog_endpoint(uploaded):
    response = uploaded.get("/skills/catalog")

    names = [item["name"] for item in response.json()["skills"]]
    assert response.status_code == 200
    assert "PostgreSQL" in names
    assert len(names) == len(set(names))
    assert {"name": "PostgreSQL", "aliases": ["Postgres"], "category": "databases"} in response.json()["skills"]


@pytest.mark.parametrize("text", [
    "Improved storage and average leverage; digital marketing",
    "I react quickly and go to every meeting",
    "Spring 2024 semester; American Express; Grade: C",
    "Section C of the report",
    "We are swift and use a rusty pipeline",
])
def test_detector_avoids_false_matches(text):
    assert detect_skills(text) == []


@pytest.mark.parametrize("text, expected", [
    ("Languages: Python, Go, R, C, C++, C#", ["Python", "C", "C++", "C#", "Go", "R"]),
    ("Built with React and Node.js using Postgres", ["React", "Node.js", "PostgreSQL"]),
    ("RAG pipelines with LangChain and Git", ["RAG", "LangChain", "Git"]),
    ("JavaScript only", ["JavaScript"]),
])
def test_detector_finds_real_skills(text, expected):
    assert sorted(detect_skills(text)) == sorted(expected)


def test_skill_names_are_canonical():
    assert canonical_skill(" postgres ") == "PostgreSQL"
    assert canonical_skill("my   own skill") == "my own skill"
    assert dedupe_skills(["React", "react.js", "ReactJS"]) == ["React"]
    assert all(item["name"] == canonical_skill(item["name"]) for item in catalog())


# ---------------------------------------------------------
# Persistence and compatibility
# ---------------------------------------------------------

def test_edits_survive_a_real_backend_restart(uploaded, tmp_path):
    put(uploaded, "personal", {**PERSONAL, "phone": ""})
    put(uploaded, "professional", PROFESSIONAL)
    put(uploaded, "preferences", PREFERENCES)
    put(uploaded, "skills", {"skills": ["Python", "Docker"]})
    expected = profile(uploaded)

    script = """
import json
from fastapi.testclient import TestClient
import main
print(json.dumps(TestClient(main.app).get("/profile").json()))
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI", "ADZUNA"))}
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    result = subprocess.run(
        [sys.executable, "-c", script], cwd=tmp_path, env=env,
        capture_output=True, text=True, timeout=60,
    )

    assert result.returncode == 0, result.stderr[-2000:]
    assert json.loads(result.stdout.strip().splitlines()[-1]) == expected


def test_old_database_is_upgraded_without_losing_data(main_module, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    connection = sqlite3.connect("applications.db")
    connection.execute("""
        CREATE TABLE resume_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, education TEXT NOT NULL,
            career_goal TEXT NOT NULL, skills TEXT NOT NULL,
            experience TEXT NOT NULL, projects TEXT NOT NULL,
            resume_text TEXT NOT NULL
        )
    """)
    connection.execute(
        "INSERT INTO resume_profiles (name, education, career_goal, skills, "
        "experience, projects, resume_text) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (NAME, EDUCATION,
         "Software Engineering, AI, Machine Learning, or GenAI Internship",
         json.dumps(["Python", "React"]), "[]", "[]",
         "\n".join(FULL_RESUME)),
    )
    connection.commit()
    connection.close()

    from conftest import create_all_tables
    create_all_tables()
    create_all_tables()  # running twice is safe

    from fastapi.testclient import TestClient
    client = TestClient(main_module.app)
    saved = client.get("/profile").json()

    assert saved["name"] == NAME
    assert saved["skills"] == ["Python", "React"]
    assert saved["sources"]["name"] == "resume"
    assert saved["email"] == EMAIL  # filled from the resume text
    assert saved["career_goal"] is None  # old fixed text is not the user's
    assert raw_row()["career_goal"].startswith("Software Engineering")  # row untouched

    assert put(client, "professional", PROFESSIONAL).status_code == 200
    assert profile_rows() == [(1,)]


def test_damaged_source_data_does_not_break_the_profile(uploaded):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(
        "UPDATE resume_profiles SET field_sources = 'not json', skill_sources = '[1]'"
    )
    connection.commit()
    connection.close()

    saved = profile(uploaded)
    assert saved["name"] == NAME
    assert saved["sources"]["name"] == "resume"


def test_profile_editing_never_calls_the_ai(uploaded, monkeypatch):
    from services import ai_service

    calls = []
    monkeypatch.setattr(ai_service, "_get_client", lambda: calls.append(1))

    put(uploaded, "personal", PERSONAL)
    put(uploaded, "professional", PROFESSIONAL)
    put(uploaded, "skills", {"skills": ["Python"]})
    put(uploaded, "preferences", PREFERENCES)
    import_id = upload(uploaded, NEW_RESUME).json()["import_id"]
    uploaded.get("/profile/resume-import")
    uploaded.post(f"/profile/resume-import/{import_id}/apply?expected_version={version_of(uploaded)}",
                  json={"accept_fields": ["name"], "accept_skills": []})
    uploaded.get("/skills/catalog")

    assert calls == []


# ---------------------------------------------------------
# Two tabs cannot silently overwrite each other
# ---------------------------------------------------------

def test_every_write_raises_the_version(uploaded):
    first = profile(uploaded)["version"]
    put(uploaded, "personal", {**PERSONAL, "location": "Annapolis, MD"})
    second = profile(uploaded)["version"]

    assert first >= 1 and second == first + 1


def test_a_stale_tab_gets_409_and_changes_nothing(uploaded):
    tab_a = tab_b = profile(uploaded)["version"]

    # Tab B saves first.
    assert put(uploaded, "personal", {**PERSONAL, "location": "Annapolis, MD"}, version=tab_b).status_code == 200
    before = raw_row()

    # Tab A still has the old version: refused, nothing written.
    response = put(uploaded, "personal", {**PERSONAL, "phone": None}, version=tab_a)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "profile_changed_elsewhere"
    assert "another tab" in response.json()["error"]["message"]
    assert raw_row() == before
    assert profile(uploaded)["location"] == "Annapolis, MD"
    assert profile(uploaded)["phone"] is not None


def test_a_stale_tab_is_refused_for_other_sections_too(uploaded):
    stale = profile(uploaded)["version"]
    put(uploaded, "skills", {"skills": ["Python"]})

    assert put(uploaded, "preferences", PREFERENCES, version=stale).status_code == 409
    assert profile(uploaded)["preferred_job_titles"] == []


def test_the_version_is_required(uploaded):
    response = uploaded.put("/profile/sections/personal", json=PERSONAL)

    assert response.status_code == 422
    assert "expected_version" in str(response.json()["error"]["details"])


@pytest.mark.parametrize("version", [-1, "abc"])
def test_invalid_versions_are_422(uploaded, version):
    response = put(uploaded, "personal", PERSONAL, version=version)

    assert response.status_code == 422


def test_applying_a_review_after_another_edit_is_refused(uploaded):
    response = upload(uploaded, ["Jane Q Doe", "new.address@example.org", "Skills: Python, Go"])
    import_id = response.json()["import_id"]
    stale = profile(uploaded)["version"]

    put(uploaded, "personal", {**PERSONAL, "email": "typed.later@example.org"})

    refused = uploaded.post(
        f"/profile/resume-import/{import_id}/apply?expected_version={stale}",
        json={"accept_fields": ["email"], "accept_skills": []},
    )

    assert refused.status_code == 409
    assert profile(uploaded)["email"] == "typed.later@example.org"
    assert imports()[-1]["status"] == "pending"  # can still be reviewed again


def test_concurrent_writes_with_one_version_only_one_wins(uploaded):
    from database import database as db

    version = profile(uploaded)["version"]
    db.upsert_resume_profile({"location": "First"}, expected_version=version)

    with pytest.raises(db.ProfileVersionConflict):
        db.upsert_resume_profile({"location": "Second"}, expected_version=version)

    assert profile(uploaded)["location"] == "First"


def test_old_profiles_start_at_version_zero(uploaded):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("UPDATE resume_profiles SET profile_version = 0")
    connection.commit()
    connection.close()

    assert profile(uploaded)["version"] == 0
    assert put(uploaded, "personal", {**PERSONAL, "location": "Annapolis, MD"}, version=0).status_code == 200
    assert profile(uploaded)["version"] == 1
