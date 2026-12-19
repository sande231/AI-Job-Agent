"""
Phase 1, step 7b: the edited profile is used consistently.

- Every AI feature sends the same candidate text: the redacted resume
  plus the profile facts the candidate confirmed - never contact
  details, location, links or job preferences.
- Profile edits that change those facts mark saved analyses as
  possibly outdated; nothing is re-analyzed automatically.
- Live discovery searches with the candidate's preferred job titles.
- Application previews use the edited contact details.
- Older databases keep working.

OpenAI, Adzuna and Gmail are blocked (conftest.py); tests use fakes.
"""

import sqlite3

import pytest

from database import database
from services.ai_candidate import (
    PROFILE_BLOCK_HEADER,
    ai_profile_fingerprint,
    candidate_text_for_ai,
)
from services.candidate_profile import load_candidate_profile
from services.job_discovery_service import MAX_SEARCH_KEYWORDS
from services.job_preferences import DEFAULT_SEARCH_KEYWORDS, search_keywords_for
from test_candidate_profile import (
    EMAIL,
    FULL_RESUME,
    NAME,
    add_application,
    add_greenhouse_job,
    assert_no_personal_details,
)
from test_job_analysis import adzuna_job, ai_reply, fake_adzuna, fake_ai, raw_row
from testing_analysis import save_old_analysis
from test_profile_editing import PERSONAL, PROFESSIONAL, put, upload


# Distinctive values, so a leak is easy to spot in a prompt.
PREFERENCES = {
    "preferred_job_titles": ["Platform Tooling Apprentice"],
    "employment_types": ["Internship"],
    "preferred_locations": ["Zebraville"],
    "work_arrangements": ["Remote"],
    "preferred_industries": ["Quokka Finance"],
}
LOCATION = "Columbia, MD"
NOT_FOR_AI = [
    LOCATION, "Columbia", "Platform Tooling Apprentice", "Zebraville",
    "Quokka Finance",
]

# Phase 3B: a posting must say enough about the job to be analyzed
# ("Python" alone is now "not enough information", with no AI call).
REALISTIC_JOB_TEXT = "Build Python services and SQL reports for the analytics group, write tests and document the APIs."


@pytest.fixture
def uploaded(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


def edit_profile(client):
    """A profile with every kind of edit: facts, contacts, preferences."""
    assert put(client, "personal", {**PERSONAL, "location": LOCATION}).status_code == 200
    assert put(client, "professional", {
        **PROFESSIONAL,
        "headline": "Backend-focused CS student",
    }).status_code == 200
    # PostgreSQL added by hand; React removed although the resume has it.
    assert put(client, "skills", {
        "skills": ["Python", "SQL", "Machine Learning", "FastAPI", "PostgreSQL"],
    }).status_code == 200
    assert put(client, "preferences", PREFERENCES).status_code == 200


def prompt_text(prompts):
    assert len(prompts) == 1, prompts
    return str(prompts[0])


def assert_profile_sent_safely(text):
    assert PROFILE_BLOCK_HEADER in text
    assert "Headline: Backend-focused CS student" in text
    assert "PostgreSQL" in text  # confirmed by the candidate
    # Phase 3G.1: React (removed by the candidate although the resume has
    # it) is taken out of the text itself, and the AI is not told that
    # anything was removed (until 3G.1 a line named it).
    assert "React" not in text
    assert "Do not claim these skills" not in text and "removed them" not in text
    assert "AWS Cloud Practitioner" in text
    assert_no_personal_details(text)

    for value in NOT_FOR_AI:
        assert value not in text, f"{value!r} sent to the AI"


# ---------------------------------------------------------
# The candidate text itself
# ---------------------------------------------------------

def test_candidate_text_contains_only_confirmed_facts():
    profile = {
        "resume_text": "Jane Example\njane@example.org\nLives in Columbia, MD.\nPython developer",
        "name": "Jane Example",
        "email": "jane@example.org",
        "location": "Columbia, MD",
        "headline": "Data engineer in training",
        "skills": ["Python", "dbt"],
        "experience": ["Analytics intern at Example Co"],
        "projects": [],
        "preferred_job_titles": ["Secret Title"],
        "preferred_industries": ["Secret Industry"],
        "skill_sources": {"Python": "resume", "dbt": "manual", "Java": "dismissed"},
    }

    text = candidate_text_for_ai(profile)

    assert text.startswith("Resume:\n")
    assert "Headline: Data engineer in training" in text
    assert "Skills: Python, dbt" in text
    assert "Work experience:\n- Analytics intern at Example Co" in text
    # Phase 3G.1: a removed skill is not named to the AI at all.
    assert "Java" not in text and "Do not claim these skills" not in text
    assert "Projects" not in text  # empty facts are left out

    for value in ["Jane Example", "jane@example.org", "Columbia", "Secret Title", "Secret Industry"]:
        assert value not in text


def test_a_name_changed_by_hand_is_removed_in_both_spellings(uploaded):
    put(uploaded, "personal", {**PERSONAL, "name": "Janet Example"})
    profile = database.get_resume_profile_from_db()
    from services.candidate_profile import load_candidate_profile

    text = candidate_text_for_ai(load_candidate_profile())

    assert profile["name"] == "Janet Example"
    assert "Janet Example" not in text
    assert NAME not in text  # the name still written in the resume
    assert_no_personal_details(text)


def test_personal_details_typed_into_facts_are_removed(uploaded):
    put(uploaded, "professional", {
        **PROFESSIONAL,
        "headline": f"{NAME} - CS student",
        "projects": [
            "Portfolio site, see linkedin.com/in/jane-doe-dev",
            f"Contact me at {EMAIL} for the demo",
        ],
    })
    from services.candidate_profile import load_candidate_profile

    text = candidate_text_for_ai(load_candidate_profile())

    assert "Headline: [Candidate Name] - CS student" in text
    assert "Portfolio site, see [LinkedIn]" in text
    assert_no_personal_details(text)


def test_no_resume_and_no_facts_gives_empty_text():
    assert candidate_text_for_ai({}) == ""
    assert candidate_text_for_ai(None) == ""


def test_fingerprint_follows_only_facts_the_ai_sees():
    base = {"skills": ["Python"], "headline": "Student", "email": "a@example.org"}
    fp = ai_profile_fingerprint(base)

    assert ai_profile_fingerprint({**base, "email": "b@example.org"}) == fp
    assert ai_profile_fingerprint({**base, "location": "Elsewhere"}) == fp
    assert ai_profile_fingerprint({**base, "preferred_job_titles": ["X"]}) == fp
    assert ai_profile_fingerprint({**base, "headline": " Student "}) == fp

    assert ai_profile_fingerprint({**base, "skills": ["Python", "SQL"]}) != fp
    assert ai_profile_fingerprint({**base, "headline": "Graduate"}) != fp
    assert ai_profile_fingerprint({**base, "skill_sources": {"React": "dismissed"}}) != fp


# ---------------------------------------------------------
# Every AI feature sends the same, current, safe text
# ---------------------------------------------------------

# Phase 3G.1: "ai-match" and "interview-prep" are retired (410, no AI call).
@pytest.mark.parametrize("route", [
    "generate-materials",
    "form-assistance",
    "documents/generate-cover-letter",
])
def test_ai_features_use_the_edited_profile(uploaded, monkeypatch, route):
    edit_profile(uploaded)
    prompts = fake_ai(monkeypatch)

    uploaded.post(f"/applications/{add_application()}/{route}?confirm=true")

    assert_profile_sent_safely(prompt_text(prompts))


def test_live_discovery_and_the_retired_reanalysis_send_nothing(uploaded, monkeypatch, main_module):
    edit_profile(uploaded)
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    prompts = fake_ai(monkeypatch)

    saved = uploaded.post("/jobs/live-discover-and-save").json()
    assert prompts == []  # Phase 3E: discovery matches locally, no AI

    job_id = saved["saved_jobs"][0]["id"]
    # Phase 3G.1: the reanalysis is retired (it sent the edited profile
    # until then).
    for path in (f"/discovered-jobs/{job_id}/reanalyze?confirm=true", f"/discovered-jobs/{job_id}/reanalyze?force=true&confirm=true"):
        assert uploaded.post(path).status_code == 410
    assert prompts == []


def test_sample_discovery_never_sends_the_profile_to_the_ai(uploaded, monkeypatch, main_module):
    edit_profile(uploaded)
    monkeypatch.setattr(main_module, "get_sample_internships", lambda: [adzuna_job()])
    prompts = fake_ai(monkeypatch)

    saved = uploaded.post("/jobs/discover-and-save").json()

    assert prompts == [] and saved["saved_count"] == 1


def test_editing_the_profile_never_calls_the_ai(uploaded, monkeypatch):
    prompts = fake_ai(monkeypatch)

    edit_profile(uploaded)
    uploaded.get("/profile")
    uploaded.get("/discovered-jobs")

    assert prompts == []


# ---------------------------------------------------------
# Saved analyses are flagged after relevant profile edits
# ---------------------------------------------------------

@pytest.fixture
def analyzed(uploaded, monkeypatch, main_module):
    """
    One job saved by live discovery with the analysis the retired one-step
    analysis saved (Phase 3G.1: written directly, as older databases hold it).
    """
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    fake_ai(monkeypatch)
    saved = uploaded.post("/jobs/live-discover-and-save").json()
    job_id = saved["saved_jobs"][0]["id"]
    save_old_analysis(main_module, job_id, ai_reply())

    assert job(uploaded, job_id)["outdated_reasons"] == []
    return job_id


def job(client, job_id):
    return client.get(f"/discovered-jobs/{job_id}").json()["job"]


def current_skills():
    return database.get_resume_profile_from_db()["skills"]


def test_analysis_stores_a_profile_fingerprint_but_never_returns_it(uploaded, analyzed):
    assert raw_row(analyzed)["analysis_profile_hash"]
    assert "analysis_profile_hash" not in job(uploaded, analyzed)

    listed = uploaded.get("/discovered-jobs").json()["jobs"][0]
    assert "analysis_profile_hash" not in listed


@pytest.mark.parametrize("section, body", [
    ("skills", {"skills": ["Python", "SQL"]}),
    ("professional", {**PROFESSIONAL, "headline": "New headline"}),
])
def test_relevant_profile_edit_marks_analysis_outdated(uploaded, analyzed, section, body):
    assert put(uploaded, section, body).status_code == 200

    shown = job(uploaded, analyzed)

    assert shown["outdated_reasons"] == ["profile_changed"]
    assert shown["analysis_outdated"] is True
    # The saved analysis itself is untouched.
    assert shown["match_score"] == 80


@pytest.mark.parametrize("section, body", [
    ("personal", {**PERSONAL, "email": "someone.else@example.org", "location": LOCATION}),
    ("preferences", PREFERENCES),
])
def test_contact_and_preference_edits_do_not_mark_it_outdated(uploaded, analyzed, section, body):
    assert put(uploaded, section, body).status_code == 200

    assert job(uploaded, analyzed)["outdated_reasons"] == []


def test_undoing_an_edit_makes_the_analysis_current_again(uploaded, analyzed):
    original = current_skills()

    put(uploaded, "skills", {"skills": original + ["Docker"]})
    assert job(uploaded, analyzed)["outdated_reasons"] == ["profile_changed"]

    put(uploaded, "skills", {"skills": original})
    assert job(uploaded, analyzed)["outdated_reasons"] == []


def test_after_a_profile_edit_the_saved_analysis_stays_outdated_and_nothing_is_sent(uploaded, analyzed, monkeypatch):
    """Until Phase 3G.1 a reanalysis made it current again; it is retired, so it stays marked outdated."""
    put(uploaded, "skills", {"skills": current_skills() + ["Docker"]})
    prompts = fake_ai(monkeypatch)

    assert uploaded.post(f"/discovered-jobs/{analyzed}/reanalyze?confirm=true").status_code == 410

    assert prompts == []
    assert job(uploaded, analyzed)["outdated_reasons"] == ["profile_changed"]


def test_application_analysis_shows_profile_change(uploaded, analyzed):
    response = uploaded.post(f"/discovered-jobs/{analyzed}/apply")
    assert response.status_code == 200, response.text
    application_id = response.json()["application_id"]

    put(uploaded, "skills", {"skills": ["Python"]})

    shown = uploaded.get(f"/applications/{application_id}/analysis").json()["job"]
    assert shown["outdated_reasons"] == ["profile_changed"]


def set_row(job_id, **values):
    connection = sqlite3.connect(database.DATABASE_NAME)
    try:
        assignments = ", ".join(f"{key} = ?" for key in values)
        connection.execute(
            f"UPDATE discovered_jobs SET {assignments} WHERE id = ?",
            (*values.values(), job_id),
        )
        connection.execute(
            "UPDATE resume_profiles SET ai_profile_updated_at = NULL"
        )
        connection.commit()
    finally:
        connection.close()


def test_older_analysis_without_fingerprint_uses_the_edit_date(uploaded, analyzed):
    # As saved before step 7b: no profile fingerprint.
    set_row(analyzed, analysis_profile_hash=None, analyzed_at="2026-01-01T00:00:00+00:00")
    assert job(uploaded, analyzed)["outdated_reasons"] == []

    # A relevant edit after the analysis was made.
    put(uploaded, "skills", {"skills": ["Python"]})
    assert job(uploaded, analyzed)["outdated_reasons"] == ["profile_changed"]


def test_older_analysis_made_after_the_last_edit_stays_current(uploaded, analyzed):
    put(uploaded, "skills", {"skills": ["Python"]})
    set_row(analyzed, analysis_profile_hash=None, analyzed_at="2999-01-01T00:00:00+00:00")
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("UPDATE resume_profiles SET ai_profile_updated_at = '2026-06-01T00:00:00+00:00'")
    connection.commit()
    connection.close()

    assert job(uploaded, analyzed)["outdated_reasons"] == []


# ---------------------------------------------------------
# Discovery searches with the candidate's preferences
# ---------------------------------------------------------

def test_search_keywords_default_without_preferences():
    assert search_keywords_for(None) == list(DEFAULT_SEARCH_KEYWORDS)
    assert search_keywords_for({"preferred_job_titles": []}) == list(DEFAULT_SEARCH_KEYWORDS)
    assert search_keywords_for({"preferred_job_titles": ["  ", None]}) == list(DEFAULT_SEARCH_KEYWORDS)


def test_search_keywords_from_titles():
    assert search_keywords_for({
        "preferred_job_titles": ["Backend Engineer", "ML Intern", "backend engineer"],
        "employment_types": ["Internship"],
    }) == ["Backend Engineer intern", "ML Intern"]

    # Full-time (or both): titles are used as written.
    assert search_keywords_for({
        "preferred_job_titles": ["Backend Engineer"],
        "employment_types": ["Internship", "Full-time"],
    }) == ["Backend Engineer"]


def test_search_keywords_are_capped_so_costs_do_not_grow():
    titles = [f"Role {n}" for n in range(10)]

    assert len(search_keywords_for({"preferred_job_titles": titles})) == MAX_SEARCH_KEYWORDS
    assert MAX_SEARCH_KEYWORDS == len(DEFAULT_SEARCH_KEYWORDS)


def test_live_discovery_searches_preferred_titles(uploaded, monkeypatch, main_module):
    searched = []

    def fake_search(results_per_category, plan=None, **_):
        searched.append([search["keyword"] for search in plan["searches"]])
        return []

    monkeypatch.setattr(main_module, "search_multiple_internship_categories", fake_search)

    uploaded.post("/jobs/live-discover-and-save")
    put(uploaded, "preferences", PREFERENCES)
    uploaded.post("/jobs/live-discover-and-save")

    assert searched == [
        list(DEFAULT_SEARCH_KEYWORDS),
        # In the preferred location, plus remote jobs anywhere.
        ["Platform Tooling Apprentice intern", "Platform Tooling Apprentice intern remote"],
    ]


# ---------------------------------------------------------
# Application previews and older databases
# ---------------------------------------------------------

def test_application_preview_uses_edited_contact_details(uploaded):
    put(uploaded, "personal", {**PERSONAL, "email": "edited@example.org"})
    job_id = add_greenhouse_job()

    fields = uploaded.post(f"/discovered-jobs/{job_id}/prepare-application").json()["fields"]

    assert fields["email"] == "edited@example.org"
    assert fields["email"] != EMAIL


def test_old_discovered_jobs_table_gains_the_column_and_keeps_rows(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("""
        CREATE TABLE discovered_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, company TEXT NOT NULL,
            description TEXT NOT NULL, location TEXT, job_url TEXT,
            source TEXT, match_score INTEGER,
            status TEXT NOT NULL DEFAULT 'Discovered'
        )
    """)
    connection.execute(
        "INSERT INTO discovered_jobs (title, company, description, match_score) "
        "VALUES ('Old', 'Co', 'Desc', 70)"
    )
    connection.commit()
    connection.close()

    database.create_discovered_jobs_table()
    database.create_discovered_jobs_table()  # running twice is safe

    rows = database.get_discovered_jobs_from_db()
    assert len(rows) == 1
    assert rows[0]["title"] == "Old" and rows[0]["match_score"] == 70
    assert rows[0]["analysis_profile_hash"] is None


# ---------------------------------------------------------
# Phase 2F: the redesigned profile sections
# ---------------------------------------------------------

def _entries(client, column):
    return client.get("/profile").json()[column]


def test_saving_unchanged_older_entries_keeps_analyses_current(uploaded, analyzed):
    # The resume's own lines, saved once as records without edits.
    for section, column in (("education", "education_entries"), ("experience", "experience_entries"), ("projects", "project_entries"), ("certifications", "certification_entries")):
        assert put(uploaded, section, {column: _entries(uploaded, column)}).status_code == 200

    assert job(uploaded, analyzed)["outdated_reasons"] == []


def test_new_project_record_marks_analysis_outdated_without_touching_it(uploaded, analyzed):
    project = {"name": "Transit Map", "description": "Late buses on a map.", "technologies": ["React"]}
    entries = _entries(uploaded, "project_entries") + [project]
    assert put(uploaded, "projects", {"project_entries": entries}).status_code == 200

    shown = job(uploaded, analyzed)
    assert shown["outdated_reasons"] == ["profile_changed"]
    assert shown["match_score"] == 80  # nothing rewritten


@pytest.mark.parametrize("section, body", [
    ("identity", {
        "name": "Jane Doe", "preferred_name": "Janie", "headline": None, "email": "someone.else@example.org",
        "phone": "+44 20 7946 0958", "city": "Columbia", "region": "MD", "country": "United States",
        "linkedin_url": None, "github_url": None, "portfolio_url": None, "website_url": "janie.example.org",
    }),
    ("job_preferences", {**PREFERENCES, "experience_level": "student", "preferred_technologies": ["Rust"], "excluded_keywords": ["Senior"], "career_areas": ["Data"]}),
])
def test_contact_and_new_preference_sections_do_not_mark_it_outdated(uploaded, analyzed, section, body):
    current = uploaded.get("/profile").json()
    if section == "identity":
        body = {**body, "name": current["name"], "headline": current.get("headline")}
    assert put(uploaded, section, body).status_code == 200

    assert job(uploaded, analyzed)["outdated_reasons"] == []


def test_new_preferences_never_reach_the_ai_and_search_still_uses_titles(uploaded, monkeypatch):
    prompts = fake_ai(monkeypatch)
    body = {**PREFERENCES, "experience_level": "student", "preferred_technologies": ["Zebracode"], "excluded_keywords": ["Quokkaword"], "career_areas": ["Narwhal Analytics"]}
    assert put(uploaded, "job_preferences", body).status_code == 200

    profile = database.get_resume_profile_from_db()
    assert search_keywords_for(profile)[0].startswith("Platform Tooling Apprentice")
    text = candidate_text_for_ai(load_candidate_profile())
    for value in ("Zebracode", "Quokkaword", "Narwhal Analytics", "Platform Tooling Apprentice"):
        assert value not in text
    assert prompts == []  # saving never calls the AI
