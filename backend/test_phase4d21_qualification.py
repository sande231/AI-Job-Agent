"""
Phase 4D.2.1: degree-or-experience alternatives (posting reader rules
4d21.1, matching rules 4d21.1). The posting's alternative paths are read
with their own words, met through either path, never both, counted once;
cumulative requirements stay cumulative; unclear wording needs confirmation
and gives no years. Synthetic postings and resumes only.

The frozen evaluation is in test_phase4d21_evaluation.py; this file checks
the behaviour directly and writes the frontend fixture (UPDATE_FIXTURES=1).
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
from test_phase3e_api import job_preferences, no_ai, put_section  # noqa: F401

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "phase4d21_qualification.json"
F072 = "A degree in IT, or 3 years of comparable work experience."


def read(text, title="Analyst"):
    return extract_requirements(title, text, None)


def alternatives(reading):
    return [g for g in reading["groups"] if g["type"] == "alternative"]


def test_versions():
    # Phase 4D.2.2 (changed assertion): was "4d21.1"; the Phase 4D.2.1 behaviour below still holds under 4d21.2.
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5" and job_matching.MATCHING_RULES_VERSION == "4d21.6"


# ---------------------------------------------------------------- reading

def test_f072_is_an_alternative_not_three_required_years():
    reading = read(F072, "IT Support Analyst")
    assert reading["experience"]["min_years"] is None
    (group,) = alternatives(reading)
    assert group["options"] == [{"degree": "any"}, {"years": 3}]
    assert group["option_details"][0]["fields"] == ["it"]
    assert group["option_details"][1]["kind"] == "comparable"
    assert group["class"] == "required" and "unclear" not in group


@pytest.mark.parametrize("text, options", [
    ("A bachelor's degree or three years of relevant experience.", [{"degree": "bachelor"}, {"years": 3}]),
    (F072, [{"degree": "any"}, {"years": 3}]),
    ("A degree in computer science or equivalent professional experience.", [{"degree": "any"}, {"experience": "equivalent"}]),
    ("In lieu of a degree, four years of experience.", [{"degree": "any"}, {"years": 4}]),
    ("A master's degree with two years of experience, or a bachelor's degree with four years.",
     [{"degree": "master", "years": 2}, {"degree": "bachelor", "years": 4}]),
    ("An associate degree plus two years, or four years of related experience.",
     [{"degree": "associate", "years": 2}, {"years": 4}]),
    ("Without a degree, five years of support experience.", [{"degree": "any"}, {"years": 5}]),
    ("Four years of experience will be accepted instead of a degree.", [{"degree": "any"}, {"years": 4}]),
    ("Bachelor's degree or an equivalent combination of education and experience.",
     [{"degree": "bachelor"}, {"experience": "combination"}]),
])
def test_the_alternative_wordings_of_the_brief(text, options):
    reading = read(text)
    (group,) = alternatives(reading)
    assert group["options"] == options
    assert reading["experience"]["min_years"] is None


def test_substitution_takes_the_degree_the_posting_states_elsewhere():
    reading = read("Bachelor's degree required.\nTwo years of experience may substitute for the education requirement.")
    (group,) = alternatives(reading)
    assert group["options"] == [{"degree": "bachelor"}, {"years": 2}]
    assert reading["education"]["required"] == "alternative"
    assert reading["experience"]["min_years"] is None


@pytest.mark.parametrize("text, years", [
    ("Bachelor's degree AND three years of experience.", 3),
    ("Bachelor's degree plus two years of experience.", 2),
    ("A degree or equivalent education, together with three years of professional experience.", 3),
    ("Bachelor's degree in Computer Science or a related field and 3 years of experience.", 3),
    ("Bachelor's degree or 3 years of experience, together with 2 years of SQL experience.", 2),
    ("5 years of Python experience required; a bachelor's degree or 3 years of experience is also required.", 5),
])
def test_cumulative_years_stay_required(text, years):
    assert read(text)["experience"]["min_years"] == years


def test_requires_a_degree_and_relevant_experience_is_not_an_alternative():
    assert alternatives(read("Requires a degree and relevant experience.")) == []


@pytest.mark.parametrize("text", [
    "Degree and/or 3 years of relevant experience.",
    "Bachelor's degree and 2 years of experience or 5 years of experience.",
])
def test_unclear_wording_needs_confirmation_and_gives_no_years(text):
    reading = read(text)
    (group,) = alternatives(reading)
    assert group["unclear"] is True and group["options"] == []
    assert reading["experience"]["min_years"] is None


@pytest.mark.parametrize("text", ["Python or Java required.", "A bachelor's or master's degree in Statistics.",
                                  "Three or more years of experience."])
def test_not_every_or_is_a_degree_or_experience_alternative(text):
    assert alternatives(read(text)) == []


@pytest.mark.parametrize("text, preferred, required", [
    ("A year of experience would be a plus.", 1, None),
    ("A year of coordination experience helps.", 1, None),
    ("At least a year of experience in a school setting.", None, 1),
    ("Experience is helpful but not required.", None, None),
])
def test_preferred_and_a_year(text, preferred, required):
    exp = read(text)["experience"]
    assert exp["preferred_min_years"] == preferred and exp["min_years"] == required


def test_mentors_years_are_not_the_applicants():
    reading = read("Mentors with 8 years of experience will guide you; a bachelor's degree or 2 years of relevant "
                   "experience is required.")
    assert reading["experience"]["min_years"] is None
    # Phase 4D.2.3 (changed assertion): was min_years == 5; under R1 (rules 4d21.3) "encouraged to apply" is neither a
    # requirement nor a preference: the applicant's years, shown as needing confirmation (never another person's).
    exp = read("Developers with 5+ years of experience are encouraged to apply.")["experience"]
    assert exp["min_years"] is None and exp["unconfirmed_min_years"] == 5


@pytest.mark.parametrize("title, student", [
    ("Student Assistant, IT Services", True), ("Graduate Teaching Assistant", True),
    ("Data Analyst Intern", False), ("Student Intern, Finance", False), ("Co-op Student Developer", False),
])
def test_a_student_position_is_not_an_internship(title, student):
    exp = read("Help with daily tasks.", title)["experience"]
    assert exp["level"] == "intern"
    assert exp["level_kind"] == ("student" if student else None)


# ---------------------------------------------------------------- matching

def candidate(lines):
    from services.job_matching import build_candidate
    return build_candidate({"resume_text": "\n".join(lines), "skills": ["Windows", "Active Directory"]}, REF)


DEGREE = ["Education", "B.S. Information Technology, Example State University, Aug 2018 - May 2022"]
UNRELATED = ["Education", "B.A. Music, Example State University, Aug 2018 - May 2022"]
IN_PROGRESS = ["Education", "B.S. Information Technology, Example State University, Aug 2024 - May 2027 (expected)"]
HIGH_SCHOOL = ["Education", "High School Diploma, Example Central High School, 2017"]
LONG = ["Experience", "IT Support Specialist, Example Works, Jan 2020 - Dec 2025", "- Resolved Windows tickets"]
SHORT = ["Experience", "IT Support Specialist, Example Works, Jan 2025 - Dec 2025", "- Resolved Windows tickets"]
YEARS_ONLY = ["Experience", "IT Support Specialist, Example Works, 2019 - 2024", "- Resolved Windows tickets"]


def degree_item(lines, text=F072, title="IT Support Analyst"):
    job = job_matching.build_job({"title": title, "description": f"Requirements:\n- {text}\n- Windows\n- Active Directory"})
    # Three skills: a profile with no work history and two skills or fewer is thin, and its years unknown (3G.2).
    result = job_matching.match(candidate(["Synthetic Candidate"] + lines + ["Skills", "Windows, Active Directory, Networking"]),
                                job, detail=True)
    return next(i for i in result["education"] if i["topic"] == "degree"), result


@pytest.mark.parametrize("lines, status, path, outcome", [
    (DEGREE, "meets", "degree", "Met through your qualifying degree."),
    (HIGH_SCHOOL + LONG, "meets", "experience", "Met through your comparable experience."),
    (DEGREE + LONG, "meets", "degree", "Met through your qualifying degree."),
    (HIGH_SCHOOL + SHORT, "gap", None, "Your profile does not show either qualification path."),
    (SHORT, "alternative", None, "More information is needed to verify either qualification path."),
    (HIGH_SCHOOL + YEARS_ONLY, "alternative", None, "More information is needed to verify either qualification path."),
    (IN_PROGRESS, "gap", None, "Your profile does not show either qualification path."),
    (UNRELATED, "gap", None, "Your profile does not show either qualification path."),
    (UNRELATED + SHORT, "gap", None, "Your profile does not show either qualification path."),
])
def test_f072_is_met_through_either_path(lines, status, path, outcome):
    item, result = degree_item(lines)
    assert item["requirement"] == "Degree in IT or 3 years of comparable experience."
    assert (item["status"], item["path"], item["outcome_text"]) == (status, path, outcome)
    assert item["text"] == f"{item['requirement']} {outcome}"
    # Counted once: one degree item, and never an experience gap for years the posting does not require.
    assert [i["topic"] for i in result["education"]].count("degree") == 1
    assert result["experience"]["status"] == "not_stated"
    assert (item["text"] in result["gap_list"]) == (status == "gap")
    # Needing information is never a gap and never "unable to verify".
    if status == "alternative":
        assert not result["gap_list"] and item["text"] not in result["unknowns"]


def test_equivalent_experience_is_never_decided():
    item, _ = degree_item(HIGH_SCHOOL + LONG, "A degree in IT or equivalent professional experience.")
    assert item["status"] == "alternative"
    item, _ = degree_item(DEGREE, "A degree in IT or equivalent professional experience.")
    assert item["status"] == "meets" and item["path"] == "degree"


def test_a_combined_path_needs_both_parts():
    text = "A master's degree with 1 year of experience, or a bachelor's degree in IT with 3 years of experience."
    item, _ = degree_item(DEGREE, text)
    assert item["status"] == "gap"
    item, _ = degree_item(DEGREE + LONG, text)
    assert item["status"] == "meets" and item["path"] == "combined"
    assert item["outcome_text"] == "Met through your degree and experience together."


def test_an_internship_accepts_a_degree_in_progress():
    item, _ = degree_item(IN_PROGRESS, "A degree in IT or 1 year of help desk experience.", "IT Support Intern")
    assert item["status"] == "meets" and item["path"] == "degree"


def test_unclear_wording_keeps_the_posting_text():
    item, result = degree_item(DEGREE, "Degree and/or 3 years of relevant experience.")
    assert item["status"] == "alternative" and item["kind"] == "unclear"
    assert item["requirement"] == "Degree and/or 3 years of relevant experience."
    assert "needs confirmation" in item["text"] and not result["gap_list"]


def test_a_preferred_alternative_is_never_a_gap():
    item, result = degree_item(HIGH_SCHOOL + SHORT, "A degree in IT or 3 years of IT experience is preferred.")
    assert item["status"] == "preferred_only" and not result["gap_list"]


def test_cumulative_requirements_are_unchanged():
    job = job_matching.build_job({"title": "Staff Accountant",
                                  "description": "Requirements:\n- Bachelor's degree and 2 years of accounting experience."})
    result = job_matching.match(candidate(["Synthetic Candidate"] + HIGH_SCHOOL + LONG), job, detail=True)
    degree = next(i for i in result["education"] if i["topic"] == "degree")
    assert degree["status"] == "gap" and "path" not in degree
    assert result["experience"]["min_years"] == 2


def test_a_student_position_is_not_called_an_internship_in_preferences():
    job = job_matching.build_job({"title": "Student Assistant, IT Services", "description": "Help students with Windows."})
    cand = candidate(["Synthetic Candidate"] + IN_PROGRESS)
    pref = job_matching._employment_pref({"employment_types": ["Internship"]}, job)
    assert pref["status"] == "partial" and pref["text"] == "The posting is a student position."
    assert cand is not None


# ---------------------------------------------------------------- the frontend fixture

POSTINGS = [
    ("f072", "IT Support Analyst", f"Requirements:\n- {F072}\n- Windows\n- Active Directory"),
    ("substitution", "Operations Analyst", "Requirements:\n- In lieu of a degree, four years of operations experience.\n- Excel"),
    ("combined", "Software Developer",
     "Requirements:\n- A master's degree with two years of experience, or a bachelor's degree with four years.\n- Python"),
    ("cumulative", "Staff Accountant", "Requirements:\n- Bachelor's degree and 2 years of accounting experience.\n- Excel"),
    ("unclear", "Data Analyst", "Requirements:\n- Degree and/or 3 years of relevant experience.\n- SQL"),
    ("preferred_year", "Store Associate", "Help customers in the store.\nA year of retail experience would be a plus."),
    ("student", "Student Assistant, IT Services", "Help students reset passwords.\nCurrently enrolled students only."),
]
RESUMES = {
    "degree": ["Synthetic Candidate"] + DEGREE + ["Skills", "Windows, Active Directory, Excel, Python, SQL"],
    "experience": ["Synthetic Candidate"] + HIGH_SCHOOL + LONG + ["Skills", "Windows, Active Directory, Excel, Python, SQL"],
    "unknown": ["Synthetic Candidate"] + YEARS_ONLY + ["Skills", "Windows, Active Directory, Excel, Python, SQL"],
}


def test_the_frontend_qualification_fixture_is_this_backends_real_response(client, monkeypatch, tmp_path):
    from datetime import datetime, timezone

    import main
    from conftest import create_all_tables
    from services import clock

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), REF))
    monkeypatch.setattr(clock, "utc_now", lambda: datetime(2026, 12, 23, 17, 0, tzinfo=timezone.utc))

    def fresh_database(who):
        # Each synthetic candidate in its own empty database (an upload adds to a saved profile).
        folder = tmp_path / who
        folder.mkdir()
        monkeypatch.chdir(folder)
        create_all_tables()
        ids = {}
        for index, (key, title, description) in enumerate(POSTINGS):
            ids[key] = database.save_discovered_job_to_db(
                title=title, company="Example Employer", description=description, location="Remote",
                job_url=f"https://jobs.example.com/qualification-{index}", source="Synthetic",
                search_details={"created": "2026-12-15T09:00:00Z"})
        return ids
    built = {"note": "Generated by backend/test_phase4d21_qualification.py (UPDATE_FIXTURES=1 to regenerate). "
                     "Synthetic resumes and postings.",
             "rules_version": RULES_VERSION, "matching_rules": job_matching.MATCHING_RULES_VERSION,
             "postings": {}, "matches": {}}
    for who, lines in RESUMES.items():
        ids = fresh_database(who)
        assert upload(client, lines).status_code == 200
        built["matches"][who] = {}
        for key, title, description in POSTINGS:
            job = client.get(f"/discovered-jobs/{ids[key]}").json()["job"]
            details = job.get("local_match") or {}
            if who == "degree":
                built["postings"][key] = {"title": title, "description": description, "requirements": job.get("requirements")}
            built["matches"][who][key] = {"education": details.get("education"), "gaps": details.get("gap_list"),
                                          "experience": details.get("experience"), "label": details.get("label")}
    built = json.loads(json.dumps(built))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    f072 = built["postings"]["f072"]["requirements"]
    assert f072["experience"]["min_years"] is None
    texts = {who: next(i for i in m["f072"]["education"] if i["topic"] == "degree")["outcome_text"]
             for who, m in built["matches"].items()}
    assert texts == {"degree": "Met through your qualifying degree.",
                     "experience": "Met through your comparable experience.",
                     "unknown": "More information is needed to verify either qualification path."}
    assert built["postings"]["student"]["requirements"]["experience"]["level_kind"] == "student"


def test_the_summary_and_the_preparation_question_name_the_path():
    from services import job_explanation

    _, met = degree_item(HIGH_SCHOOL + LONG)
    assert job_explanation._qualification_sentence(met) == \
        "Degree in IT or 3 years of comparable experience. Met through your comparable experience."
    _, unknown = degree_item(SHORT)
    assert job_explanation._qualification_sentence(unknown).endswith(
        "More information is needed to verify either qualification path.")
    job = job_matching.build_job({"title": "IT Support Analyst", "description": f"Requirements:\n- {F072}"})
    questions = job_explanation.interview_topics(unknown, job, {"highlight": []})["questions"]
    assert "Would your background meet one of the posting's qualification paths (the degree or the experience)?" in questions
    assert not any("equivalent experience instead of the degree" in q for q in questions)
