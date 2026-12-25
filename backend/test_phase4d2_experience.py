"""
Phase 4D.2: experience-level and years attribution (posting reader rules
4d2.1, matching rules 4d2.1). Whose level and whose years a sentence states;
the job title before the description; conflicts recorded, not resolved; the
matching scale, weights and formulas unchanged. Synthetic postings only.

The frozen evaluation is in test_phase4d2_evaluation.py; this file checks the
behaviour directly and writes the frontend fixture (UPDATE_FIXTURES=1).
"""

import json
import os
from pathlib import Path

import pytest

from database import database
from services import experience_reader, job_matching
from services.job_requirements import extract_requirements
from services.job_understanding import RULES_VERSION
from test_candidate_profile import upload
from test_job_matching import REF
from test_phase3e_api import RESUME, job_preferences, no_ai, put_section  # noqa: F401

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "phase4d2_experience.json"


def experience(title, description):
    return extract_requirements(title, description, None)["experience"]


def match_level(title, description):
    reading = extract_requirements(title, description, None)
    return job_matching._job_level(title, reading)


def test_versions():
    # Phase 4D.2.1 (changed assertion): was "4d2.1" for all three (alternative qualifications, student
    # positions, mentors' years).
    # Phase 4D.2.2 (changed assertion): was "4d21.1" for all three (qualification generalisation,
    # wider ownership of other people's and the organisation's years, matching M1).
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5"
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert job_matching.MATCHING_RULES_VERSION == "4d21.6"


# ---------------------------------------------------------------- the reported bug

def test_the_intern_posting_is_never_senior_because_of_other_peoples_pay():
    text = "Analyze data with SQL and Excel.\nOur senior engineers earn $150,000 a year.\nSummer 2027, Baltimore."
    exp = experience("Data Analyst Intern", text)
    assert exp["level"] == "intern" and exp["level_source"] == "title" and exp["level_status"] == "stated"
    assert match_level("Data Analyst Intern", text) == (0, "title")


@pytest.mark.parametrize("title, sentence", [
    ("Graduate Software Engineer", "You will pair with senior engineers on code reviews."),
    ("Game QA Tester", "Our senior producers make the final call on releases."),
    ("Software Developer", "You will be mentored by a senior developer."),
    ("Data Analyst", "Report to the Director of Analytics."),
    ("Data Analyst", "Present findings to senior leadership."),
    ("Junior Accountant", "Our managers have 15 years of experience."),
    ("Support Analyst", "Grow into a senior role within two years."),
    ("IT Technician", "Seniors and juniors in college may apply."),
])
def test_mentions_of_other_people_or_futures_are_not_this_openings_level(title, sentence):
    exp = experience(title, f"Help our team every day.\n{sentence}")
    assert exp["level"] not in ("senior", "staff", "lead", "manager", "director")
    level, source = match_level(title, f"Help our team every day.\n{sentence}")
    assert not (source == "posting" and level >= 3)


def test_genuine_senior_and_management_openings_are_kept():
    assert experience("Senior Data Analyst", "Analyze data.")["level"] == "senior"
    assert experience("Engineering Manager", "Manage a team of six engineers.")["level"] == "manager"
    assert experience("Director of IT", "Own the IT budget.")["level"] == "director"
    assert experience("Lead Software Engineer", "Lead design reviews.")["level"] == "lead"
    assert experience("Staff Engineer, Infrastructure", "Set direction.")["level"] == "staff"
    exp = experience("Software Engineer", "This is a senior role on the platform team.")
    assert exp["level"] == "senior" and exp["level_source"] == "posting"
    assert match_level("Software Engineer", "This is a senior role on the platform team.") == (3, "posting")


def test_words_that_are_not_levels_in_a_title():
    for title in ("Senior Care Aide", "Lead Generation Coordinator", "Staff Accountant", "Product Manager",
                  "Executive Assistant"):
        assert experience(title, "Help our clients.")["level"] is None, title


def test_a_title_range_is_not_a_level():
    exp = experience("Software Engineer (Junior to Senior)", "Build our services.")
    assert exp["level"] is None and exp["level_status"] == "ambiguous"
    assert match_level("Software Engineer (Junior to Senior)", "Build our services.") == (None, None)


def test_the_title_wins_over_a_posting_statement_and_the_conflict_is_recorded():
    reading = extract_requirements("Junior Developer", "This is a senior position.", None)
    assert reading["experience"]["level"] == "junior" and reading["experience"]["level_source"] == "title"
    assert any("The job title says" in str(item) for item in reading["conflicts"])


def test_an_intern_title_asking_for_many_years_is_a_conflict_not_a_new_level():
    reading = extract_requirements("Data Analyst Intern", "Requirements: 5+ years of experience with SQL.", None)
    assert reading["experience"]["level"] == "intern" and reading["experience"]["min_years"] == 5
    assert reading["conflicts"]


# ---------------------------------------------------------------- managers of a department

def test_a_department_manager_is_shown_as_a_manager_but_matched_as_before():
    # The Phase 4D.2 ranking check: as level 5 ("manager or director") office
    # and marketing managers fell far below their own holders (RC07 nDCG@10
    # 0.995 -> 0.605). Matching judges them from the years, as in Phase 4D.1.
    text = "Run the front office.\n5+ years of office experience required."
    assert experience("Office Manager", text)["level"] == "manager"
    assert experience_reader.title_level("Office Manager") == ("manager", None)
    assert match_level("Office Manager", text) == (3, "years")
    assert experience_reader.title_level("Engineering Manager") == ("manager", 5)
    assert experience_reader.title_level("Senior IT Manager") == ("manager", 3)


# ---------------------------------------------------------------- years

@pytest.mark.parametrize("sentence", [
    "Our analysts average 12 years of experience.",
    "Learn from professionals with 8+ years of experience.",
    "Work alongside engineers who have 10 years of experience.",
    "Founded 25 years ago, we serve the whole state.",
    "Our team has 40 years of combined experience.",
    "We have a 30-year history of service.",
])
def test_other_peoples_and_the_organisations_years_are_not_required(sentence):
    reading = extract_requirements("Data Analyst", f"Analyze data with SQL.\n{sentence}", None)
    assert reading["experience"]["min_years"] is None
    assert reading["min_years"] is None  # the Phase 3C field reads the same
    if "experience" in sentence:  # (an organisation's age is not read as years of experience at all)
        assert reading["experience"]["not_applicant"]


def test_the_applicants_years_in_the_same_sentence_are_kept():
    exp = experience("Data Analyst", "Our analysts average 12 years of experience, and you need 2+ years of SQL experience.")
    assert exp["min_years"] == 2


def test_required_and_preferred_years_are_apart():
    exp = experience("Data Analyst", "3+ years of Python experience required.\n5 years of experience preferred.")
    assert exp["min_years"] == 3 and exp["preferred_min_years"] == 5
    exp = experience("Data Analyst", "2 years of experience preferred, not required.")
    assert exp["min_years"] is None and exp["preferred_min_years"] == 2 and exp["optional"] is True


def test_no_experience_required_is_its_own_field():
    exp = experience("Barista", "No experience required. We train you.")
    assert exp["no_experience_required"] is True and exp["min_years"] is None


def test_alternative_qualifications_are_kept():
    # The same as Phase 4D.1: a degree or years, never years required on their own.
    reading = extract_requirements("IT Specialist",
                                   "Bachelor's degree or 4 years of equivalent experience in IT support.", None)
    assert reading["groups"][0]["type"] == "alternative"
    assert reading["groups"][0]["options"] == [{"degree": "bachelor"}, {"years": 4}]
    assert reading["experience"]["min_years"] is None and reading["education"]["required"] == "alternative"


# ---------------------------------------------------------------- matching texts

def _candidate(level):
    return {"level": level, "level_source": "profile"}


def test_the_match_level_says_where_the_level_comes_from():
    job = job_matching.build_job({"title": "Data Analyst Intern", "description": "Our senior engineers earn $150,000 a year."})
    assert job_matching._level(_candidate(0), job)["text"] == \
        "Internship or student - matches your level. Stated in the job title."
    job = job_matching.build_job({"title": "Data Analyst", "description": "3+ years of SQL experience required."})
    assert job_matching._level(_candidate(1), job)["text"] == \
        "Mid level - one step above your level. Judged from the years of experience asked for."
    job = job_matching.build_job({"title": "Data Analyst", "description": "Analyze data."})
    assert job_matching._level(_candidate(1), job)["text"] == "Experience level not clearly stated."
    job = job_matching.build_job({"title": "Analyst (Junior to Senior)", "description": "Analyze data."})
    assert job_matching._level(_candidate(1), job)["text"] == \
        "Experience level not clearly stated: the job title gives a range."


def test_a_level_conflict_is_said_in_the_match_never_resolved():
    job = job_matching.build_job({"title": "Junior Developer", "description": "This is a senior position."})
    level = job_matching._level(_candidate(1), job)
    assert level["status"] == "aligned"  # the title's level is compared, as before
    assert level["text"] == ("Entry level - matches your level. Stated in the job title. "
                             "The job title says junior, but the posting says senior.")
    job = job_matching.build_job({"title": "Data Analyst Intern", "description": "Requirements: 5+ years of experience with SQL."})
    assert job_matching._level(_candidate(0), job)["text"].endswith(
        "The posting is an internship but asks for 5+ years of experience.")


def test_the_match_experience_text_for_preferred_years():
    job = job_matching.build_job({"title": "Data Analyst", "description": "2 years of experience preferred, not required."})
    result = job_matching._experience({"skills": {}, "timeline": []}, job)
    assert result["status"] == "not_required"
    assert result["text"] == "2 years of experience preferred, not required."


# ---------------------------------------------------------------- the frontend fixture

EXAMPLES = [
    ("intern_bug", "Data Analyst Intern",
     "Analyze data with SQL and Excel.\nOur senior engineers earn $150,000 a year.\nSummer 2027 internship in Baltimore."),
    ("graduate_pairs_with_seniors", "Graduate Software Engineer",
     "Build web services in Python.\nYou will pair with senior engineers on code reviews."),
    ("required_years", "Data Analyst", "Requirements:\n- 3+ years of Python experience\n- SQL"),
    ("preferred_years", "Data Analyst", "Work with SQL and Excel.\n2 years of experience preferred, not required."),
    ("no_experience", "Customer Service Associate", "No experience required. We train you on our systems."),
    ("other_peoples_years", "Junior Accountant",
     "Reconcile accounts in Excel.\nOur managers have 15 years of experience and will train you."),
    ("unclear", "Operations Coordinator", "Coordinate shipments and schedules."),
    ("range", "Software Engineer (Junior to Senior)", "Build our services in Python."),
    ("senior_stated", "Software Engineer", "This is a senior role on the platform team.\n6+ years of experience required."),
    ("conflict", "Junior Developer", "This is a senior position.\nBuild web services in Python."),
]


def test_the_frontend_experience_fixture_is_this_backends_real_response(client, monkeypatch):
    from datetime import datetime, timezone

    import main
    from services import clock

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), REF))
    monkeypatch.setattr(clock, "utc_now", lambda: datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc))
    assert upload(client, RESUME).status_code == 200
    built = {"note": "Generated by backend/test_phase4d2_experience.py (UPDATE_FIXTURES=1 to regenerate). "
                     "Synthetic resume and postings.",
             "rules_version": RULES_VERSION, "matching_rules": job_matching.MATCHING_RULES_VERSION, "examples": {}}
    for index, (key, title, description) in enumerate(EXAMPLES):
        job_id = database.save_discovered_job_to_db(
            title=title, company="Example Employer", description=description, location="Remote",
            job_url=f"https://jobs.example.com/experience-{index}", source="Synthetic",
            search_details={"created": "2026-12-15T09:00:00Z"})
        job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
        listed = next(item for item in client.get("/discovered-jobs").json()["jobs"] if item["id"] == job_id)
        details = job.get("local_match") or {}
        built["examples"][key] = {
            "title": title, "description": description,
            "requirements": job.get("requirements"),
            "level_detail": details.get("level_detail"),
            "experience_detail": details.get("experience"),
            "card": {"label": listed["local_match"].get("label"), "level": listed["local_match"].get("level"),
                     "conflicts": listed["local_match"].get("preference_conflicts")},
        }
    built = json.loads(json.dumps(built))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    assert built["examples"]["conflict"]["level_detail"]["text"].endswith(
        "The job title says junior, but the posting says senior.")
    # The bug, end to end: Internship from the title, never Senior.
    intern = built["examples"]["intern_bug"]
    assert intern["requirements"]["experience"]["level"] == "intern"
    assert intern["level_detail"] is None or "Senior" not in intern["level_detail"]["text"]
