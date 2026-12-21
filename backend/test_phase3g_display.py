"""
Phase 3G: one reading of a posting's requirements in every view.

The Northwind Apps "Backend Developer Intern" posting from the Phase 3F
screenshots asks for "Python or Java", "Django or Flask" and Docker -
three required qualifications naming five technologies - and prefers AWS
and Redis. A candidate with Python and Flask (from a project) and no
Docker meets 2 of 3, through Python and Flask; the card, the details, the
posting section, the guidance and the trends must all say so, and none
may present Java or Django as matched or the five options as five
requirements. Also: any-of, at-least-N, aliases and duplicates; required
and preferred guidance apart; the experience sentence; the ranking note;
and trends (required outright vs accepted as an option, satisfied
alternatives, actual frequencies, the scope, reposts, filtered, moved and
skipped jobs, an incomplete profile).

Synthetic data only; the AI client fails the test if it is ever called.
"""

import json
import os
from pathlib import Path

import pytest

from database import database
from services import job_explanation, job_matching, job_trends
from test_candidate_profile import upload, version_of
from test_job_matching import REF, student
from test_phase3e_api import RESUME, job_preferences, no_ai, put_section  # noqa: F401

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "display_3g.json"

NORTHWIND = "\n".join([
    "Help build our APIs.",
    "Requirements:",
    "- Python or Java",
    "- Experience with Django or Flask",
    "- Docker",
    "Preferred: AWS, Redis.",
    "Hybrid: two days a week in our Baltimore office.",
    "Internship, summer 2027.",
])


def save(title, description, company="Northwind Apps", location="Baltimore, MD", index=0, **extra):
    return database.save_discovered_job_to_db(
        title=title, company=company, description=description, location=location,
        job_url=f"https://jobs.example.com/g3-{index}", source="Synthetic",
        search_details={"created": f"2026-11-{10 + index:02d}T09:00:00Z"}, **extra)


@pytest.fixture
def northwind(client, monkeypatch):
    import main

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), REF))
    assert upload(client, RESUME).status_code == 200
    job_id = save("Backend Developer Intern", NORTHWIND)
    return client, job_id


def details(client, job_id):
    return client.get(f"/discovered-jobs/{job_id}").json()["job"]


# ---------------------------------------------------------------------------
# Northwind: the same groups in every view
# ---------------------------------------------------------------------------

def test_northwind_card_counts_three_qualifications_and_names_only_the_matched_skills(northwind):
    client, job_id = northwind
    listed = next(job for job in client.get("/discovered-jobs").json()["jobs"] if job["id"] == job_id)
    match = listed["local_match"]
    assert match["coverage"]["text"] == "2 of 3 required qualifications matched"
    assert match["coverage"]["required"]["total"] == 3 and match["coverage"]["required"]["covered"] == 2
    # The card's chips: the candidate's skills, never a posting option they lack.
    assert match["matched_skills"] == ["Python", "Flask"]
    # The posting's own skill names stay available (filtering), separately.
    assert {"Java", "Django", "Docker", "AWS", "Redis"} <= set(match["job_skills"])


def test_northwind_details_say_2_of_3_through_python_and_flask(northwind):
    client, job_id = northwind
    match = details(client, job_id)["local_match"]
    units = {unit["text"]: unit for unit in match["requirements"]}
    assert list(units) == ["Python or Java", "Django or Flask", "Docker"]
    assert units["Python or Java"]["matched"] == ["Python"] and units["Python or Java"]["type"] == "any"
    assert units["Django or Flask"]["matched"] == ["Flask"]
    assert units["Docker"]["matched"] == [] and units["Docker"]["outcome"] == "none"
    assert [unit["text"] for unit in match["preferred_requirements"]] == ["AWS", "Redis"]

    explanation = match["explanation"]
    assert explanation["counts"] == {"required_groups": 3, "required_technologies": 5, "preferred_groups": 2,
                                     "preferred_technologies": 2, "basis": "required"}
    summary = " ".join(explanation["summary"])
    assert summary.startswith("2 of 3 required qualifications are matched: Python (for Python or Java) and Flask "
                              "(for Django or Flask)")
    assert "5 required" not in json.dumps(match)


def test_northwind_posting_section_has_two_groups_and_one_single_skill(northwind):
    client, job_id = northwind
    requirements = details(client, job_id)["requirements"]
    required = [item["skill"] for item in requirements["skill_classes"]["required"]]
    assert sorted(required) == ["Django", "Docker", "Flask", "Java", "Python"]
    groups = [group for group in requirements["groups"] if group["type"] == "any"]
    assert [sorted(group["items"]) for group in groups] == [["Java", "Python"], ["Django", "Flask"]]
    assert all(group["class"] == "required" for group in groups)
    assert sorted(item["skill"] for item in requirements["skill_classes"]["preferred"]) == ["AWS", "Redis"]


def test_northwind_guidance_names_python_and_flask_and_keeps_preferred_apart(northwind):
    client, job_id = northwind
    guidance = details(client, job_id)["local_match"]["guidance"]
    gaps = {gap["text"]: gap for gap in guidance["skill_gaps"]}
    assert gaps["Python or Java"]["step"] == "Be ready to explain how you used Python from Course Planner (project)."
    assert gaps["Django or Flask"]["step"] == "Be ready to explain how you used Flask from Course Planner (project)."
    assert gaps["Python or Java"]["label"] == "Required qualification with evidence"
    for name in ("AWS", "Redis"):
        assert gaps[name]["class"] == "preferred" and gaps[name]["kind"] == "preferred_missing"
        assert "not required" in gaps[name]["step"]
    assert gaps["Docker"]["class"] == "required"
    text = json.dumps(guidance)
    for wrong in ("used Java", "used Django", "Python or Java in", "Django or Flask in"):
        assert wrong not in text, wrong
    topics = [topic["text"] for topic in guidance["interview"]["topics"]]
    assert "How you used Python in Course Planner (project)." in topics
    assert "How you used Flask in Course Planner (project)." in topics


# ---------------------------------------------------------------------------
# Groups: any-of, at-least-N, aliases, duplicates
# ---------------------------------------------------------------------------

def matched(description):
    candidate = job_matching.build_candidate(student(), REF)
    job = job_matching.build_job({"title": "Software Intern", "company": "Example Co", "location": "Remote",
                                  "description": description})
    return job_matching.match(candidate, job, detail=True)


def test_any_of_lists_only_the_option_the_candidate_has():
    match = matched("Requirements:\n- Python or Java\n- Go or Rust")
    units = {unit["text"]: unit for unit in match["requirements"]}
    assert units["Python or Java"]["matched"] == ["Python"]
    assert units["Go or Rust"]["matched"] == [] and units["Go or Rust"]["outcome"] in ("none", "unknown")
    assert match["matched_skills"] == ["Python"]
    assert match["coverage"]["text"] == "1 of 2 required qualifications matched"


def test_at_least_n_counts_once_and_names_what_is_met():
    match = matched("Requirements:\n- At least two of Python, SQL and Go")
    [unit] = match["requirements"]
    assert unit["type"] == "at_least" and unit["text"].startswith("At least 2 of")
    assert sorted(unit["matched"]) == ["Python", "SQL"]
    assert match["coverage"]["required"]["total"] == 1


def test_an_alias_is_matched_under_one_name_and_duplicates_count_once():
    match = matched("Requirements:\n- Python\n- Python\n- Postgres")
    assert [unit["text"] for unit in match["requirements"]] == ["Python", "PostgreSQL"]
    assert match["matched_skills"].count("Python") == 1
    assert match["coverage"]["required"]["total"] == 2


def test_a_preferred_skill_with_evidence_is_never_labelled_required():
    candidate = job_matching.build_candidate(student(), REF)
    job = job_matching.build_job({"title": "Software Intern", "company": "Example Co", "location": "Remote",
                                  "description": "Requirements:\n- Go\nPreferred:\n- Python"})
    match = job_matching.match(candidate, job, detail=True)
    gaps = {gap["text"]: gap for gap in job_explanation.guidance(candidate, match, job)["skill_gaps"]}
    assert gaps["Python"]["class"] == "preferred"
    assert gaps["Python"]["label"] == "Preferred qualification with evidence"


# ---------------------------------------------------------------------------
# Experience sentence and ranking note
# ---------------------------------------------------------------------------

def test_experience_is_not_claimed_as_verified_when_no_years_are_asked():
    sentence = job_explanation._qualification_sentence(
        {"experience": {"status": "not_stated"}, "education": [{"status": "meets"}]})
    assert sentence == "Your education meets what the posting states. It asks for no number of years."
    assert "experience" not in sentence.lower().split(". ")[0]
    zero = job_explanation._qualification_sentence({"experience": {"status": "meets", "min_years": 0}, "education": []})
    assert zero == ""
    both = job_explanation._qualification_sentence(
        {"experience": {"status": "meets", "min_years": 2}, "education": [{"status": "meets"}]})
    assert both == "Your dated roles and your education meet what the posting states."


@pytest.mark.parametrize("label, conflicts, expected", [
    ("strong", 1, "sorted with Good alignment jobs instead of with Strong alignment jobs"),
    ("good", 1, "sorted with Worth reviewing jobs instead of with Good alignment jobs"),
    ("good", 3, "sorted just after Worth reviewing jobs instead of with Good alignment jobs"),
    ("limited", 1, "already sorted after the jobs you match better"),
])
def test_the_ranking_note_states_the_step_and_promises_no_position(label, conflicts, expected):
    note = job_explanation.explain({
        "technical_label": label, "label": label, "flexible_conflicts": ["work_arrangements"] * conflicts,
        "requirements": [], "preferred_requirements": [], "coverage": {"basis": "required", "required": {}},
    })["ranking_note"]
    assert expected in note
    assert "exact place depends on your other jobs" in note
    assert not any(word in note for word in ("position", "#", "top "))


# ---------------------------------------------------------------------------
# Trends
# ---------------------------------------------------------------------------

def posting(title, description, company):
    return {"title": title, "company": company, "description": description, "location": "Remote"}


PY_ONLY = "Requirements:\n- Python\n- SQL"
PY_OR_JAVA = "Requirements:\n- Python or Java\n- Git"
SIX_AND_TWO = ([posting(f"Data Intern {i}", PY_ONLY, f"Co {i}") for i in range(6)]
               + [posting(f"Backend Intern {i}", PY_OR_JAVA, f"Option Co {i}") for i in range(2)])


def test_trends_count_required_outright_apart_from_accepted_as_an_option():
    result = job_trends.trends(SIX_AND_TWO, scope_label="the selected jobs")
    python = next(row for row in result["required_skills"] if row["name"] == "Python")
    assert (python["count"], python["mandatory"], python["as_option"]) == (8, 6, 2)
    assert python["note"] == "6 require it outright; 2 more accept it as one of several options"
    assert "6 postings require Python and 2 more accept it as an option" in result["headline"]
    java = next(row for row in result["required_skills"] if row["name"] == "Java")
    assert (java["mandatory"], java["as_option"]) == (0, 2)
    assert java["note"].startswith("All 2 accept it as one of several options")


def test_a_satisfied_alternative_is_never_a_gap():
    candidate = job_matching.build_candidate(student(), REF)  # Python shown in a project
    review = {row["name"]: row for row in job_trends.trends(SIX_AND_TWO, candidate)["skills_to_review"]}
    assert "Java" not in review and "Python" not in review


def test_an_unmet_alternative_is_marked_as_an_option_with_actual_frequencies():
    profile = student()
    profile["skills"] = ["Excel"]
    profile["projects"], profile["experience"] = [], []
    profile["resume_text"] = "Synthetic Candidate\nSkills\nExcel"
    candidate = job_matching.build_candidate(profile, REF)
    jobs = SIX_AND_TWO + [posting("Ops Intern", "Requirements:\n- Kubernetes", "One Co")]
    review = {row["name"]: row for row in job_trends.trends(jobs, candidate)["skills_to_review"]}
    assert review["Python"]["text"].startswith("6 of 9 postings require it and 2 more accept it as an option")
    assert review["Java"]["text"].startswith("2 of 9 postings accept it as one of several options")
    assert (review["Java"]["required"], review["Java"]["as_option"]) == (0, 2)
    # A one-off says "1 of 9", never "often required".
    assert review["Kubernetes"]["text"].startswith("1 of 9 postings requires it")


def test_trends_scope_explains_filtered_moved_reposted_and_skipped_jobs(client, monkeypatch):
    import main

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), REF))
    assert upload(client, RESUME).status_code == 200
    save("Backend Developer Intern", NORTHWIND, index=1)
    save("Backend Developer Intern", NORTHWIND, index=2)  # a repost under another link
    save("Data Intern", PY_ONLY, company="Onsite Co", location="Austin, TX", index=3)
    save("Python Intern", "Requirements:\n- Python\nFully onsite internship.", company="Onsite Co 2",
         location="Austin, TX", index=4)
    moved = save("Platform Intern", PY_ONLY, company="Moved Co", index=5)
    assert client.post(f"/discovered-jobs/{moved}/apply").status_code == 200
    assert put_section(client, "job_preferences", job_preferences(
        work_arrangements=["Remote", "Hybrid"], preference_modes={"work_arrangements": "only"})).status_code == 200

    trends = client.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert trends["postings"] == 4 and trends["reposts_merged"] == 1
    places = trends["scope_detail"]["places"]
    assert places["filtered"] == 1 and places["applications"] == 1
    assert places["recommended"] + places["other"] == 2
    assert trends["scope_text"].startswith("4 postings counted: ")
    assert "1 filtered out (kept under Other saved > Filtered out)" in trends["scope_text"]
    assert "1 moved to Applications" in trends["scope_text"]
    assert "1 repeated posting merged" in trends["scope_text"]
    assert "Skipped search results are never saved, so they are not counted." in trends["scope_text"]
    # Never deleted: the filtered job is still saved.
    assert len(database.get_discovered_jobs_from_db()) == 5


def test_trends_with_an_incomplete_profile_count_postings_and_list_no_gaps(client):
    save("Backend Developer Intern", NORTHWIND, index=6)
    trends = client.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert trends["postings"] == 1 and trends["skills_to_review"] == []
    assert {row["name"] for row in trends["required_skills"]} >= {"Python", "Java", "Docker"}


# ---------------------------------------------------------------------------
# Frontend fixture (real responses of this backend)
# ---------------------------------------------------------------------------

def build_fixture(client, job_id):
    for index, (title, text, company) in enumerate(
            [(job["title"], job["description"], job["company"]) for job in SIX_AND_TWO[:3]]):
        save(title, text, company=company, location="Remote", index=20 + index)
    listed = next(job for job in client.get("/discovered-jobs").json()["jobs"] if job["id"] == job_id)
    return {
        "note": "Generated by backend/test_phase3g_display.py (synthetic resume and postings, reference month 2026-12).",
        "list_job": listed,
        "details": details(client, job_id),
        "trends": client.post("/job-trends", json={"scope": "discovered"}).json()["trends"],
        "trends_options": job_trends.trends(SIX_AND_TWO, scope_label="the selected jobs"),
    }


def test_frontend_fixture_is_this_backends_real_response(northwind, monkeypatch):
    from datetime import datetime, timezone

    from services import clock

    client, job_id = northwind
    # Phase 4C: ages and availability at a fixed moment of the reference month.
    monkeypatch.setattr(clock, "utc_now", lambda: datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc))
    built = json.loads(json.dumps(build_fixture(client, job_id)))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    assert "@" not in json.dumps(built)


# ---------------------------------------------------------------------------
# Northwind AI insight (the 3F screenshot's fake answer, through the checks)
# ---------------------------------------------------------------------------

def test_northwind_insight_explains_python_and_flask_and_drops_unstated_details(northwind, monkeypatch):
    import httpx2

    from services import ai_service
    from test_phase3g_ai_spending import Transport

    client, job_id = northwind
    view = client.get(f"/discovered-jobs/{job_id}/career-insights").json()
    render = {r["text"]: r for r in view["request"]["requirements"]} if "requirements" in view["request"] else {}
    reply = {  # what the Phase 3F screenshot harness answered for this posting
        "role_overview": "The Backend Developer Intern role works on the tasks the posting describes, within a small team.",
        "fit": [{"text": "Your project work shows the Python or Java and Django or Flask this posting asks for.",
                 "requirement_ids": ["R1", "R2"], "fact_ids": ["P1"]}],
        "relevant": [{"fact_id": "P1", "requirement_ids": ["R1"],
                      "text": "It is the clearest example of the work this posting describes."}],
        "requirements_to_review": [{"requirement_id": "R3",
                                    "text": "If you have used Docker, add a real example; otherwise review the basics."}],
        "resume_emphasis": [{"fact_id": "P1", "text": "Say clearly what you built and which parts were yours."}],
        "interview_topics": [{"topic": "Project walkthrough", "requirement_ids": ["R1"], "fact_ids": ["P1"],
                              "text": "Be ready to explain how you used Python or Java in this project."}],
        "next_steps": [{"text": "Review the basics of Docker before applying."}],
    }
    t = Transport(reply)
    sdk = ai_service.build_client("sk-test-not-real", base_url="http://ai.invalid/v1",
                                  http_client=httpx2.Client(transport=httpx2.MockTransport(t.handler)))
    monkeypatch.setattr(ai_service, "_get_client", lambda: sdk)
    key = view["request"]["consent_key"]
    response = client.post(f"/discovered-jobs/{job_id}/career-insights?confirm=true&consent={key}")
    assert response.status_code == 200, response.text
    content = response.json()["insight"]["content"]
    sections = content["sections"]
    # The overview claimed a "small team" the posting never states: left out.
    assert sections["role_overview"] is None
    # "shows the Python or Java and Django or Flask" and "how you used Python or Java" credit
    # every option: left out.
    assert sections["fit"] == [] and sections["interview_topics"] == []
    reasons = sorted(item["reason"] for item in content["rejected"])
    assert reasons == ["options_as_matched", "options_as_matched", "posting_detail_not_stated"]
    # What is shown about the candidate is written from the checked facts: Python, via Course Planner.
    [relevant] = sections["relevant"]
    assert relevant["evidence"] == ["Python or Java: met through Python - Course Planner (Academic project)"]
    assert relevant["advice"] == "" and relevant["statements_replaced"] == 1
    [emphasis] = sections["resume_emphasis"]
    assert emphasis["advice"] == "Say clearly what you built and which parts were yours."
    assert emphasis["evidence"] == ["Course Planner (Academic project) shows Flask, Python, PostgreSQL"]
    shown = json.dumps(sections)
    for wrong in ("Python or Java and Django or Flask this posting", "small team", "used Python or Java", "used Java",
                  "used Django"):
        assert wrong not in shown, wrong
    assert len(t.sent) == 1 and render == render
