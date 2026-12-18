"""
Phase 3F flexible and strict preferences through the API (Decision 2):
existing profiles stay flexible, strict filters need an explicit choice,
filtered jobs are kept and can be reached, and older pages that do not
send the modes change nothing. Synthetic data only; the AI is never used.
"""

from database import database
from test_candidate_profile import upload, version_of
from test_phase3e_api import RESUME, job_preferences, listed, no_ai, put_section, save_job  # noqa: F401


def onsite_and_remote():
    save_job(title="Software Engineering Intern", location="Towson, MD", company="Alpha Co",
             description="Requirements:\n- Python\n- PostgreSQL\nThis is an on-site role in Towson, Maryland.")
    save_job(title="Software Engineering Intern", location="Remote", company="Beta Co")


def test_an_existing_profile_is_flexible_and_an_older_page_changes_nothing(client):
    assert upload(client, RESUME).status_code == 200
    profile = client.get("/profile").json()
    assert profile["preference_modes"]["work_arrangements"] == "prefer"
    assert profile["preference_modes"]["excluded_keywords"] == "exclude"
    # A page that does not know about modes (no "preference_modes" key).
    assert put_section(client, "job_preferences", job_preferences(work_arrangements=["Remote"])).status_code == 200
    assert client.get("/profile").json()["preference_modes"]["work_arrangements"] == "prefer"


def test_unknown_mode_values_are_refused(client):
    assert upload(client, RESUME).status_code == 200
    body = job_preferences(work_arrangements=["Remote"], preference_modes={"work_arrangements": "always"})
    assert put_section(client, "job_preferences", body).status_code == 422
    assert client.get("/profile").json()["preference_modes"]["work_arrangements"] == "prefer"


def test_a_strict_choice_filters_jobs_out_of_the_main_list_without_deleting_them(client):
    assert upload(client, RESUME).status_code == 200
    onsite_and_remote()
    flexible = put_section(client, "job_preferences", job_preferences(work_arrangements=["Remote"]))
    assert flexible.status_code == 200
    dashboard = client.get("/dashboard").json()
    assert [job["company"] for job in dashboard["top_discovered_jobs"]] == ["Beta Co", "Alpha Co"]
    assert dashboard["local_match_counts"]["filtered"] == 0

    strict = job_preferences(work_arrangements=["Remote"], preference_modes={
        "work_arrangements": "only", "employment_types": "prefer", "preferred_locations": "prefer",
        "excluded_keywords": "exclude"})
    assert put_section(client, "job_preferences", strict).status_code == 200
    assert client.get("/profile").json()["preference_modes"]["work_arrangements"] == "only"
    dashboard = client.get("/dashboard").json()
    assert [job["company"] for job in dashboard["top_discovered_jobs"]] == ["Beta Co"]
    assert dashboard["local_match_counts"]["filtered"] == 1
    jobs = listed(client)
    assert len(jobs) == 2 and len(database.get_discovered_jobs_from_db()) == 2  # never deleted
    alpha = next(job for job in jobs.values() if job["company"] == "Alpha Co")["local_match"]
    assert alpha["filtered"] and alpha["filtered_by"] == ["work_arrangements"]
    assert alpha["rank"] == 2  # still listed, after the main list

    # Turning the filter off (the reset) brings it back.
    reset = job_preferences(work_arrangements=["Remote"], preference_modes={
        "work_arrangements": "prefer", "employment_types": "prefer", "preferred_locations": "prefer",
        "excluded_keywords": "exclude"})
    assert put_section(client, "job_preferences", reset).status_code == 200
    assert client.get("/dashboard").json()["local_match_counts"]["filtered"] == 0


def test_a_mode_change_needs_the_current_profile_version(client):
    assert upload(client, RESUME).status_code == 200
    stale = version_of(client)
    assert put_section(client, "job_preferences", job_preferences(work_arrangements=["Remote"])).status_code == 200
    body = job_preferences(work_arrangements=["Remote"], preference_modes={"work_arrangements": "only"})
    response = client.put(f"/profile/sections/job_preferences?expected_version={stale}", json=body)
    assert response.status_code == 409
    assert client.get("/profile").json()["preference_modes"]["work_arrangements"] == "prefer"


def test_job_details_carry_the_free_explanation_and_the_list_does_not(client, no_ai):
    assert upload(client, RESUME).status_code == 200
    onsite_and_remote()
    jobs = listed(client)
    assert all("explanation" not in job["local_match"] for job in jobs.values())
    job_id = next(iter(jobs))
    match = client.get(f"/discovered-jobs/{job_id}").json()["job"]["local_match"]
    assert match["explanation"]["summary"] and match["guidance"]["skill_gaps"]
    assert match["explanation"]["counts"]["required_groups"] == 2
    assert no_ai == []  # never the AI


def test_job_details_link_to_an_application_and_mark_practised_topics_without_changing_anything(client, no_ai):
    assert upload(client, RESUME).status_code == 200
    onsite_and_remote()
    job_id = next(job["id"] for job in listed(client).values() if job["company"] == "Beta Co")
    assert client.get(f"/discovered-jobs/{job_id}").json()["job"]["application"] is None
    response = client.post(f"/discovered-jobs/{job_id}/apply")
    assert response.status_code in (200, 201), response.text
    application_id = response.json()["application_id"]
    before = client.get("/applications").json()
    detail = client.get(f"/discovered-jobs/{job_id}").json()["job"]
    assert detail["application"] == {"id": application_id, "status": "Saved", "interview_rounds": 0, "practice_questions": 0}
    assert all(topic.get("covered") is False for topic in detail["local_match"]["guidance"]["interview"]["topics"])
    assert client.get("/applications").json() == before  # reading created nothing
