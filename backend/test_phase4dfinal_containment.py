"""
Phase 4D FINAL: qualification safety containment (posting reader and matching
rules 4d21.5). The five structural safeguards A-E are in
backend/evaluation/ground_truth/phase4dfinal_containment_policy.md; the
measured results in evaluation/results/phase4dfinal_*.json.

Every exposed failure is a test here: top-10 screenshot 9 and the second
two-sentence posting of the Phase 4D.2.4 browser review, and the wordings of
EW02, EW11, EW12-09, EW22, EW28, QW071, QW077 and QW125 (re-phrased where an
8-word sequence would repeat the exposed set). Synthetic wording only.
"""

from datetime import date
from pathlib import Path

import pytest

from services import experience_reader, job_matching
from services.job_understanding import RULES_VERSION, understand_posting

REF = date(2026, 12, 1)
HERE = Path(__file__).resolve().parent
RELATED = "Related experience — needs confirmation."
MUSIC = ["Education", "B.A. Music, Example State University, Aug 2018 - May 2022"]
IT_DEGREE = ["Education", "B.S. Information Technology, Example State University, Aug 2018 - May 2022"]
HIGH_SCHOOL = ["Education", "High School Diploma, Example Hills High School, 2012"]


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


def work(title, duty, start="Jan 2019", end="Dec 2024"):
    return ["Experience", f"{title}, Example Works, {start} - {end}", f"- {duty}"]


def test_versions_and_no_service_names_the_evaluation():
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5" and job_matching.MATCHING_RULES_VERSION == "4d21.6"
    for name in ("job_understanding", "qualification_reader", "experience_reader", "job_matching"):
        assert "evaluation" not in (HERE / "services" / f"{name}.py").read_text(encoding="utf-8").lower(), name


# ---------------------------------------------------------------- A. degree details of an alternative

SCREENSHOT_9 = ("Answer staff questions about laptops and accounts.\nRequirements:\n- Bachelor's degree in IT. Not degreed? "
                "Then four years of help desk experience.\n- Windows")
WAIVED = ("Install and maintain office networks.\nRequirements:\n- Associate degree in Networking. Degree requirement waived "
          "for applicants with sufficient experience.\n- Windows")


def test_screenshot_9_keeps_the_bachelors_degree_in_it():
    group = alternatives(read(SCREENSHOT_9))[0]
    assert group["options"] == [{"degree": "bachelor"}, {"years": 4}]
    assert group["option_details"][0]["fields"] == ["it"]
    assert "Bachelor's degree in IT" in group["evidence"]["quote"]


def test_screenshot_9_a_music_degree_never_meets_a_bachelors_in_it():
    item = degree_item(match(MUSIC, "Support Analyst", SCREENSHOT_9))
    assert item["status"] != "meets"
    assert item["outcome_text"] != "Met through your qualifying degree."
    assert item["requirement"] == "Bachelor's degree in IT or 4 years of experience."


def test_screenshot_9_the_it_degree_and_the_experience_path_still_meet_it():
    assert degree_item(match(IT_DEGREE, "Support Analyst", SCREENSHOT_9))["outcome_text"] == "Met through your qualifying degree."
    lines = HIGH_SCHOOL + work("Help Desk Technician", "Resolved help desk tickets for 300 staff", "Jan 2019", "Dec 2024")
    item = degree_item(match(lines, "Support Analyst", SCREENSHOT_9))
    assert item["status"] == "meets" and item["path"] == "experience"


def test_a_waived_degree_keeps_its_level_and_field():
    group = alternatives(read(WAIVED))[0]
    assert group["options"] == [{"degree": "associate"}, {"experience": "equivalent"}]
    assert group["option_details"][0]["fields"] == ["networking"]
    assert degree_item(match(MUSIC, "Network Technician", WAIVED))["status"] != "meets"


def test_a_reference_is_not_resolved_from_several_degree_statements():
    # Two different degree statements: which one "the degree" means is unknown; nothing is borrowed.
    text = ("Requirements:\n- A master's degree in Statistics for the senior track.\n- A bachelor's degree in Economics for "
            "the analyst track.\n- SQL\n- Survey design\nFive years of research experience may substitute for the degree.")
    group = alternatives(read(text))[0]
    assert group["options"][0] == {"degree": "any"} and not group["option_details"][0]["fields"]


def test_an_any_degree_path_needs_confirmation_when_the_posting_names_a_specific_required_degree():
    # The alternative's own words give no level or field; the posting requires a bachelor's in Accounting elsewhere.
    text = ("Requirements:\n- A bachelor's degree in Accounting is required.\n- A degree or six years of bookkeeping "
            "experience.")
    item = degree_item(match(MUSIC, "Staff Accountant", text))
    assert item["status"] != "meets"
    accounting = ["Education", "B.S. Accounting, Example State University, Aug 2018 - May 2022"]
    assert degree_item(match(accounting, "Staff Accountant", text))["status"] == "meets"


def test_a_plain_any_degree_alternative_is_still_met_by_any_degree():
    item = degree_item(match(MUSIC, "Support Analyst", "Requirements:\n- A degree or 4 years of help desk experience."))
    assert item["status"] == "meets" and item["path"] == "degree"


# ---------------------------------------------------------------- B. a degree that cannot be read

EW22_LIKE = ("Requirements:\n- Learning Technology degree, and four years of course design experience.\n- Storyboards\n"
             "- LMS")


def test_an_unread_degree_requirement_keeps_its_words_and_needs_confirmation():
    edu = read(EW22_LIKE, "Instructional Designer")["education"]
    assert edu["required"] == "unresolved" and edu["level"] is None
    assert "Learning Technology degree" in edu["evidence"][0]["quote"]


def test_an_unread_degree_is_never_met_never_a_gap_and_blocks_strong():
    lines = HIGH_SCHOOL + work("Course Designer", "Built e-learning storyboards in the LMS")
    result = match(lines, "Instructional Designer", EW22_LIKE, skills=("Storyboards", "LMS"))
    item = degree_item(result)
    assert item["status"] == "unknown" and "could not read this degree requirement" in item["text"]
    assert result["technical_label"] != "strong"


@pytest.mark.parametrize("text", [
    "We offer tuition support toward your degree.",
    "Requirements:\n- Degree in a related discipline is a plus.",
    "Requirements:\n- No degree required.",
    "Requirements:\n- Your skills matter more to us than a degree.",
])
def test_a_degree_mention_that_asks_for_nothing_is_not_an_unresolved_requirement(text):
    assert (read(text)["education"] or {}).get("required") != "unresolved"


def test_a_separately_established_alternative_decides_the_degree():
    text = ("Requirements:\n- Learning Technology degree preferred.\n- A bachelor's degree or 4 years of course design "
            "experience.")
    result = match(HIGH_SCHOOL + work("Course Designer", "Did course design for a college", "Jan 2018", "Dec 2024"),
                   "Instructional Designer", text)
    assert not any(i.get("unresolved") and i["status"] == "unknown" for i in result["education"] if i.get("kind") != "alternative")


# ---------------------------------------------------------------- C. the work activity

EVENTS = "Requirements:\n- A bachelor's degree in Event Management or 3+ years of event planning experience."


def test_booking_private_events_is_not_event_planning():
    lines = HIGH_SCHOOL + work("Restaurant Manager", "Booked private events", "Jul 2018", "Jun 2024")
    item = degree_item(match(lines, "Event Planner", EVENTS))
    assert item["status"] != "meets" and item["outcome_text"] == RELATED


def test_planning_events_is_event_planning():
    # Phase 4D release preparation (F1, changed assertion; before: "meets"): the duties describe the activity, so the role
    # is related experience, but duty lines alone never verify: it needs confirmation (never met, never a gap).
    lines = HIGH_SCHOOL + work("Team Member", "Planned corporate events and galas from budget to run sheet", "Jul 2018", "Jun 2024")
    result = match(lines, "Event Planner", EVENTS)
    item = degree_item(result)
    assert item["status"] == "alternative" and "Related experience — needs confirmation." in item["text"]
    assert not result["gaps"]


def test_working_in_a_pharmacy_is_not_medical_assistant_experience():
    text = "Requirements:\n- 2 years of medical assistant experience required.\n- Customer service"
    lines = HIGH_SCHOOL + work("Pharmacy Cashier", "Rang up prescriptions at the pharmacy counter")
    exp = match(lines, "Medical Assistant", text, skills=("Customer service",))["experience"]
    assert exp["status"] != "meets" and exp.get("needs_confirmation") is not False


def test_it_support_is_not_cybersecurity_experience():
    text = "Requirements:\n- 3 years of cybersecurity experience required.\n- Network security"
    lines = HIGH_SCHOOL + work("IT Support Specialist", "Supported staff laptops and network printers")
    exp = match(lines, "Cybersecurity Analyst", text, skills=("Network security",))["experience"]
    assert exp["status"] != "meets" and exp["text"].startswith(RELATED)


def test_checking_codes_on_bills_is_not_coding():
    # A one-word kind of work ("coding") is never matched through a shared word stem ("codes"): the role's kind of work
    # stays unclear (needs confirmation), neither verified nor called related.
    text = "Requirements:\n- An associate degree in Health Information or 3 years of coding experience."
    lines = HIGH_SCHOOL + work("Billing Clerk", "Checked the codes on patient bills", "Apr 2018", "Mar 2024")
    item = degree_item(match(lines, "Medical Coder", text))
    assert item["status"] == "alternative" and "need" in item["outcome_text"].lower()


def test_user_accounts_are_not_accounting_work():
    text = "Requirements:\n- 2+ years of accounting experience.\n- Excel"
    lines = HIGH_SCHOOL + work("IT Support Specialist", "Reset user accounts and passwords")
    exp = match(lines, "Staff Accountant", text, skills=("Excel",))["experience"]
    assert exp["status"] != "meets" and not exp["text"].startswith(RELATED)


# ---------------------------------------------------------------- D. degree and years with no clear relation

@pytest.mark.parametrize("text", [
    "Requirements:\n- A bachelor's degree in Marine Biology is our usual bar; four years of reef survey work is an equal route.",
    "Requirements:\n- Candidates with seven years of cable splicing are excused from the associate degree requirement.",
    "Requirements:\n- Missing a degree? Then five years of fire alarm inspection is the standard.",
    "A degree plus three years, or else six years, in the trade.",
])
def test_an_unplaced_relation_is_unresolved_never_required_years(text):
    reading = read(text)
    assert reading["experience"]["min_years"] is None
    assert any(g.get("unresolved") for g in alternatives(reading))


@pytest.mark.parametrize("text, years", [
    ("Requirements:\n- Bachelor's degree in Computer Science or related field, 3+ years of experience.", 3),
    ("Requirements:\n- A bachelor's degree is required; 5 years of experience is needed.", 5),
    ("Requirements:\n- A bachelor's degree in Nursing and two years of ICU experience.", 2),
    ("Requirements:\n- Bachelor's degree in Finance, plus 4 years of accounting experience.", 4),
])
def test_genuinely_mandatory_years_next_to_a_degree_stay_required(text, years):
    assert read(text)["experience"]["min_years"] == years


UNPLACED = "Requirements:\n- A bachelor's degree in Marine Biology is our usual bar; four years of reef survey work is an equal route."


def test_an_unplaced_relation_is_decided_only_when_every_reading_agrees():
    marine = ["Education", "B.S. Marine Biology, Example State University, Aug 2010 - May 2014"]
    both = marine + work("Reef Survey Technician", "Ran reef survey dives", "Jan 2018", "Dec 2024")
    assert degree_item(match(both, "Reef Technician", UNPLACED))["status"] == "meets"
    neither = HIGH_SCHOOL + work("Barista", "Made coffee", "Jan 2025", "Jun 2025")
    assert degree_item(match(neither, "Reef Technician", UNPLACED))["status"] == "gap"
    one = HIGH_SCHOOL + work("Reef Survey Technician", "Ran reef survey dives", "Jan 2018", "Dec 2024")
    item = degree_item(match(one, "Reef Technician", UNPLACED))
    assert item["status"] == "alternative" and "needs confirmation" in item["text"]
    assert match(one, "Reef Technician", UNPLACED)["experience"].get("min_years") is None


# ---------------------------------------------------------------- E. descriptive years

@pytest.mark.parametrize("text", [
    "Requirements:\n- Three years of tanker scheduling experience would strengthen your application.",
    "Two years of pipeline survey work is welcome.",
    "What you bring:\n- Four years of harbor towing would round out your profile.",
])
def test_descriptive_years_are_never_required(text):
    experience = read(text)["experience"]
    assert experience["min_years"] is None
    assert experience["unconfirmed_min_years"] or experience["preferred_min_years"]


@pytest.mark.parametrize("text, years", [
    ("Requirements:\n- Five years of locksmithing experience.", 5),
    ("Requirements:\n- At least four years of payroll experience is required.", 4),
    ("Requirements:\n- 3+ years of SQL, and you can write complex queries.", 3),
    ("Requirements:\n- 3 years of experience in a role that is customer-facing.", 3),
    ("Requirements:\n- Must have 3 years of experience and be able to lift 50 lbs.", 3),
    ("Requirements:\n- Have 2+ years of retail experience.", 2),
])
def test_clear_requirements_and_list_items_stay_required(text, years):
    assert read(text)["experience"]["min_years"] == years


# ---------------------------------------------------------------- consistency

def test_the_api_reading_and_the_match_rows_say_the_same_thing():
    # The match rows are the single source for every view (Discover, details, Applications, preparation, AI insight
    # input): the unresolved statement is one row, and no separate experience requirement contradicts it.
    result = match(HIGH_SCHOOL, "Reef Technician", UNPLACED)
    assert result["experience"].get("covered_by_alternative") is True
    assert [i["topic"] for i in result["education"]].count("degree") == 1
