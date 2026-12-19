"""
Phase 3F local career trends: distinct postings, aliases once, required
and preferred apart, sample size and a small-sample warning, scopes, and
never the AI. Synthetic postings only.
"""

from database import database
from services import job_matching, job_trends
from test_candidate_profile import upload
from test_job_matching import REF, student
from test_phase3e_api import RESUME, no_ai, save_job  # noqa: F401


def posting(title, description, company="Example Co", location="Remote"):
    return {"title": title, "company": company, "description": description, "location": location}


SQL_JOB = "Requirements:\n- SQL\n- Python\nPreferred:\n- Tableau"
JS_JOB = "Requirements:\n- JavaScript\n- JS\n- SQL\n- SQL\nPreferred:\n- Python"


def test_each_posting_counts_once_and_reposts_are_merged():
    jobs = [posting("Data Analyst", SQL_JOB), posting("Data Analyst", SQL_JOB),  # the same posting again
            posting("Web Developer", JS_JOB, company="Other Co")]
    result = job_trends.trends(jobs, scope_label="the selected jobs")
    assert result["postings"] == 2 and result["reposts_merged"] == 1
    required = {row["name"]: row["count"] for row in result["required_skills"]}
    assert required["SQL"] == 2  # named twice in one posting: still one
    assert required["JavaScript"] == 1  # JS and JavaScript are one skill
    assert "JS" not in required
    # Python is required in one and preferred in the other: counted apart.
    assert required["Python"] == 1
    assert {row["name"]: row["count"] for row in result["preferred_skills"]}["Python"] == 1
    assert result["headline"] == "2 of 2 postings in the selected jobs require SQL."


def test_small_samples_are_flagged_and_the_scope_is_named():
    result = job_trends.trends([posting("Data Analyst", SQL_JOB)], scope_label="the current results")
    assert result["small_sample"] and "too few to show a pattern" in result["warning"]
    assert "not the job market" in result["note"]
    empty = job_trends.trends([], scope_label="the selected jobs")
    assert empty["postings"] == 0 and empty["warning"] == "No postings in this scope yet." and empty["headline"] == ""
    many = job_trends.trends([posting(f"Data Analyst {i}", SQL_JOB, company=f"Co {i}") for i in range(12)])
    assert not many["small_sample"] and many["warning"] is None


def test_an_option_in_an_or_group_is_marked():
    result = job_trends.trends([posting("Software Intern", "Requirements:\n- Python or Java\n- Git")])
    rows = {row["name"]: row for row in result["required_skills"]}
    assert rows["Java"]["as_option"] == 1 and "one of several options" in rows["Java"]["note"]
    # Phase 3G: every row now carries both counts (Git: required outright, never an option).
    assert rows["Git"]["as_option"] == 0 and rows["Git"]["mandatory"] == 1 and "note" not in rows["Git"]


def test_skills_to_review_use_the_candidates_own_evidence():
    candidate = job_matching.build_candidate(student(), REF)
    result = job_trends.trends([posting("Data Analyst", SQL_JOB), posting("Backend Intern", "Requirements:\n- Docker\n- Python",
                                                                          company="B Co")], candidate)
    review = {row["name"]: row for row in result["skills_to_review"]}
    assert "Python" not in review  # shown in a project
    assert review["Docker"]["no_evidence"] == 1 and "no evidence" in review["Docker"]["text"]


def test_other_facts_are_counted_per_posting():
    jobs = [posting("Data Intern", "Requirements:\n- SQL\n- 3+ years of experience\nBachelor's degree required.\n"
                    "This is a hybrid internship."),
            posting("Data Analyst", "Requirements:\n- SQL\nFull-time, fully remote.", company="Z Co")]
    result = job_trends.trends(jobs)
    assert {r["name"]: r["count"] for r in result["experience"]}["2 to 4 years"] == 1
    assert {r["name"]: r["count"] for r in result["education"]}["Bachelor's degree"] == 1
    assert sum(r["count"] for r in result["work_arrangements"]) >= 2


def test_the_endpoint_scopes_and_never_uses_the_ai(client, no_ai):
    assert upload(client, RESUME).status_code == 200
    save_job(title="Data Analyst", company="A Co", description=SQL_JOB)
    save_job(title="Web Developer", company="B Co", description=JS_JOB)
    ids = [job["id"] for job in database.get_discovered_jobs_from_db()]
    everything = client.post("/job-trends", json={"scope": "discovered"}).json()["trends"]
    assert everything["postings"] == 2 and everything["uses_ai"] is False
    selected = client.post("/job-trends", json={"scope": "selected", "ids": ids[:1]}).json()["trends"]
    assert selected["postings"] == 1 and selected["scope"] == "the selected jobs"
    applications = client.post("/job-trends", json={"scope": "applications"}).json()["trends"]
    assert applications["postings"] == 0
    area = client.post("/job-trends", json={"scope": "career_area", "career_area": "Data analysis"}).json()["trends"]
    assert area["postings"] == 1
    assert client.post("/job-trends", json={"scope": "career_area"}).status_code == 400
    assert client.post("/job-trends", json={"scope": "market"}).status_code == 422
    assert no_ai == []


def test_phase3g1_each_skill_row_says_what_your_profile_shows():
    candidate = job_matching.build_candidate(student(), REF)
    result = job_trends.trends([posting("Data Analyst", SQL_JOB), posting("Backend Intern", "Requirements:\n- Docker\n- Python",
                                                                          company="B Co")], candidate)
    evidence = {row["name"]: row["evidence"] for row in result["required_skills"] + result["preferred_skills"]}
    assert evidence["Python"] == "verified" and evidence["Docker"] == "none"
    assert set(evidence.values()) <= {"verified", "listed", "none"}
    # Without a candidate (no profile) rows carry no evidence at all.
    assert all("evidence" not in row for row in job_trends.trends([posting("Data Analyst", SQL_JOB)])["required_skills"])
