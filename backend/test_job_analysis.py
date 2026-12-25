"""
Regression tests for the saved AI job analysis (Phase 1, Step 4).

Covers:
- the complete analysis is saved by live (and sample) discovery
- duplicate jobs never trigger a repeated AI call
- failed / empty / invalid AI answers never overwrite a saved analysis
- reanalysis (reuse when current, update when outdated or forced)
- outdated detection (resume or job description changed)
- backend restarts, moving jobs to Applications
- existing (older) databases and score-only jobs

Safety:
- Each test uses a brand-new SQLite database in a temp folder.
- OpenAI, Adzuna and Gmail are blocked (conftest.py); tests use fakes.
  Reading a job's analysis must never call the AI - the blocker would
  turn such a call into a failing test.
"""

import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import openai
import pytest

from database import database
from services import ai_service
from testing_analysis import save_old_analysis
from services.job_analysis import (
    analysis_columns,
    find_job_for_application,
    fingerprint,
)
from test_api_errors import make_exception
from test_candidate_profile import (
    version_of,
    FULL_RESUME,
    assert_no_personal_details,
    upload,
)


BACKEND_DIR = Path(__file__).resolve().parent

MODEL_SNAPSHOT = "gpt-5-2025-08-07"

ANALYSIS_FIELDS = (
    "match_score",
    "score_breakdown",
    "matching_skills",
    "missing_skills",
    "strengths",
    "gaps",
    "improvement_suggestions",
    "recommendation",
    "explanation",
    "analyzed_at",
    "analysis_model",
    "analysis_resume_hash",
    "analysis_job_hash",
)

BREAKDOWN = {
    "technical_skills": 35,
    "experience_projects": 20,
    "education": 12,
    "role_relevance": 8,
    "preferred_qualifications": 5,
}  # = 80


def ai_reply(**changes):
    reply = {
        "match_score": 99,  # wrong on purpose: must be recalculated
        "score_breakdown": dict(BREAKDOWN),
        "matching_skills": ["Python", "SQL"],
        "missing_skills": ["Kubernetes"],
        "strengths": ["Built an AI project with FastAPI"],
        "gaps": ["No cloud deployment experience"],
        "improvement_suggestions": ["Highlight the FastAPI project"],
        "recommendation": "Apply - strong Python match.",
        "explanation": "The candidate matches most required skills.",
    }
    reply.update(changes)
    return json.dumps(reply)


def fake_ai(monkeypatch, reply=None, model=MODEL_SNAPSHOT, error=None):
    """Fake OpenAI client; returns the list of prompts it received."""
    prompts = []

    def create(**kwargs):
        prompts.append(kwargs["input"])

        if error is not None:
            raise error

        response = SimpleNamespace(
            output_text=reply if reply is not None else ai_reply()
        )

        if model is not None:
            response.model = model

        return response

    monkeypatch.setattr(
        ai_service,
        "_get_client",
        lambda: SimpleNamespace(responses=SimpleNamespace(create=create)),
    )

    return prompts


def adzuna_job(**changes):
    job = {
        "title": "AI Engineering Intern",
        "company": "Example Labs",
        # Phase 3B: mentions Kubernetes, because a missing skill is only
        # kept when the posting asks for it (see ai_reply()).
        "description": "Python, SQL and FastAPI for AI tools. Kubernetes is a plus.",
        "location": "Remote",
        "job_url": "https://www.adzuna.com/details/123",
        "source": "Adzuna",
    }
    job.update(changes)
    return job


def fake_adzuna(monkeypatch, main_module, jobs):
    monkeypatch.setattr(
        main_module,
        "search_multiple_internship_categories",
        lambda results_per_category, **search: [dict(job) for job in jobs],
    )


def found_job(client, monkeypatch, main_module, **job_changes):
    """Upload the resume and save one job through live discovery (no AI); its id."""
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job(**job_changes)])
    response = client.post("/jobs/live-discover-and-save")
    assert response.status_code == 200, response.text
    return response.json()["saved_jobs"][0]["id"]


def discover_one(client, monkeypatch, main_module, reply=None, **job_changes):
    """
    Upload the resume, save one job through live discovery (no AI since
    Phase 3E) and give it the analysis the retired one-step AI analysis
    would have saved (Phase 3G.1: written directly, testing_analysis.py -
    databases from earlier versions hold such analyses).
    """
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job(**job_changes)])
    prompts = fake_ai(monkeypatch)

    response = client.post("/jobs/live-discover-and-save")

    assert response.status_code == 200, response.text
    assert response.json()["saved_count"] == 1
    assert prompts == []
    job_id = response.json()["saved_jobs"][0]["id"]

    save_old_analysis(main_module, job_id, reply or ai_reply(), model=MODEL_SNAPSHOT)
    assert prompts == []

    return job_id


def raw_row(job_id):
    """Every stored column of a discovered job, exactly as stored."""
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute(
            "SELECT * FROM discovered_jobs WHERE id = ?", (job_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def saved_resume_text():
    return database.get_resume_profile_from_db()["resume_text"]


def add_score_only_job(**changes):
    """A job as older versions saved it: a match score, no analysis."""
    values = {
        "title": "Data Intern",
        "company": "Old Co",
        # Phase 3B: enough text to be analyzed ("SQL and dashboards" alone
        # is now "not enough information").
        "description": "Build SQL queries and dashboards for the sales group and document weekly reporting steps.",
        "location": "Remote",
        "job_url": "https://www.adzuna.com/details/old",
        "source": "Adzuna",
        "match_score": 60,
        "status": "Review",
    }
    values.update(changes)
    return database.save_discovered_job_to_db(**values)


# ---------------------------------------------------------
# What counts as a usable AI analysis
# ---------------------------------------------------------

def test_complete_answer_gives_every_field(monkeypatch):
    fake_ai(monkeypatch)

    result = ai_service.analyze_resume_and_job("Python resume", "Python")

    assert result["analysis_failed"] is False
    assert result["match_score"] == 80  # from the breakdown, not 99
    assert result["score_breakdown"] == BREAKDOWN
    assert result["improvement_suggestions"] == [
        "Highlight the FastAPI project"
    ]
    assert result["explanation"].startswith("The candidate")
    assert result["analysis_model"] == MODEL_SNAPSHOT


def test_model_name_falls_back_to_the_requested_model(monkeypatch):
    fake_ai(monkeypatch, model=None)

    result = ai_service.analyze_resume_and_job("resume", "job")

    assert result["analysis_model"] == ai_service.AI_MODEL


@pytest.mark.parametrize("reply", [
    "not json",
    "[1, 2, 3]",
    ai_reply(score_breakdown=None),
    ai_reply(score_breakdown={"technical_skills": 30}),
    ai_reply(score_breakdown={**BREAKDOWN, "education": "12"}),
    ai_reply(score_breakdown={**BREAKDOWN, "education": True}),
    ai_reply(score_breakdown={**BREAKDOWN, "education": None}),
    ai_reply(
        matching_skills=[], missing_skills=[], strengths=[], gaps=[],
        improvement_suggestions=[], recommendation="", explanation="",
    ),
    json.dumps({}),
])
def test_unusable_answers_are_marked_failed(monkeypatch, reply):
    fake_ai(monkeypatch, reply=reply)

    result = ai_service.analyze_resume_and_job("resume", "job")

    assert result["analysis_failed"] is True


# Phase 3B: impossible values are rejected, never clamped. (Until Phase
# 3B, 55 of 40 became full marks and -3 became 0.)
@pytest.mark.parametrize("parts", [
    {"technical_skills": 55},
    {"experience_projects": -3},
    {"education": 15.4},
    {"role_relevance": -0.1},
])
def test_parts_outside_their_range_are_rejected_not_clamped(monkeypatch, parts):
    fake_ai(monkeypatch, reply=ai_reply(score_breakdown={**BREAKDOWN, **parts}))

    result = ai_service.analyze_resume_and_job("resume", "job")

    assert result["analysis_failed"] is True
    assert result["match_score"] is None


def test_decimal_parts_inside_their_range_are_rounded(monkeypatch):
    fake_ai(monkeypatch, reply=ai_reply(score_breakdown={
        "technical_skills": 40,
        "experience_projects": 0,
        "education": 12.5,
        "role_relevance": 9.4,
        "preferred_qualifications": 10,
    }))

    result = ai_service.analyze_resume_and_job("resume", "job")

    assert result["score_breakdown"] == {
        "technical_skills": 40,
        "experience_projects": 0,
        "education": 13,
        "role_relevance": 9,
        "preferred_qualifications": 10,
    }
    assert result["match_score"] == 72


def test_blank_list_items_are_dropped_and_text_is_trimmed(monkeypatch):
    fake_ai(monkeypatch, reply=ai_reply(matching_skills=["Python", "", "   ", "  SQL  "]))

    result = ai_service.analyze_resume_and_job("resume", "job")

    assert result["matching_skills"] == ["Python", "SQL"]


# Phase 3B: wrong types are rejected. (Until Phase 3B, None and 5 inside a
# list were dropped and a text "strengths" became [].)
@pytest.mark.parametrize("changes", [
    {"matching_skills": ["Python", None]},
    {"matching_skills": ["Python", 5]},
    {"strengths": "not a list"},
    {"missing_skills": {"skill": "Docker"}},
    {"explanation": ["not", "text"]},
    {"recommendation": 7},
])
def test_wrong_field_types_are_rejected(monkeypatch, changes):
    fake_ai(monkeypatch, reply=ai_reply(**changes))

    assert ai_service.analyze_resume_and_job("resume", "job")["analysis_failed"] is True


def test_failed_analysis_can_never_be_turned_into_database_values():
    with pytest.raises(ValueError):
        analysis_columns(ai_service.failed_analysis(), "resume", "job")

    with pytest.raises(ValueError):
        analysis_columns({"error": "x"}, "resume", "job")


def test_fingerprint_ignores_whitespace_only_changes():
    assert fingerprint("Python  and\nSQL ") == fingerprint("Python and SQL")
    assert fingerprint("Python and SQL") != fingerprint("Python and Java")
    assert len(fingerprint("x")) == 64


# ---------------------------------------------------------
# Live discovery saves the complete analysis
# ---------------------------------------------------------

def test_live_discovery_saves_the_job_without_any_ai_request(
    client, monkeypatch, main_module
):
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    prompts = fake_ai(monkeypatch)

    response = client.post("/jobs/live-discover-and-save").json()

    assert prompts == [] and response["ai_requests"] == 0
    row = raw_row(response["saved_jobs"][0]["id"])
    assert row["status"] == "Discovered"
    for field in ANALYSIS_FIELDS:
        assert row[field] is None, field
    saved = response["saved_jobs"][0]
    assert saved["analysis_status"] == "none"
    assert saved["local_match"]["label"] in ("strong", "good", "review", "preference_conflict", "limited", "insufficient")


def test_a_saved_analysis_keeps_every_field(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    row = raw_row(job_id)

    assert row["match_score"] == 80
    assert json.loads(row["score_breakdown"]) == BREAKDOWN
    assert json.loads(row["matching_skills"]) == ["Python", "SQL"]
    assert json.loads(row["missing_skills"]) == ["Kubernetes"]
    assert json.loads(row["strengths"]) == ["Built an AI project with FastAPI"]
    assert json.loads(row["gaps"]) == ["No cloud deployment experience"]
    assert json.loads(row["improvement_suggestions"]) == [
        "Highlight the FastAPI project"
    ]
    assert row["recommendation"] == "Apply - strong Python match."
    assert row["explanation"].startswith("The candidate")
    assert row["analysis_model"] == MODEL_SNAPSHOT
    assert datetime.fromisoformat(row["analyzed_at"]).tzinfo is not None
    assert row["analysis_resume_hash"] == fingerprint(saved_resume_text())
    assert row["analysis_job_hash"] == fingerprint(row["description"])
    assert row["status"] == "Discovered"


def test_saved_analysis_is_returned_complete_and_current(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    assert job["analysis_status"] == "complete"
    assert job["analysis_outdated"] is False
    assert job["outdated_reasons"] == []
    assert job["explanation"].startswith("The candidate")
    # The fingerprints stay on the server.
    assert "analysis_resume_hash" not in job
    assert "analysis_job_hash" not in job

    # The list shows the same saved job. Only the details carry the
    # posting's extracted requirements (Phase 3C, read-only), so a list
    # stays light; every other field must be identical.
    listed = client.get("/discovered-jobs").json()["jobs"]
    assert "requirements" in job
    # Phase 3F: the details also link to an application saved from the job.
    # Phase 4B: both carry "duplicates" (the list the short facts, the
    # details also the sources); the short facts must agree.
    # Phase 4C: both carry the same "freshness" and "opportunity_freshness";
    # only the details carry "salary" (every source's statements).
    details_only = ("requirements", "local_match", "application", "duplicates", "salary", "source_freshness")
    assert [{k: v for k, v in item.items() if k not in ("local_match", "duplicates")} for item in listed] == [
        {key: value for key, value in job.items() if key not in details_only}]
    assert listed[0]["duplicates"].items() <= job["duplicates"].items()
    # Phase 3E: the local match agrees; only the details explain it in full.
    for key in ("label", "coverage", "career", "preference_summary", "rank"):
        assert listed[0]["local_match"][key] == job["local_match"][key], key
    assert "requirements" in job["local_match"] and "requirements" not in listed[0]["local_match"]


def test_discovery_response_matches_what_was_saved(
    client, monkeypatch, main_module
):
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    fake_ai(monkeypatch)

    saved = client.post("/jobs/live-discover-and-save").json()["saved_jobs"][0]
    shown = client.get(f"/discovered-jobs/{saved['id']}").json()["job"]

    # Phase 4B: the details also list the job's sources ("duplicates").
    # Phase 4C: and its freshness and per-source salary (Discover only).
    assert {k: v for k, v in saved.items() if k != "local_match"} == \
        {k: v for k, v in shown.items() if k not in ("local_match", "application", "duplicates", "freshness",
                                                       "opportunity_freshness", "salary", "source_freshness")}
    assert shown["duplicates"]["sources"] == 1
    assert shown["application"] is None  # nothing saved to Applications yet
    assert saved["local_match"]["label"] == shown["local_match"]["label"]


def test_review_status_jobs_also_keep_their_analysis(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module, reply=ai_reply(score_breakdown={
        **BREAKDOWN, "technical_skills": 15,
    }))  # 60 -> "Review"

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    assert job["status"] == "Review"
    assert job["analysis_status"] == "complete"
    assert job["strengths"]


def test_sample_discovery_saves_every_new_job_without_ai(client, monkeypatch):
    upload(client, FULL_RESUME)
    prompts = fake_ai(monkeypatch)

    response = client.post("/jobs/discover-and-save").json()

    assert prompts == [] and response["ai_requests"] == 0
    assert response["saved_count"] == 3 and response["skipped_count"] == 0

    for job in response["saved_jobs"]:
        assert job["analysis_status"] == "none"
        assert job["match_score"] is None
        # Phase 4D.2 (changed assertion): was "3g.3". The matching rules version moved to 4d2.1 because the
        # facts matching reads (whose level, whose years) changed; weights and formulas did not.
        # Phase 4D.2.1 (changed assertion): was "4d2.1"; 4d21.1 meets a degree-or-experience alternative through either path.
        # Phase 4D.2.2 (changed assertion): was "4d21.1"; matching rules 4d21.2 (one explanation for a
        # degree-or-experience requirement, the completed-degree rule M1, unresolved statements need confirmation).
        # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
        # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
        # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
        # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
        assert job["local_match"]["rules_version"] == "4d21.6"


# ---------------------------------------------------------
# Duplicate jobs: no repeated AI calls
# ---------------------------------------------------------

def test_duplicate_live_job_makes_no_ai_call_and_keeps_analysis(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    before = raw_row(job_id)
    prompts = fake_ai(monkeypatch, reply=ai_reply(explanation="NEW"))

    response = client.post("/jobs/live-discover-and-save").json()

    assert prompts == []
    assert response["saved_count"] == 0
    assert response["skipped_jobs"][0]["reason"] == "Job already discovered"
    assert response["skipped_jobs"][0]["id"] == job_id
    assert raw_row(job_id) == before


def test_duplicate_with_new_description_flags_analysis_as_outdated(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    before = raw_row(job_id)
    fake_adzuna(monkeypatch, main_module, [adzuna_job(
        description="Now also requires Kubernetes and Go.",
    )])
    prompts = fake_ai(monkeypatch)

    response = client.post("/jobs/live-discover-and-save").json()

    assert prompts == []  # no automatic, paid re-analysis
    assert "description changed" in response["skipped_jobs"][0]["reason"]

    after = raw_row(job_id)
    assert after["description"] == "Now also requires Kubernetes and Go."
    for field in ANALYSIS_FIELDS:
        assert after[field] == before[field]

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
    assert job["analysis_outdated"] is True
    assert job["outdated_reasons"] == ["job_description_changed"]


def test_duplicate_with_empty_description_keeps_the_saved_text(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    before = raw_row(job_id)
    fake_adzuna(monkeypatch, main_module, [adzuna_job(description="  ")])

    client.post("/jobs/live-discover-and-save")

    assert raw_row(job_id) == before


def test_duplicate_sample_job_makes_no_ai_call(client, monkeypatch):
    upload(client, FULL_RESUME)
    fake_ai(monkeypatch)
    client.post("/jobs/discover-and-save")
    prompts = fake_ai(monkeypatch)

    response = client.post("/jobs/discover-and-save").json()

    assert prompts == []
    assert response["saved_count"] == 0
    assert all(
        job["reason"] == "Job already discovered"
        for job in response["skipped_jobs"]
    )


def test_manual_duplicate_is_still_409(client):
    body = {
        "title": "Intern", "company": "Co", "description": "Python",
        "location": "Remote",
    }

    assert client.post("/discovered-jobs", json=body).status_code == 200
    assert client.post("/discovered-jobs", json=body).status_code == 409


# ---------------------------------------------------------
# Discovery never depends on the AI
# ---------------------------------------------------------

def test_live_discovery_never_depends_on_the_ai(
    client, monkeypatch, main_module
):
    # Phase 3E: an AI that would fail (or no AI at all) changes nothing:
    # discovery does not call it.
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    prompts = fake_ai(monkeypatch, reply="not json")

    response = client.post("/jobs/live-discover-and-save").json()

    assert prompts == []
    assert response["saved_count"] == 1 and response["skipped_count"] == 0
    assert len(database.get_discovered_jobs_from_db()) == 1


# ---------------------------------------------------------
# Phase 3G.1: the one-step AI analysis is retired; saved ones stay
# ---------------------------------------------------------

@pytest.mark.parametrize("path", ["/discovered-jobs/{id}/reanalyze?confirm=true",
                                  "/discovered-jobs/{id}/reanalyze?force=true&confirm=true",
                                  "/discovered-jobs/999/reanalyze?confirm=true"])
def test_the_retired_reanalysis_sends_nothing_and_changes_nothing(client, monkeypatch, main_module, path):
    """
    Replaces the Phase 3B-3G reanalysis tests (reuse, forced, failed and
    unavailable AI answers): the endpoint no longer reads the job or calls
    the AI at all, so a saved analysis can never be overwritten by it.
    """
    job_id = discover_one(client, monkeypatch, main_module)
    before = raw_row(job_id)
    prompts = fake_ai(monkeypatch, reply=ai_reply(explanation="NEW"))

    response = client.post(path.replace("{id}", str(job_id)))

    assert response.status_code == 410
    error = response.json()["error"]
    assert error["code"] == "endpoint_retired"
    assert "career insights" in error["message"] and "Nothing was sent" in error["message"]
    assert prompts == []
    assert raw_row(job_id) == before
    assert client.get(f"/discovered-jobs/{job_id}").json()["job"]["analysis_status"] == "complete"


def test_a_score_only_job_stays_as_it_was(client, monkeypatch):
    upload(client, FULL_RESUME)
    job_id = add_score_only_job()
    before = raw_row(job_id)
    prompts = fake_ai(monkeypatch)

    assert client.post(f"/discovered-jobs/{job_id}/reanalyze?confirm=true").status_code == 410

    assert prompts == [] and raw_row(job_id) == before
    assert client.get(f"/discovered-jobs/{job_id}").json()["job"]["analysis_status"] == "score_only"


def test_resume_change_marks_a_saved_analysis_outdated(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)

    response = upload(client, FULL_RESUME + ["Projects: Built a Docker deployment"])

    # A re-upload waits for review; the new resume text is used once
    # the user applies it (even without accepting field changes).
    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
    assert job["analysis_outdated"] is False

    client.post(
        f"/profile/resume-import/{response.json()['import_id']}/apply?expected_version={version_of(client)}",
        json={"accept_fields": [], "accept_skills": []},
    )

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
    assert job["analysis_outdated"] is True
    assert job["outdated_reasons"] == ["resume_changed"]


def test_uploading_the_same_resume_again_is_not_a_change(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)

    upload(client, FULL_RESUME)

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
    assert job["analysis_outdated"] is False


def test_get_unknown_job_is_404(client):
    response = client.get("/discovered-jobs/999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "discovered_job_not_found"


# ---------------------------------------------------------
# Moving jobs to Applications
# ---------------------------------------------------------

def test_analysis_stays_available_after_moving_to_applications(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    discovered = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    moved = client.post(f"/discovered-jobs/{job_id}/apply").json()
    application_id = moved["application_id"]

    applications = client.get("/applications").json()["applications"]
    assert applications[0]["discovered_job_id"] == job_id
    assert applications[0]["analysis_job_id"] == job_id

    analysis = client.get(f"/applications/{application_id}/analysis").json()

    assert analysis["discovered_job_id"] == job_id
    # Phase 4B: "duplicates" (the job's sources) is shown in Discover only.
    # Phase 4C: so are its freshness and per-source salary.
    assert {
        key: value for key, value in analysis["job"].items()
        if key not in ("status", "application")
    } == {
        key: value for key, value in discovered.items()
        if key not in ("status", "application", "duplicates", "freshness", "opportunity_freshness", "salary",
                       "source_freshness")
    }
    # Phase 3F: read before saving there was no application; now there is.
    assert discovered["application"] is None
    assert analysis["job"]["application"]["id"] == application_id
    # Moving saves the job; it is not marked as applied (Step 5).
    assert analysis["job"]["status"] == "Saved"


def test_application_shows_the_latest_analysis(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    application_id = client.post(
        f"/discovered-jobs/{job_id}/apply"
    ).json()["application_id"]
    # An analysis saved later (by an earlier version) is the one shown.
    save_old_analysis(main_module, job_id, ai_reply(explanation="Fresh view."))

    analysis = client.get(f"/applications/{application_id}/analysis").json()
    assert analysis["job"]["explanation"] == "Fresh view."


def test_manual_application_has_no_analysis(client):
    application_id = database.save_application_to_db(
        title="AI Engineering Intern",
        company="Example Labs",
        description="Python",
        status="Applied",
    )

    applications = client.get("/applications").json()["applications"]
    assert applications[0]["analysis_job_id"] is None

    response = client.get(f"/applications/{application_id}/analysis")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "analysis_not_found"


def test_analysis_of_unknown_application_is_404(client):
    response = client.get("/applications/999/analysis")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "application_not_found"


def test_older_moved_application_is_matched_without_guessing():
    moved = {
        "id": 1, "title": "Intern", "company": "Co", "location": "Remote",
        "job_url": "https://x/1", "status": "Applied",
    }
    application = {
        "title": "Intern", "company": "Co", "location": "Remote",
        "job_url": "https://x/1", "discovered_job_id": None,
    }

    # One moved job with the same URL -> linked.
    assert find_job_for_application(application, [moved]) == moved

    # Same job, but never moved to Applications -> not linked.
    assert find_job_for_application(
        application, [{**moved, "status": "Discovered"}]
    ) is None

    # Two moved jobs with that URL -> ambiguous, not linked.
    assert find_job_for_application(
        application, [moved, {**moved, "id": 2}]
    ) is None

    # No URL: same title + company + location.
    assert find_job_for_application(
        {**application, "job_url": None}, [{**moved, "job_url": None}]
    )["id"] == 1

    # A stored link always wins.
    assert find_job_for_application(
        {**application, "discovered_job_id": 2},
        [moved, {**moved, "id": 2, "status": "Discovered"}],
    )["id"] == 2


# ---------------------------------------------------------
# Backend restart
# ---------------------------------------------------------

def test_analysis_survives_a_real_backend_restart(
    client, monkeypatch, main_module, tmp_path
):
    job_id = discover_one(client, monkeypatch, main_module)
    application_id = client.post(
        f"/discovered-jobs/{job_id}/apply"
    ).json()["application_id"]
    expected = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    script = f"""
import json
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)
print(json.dumps({{
    "job": client.get("/discovered-jobs/{job_id}").json(),
    "application": client.get(
        "/applications/{application_id}/analysis"
    ).json(),
}}))
"""
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("OPENAI", "ADZUNA"))
    }
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr[-2000:]
    data = json.loads(result.stdout.strip().splitlines()[-1])

    assert data["job"]["job"] == expected
    # Phase 4B: "duplicates" (the job's sources) is shown in Discover only.
    assert data["application"]["job"] == {k: v for k, v in expected.items()
                                          if k not in ("duplicates", "freshness", "opportunity_freshness", "salary",
                                                       "source_freshness")}
    assert data["job"]["job"]["duplicates"]["application_in_opportunity"]["id"] == application_id
    assert data["job"]["job"]["analysis_outdated"] is False


# ---------------------------------------------------------
# Existing databases and older jobs
# ---------------------------------------------------------

def make_old_job_tables():
    """discovered_jobs + applications as the first versions made them."""
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.executescript("""
        CREATE TABLE discovered_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT,
            job_url TEXT,
            source TEXT,
            match_score INTEGER,
            status TEXT NOT NULL DEFAULT 'Discovered'
        );
        CREATE TABLE applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL
        );
        INSERT INTO discovered_jobs
            (title, company, description, location, job_url, source,
             match_score, status)
        VALUES
            ('Data Intern', 'Old Co', 'SQL', 'Remote', 'https://x/1',
             'Adzuna', 62, 'Review'),
            ('ML Intern', 'Old Co', 'Python', 'NYC', NULL,
             'Sample Jobs', NULL, 'Discovered');
        INSERT INTO applications (title, company, description, status)
        VALUES ('Data Intern', 'Old Co', 'SQL', 'Applied');
    """)
    connection.commit()
    connection.close()


def all_rows(table):
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    try:
        return [
            dict(row) for row in
            connection.execute(f"SELECT * FROM {table} ORDER BY id")
        ]
    finally:
        connection.close()


def test_migration_keeps_every_existing_row(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    make_old_job_tables()
    jobs_before = all_rows("discovered_jobs")
    applications_before = all_rows("applications")

    for _ in range(2):  # running the migration twice is harmless
        database.create_discovered_jobs_table()
        database.create_database()

    jobs_after = all_rows("discovered_jobs")
    applications_after = all_rows("applications")

    for before, after in zip(jobs_before, jobs_after):
        for column, value in before.items():
            assert after[column] == value

        for column in ANALYSIS_FIELDS:
            if column != "match_score":
                assert after[column] is None

    assert applications_after[0]["discovered_job_id"] is None
    for column, value in applications_before[0].items():
        assert applications_after[0][column] == value


def test_score_only_jobs_are_shown_honestly(
    client, tmp_path, monkeypatch
):
    """No analysis is invented and no AI call is made for old jobs."""
    make_old_job_tables_in_client_db()

    jobs = {
        job["title"]: job
        for job in client.get("/discovered-jobs").json()["jobs"]
    }

    score_only = jobs["Data Intern"]
    assert score_only["analysis_status"] == "score_only"
    assert score_only["match_score"] == 62
    assert score_only["score_breakdown"] == {}
    assert score_only["matching_skills"] == []
    assert score_only["improvement_suggestions"] == []
    assert score_only["recommendation"] is None
    assert score_only["explanation"] is None
    assert score_only["analyzed_at"] is None
    # Phase 3B: until then this was None (unknown). A score saved before
    # analysis versions existed is known to come from earlier matching
    # rules, so it is shown as outdated - kept, never recalculated.
    assert score_only["analysis_outdated"] is True
    assert score_only["outdated_reasons"] == ["analysis_rules_changed"]
    assert score_only["analysis_state"] == "outdated"
    assert score_only["match_label"] == "Moderate match"

    assert jobs["ML Intern"]["analysis_status"] == "none"
    assert jobs["ML Intern"]["analysis_state"] == "not_analyzed"
    assert jobs["ML Intern"]["match_label"] is None


def make_old_job_tables_in_client_db():
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.executescript("""
        INSERT INTO discovered_jobs
            (title, company, description, location, job_url, source,
             match_score, status)
        VALUES
            ('Data Intern', 'Old Co', 'SQL', 'Remote', 'https://x/1',
             'Adzuna', 62, 'Review'),
            ('ML Intern', 'Old Co', 'Python', 'NYC', NULL,
             'Sample Jobs', NULL, 'Discovered');
    """)
    connection.commit()
    connection.close()


def test_analysis_saved_before_dates_were_tracked_has_unknown_age(
    client
):
    upload(client, FULL_RESUME)
    job_id = database.save_discovered_job_to_db(
        title="Backend Intern", company="Co", description="Python",
        match_score=75, status="Discovered",
        score_breakdown=BREAKDOWN, matching_skills=["Python"],
        missing_skills=[], strengths=["Python"], gaps=[],
        recommendation="Apply",
    )

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    assert job["analysis_status"] == "complete"
    # Phase 3B: until then None (unknown age). With no fingerprints the
    # resume/profile/job comparison is still unknown, but the analysis
    # is known to come from earlier matching rules (no version stored).
    assert job["analysis_outdated"] is True
    assert job["outdated_reasons"] == ["analysis_rules_changed"]
    assert job["improvement_suggestions"] == []
    assert job["explanation"] is None


def test_damaged_analysis_data_does_not_break_the_page(client):
    job_id = add_score_only_job()
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute(
        "UPDATE discovered_jobs SET score_breakdown = '[1,2]', "
        "matching_skills = 'oops', improvement_suggestions = '{}' "
        "WHERE id = ?", (job_id,),
    )
    connection.commit()
    connection.close()

    response = client.get(f"/discovered-jobs/{job_id}")

    assert response.status_code == 200
    job = response.json()["job"]
    assert job["score_breakdown"] == {}
    assert job["matching_skills"] == []
    assert job["improvement_suggestions"] == []
    assert job["analysis_status"] == "score_only"


def test_without_a_resume_outdated_state_is_unknown(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)
    connection = sqlite3.connect(database.DATABASE_NAME)
    connection.execute("DELETE FROM resume_profiles")
    connection.commit()
    connection.close()

    job = client.get(f"/discovered-jobs/{job_id}").json()["job"]

    assert job["analysis_status"] == "complete"
    assert job["analysis_outdated"] is None


# ---------------------------------------------------------
# Privacy
# ---------------------------------------------------------

def test_saved_job_rows_contain_no_personal_details(
    client, monkeypatch, main_module
):
    job_id = discover_one(client, monkeypatch, main_module)

    row = raw_row(job_id)
    stored = json.dumps(row)

    assert_no_personal_details(stored)
    assert "Example Corp" not in stored  # no resume text copied
    assert len(row["analysis_resume_hash"]) == 64


def test_the_retired_analysis_prompt_stays_redacted(client, monkeypatch, main_module):
    """
    The one-step analysis prompt is no longer sent by any endpoint (Phase
    3G.1); the function is kept for the frozen Phase 3A evaluation, so its
    redaction is still checked - with the candidate text the app prepares.
    """
    upload(client, FULL_RESUME)
    fake_adzuna(monkeypatch, main_module, [adzuna_job()])
    prompts = fake_ai(monkeypatch)

    job_id = client.post(
        "/jobs/live-discover-and-save"
    ).json()["saved_jobs"][0]["id"]
    assert prompts == []  # discovery itself never asks the AI (Phase 3E)
    profile = main_module.load_candidate_profile()
    ai_service.analyze_resume_and_job(main_module.resume_text_for_ai(profile), adzuna_job()["description"])

    assert len(prompts) == 1

    for prompt in prompts:
        assert_no_personal_details(prompt)
        assert "Python" in prompt
