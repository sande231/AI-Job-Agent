"""
Phase 4D.2.4 qualification safety finalization (posting reader, experience
reader and matching rules 4d21.4; career areas 3g.4). The rules are in
backend/evaluation/ground_truth/phase4d24_qualification_policy.md (R11-R17,
the owner-approved comparable-experience rule M7, M8, M9, D1-D3); the
measured results in evaluation/results/.

Synthetic wording only (no real posting, no real person).
"""

import re
from datetime import date
from pathlib import Path

import pytest

from services import career_areas, experience_reader, job_matching
from services.candidate_evidence import candidate_evidence
from services.job_understanding import RULES_VERSION, understand_posting

REF = date(2026, 12, 1)
HERE = Path(__file__).resolve().parent
RELATED = "Related experience — needs confirmation."


def read(text, title="Analyst"):
    return understand_posting(title, text)


def alternatives(reading):
    return [g for g in reading["groups"] if g.get("type") == "alternative"]


def candidate(lines, skills=("Windows",)):
    return job_matching.build_candidate({"resume_text": "\n".join(["Synthetic Candidate"] + lines), "skills": list(skills)}, REF)


def match(lines, title, text, skills=("Windows",)):
    return job_matching.match(candidate(lines, skills), job_matching.build_job({"title": title, "description": text}), detail=True)


def degree_item(result):
    return next(i for i in result["education"] if i["topic"] == "degree")


def role(title, duty="Handled daily tasks", start="Jan 2019", end="Dec 2024"):
    return ["Education", "High School Diploma, Example Hills High School, 2012", "Experience",
            f"{title}, Example Works, {start} - {end}", f"- {duty}"]


def test_versions():
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5" and job_matching.MATCHING_RULES_VERSION == "4d21.6"
    assert career_areas.RULES_VERSION == "3g.4"


def test_the_changed_services_never_name_the_evaluation():
    # No rule may be keyed to the evaluation sets: the services changed in this phase never mention them.
    for name in ("job_understanding", "qualification_reader", "experience_reader", "job_matching", "career_areas",
                 "candidate_evidence"):
        assert "evaluation" not in (HERE / "services" / f"{name}.py").read_text(encoding="utf-8").lower(), name


# ---------------------------------------------------------------- R11 fields named around the degree

@pytest.mark.parametrize("text, majors, status", [
    ("We are looking for Biology majors who have completed their degree.", ["biology"], "completed"),
    ("Requirements:\n- Graduates of a Computer Science program.", ["computer science"], None),
    ("Applicants holding a degree in Accounting.", ["accounting"], None),
    ("Requirements:\n- A Public Health degree is required.", ["public health"], None),
])
def test_fields_named_around_the_degree_are_read(text, majors, status):
    edu = read(text)["education"]
    assert edu["majors"] == majors
    if status:
        assert edu["status"] == status


def test_library_science_masters_program_or_years():
    reading = read("Requirements:\n- Graduates of a Library Science master's program, or library staff with six years "
                   "of experience.")
    group = alternatives(reading)[0]
    assert group["options"][0] == {"degree": "master"} and group["option_details"][0]["fields"] == ["library science"]
    assert group["options"][1] == {"years": 6}
    assert reading["experience"]["min_years"] is None


@pytest.mark.parametrize("text, field", [
    ("A bachelor's degree in Dietetics - or 4 years of nutrition counseling.", "dietetics"),
    ("A bachelor's degree in Forestry -- or five years of field work.", "forestry"),
    ("A bachelor's degree in Geology — or six years of survey work.", "geology"),
])
def test_a_field_never_keeps_a_dash(text, field):
    group = alternatives(read(text))[0]
    assert group["option_details"][0]["fields"] == [field]


def test_a_level_word_is_not_a_field_signal():
    # "enrolled in a Bachelor's program" names no field: the level alone decides, as before.
    edu = read("Eligibility: currently enrolled in a Bachelor's program and graduating between December 2026 "
               "and June 2027.")["education"]
    assert not edu.get("field_unread")


# ---------------------------------------------------------------- R12-R17 experience wording

@pytest.mark.parametrize("text, other", [
    ("Requirements:\n- Not degreed? Then four years of court administration experience is what we need.", {"years": 4}),
    ("Requirements:\n- The degree requirement is waived for anyone with five years of claims experience.", {"years": 5}),
    ("Requirements:\n- Degree requirement waived for applicants with sufficient experience.", {"experience": "equivalent"}),
    ("Requirements:\n- Bachelor's degree, or an equivalent combination of education and work.",
     {"experience": "combination"}),
])
def test_conditions_waivers_and_combinations_are_alternatives_never_required_years(text, other):
    reading = read(text)
    group = alternatives(reading)[0]
    assert "degree" in group["options"][0] and group["options"][1] == other
    assert reading["experience"]["min_years"] is None


def test_a_slash_between_degree_and_years_is_unclear():
    reading = read("Requirements:\n- Bachelor's degree / five years of experience.")
    group = alternatives(reading)[0]
    assert group["unclear"] is True
    assert reading["experience"]["min_years"] is None


def test_years_or_an_equivalent_combination_are_not_mandatory():
    reading = read("Requirements:\n- Three years of program coordination experience, or an equivalent combination of "
                   "education and experience.")
    assert reading["experience"]["min_years"] is None
    group = alternatives(reading)[0]
    assert {"years": 3} in group["options"] and {"experience": "combination"} in group["options"]


def test_nested_years_plus_degree_or_comparable_experience():
    reading = read("Requirements:\n- Two years of dispatch experience plus a degree in Logistics or comparable experience.")
    assert reading["experience"]["min_years"] == 2  # genuinely mandatory years are kept
    group = alternatives(reading)[0]
    assert group["options"] == [{"degree": "any"}, {"experience": "equivalent"}]
    assert group["option_details"][0]["fields"] == ["logistics"]


def test_years_followed_by_the_work_itself():
    assert read("Requirements:\n- Degree in Exercise Science, as well as three years coaching clients.")[
        "experience"]["min_years"] == 3


# ---------------------------------------------------------------- M7 comparable experience (changed, owner-approved)

MA = "Requirements:\n- An associate degree in Medical Assisting or two years of clinical medical assisting experience.\n- Vitals"


def test_a_pharmacy_cashier_is_not_a_medical_assistant():
    result = match(role("Pharmacy Cashier", "Rang up prescriptions"), "Medical Assistant", MA)
    item = degree_item(result)
    assert item["status"] == "alternative"  # needs confirmation, never met, never a gap
    assert item["outcome_text"] == RELATED
    assert result["label"] != "strong"
    assert not result["gaps"]


def test_a_medical_assistant_role_still_meets_it():
    result = match(role("Clinical Medical Assistant", "Took vitals"), "Medical Assistant", MA)
    assert degree_item(result)["status"] == "meets"


def test_duties_that_describe_the_work_count():
    # Phase 4D release preparation (F1, changed assertion; before: "meets"): duty lines alone never verify; the role is
    # related experience that needs confirmation (never met, never a gap).
    result = match(role("Team Member", "Handled clinical medical assisting for a family practice"), "Medical Assistant", MA)
    item = degree_item(result)
    assert item["status"] == "alternative" and RELATED in item["text"]
    assert not result["gaps"]


def test_duties_must_describe_the_activity_not_what_it_works_on():
    result = match(role("Billing Clerk", "Checked CPT and ICD-10 codes on bills"), "Medical Coder",
                   "Requirements:\n- An associate degree in Health Information Management or 3 years of coding experience.")
    assert degree_item(result)["status"] != "meets"


def test_a_warehouse_clerk_is_not_a_logistics_planner():
    result = match(role("Warehouse Clerk", "Picked orders"), "Logistics Planner",
                   "Requirements:\n- 3+ years of logistics planning experience\n- Excel")
    exp = result["experience"]
    assert exp["status"] == "transferable" and exp["needs_confirmation"] is True
    assert exp["text"].startswith(RELATED)
    assert "different occupation in the same field" in exp["text"]
    assert not result["gaps"]


def test_it_support_is_not_cybersecurity_and_a_security_guard_never_is():
    text = "Requirements:\n- A bachelor's degree in Cybersecurity, or three years of security operations experience."
    support = degree_item(match(role("IT Support Specialist", "Reset passwords"), "Cybersecurity Analyst", text))
    assert support["status"] == "alternative" and support["outcome_text"] == RELATED
    guard = degree_item(match(role("Security Guard", "Patrolled the lobby"), "Cybersecurity Analyst", text))
    assert guard["status"] != "meets"


def test_years_that_name_the_area_itself_are_met_by_a_role_in_it():
    result = match(role("Patient Services Coordinator", "Scheduled patients"), "Healthcare Operations Coordinator",
                   "Requirements:\n- 2+ years of healthcare administration experience")
    exp = result["experience"]
    assert exp["status"] == "meets" and not exp["needs_confirmation"]


def test_a_volunteer_role_is_never_verified_and_never_ignored():
    result = match(role("Clinic Volunteer Medical Assistant", "Took vitals") , "Medical Assistant", MA)
    item = degree_item(result)
    assert item["status"] != "meets"
    assert not result["gaps"]


def test_an_unrelated_recognised_occupation_is_not_comparable():
    result = match(role("Barista", "Served customers"), "Medical Assistant", MA)
    assert degree_item(result)["status"] != "meets"


def test_related_experience_never_strong():
    result = match(role("Warehouse Clerk", "Picked orders"), "Logistics Planner",
                   "Requirements:\n- 3+ years of logistics planning experience\n- Excel", skills=("Excel",))
    assert result["label"] != "strong"


# ---------------------------------------------------------------- M8 field safety

def test_a_clearly_different_known_field_is_a_gap_and_a_neighbour_needs_confirmation():
    text = "Requirements:\n- An associate degree in Respiratory Therapy is required."
    history = match(["Education", "Associate of Science in History, Example College, 2012 - 2016"], "Respiratory Therapist", text)
    assert degree_item(history)["status"] == "gap"
    nursing = match(["Education", "Associate of Science in Nursing, Example College, 2012 - 2016"], "Respiratory Therapist", text)
    assert degree_item(nursing)["status"] == "unknown"


def test_a_discipline_that_is_not_read_is_never_met_by_the_level():
    edu_lines = ["Education", "Bachelor of Science in Marketing, Example University, 2012 - 2016"]
    result = match(edu_lines, "Analyst", "Requirements:\n- A bachelor's degree in Quantitative Ethnobotany Xyz is required.")
    assert degree_item(result)["status"] in ("unknown", "gap")
    assert degree_item(result)["status"] != "meets"


# ---------------------------------------------------------------- unread work history is never a gap

def test_roles_the_resume_reader_reads_as_training_need_confirmation():
    result = match(role("Engineer Trainee", "Designed parts"), "Engineer Trainee",
                   "Requirements:\n- A completed bachelor's degree in Mechanical Engineering or two years of design experience.")
    assert degree_item(result)["status"] != "gap"
    assert not result["gaps"]


# ---------------------------------------------------------------- D2 display and the API

@pytest.mark.parametrize("field, shown", [("it", "IT"), ("hvac technology", "HVAC Technology"), ("gis", "GIS"),
                                          ("human resources", "Human Resources"), ("information systems", "Information Systems")])
def test_fields_are_shown_with_abbreviations_in_capitals(field, shown):
    assert job_matching._field_name(field) == shown


def test_degree_in_it_is_shown_correctly():
    result = match(["Education", "Associate of Science in IT, Example College, 2012 - 2016"], "IT Technician",
                   "Requirements:\n- A completed degree in IT or 1 year of experience.")
    text = degree_item(result)["text"]
    assert "IT" in text and not re.search(r"\bin it\b", text)


def test_the_evidence_view_is_unchanged_without_details():
    profile = {"resume_text": "\n".join(["Synthetic Candidate"] + role("Office Assistant", "Filed records"))}
    plain = candidate_evidence(profile, reference_date=REF)
    assert all("details" not in row for row in plain["timeline"])
    detailed = candidate_evidence(profile, reference_date=REF, details=True)
    assert detailed["timeline"][0]["details"] == ["Filed records"]
