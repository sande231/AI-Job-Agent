"""
Phase 3E through the API: local matching without the AI, ignore and
exclude, preferences and profile edits changing recommendations, caches
after a resume is removed, old AI scores kept apart, and every view
agreeing. Synthetic data only; the AI client is replaced by one that
fails the test if it is ever called.
"""

import json
from pathlib import Path
import sqlite3

import pytest

from database import database
from services import ai_service, job_matching
from test_candidate_profile import upload, version_of

RESUME = [
    "Synthetic Candidate",
    "Education",
    "B.S. Computer Science, Example State University, Expected May 2028",
    "Projects",
    "Course Planner - Built a Flask web app in Python that stores plans in PostgreSQL",
    "Skills",
    "Python, Git, HTML",
]

PYTHON_JOB = (
    "Build internal tools for our data group.\n"
    "Requirements:\n"
    "- Python\n"
    "- PostgreSQL\n"
    "Currently pursuing a degree in Computer Science."
)


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    """Any AI call fails the test; matching must never need one."""
    calls = []

    def refuse():
        calls.append(1)
        raise AssertionError("the AI was called")

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(ai_service, "_get_client", refuse)
    job_matching.clear_caches()
    yield calls
    job_matching.clear_caches()


def save_job(title="Software Engineering Intern", description=PYTHON_JOB, location="Remote",
             company="Example Co", **extra):
    return database.save_discovered_job_to_db(
        title=title, company=company, description=description, location=location,
        job_url=f"https://jobs.example.com/{abs(hash((title, company, location))) % 10**8}",
        source="Synthetic", **extra,
    )


def job_ids():
    return {job["title"] + "|" + job["location"]: job["id"] for job in database.get_discovered_jobs_from_db()}


def listed(client):
    return {job["id"]: job for job in client.get("/discovered-jobs").json()["jobs"]}


def detail(client, job_id):
    return client.get(f"/discovered-jobs/{job_id}").json()["job"]["local_match"]


def requirement(match, text):
    return next(unit for unit in match["requirements"] if unit["text"] == text)


def put_section(client, section, body):
    return client.put(f"/profile/sections/{section}?expected_version={version_of(client)}", json=body)


def job_preferences(**changes):
    body = {
        "preferred_job_titles": [], "employment_types": [], "experience_level": None,
        "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
        "preferred_technologies": [], "excluded_keywords": [], "career_areas": [],
    }
    body.update(changes)
    return body


@pytest.fixture
def student(client):
    assert upload(client, RESUME).status_code == 200
    return client


# ---------------------------------------------------------
# Works with no AI key; opening pages never calls the AI
# ---------------------------------------------------------

def test_every_view_has_a_local_match_without_an_ai_key(student, no_ai):
    save_job()
    [job_id] = job_ids().values()
    application_id = student.post(f"/discovered-jobs/{job_id}/apply").json()["application_id"]

    assert student.get("/discovered-jobs").json()["jobs"][0]["local_match"]["label"]
    assert detail(student, job_id)["requirements"]
    analysis = student.get(f"/applications/{application_id}/analysis").json()
    assert analysis["job"]["local_match"]["label"] == detail(student, job_id)["label"]
    assert student.get("/dashboard").json()["matching"]["uses_ai"] is False
    assert no_ai == []


@pytest.mark.parametrize("path", [
    "/dashboard", "/discovered-jobs", "/discovered-jobs/1", "/applications", "/applications/1/analysis",
    "/profile", "/profile/evidence", "/profile/completeness",
])
def test_opening_a_page_never_calls_the_ai(student, no_ai, path):
    save_job()
    student.post("/discovered-jobs/1/apply")

    assert student.get(path).status_code == 200, path
    assert no_ai == []


def test_discovery_saves_new_jobs_with_a_local_match_and_no_ai(student, no_ai, monkeypatch):
    import main

    monkeypatch.setattr(main, "get_sample_internships", lambda: [
        {"title": "Data Intern", "company": "Example Co", "description": PYTHON_JOB, "location": "Remote",
         "job_url": "https://jobs.example.com/data", "source": "Sample Jobs"},
        {"title": "Payroll Clerk", "company": "Example Co", "description": "Payroll processing. 3+ years in payroll.",
         "location": "Remote", "job_url": "https://jobs.example.com/payroll", "source": "Sample Jobs"},
    ])

    body = student.post("/jobs/discover-and-save").json()

    # No AI score threshold: a job that fits less well is saved and labelled.
    assert body["saved_count"] == 2 and body["ai_requests"] == 0 and no_ai == []
    labels = {job["title"]: job["local_match"]["label"] for job in body["saved_jobs"]}
    assert labels["Payroll Clerk"] in ("limited", "insufficient")
    assert labels["Data Intern"] in ("strong", "good", "review")
    assert all(job["status"] in ("Discovered", "Needs review") for job in body["saved_jobs"])


# ---------------------------------------------------------
# Ignore one evidence item; exclude a whole skill
# ---------------------------------------------------------

def python_evidence(client):
    skills = client.get("/profile/evidence").json()["skills"]
    return next(skill for skill in skills if skill["name"] == "Python")["evidence"]


def test_ignoring_one_item_keeps_the_skill_while_other_evidence_remains(student):
    save_job()
    [job_id] = job_ids().values()
    assert requirement(detail(student, job_id), "Python")["outcome"] == "supported"
    items = python_evidence(student)
    project = next(item for item in items if item["kind"] == "project")
    assert project["id"].startswith("ev:python:project:")

    response = student.post(f"/profile/evidence/review?expected_version={version_of(student)}",
                            json={"item": project["id"], "decision": "ignored"})
    assert response.status_code == 200, response.text

    unit = requirement(detail(student, job_id), "Python")
    # The project no longer counts; the skills-list mention still does.
    assert unit["outcome"] == "self_reported" and unit["label"] == "Listed skill"
    # Not even through Flask, which the same sentence also names.
    assert unit["via"] is None
    assert [item["quote"] for item in unit["your_evidence"]] == ["Python"]
    # Nothing was deleted: the item is still shown, marked ignored, and the skill stays in the profile.
    assert next(i for i in python_evidence(student) if i["id"] == project["id"])["decision"] == "ignored"
    assert "Python" in student.get("/profile").json()["skills"]

    student.post(f"/profile/evidence/review?expected_version={version_of(student)}",
                 json={"item": project["id"], "decision": "undo"})
    assert requirement(detail(student, job_id), "Python")["outcome"] == "supported"


def test_an_ignored_item_keeps_its_id_after_the_same_resume_is_uploaded_again(student):
    project = next(item for item in python_evidence(student) if item["kind"] == "project")
    student.post(f"/profile/evidence/review?expected_version={version_of(student)}",
                 json={"item": project["id"], "decision": "ignored"})

    upload(student, RESUME)

    again = next(item for item in python_evidence(student) if item["kind"] == "project")
    assert again["id"] == project["id"] and again["decision"] == "ignored"


def test_excluding_a_skill_is_reversible_and_changes_nothing_else(student):
    save_job()
    [job_id] = job_ids().values()
    before_profile = student.get("/profile").json()
    before_evidence = python_evidence(student)

    response = student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                            json={"skill": "python", "action": "exclude"})
    assert response.status_code == 200, response.text
    assert response.json()["matching_exclusions"] == ["Python"]

    unit = requirement(detail(student, job_id), "Python")
    assert unit["outcome"] == "excluded" and unit["label"] == "Excluded from matching"
    after = student.get("/profile").json()
    assert after["skills"] == before_profile["skills"] and after["matching_exclusions"] == ["Python"]
    assert python_evidence(student) == before_evidence

    student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                 json={"skill": "Python", "action": "restore"})
    assert requirement(detail(student, job_id), "Python")["outcome"] == "supported"
    assert student.get("/profile").json()["matching_exclusions"] == []


def test_a_stale_exclusion_is_refused_and_bad_input_rejected(student):
    stale = version_of(student)
    put_section(student, "skills", {"skills": ["Python", "Git"]})

    response = student.post(f"/profile/matching/exclusions?expected_version={stale}",
                            json={"skill": "Python", "action": "exclude"})
    assert response.status_code == 409
    assert student.get("/profile").json()["matching_exclusions"] == []

    for body in ({"skill": "Python", "action": "delete"}, {"skill": "x" * 101, "action": "exclude"}, {"skill": "Python"}):
        assert student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                            json=body).status_code == 422


# ---------------------------------------------------------
# Preferences and profile edits change recommendations
# ---------------------------------------------------------

def test_a_work_arrangement_preference_changes_the_dashboard_order(student):
    save_job(title="Software Engineering Intern", location="Towson, MD",
             description=PYTHON_JOB + "\nThis is an on-site role in Towson, Maryland.", company="Alpha Co")
    save_job(title="Software Engineering Intern", location="Remote", company="Beta Co")

    def order():
        return [job["company"] for job in student.get("/dashboard").json()["top_discovered_jobs"]]

    assert order() == ["Alpha Co", "Beta Co"]  # the same match: older first

    assert put_section(student, "job_preferences", job_preferences(work_arrangements=["Remote"])).status_code == 200

    top = student.get("/dashboard").json()["top_discovered_jobs"]
    assert [job["company"] for job in top][:1] == ["Beta Co"]
    onsite = next(job for job in listed(student).values() if job["company"] == "Alpha Co")
    # Never hidden: shown with the conflict named. Phase 3F: a flexible
    # conflict keeps the label and ranks the job one step lower.
    assert onsite["local_match"]["label"] == onsite["local_match"]["technical_label"]
    assert onsite["local_match"]["preference_conflicts"] == ["work_arrangements"]
    assert onsite["local_match"]["flexible_conflicts"] == ["work_arrangements"]
    assert not onsite["local_match"]["filtered"]
    assert student.get("/profile").json()["work_arrangements"] == ["Remote"]  # never rewritten


def test_a_skill_added_to_the_profile_refreshes_the_match(student):
    save_job(description=PYTHON_JOB.replace("- PostgreSQL", "- Docker"))
    [job_id] = job_ids().values()
    before = listed(student)[job_id]["local_match"]
    assert requirement(detail(student, job_id), "Docker")["outcome"] == "none"

    skills = student.get("/profile").json()["skills"]
    assert put_section(student, "skills", {"skills": skills + ["Docker"]}).status_code == 200

    after = listed(student)[job_id]["local_match"]
    assert requirement(detail(student, job_id), "Docker")["outcome"] == "self_reported"
    assert after["coverage"] != before["coverage"]


def test_contact_edits_do_not_change_or_recompute_the_match(student):
    save_job()
    [job_id] = job_ids().values()
    before = listed(student)[job_id]["local_match"]
    job_matching.cache_sizes()
    key = job_matching._CANDIDATE["key"]

    profile = student.get("/profile").json()
    put_section(student, "personal", {
        "name": "Another Synthetic Name", "email": profile.get("email"), "phone": profile.get("phone"),
        "location": profile.get("location"), "linkedin_url": None, "github_url": None, "portfolio_url": None,
    })

    assert listed(student)[job_id]["local_match"] == before
    assert job_matching._CANDIDATE["key"] == key  # same inputs, same cached candidate


def test_statuses_and_materials_never_change_when_matches_change(student):
    save_job(title="First Intern")
    save_job(title="Second Intern")
    save_job(title="Third Intern")
    ids = sorted(job_ids().values())
    application_id = student.post(f"/discovered-jobs/{ids[0]}/apply").json()["application_id"]
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("UPDATE discovered_jobs SET status = 'Saved' WHERE id = ?", (ids[1],))
    connection.commit()
    connection.close()

    def statuses():
        jobs = {job["id"]: job["status"] for job in database.get_discovered_jobs_from_db()}
        apps = {app["id"]: (app["status"], app.get("notes")) for app in student.get("/applications").json()["applications"]}
        return jobs, apps

    before = statuses()
    put_section(student, "job_preferences", job_preferences(work_arrangements=["Onsite"], excluded_keywords=["intern"]))
    put_section(student, "skills", {"skills": ["Excel"]})
    student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                 json={"skill": "Excel", "action": "exclude"})
    student.get("/dashboard")
    student.get("/discovered-jobs")
    student.get(f"/applications/{application_id}/analysis")

    assert statuses() == before


# ---------------------------------------------------------
# Removing the resume: nothing derived from it lingers
# ---------------------------------------------------------

def test_removing_the_resume_leaves_no_resume_evidence_in_matches_or_caches(student):
    save_job()
    [job_id] = job_ids().values()
    quote = "Built a Flask web app in Python that stores plans in PostgreSQL"
    assert quote in json.dumps(detail(student, job_id))
    assert job_matching.cache_sizes()["candidate"] == 1

    response = student.post(f"/profile/resume/remove?confirm=true&expected_version={version_of(student)}")
    assert response.status_code == 200, response.text
    assert job_matching.cache_sizes() == {**job_matching.cache_sizes(), "candidate": 0, "results": 0}

    shown = json.dumps(detail(student, job_id)) + json.dumps(student.get("/discovered-jobs").json())
    assert "Course Planner" not in shown and "Flask web app" not in shown
    assert "Flask web app" not in repr(job_matching._CANDIDATE["value"] or {})
    # The profile's listed skills still count (as listed, not verified).
    assert requirement(detail(student, job_id), "Python")["outcome"] == "self_reported"


# ---------------------------------------------------------
# Old AI scores stay separate; every view agrees
# ---------------------------------------------------------

def test_an_old_ai_score_is_kept_but_never_read_as_a_local_match(student):
    save_job(title="Payroll Clerk", description="Payroll processing and bookkeeping. 3+ years in payroll.",
             match_score=97)
    [job_id] = job_ids().values()

    job = listed(student)[job_id]
    assert job["match_score"] == 97  # kept and shown as it was
    assert job["analysis_state"] == "outdated"  # made with earlier rules
    match = job["local_match"]
    assert match["label"] in ("limited", "insufficient")
    assert not any(key in match for key in ("score", "match_score", "percent", "probability"))
    assert "97" not in json.dumps(match)


def test_every_view_shows_the_same_label_and_rank(student):
    for number, (title, text) in enumerate([
        ("Software Engineering Intern", PYTHON_JOB),
        ("Data Analyst Intern", "Requirements: SQL, Excel and Tableau. Currently pursuing a degree."),
        ("Payroll Clerk", "Payroll processing. 3+ years in payroll."),
        ("Backend Intern", "Requirements: Python, Flask and Git. Currently pursuing a degree."),
    ]):
        save_job(title=title, description=text, company=f"Company {number}")

    jobs = listed(student)
    dashboard = {job["id"]: job for job in student.get("/dashboard").json()["top_discovered_jobs"]}
    assert dashboard
    ranks = sorted(job["local_match"]["rank"] for job in jobs.values())
    assert ranks == list(range(1, len(jobs) + 1))
    for job_id, job in jobs.items():
        shown = detail(student, job_id)
        for key in ("label", "coverage", "rank", "preference_summary"):
            assert shown[key] == job["local_match"][key], (job_id, key)
        if job_id in dashboard:
            assert dashboard[job_id]["local_match"] == job["local_match"]
    # The Dashboard shows the best of Discover's order, in that order.
    expected = [job_id for job_id, job in sorted(jobs.items(), key=lambda item: item[1]["local_match"]["rank"])
                if job["local_match"]["label"] in ("strong", "good", "review")]
    assert list(dashboard) == expected[:5]


def test_the_list_carries_no_evidence_quotes(student):
    save_job()
    body = json.dumps(student.get("/discovered-jobs").json())

    assert "Course Planner" not in body
    assert '"requirements"' not in body


# ---------------------------------------------------------
# The frontend's fixture: this backend's real responses
# ---------------------------------------------------------

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "matching_3e.json"

FIXTURE_JOBS = [
    ("Software Engineering Intern", "Example Labs", "Remote",
     "Build internal tools for our data group.\nRequirements:\n- Python\n- PostgreSQL\n- Git\n"
     "Currently pursuing a degree in Computer Science.\nThis is a remote internship."),
    ("Backend Developer Intern", "Northwind Apps", "Baltimore, MD",
     "Help build our APIs.\nRequirements:\n- Python or Java\n- Experience with Flask or Django\n- Docker\n"
     "Preferred: AWS.\nHybrid: two days a week in our Baltimore office.\nInternship, summer 2027."),
    ("Data Analyst Intern", "Harbor Health", "Remote - Maryland residents only",
     "Requirements: SQL, Excel and Tableau. Experience with Python is a plus.\n"
     "This is a remote role; candidates must reside in Maryland.\n"
     "Candidates must be authorized to work in the United States.\nPaid internship."),
    ("Senior Software Engineer", "Summit Systems", "Austin, TX",
     "Requirements:\n- 7+ years of professional software engineering experience\n- Go\n- Kubernetes\n"
     "- Bachelor's degree in Computer Science\nOn-site in Austin, Texas. Full-time."),
    ("Payroll Clerk", "Example Finance", "Towson, MD",
     "Process payroll and reconcile timesheets.\nRequirements: 3+ years of payroll experience.\n"
     "On-site in Towson, Maryland. Full-time."),
    ("Intern", "Quiet Co", "Remote", "Join us."),
    ("Software Engineering Intern", "Lone Star Labs", "Austin, TX",
     "Requirements:\n- Python\n- Git\n- PostgreSQL\nCurrently pursuing a degree in Computer Science.\n"
     "This internship is fully on-site in Austin, Texas."),
    ("Web Developer Intern (Commission Only)", "Brightside Media", "Remote",
     "Requirements:\n- HTML\n- JavaScript\n- React\nThis is a commission only role. Internship."),
]


def build_frontend_fixture(client, monkeypatch):
    import main
    from datetime import datetime, timezone

    from services import clock

    # Phase 4C: posting ages and availability are worked out at the app's
    # clock; the fixture is built at a fixed moment of its reference month.
    monkeypatch.setattr(clock, "utc_now", lambda: datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc))

    monkeypatch.setattr(main, "local_candidate",
                        lambda profile=None: job_matching.candidate_for(
                            profile if profile is not None else (main.load_candidate_profile() or {}), "2026-12-01"))
    assert upload(client, RESUME).status_code == 200
    for index, (title, company, location, text) in enumerate(FIXTURE_JOBS):
        database.save_discovered_job_to_db(
            title=title, company=company, description=text, location=location,
            job_url=f"https://jobs.example.com/fixture-{index + 1}", source="Synthetic",
            search_details={"created": f"2026-11-{20 + index:02d}T09:00:00Z"},
            match_score=88 if title == "Payroll Clerk" else None)
    assert put_section(client, "job_preferences", job_preferences(
        work_arrangements=["Remote", "Hybrid"], employment_types=["Internship"], experience_level="student",
        career_areas=["Software engineering"], preferred_locations=["Baltimore, MD"],
        preferred_technologies=["Python"], excluded_keywords=["commission only"],
        # Phase 3F: employment type strict, so the fixture has a filtered job.
        preference_modes={"work_arrangements": "prefer", "employment_types": "only",
                          "preferred_locations": "prefer", "excluded_keywords": "exclude"},
    )).status_code == 200
    project = next(item for item in python_evidence(client) if item["kind"] == "project")
    flask = next(skill for skill in client.get("/profile/evidence").json()["skills"] if skill["name"] == "Flask")
    client.post(f"/profile/matching/exclusions?expected_version={version_of(client)}",
                json={"skill": "HTML", "action": "exclude"})
    jobs = client.get("/discovered-jobs").json()
    details = {str(job["id"]): client.get(f"/discovered-jobs/{job['id']}").json()["job"]["local_match"]
               for job in jobs["jobs"]}
    dashboard = client.get("/dashboard").json()
    return {
        "note": "Generated by backend/test_phase3e_api.py (synthetic resume and postings, reference month 2026-12). "
                "Regenerate with UPDATE_FIXTURES=1.",
        "jobs": jobs,
        "details": details,
        "dashboard": {key: dashboard[key] for key in ("top_discovered_jobs", "recommended_jobs_count",
                                                       "local_match_counts", "matching")},
        "evidence_ids": {"python_project": project["id"], "flask": [item["id"] for item in flask["evidence"]]},
        "matching_exclusions": client.get("/profile").json()["matching_exclusions"],
    }


def test_frontend_fixture_is_this_backends_real_response(client, monkeypatch):
    import os

    built = json.loads(json.dumps(build_frontend_fixture(client, monkeypatch)))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Matching output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    labels = {job["local_match"]["label"] for job in built["jobs"]["jobs"]}
    # The fixture shows the labels and states the pages must handle. Phase
    # 3F: "Preference conflict" is no longer a label; conflicts are flexible
    # (marked, ranked lower) or strict (filtered out).
    assert {"insufficient", "limited"} <= labels and "preference_conflict" not in labels
    assert any(job["local_match"]["excluded"] for job in built["jobs"]["jobs"])
    assert any(job["local_match"]["filtered"] for job in built["jobs"]["jobs"])
    assert any(job["local_match"]["flexible_conflicts"] for job in built["jobs"]["jobs"])
    assert "@" not in json.dumps(built)


# ---------------------------------------------------------
# Logs (privacy)

def test_matching_logs_carry_no_resume_text_or_preferences(student, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    assert put_section(student, "job_preferences", job_preferences(
        preferred_locations=["Baltimore, MD"], excluded_keywords=["commission only"],
        career_areas=["Software engineering"])).status_code == 200
    job_id = save_job()
    listed(student)
    detail(student, job_id)
    student.get("/dashboard")
    student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                 json={"skill": "PostgreSQL", "action": "exclude"})
    logged = "\n".join(record.getMessage() for record in caplog.records)
    for private in ("Course Planner", "Flask web app", "Synthetic Candidate", "Baltimore", "commission only",
                    "Example State University"):
        assert private not in logged, private


def test_a_skill_left_out_before_the_resume_was_removed_can_still_be_used_again(student):
    # The choice is about a skill name, not resume text: it stays (like a
    # preference) and must stay reversible from Resume understanding.
    response = student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                            json={"skill": "Python", "action": "exclude"})
    assert response.status_code == 200, response.text
    response = student.post(f"/profile/resume/remove?confirm=true&expected_version={version_of(student)}")
    assert response.status_code == 200, response.text
    assert student.get("/profile").json()["matching_exclusions"] == ["Python"]
    skills = {s["name"] for s in student.get("/profile/evidence").json()["skills"]}
    assert "Python" in skills
    response = student.post(f"/profile/matching/exclusions?expected_version={version_of(student)}",
                            json={"skill": "Python", "action": "restore"})
    assert response.status_code == 200, response.text
    assert student.get("/profile").json()["matching_exclusions"] == []
