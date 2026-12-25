"""
Phase 4D release preparation: F1, the conservative fallback (matching rules
4d21.6, approved by the owner). A role's duty lines alone never verify years of
experience or an experience path: such a role is "Related experience — needs
confirmation." Only a matching title or the same occupation verifies, and only
with enough documented time. Never a confirmed gap because of the fallback, and
never Strong while the experience needs confirmation. The weights, formulas and
ranking policy are unchanged.

XE07-09 (the last unsupported claim of the Phase 4D FINAL challenge run) is a
test here, in its own words and re-phrased. Synthetic wording only.
"""

import json
from datetime import date
from pathlib import Path

import pytest

from services import experience_reader, job_matching
from services.job_understanding import RULES_VERSION

REF = date(2026, 12, 1)
HERE = Path(__file__).resolve().parent
RELATED = "Related experience — needs confirmation."
HIGH_SCHOOL = ["Education", "High School Diploma, Example Hills High School, 2012"]
EVENTS = "Requirements:\n- 3+ years of event planning experience\n- Excel"
VOLUNTEERS = "Requirements:\n- 4 years of volunteer coordination experience\n- Excel"
ALTERNATIVE = ("Requirements:\n- A bachelor's degree in Hospitality Management, or 4 years of event planning experience."
               "\n- Excel")


def candidate(lines, skills=("Excel",)):
    return job_matching.build_candidate({"resume_text": "\n".join(["Synthetic Candidate"] + lines), "skills": list(skills)}, REF)


def match(lines, title, text, skills=("Excel",)):
    return job_matching.match(candidate(lines, skills), job_matching.build_job({"title": title, "description": text}), detail=True)


def work(title, duty, start="Jan 2019", end="Dec 2024"):
    return ["Experience", f"{title}, Example Works, {start} - {end}", f"- {duty}"]


def degree_item(result):
    return next(i for i in result["education"] if i["topic"] == "degree")


def assert_needs_confirmation(exp, result):
    assert exp["status"] not in ("meets", "above_range", "below")
    assert exp["needs_confirmation"] is True
    assert exp["text"].startswith(RELATED)
    assert not result["gaps"]
    assert result["technical_label"] != "strong"


def test_versions():
    # The posting reader is unchanged (4d21.5); only the matching rules change (4d21.6).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5"
    assert job_matching.MATCHING_RULES_VERSION == "4d21.6"
    for name in ("job_understanding", "qualification_reader", "experience_reader", "job_matching"):
        assert "evaluation" not in (HERE / "services" / f"{name}.py").read_text(encoding="utf-8").lower(), name


# ---------------------------------------------------------------- XE07-09: volunteer coordination

def test_xe07_09_welcoming_volunteers_never_satisfies_four_years_of_volunteer_coordination():
    from evaluation import phase4d24_qualification as scoring
    cases = json.loads((HERE / "evaluation" / "dataset" / "qualification_phase4dfinal_e2e_challenge.json")
                       .read_text(encoding="utf-8"))["cases"]
    case = next(c for c in cases if c["id"] == "XE07-09")
    predicted = scoring.predict_e2e(case)
    assert predicted["outcome"] == "needs_information" == case["expected"]["outcome"]
    assert predicted["technical_label"] != "strong"
    assert RELATED in predicted["degree_outcome_text"]


@pytest.mark.parametrize("duty", ["Welcomed volunteers at the door", "Greeted volunteers at the front desk",
                                  "Signed in volunteers for weekend shifts"])
def test_greeting_volunteers_is_related_experience_at_most(duty):
    result = match(HIGH_SCHOOL + work("Team Member", duty, "Jan 2018", "Dec 2024"), "Volunteer Coordinator", VOLUNTEERS)
    exp = result["experience"]
    assert exp["status"] != "meets" and exp["needs_confirmation"] is not False
    assert not result["gaps"]
    assert result["technical_label"] != "strong"


def test_coordinating_volunteers_in_the_duties_still_needs_confirmation():
    """Even duties that name the activity itself never verify the years on their own."""
    result = match(HIGH_SCHOOL + work("Team Member", "Coordinated volunteer schedules and trained new volunteers",
                                      "Jan 2018", "Dec 2024"), "Volunteer Coordinator", VOLUNTEERS)
    assert_needs_confirmation(result["experience"], result)


# ---------------------------------------------------------------- legitimate comparable duties

def test_comparable_duties_are_related_experience_needing_confirmation():
    result = match(HIGH_SCHOOL + work("Team Member", "Planned corporate events and galas from budget to run sheet"),
                   "Event Planner", EVENTS)
    exp = result["experience"]
    assert_needs_confirmation(exp, result)
    assert exp["status"] == "transferable"
    assert "duties alone are not verified experience" in exp["text"]
    assert exp["durations"]["verified_months"] == 0 and exp["durations"]["transferable_months"] == 72


def test_comparable_duties_on_a_degree_or_experience_path_need_confirmation():
    result = match(HIGH_SCHOOL + work("Team Member", "Planned corporate events and galas from budget to run sheet",
                                      "Jan 2018", "Dec 2024"), "Event Planner", ALTERNATIVE)
    item = degree_item(result)
    assert item["status"] == "alternative" and RELATED in item["text"]
    assert not result["gaps"]
    assert result["technical_label"] != "strong"


# ---------------------------------------------------------------- verified matching occupation

def test_a_matching_title_with_enough_time_is_still_verified():
    result = match(HIGH_SCHOOL + work("Event Planner", "Planned corporate events and galas"), "Event Planner", EVENTS)
    exp = result["experience"]
    assert exp["status"] == "meets" and exp["needs_confirmation"] is False
    assert not exp["text"].startswith(RELATED)
    assert exp["durations"]["verified_months"] == 72


def test_a_matching_title_on_a_degree_or_experience_path_is_still_met():
    result = match(HIGH_SCHOOL + work("Event Planner", "Planned corporate events and galas", "Jan 2018", "Dec 2024"),
                   "Event Planner", ALTERNATIVE)
    item = degree_item(result)
    assert item["status"] == "meets" and item.get("path") == "experience"


def test_a_matching_title_needs_enough_documented_time():
    result = match(HIGH_SCHOOL + work("Event Planner", "Planned corporate events", "Jan 2024", "Dec 2024"),
                   "Event Planner", EVENTS)
    exp = result["experience"]
    assert exp["status"] == "below"  # a real shortfall of documented time, as before


def test_time_in_a_role_is_never_turned_into_years_of_a_skill():
    text = "Requirements:\n- 3+ years of Python experience\n- SQL"
    result = match(HIGH_SCHOOL + work("Software Developer", "Built Python services"), "Software Developer", text,
                   skills=("Python", "SQL"))
    exp = result["experience"]
    assert exp["status"] != "meets"
    assert "does not work out years of a skill from how long a job lasted" in exp["text"]


# ---------------------------------------------------------------- unrelated occupation, incomplete history

def test_an_unrelated_occupation_is_not_comparable_experience():
    text = "Requirements:\n- 2 years of medical assistant experience required.\n- Excel"
    result = match(HIGH_SCHOOL + work("Barista", "Made espresso drinks and handled the register"), "Medical Assistant", text)
    exp = result["experience"]
    assert exp["status"] not in ("meets", "above_range", "transferable") and not exp["text"].startswith(RELATED)
    assert result["technical_label"] != "strong"


def test_an_occupation_of_unclear_kind_is_counted_but_never_verified():
    """Phase 3G.2, unchanged: a job in no known career area cannot place a barista's time; it counts but needs
    confirmation (never verified, never Strong)."""
    result = match(HIGH_SCHOOL + work("Barista", "Made espresso drinks and handled the register"), "Event Planner", EVENTS)
    exp = result["experience"]
    assert exp["needs_confirmation"] is True and exp["durations"]["verified_months"] == 0
    assert result["technical_label"] != "strong"


def test_incomplete_employment_history_is_never_verified_by_duties():
    lines = HIGH_SCHOOL + ["Experience", "Team Member, Example Works", "- Planned corporate events and galas"]
    result = match(lines, "Event Planner", EVENTS)
    exp = result["experience"]
    assert exp["status"] not in ("meets", "above_range")
    assert exp.get("needs_confirmation") is not False or exp["status"] == "unknown"
    assert result["technical_label"] != "strong"


def test_verified_and_duty_only_roles_together_need_confirmation_when_only_both_reach_the_years():
    lines = HIGH_SCHOOL + ["Experience", "Event Planner, Example Works, Jan 2023 - Dec 2024", "- Planned weddings",
                           "Team Member, Example Shop, Jan 2019 - Dec 2022", "- Planned corporate events and galas"]
    exp = match(lines, "Event Planner", EVENTS)["experience"]
    assert exp["status"] == "transferable" and exp["needs_confirmation"] is True
    assert exp["durations"]["verified_months"] == 24


# ---------------------------------------------------------------- every view says the same

def test_the_insight_input_and_guidance_carry_the_fallback():
    from services import career_insights, job_explanation

    lines = HIGH_SCHOOL + work("Team Member", "Planned corporate events and galas from budget to run sheet")
    cand = candidate(lines)
    text = "Requirements:\n- 3+ years of event planning experience"
    built = job_matching.build_job({"title": "Event Planner", "description": text})
    result = job_matching.match(cand, built, detail=True)
    request = career_insights.build_request(cand, result, built, {"title": "Event Planner", "description": text})
    rows = request["payload"]["job"]["qualifications"]
    assert rows == [{"requirement": "Experience", "this_app_result": result["experience"]["text"]}]
    assert rows[0]["this_app_result"].startswith(RELATED)
    assert job_explanation.requirements_status(result)["key"] == "experience_to_confirm"


def test_discover_details_and_compact_list_agree(client, monkeypatch):
    import main
    from database import database
    from test_candidate_profile import upload

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), REF.isoformat()))
    resume = ["Synthetic Candidate"] + HIGH_SCHOOL + [
        "Experience", "Team Member, Example Works, Jan 2019 - Dec 2024",
        "- Planned corporate events and galas from budget to run sheet", "Skills", "Excel"]
    assert upload(client, resume).status_code == 200
    job_id = database.save_discovered_job_to_db(
        title="Event Planner", company="Example Employer", description=EVENTS, location="Remote",
        job_url="https://jobs.example.com/f1-events", source="Synthetic", search_details={"created": "2026-11-20T09:00:00Z"})
    details = client.get(f"/discovered-jobs/{job_id}").json()["job"]["local_match"]
    listed = next(j for j in client.get("/discovered-jobs").json()["jobs"] if j["id"] == job_id)["local_match"]
    compact = next(j for j in client.get("/discovered-jobs?view=compact").json()["jobs"] if j["id"] == job_id)
    assert details["experience"]["text"].startswith(RELATED) and details["experience"]["needs_confirmation"] is True
    assert details["technical_label"] != "strong"
    assert listed["label"] == details["label"] and listed["rank"] == details["rank"]
    assert listed.get("experience_needs_confirmation") is True
    compact_match = compact.get("local_match") or compact.get("match") or {}
    assert compact_match.get("experience_needs_confirmation") is True
    assert details["experience"]["text"] not in details["gap_list"]


def test_years_of_work_that_is_also_a_skill_name_the_duty_role_as_related_experience():
    """HC10 / HJ062 of the Phase 3G.1 development set: years of a kind of work that is also a skill ("medical billing")
    are met by verified roles only; a role whose duties describe the work is named as related experience, and the
    years of the skill are never worked out from how long the job lasted (status unknown: never met, never a gap)."""
    text = ("Requirements:\n- Medical billing\n- ICD-10 and CPT coding\n- Insurance claims\n"
            "- 1+ year of medical billing experience")
    lines = HIGH_SCHOOL + work("Team Member", "Submit medical billing claims with ICD-10 codes and follow up on denials",
                               "Mar 2024", "Nov 2026")
    result = match(lines, "Medical Billing Specialist", text, skills=("Medical billing", "ICD-10"))
    exp = result["experience"]
    assert exp["status"] == "unknown" and exp["needs_confirmation"] is True
    assert exp["text"].startswith(RELATED) and "{" not in exp["text"]
    assert "does not work out years of a skill from how long a job lasted" in exp["text"]
    assert exp["text"] not in result["gap_list"]
    assert result["technical_label"] != "strong"
