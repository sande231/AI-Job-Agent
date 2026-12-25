"""
Phase 4D.2.2: qualification generalisation and conservative requirement
attribution (posting reader, experience reader and matching rules 4d21.2;
services/qualification_reader.py). The owner's examples word for word, the
conservative fallback, ownership, strength, the completed-degree rule (M1),
and one explanation for a degree-or-experience requirement (no contradicting
Experience row). Synthetic postings and resumes only.

The frozen evaluation is in test_phase4d22_evaluation.py; this file checks
the behaviour directly and writes the frontend fixture (UPDATE_FIXTURES=1).
"""

import json
import os
from pathlib import Path

import pytest

from database import database
from services import experience_reader, job_matching, qualification_reader
from services.job_requirements import extract_requirements
from services.job_understanding import RULES_VERSION
from test_candidate_profile import upload
from test_job_matching import REF
from test_phase3e_api import job_preferences, no_ai, put_section  # noqa: F401

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "phase4d22_qualification.json"
F072 = "A degree in IT, or 3 years of comparable work experience."


def read(text, title="Analyst"):
    return extract_requirements(title, text, None)


def alternatives(reading):
    return [g for g in reading["groups"] if g["type"] == "alternative"]


def paths(reading):
    return [g.get("options") for g in alternatives(reading)]


def test_versions():
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5" and job_matching.MATCHING_RULES_VERSION == "4d21.6"


# ---------------------------------------------------------------- the owner's examples (brief sections 5 to 8)

@pytest.mark.parametrize("text, options", [
    ("A master's degree and two years of experience, or a bachelor's degree and four years.",
     [{"degree": "master", "years": 2}, {"degree": "bachelor", "years": 4}]),
    ("A doctorate; alternatively, a master's degree and four years of experience.", [{"degree": "phd"}, {"degree": "master", "years": 4}]),
    ("Three years of hands-on work can replace the degree requirement.", [{"degree": "any"}, {"years": 3}]),
    ("An MBA or seven years of progressive management experience.", [{"degree": "master"}, {"years": 7}]),
    ("Applicants who lack a degree need five years of professional experience.", [{"degree": "any"}, {"years": 5}]),
    ("No degree? Two years of relevant experience also qualifies.", [{"degree": "any"}, {"years": 2}]),
    ("A relevant degree (or three years of comparable experience) is required.", [{"degree": "any"}, {"years": 3}]),
])
def test_the_alternative_wordings_of_the_brief(text, options):
    reading = read(text)
    assert paths(reading) == [options]
    assert reading["experience"]["min_years"] is None  # never the lowest degree with the lowest years, never unconditional


@pytest.mark.parametrize("text, years", [
    ("Computer science or a related field.", None),
    ("Python or Java, plus two years of experience.", 2),
    ("Remote or hybrid.", None),
])
def test_not_every_or_is_an_alternative(text, years):
    reading = read(text)
    assert alternatives(reading) == [] and reading["experience"]["min_years"] == years


@pytest.mark.parametrize("text, required, preferred, optional", [
    ("A minimum of six years' experience.", 6, None, None),
    ("Candidates must have three years.", 3, None, None),
    ("Bachelor's degree with at least two years.", 2, None, None),
    ("Requires two years of experience.", 2, None, None),
    ("Five years of relevant experience required.", 5, None, None),
    ("Bonus points for two years of experience.", None, 2, True),
    ("A year in a customer-facing role is a plus.", None, 1, True),
    ("We'd love to see two or more years.", None, 2, True),
    ("One year would be beneficial.", None, 1, True),
    ("Experience is desirable.", None, None, None),
    ("No prior experience is necessary.", None, None, True),
    ("Experience is helpful but not required.", None, None, True),
    ("Training is provided.", None, None, True),
    ("Previous experience is optional.", None, None, True),
])
def test_strength_of_years(text, required, preferred, optional):
    exp = read(text)["experience"]
    assert (exp["min_years"], exp["preferred_min_years"], exp["optional"]) == (required, preferred, optional)


def test_training_alone_never_waives_stated_years():
    exp = read("Training is provided.\nRequires two years of experience.")["experience"]
    assert exp["min_years"] == 2 and not exp["optional"]


@pytest.mark.parametrize("text", [
    "With 50 years in business.",
    "Our team has 30 years of combined experience.",
    "Learn from veterans with 15 years of experience.",
    "Work alongside specialists who bring 20 years.",
    "Our senior developers average ten years.",
    "An established employer operating for 25 years.",
    "Report to an experienced manager with 12 years.",
])
def test_the_organisation_and_other_people_never_become_requirements(text):
    reading = read(text)
    assert reading["experience"]["min_years"] is None and reading["experience"]["preferred_min_years"] is None
    assert alternatives(reading) == []


def test_mixed_ownership():
    reading = read("Join a company with 50 years in business.\nApplicants must have two years of experience.")
    assert reading["experience"]["min_years"] == 2
    reading = read("A degree or three years of experience is acceptable.\nLearn from veterans with fifteen years.")
    assert paths(reading) == [[{"degree": "any"}, {"years": 3}]] and reading["experience"]["min_years"] is None


def test_the_applicant_keeps_years_asked_of_them():
    assert read("We are looking to hire engineers with 3 years of experience.")["experience"]["min_years"] == 3
    # Phase 4D.2.3 (changed assertion): was min_years 5 and 3 for the two invitations below; under R1 (rules 4d21.3) an
    # invitation is neither a requirement nor a preference: the years stay the applicant's (never another person's),
    # shown as needing confirmation, never required years or a gap.
    for text, years in (("Developers with 5+ years of experience are encouraged to apply.", 5),
                        ("Join our team with 3+ years of experience in sales.", 3)):
        exp = read(text)["experience"]
        assert exp["min_years"] is None and exp["unconfirmed_min_years"] == years, text


# ---------------------------------------------------------------- structures

def test_nested_a_and_b_or_c_keeps_the_required_part():
    reading = read("Three years of SQL experience, plus a bachelor's degree or equivalent experience.")
    assert paths(reading) == [[{"degree": "bachelor"}, {"experience": "equivalent"}]]
    assert reading["experience"]["min_years"] == 3


def test_a_list_of_paths():
    reading = read("Qualifications (any one of the following):\n- Bachelor's degree in IT\n- Associate degree and 2 years of IT experience\n"
                   "- 5 years of IT experience")
    assert paths(reading) == [[{"degree": "bachelor"}, {"degree": "associate", "years": 2}, {"years": 5}]]
    assert reading["experience"]["min_years"] is None


def test_a_condition_keeps_the_other_path_whole():
    reading = read("Applicants with a degree need 2 years; those without one need 5 years.")
    assert paths(reading) == [[{"degree": "any", "years": 2}, {"years": 5}]]
    assert reading["experience"]["min_years"] is None


def test_ungrouped_wording_is_unclear_not_an_alternative():
    reading = read("Bachelor's degree in CS or Math and 3 years of experience.")
    [group] = alternatives(reading)
    assert group["unclear"] is True and group["options"] == [] and reading["experience"]["min_years"] is None


@pytest.mark.parametrize("text", [
    "In some cases, two years of experience can stand in for the degree.",
    "A bachelor's degree is required unless you have 4 years of experience.",
])
def test_the_conservative_fallback(text):
    reading = read(text)
    [group] = alternatives(reading)
    assert group["unresolved"] is True and group["unclear"] is True and group["reason"] == "relation_not_read"
    assert reading["experience"]["min_years"] is None  # never promoted to an unconditional requirement
    assert group["evidence"]["quote"] == text  # the statement is kept


def test_unrelated_mandatory_years_stay():
    reading = read("Five years of retail experience required.\nIn some cases, two years of experience can stand in for the degree.")
    assert reading["experience"]["min_years"] == 5


def test_the_reader_is_deterministic_and_keeps_offsets():
    text = "A degree in IT \u2014 or 3 years\u2019 comparable experience."
    assert qualification_reader.normalise(text) == "A degree in IT - or 3 years' comparable experience."
    assert len(qualification_reader.normalise(text)) == len(text)
    assert read(text) == read(text)
    assert paths(read(text)) == [[{"degree": "any"}, {"years": 3}]]


# ---------------------------------------------------------------- matching

def candidate(lines):
    from services.job_matching import build_candidate
    return build_candidate({"resume_text": "\n".join(lines), "skills": ["Windows", "Active Directory"]}, REF)


DEGREE = ["Education", "B.S. Information Technology, Example State University, Aug 2018 - May 2022"]
IN_PROGRESS = ["Education", "B.S. Information Technology, Example State University, Aug 2024 - May 2027 (expected)"]
HIGH_SCHOOL = ["Education", "High School Diploma, Example Central High School, 2017"]
LONG = ["Experience", "IT Support Specialist, Example Works, Jan 2020 - Dec 2025", "- Resolved Windows tickets"]


def match(lines, text, title="IT Support Analyst"):
    job = job_matching.build_job({"title": title, "description": f"Requirements:\n- {text}\n- Windows\n- Active Directory"})
    return job_matching.match(candidate(["Synthetic Candidate"] + lines + ["Skills", "Windows, Active Directory, Networking"]),
                              job, detail=True)


def degree_item(result):
    return next(i for i in result["education"] if i["topic"] == "degree")


def test_one_explanation_no_contradicting_experience_row():
    result = match(DEGREE, F072)
    assert result["experience"]["text"] == \
        "Experience is an alternative to the degree. There is no separate mandatory experience requirement."
    assert result["experience"]["covered_by_alternative"] is True
    assert "does not ask for a number of years" not in json.dumps(result)
    assert [i["topic"] for i in result["education"]].count("degree") == 1


def test_a_posting_without_any_years_still_says_so():
    result = match(DEGREE, "Bachelor's degree in IT.")
    assert result["experience"]["text"] == "The posting does not ask for a number of years."
    assert "covered_by_alternative" not in result["experience"]


@pytest.mark.parametrize("text, title, status", [
    # An internship accepts a degree in progress unless the posting asks for a completed one (M1).
    ("A degree in IT or 1 year of help desk experience.", "IT Support Intern", "meets"),
    ("A completed degree in IT or 1 year of help desk experience.", "IT Support Intern", "gap"),
    # Not an internship: only when the posting accepts current enrolment in its own words.
    ("A degree in IT or 3 years of help desk experience.", "IT Support Analyst", "gap"),
    ("A degree in IT (currently enrolled students welcome) or 3 years of help desk experience.", "IT Support Analyst", "meets"),
])
def test_a_degree_in_progress_m1(text, title, status):
    item = degree_item(match(IN_PROGRESS, text, title))
    assert item["status"] == status


def test_the_unresolved_statement_needs_confirmation_never_a_gap_or_credit():
    result = match(HIGH_SCHOOL, "In some cases, two years of experience can stand in for the degree.")
    item = degree_item(result)
    assert item["kind"] == "unclear" and item["unresolved"] is True and item["status"] == "alternative"
    assert "could not interpret this requirement reliably" in item["outcome_text"]
    assert not result["gap_list"] and result["experience"]["min_years"] is None
    assert result["technical_label"] != "strong"


def test_counted_once_whatever_number_of_paths_are_met():
    result = match(DEGREE + LONG, F072)
    assert [i["topic"] for i in result["education"]].count("degree") == 1
    assert degree_item(result)["path"] == "degree"


def test_the_summary_never_says_no_years_beside_an_alternative():
    from services import job_explanation
    result = match(HIGH_SCHOOL, "A degree in IT or 3 years of help desk experience.")
    assert "asks for no number of years" not in (job_explanation._qualification_sentence(result) or "")


# ---------------------------------------------------------------- the frontend fixture

POSTINGS = [
    ("f072", "IT Support Analyst", f"Requirements:\n- {F072}\n- Windows\n- Active Directory"),
    ("nested", "Data Analyst", "Requirements:\n- Three years of SQL experience, plus a bachelor's degree or equivalent experience.\n- SQL"),
    ("conditional", "Operations Analyst", "Requirements:\n- Applicants who lack a degree need five years of professional experience.\n- Excel"),
    ("unresolved", "Support Analyst", "Requirements:\n- In some cases, two years of experience can stand in for the degree.\n- Windows"),
    ("completed_intern", "IT Support Intern", "Requirements:\n- A completed degree in IT or 1 year of help desk experience.\n- Windows"),
    ("ownership", "Junior Analyst",
     "Join a company with 50 years in business.\nLearn from veterans with 15 years of experience.\nRequirements:\n- SQL\n- Excel"),
]
RESUMES = {
    "degree": ["Synthetic Candidate"] + DEGREE + ["Skills", "Windows, Active Directory, Excel, SQL"],
    "experience": ["Synthetic Candidate"] + HIGH_SCHOOL + LONG + ["Skills", "Windows, Active Directory, Excel, SQL"],
    "in_progress": ["Synthetic Candidate"] + IN_PROGRESS + ["Skills", "Windows, Active Directory, Excel, SQL"],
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
        folder = tmp_path / who
        folder.mkdir()
        monkeypatch.chdir(folder)
        create_all_tables()
        ids = {}
        for index, (key, title, description) in enumerate(POSTINGS):
            ids[key] = database.save_discovered_job_to_db(
                title=title, company="Example Employer", description=description, location="Remote",
                job_url=f"https://jobs.example.com/qualification-4d22-{index}", source="Synthetic",
                search_details={"created": "2026-12-15T09:00:00Z"})
        return ids
    built = {"note": "Generated by backend/test_phase4d22_qualification.py (UPDATE_FIXTURES=1 to regenerate). "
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
                                          "experience": details.get("experience"), "label": details.get("label"),
                                          "summary": job.get("match_summary") or details.get("summary")}
    built = json.loads(json.dumps(built))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    assert built["postings"]["f072"]["requirements"]["experience"]["min_years"] is None
    assert built["postings"]["nested"]["requirements"]["experience"]["min_years"] == 3
    assert built["postings"]["ownership"]["requirements"]["experience"]["min_years"] is None
    for who in RESUMES:
        assert built["matches"][who]["f072"]["experience"]["covered_by_alternative"] is True
        assert "does not ask for a number of years" not in json.dumps(built["matches"][who]["f072"])
