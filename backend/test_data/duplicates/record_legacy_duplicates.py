"""
Phase 4B: records how duplicates were handled before Phase 4B, so the new
duplicate system can be checked against it case by case. It was run once
on commit 4ed9540 (Phase 4A) and its output committed as
legacy_duplicates.json; test_phase4b_legacy.py replays every case on the
current code and requires either the recorded outcome or an intentional
change listed in that test.

    cd backend && JOB_AGENT_TESTING=1 venv/bin/python -m test_data.duplicates.record_legacy_duplicates

Covers every place that identified, compared, skipped or counted
duplicates in Phase 4A:
  - orchestrator: duplicates removed within one discovery run
    (normalized link, title/company/location, provider job id);
  - Find & Save: a posting found again (find_discovered_job,
    find_discovered_job_by_url), through the real endpoint with a
    scripted Adzuna answer;
  - manual save (POST /discovered-jobs, discovered_job_exists) and the
    sample jobs (POST /jobs/discover-and-save);
  - Applications: find_application_for_job;
  - career trends: distinct_postings (reposts counted once);
  - matching: job_fingerprint ignores the provider record.

Safety: a new temporary folder, JOB_AGENT_TESTING=1 (the database module
then refuses the real database), backend/.env never read (load_dotenv is
replaced before any import), requests.get replaced by a scripted replay:
no request leaves the machine. Synthetic data only.
"""

import json
import os
import sys
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

HERE = Path(__file__).resolve().parent
OUT = HERE / "legacy_duplicates.json"


def _safe_environment():
    os.environ["JOB_AGENT_TESTING"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *args, **kwargs: False
    for key in list(os.environ):
        if key.startswith(("OPENAI", "ADZUNA")):
            del os.environ[key]


# ---------------------------------------------------------------------------
# Cases (inputs). Every company, link and person is invented.
# ---------------------------------------------------------------------------

def _job(job_id, title="Software Engineering Intern", company="Example Technologies", location="Baltimore, MD",
         url=None, description=None):
    return {
        "id": job_id, "title": title, "company": company, "location": location,
        "url": url if url is not None else f"https://jobs.example.com/postings/{job_id}",
        "description": description or ("Build Python services and REST APIs with the platform team. "
                                       "Write tests, review code and use SQL and Git every day."),
        "posted": "2026-12-02T08:00:00Z",
    }


# Each case: providers (id -> jobs, in order). Run with the Find & Save shape
# (dedupe on, postings without a link not kept).
ORCHESTRATOR_CASES = {
    "same_provider_same_id_two_links": {"a": [_job("1"), _job("1", url="https://jobs.example.com/postings/1-copy")]},
    "same_provider_tracking_parameters": {"a": [_job("1", url="https://jobs.example.com/p/77?utm_source=x"),
                                                _job("2", url="https://jobs.example.com/p/77?utm_source=y")]},
    "same_provider_same_title_company_location_other_id": {"a": [_job("1"), _job("2")]},
    "two_providers_same_posting_other_links": {"a": [_job("1")], "b": [_job("b-9", url="https://board-b.example.net/j/9")]},
    "two_providers_same_link": {"a": [_job("1", url="https://careers.example.org/jobs/4411")],
                                "b": [_job("x7", url="https://careers.example.org/jobs/4411")]},
    "link_path_case_differs": {"a": [_job("1", title="Data Analyst", url="https://ats.example.com/Job/AbC"),
                                     _job("2", title="Data Engineer", url="https://ats.example.com/job/abc")]},
    "link_query_identifies_job": {"a": [_job("1", title="Data Analyst", url="https://ats.example.com/view?jobId=101"),
                                        _job("2", title="Cloud Engineer", url="https://ats.example.com/view?jobId=202")]},
    "link_fragment_identifies_job": {"a": [_job("1", title="Data Analyst", url="https://ats.example.com/#/job/101"),
                                           _job("2", title="Cloud Engineer", url="https://ats.example.com/#/job/202")]},
    "generic_careers_page": {"a": [_job("1", title="Data Analyst", url="https://www.example-retail.com/careers"),
                                   _job("2", title="Store Manager", url="https://www.example-retail.com/careers")]},
    "case_and_space_variants": {"a": [_job("1"), _job("2", title="software  engineering INTERN ",
                                                       company=" example technologies", location="baltimore, md")]},
    "legal_suffix_variant": {"a": [_job("1", company="Example Technologies Inc."),
                                   _job("2", company="Example Technologies, Inc")]},
    "unicode_variant": {"a": [_job("1", company="Café Analytics"), _job("2", company="Cafe Analytics")]},
    "abbreviation_variant": {"a": [_job("1", title="Sr. Data Analyst"), _job("2", title="Senior Data Analyst")]},
    "senior_vs_junior": {"a": [_job("1", title="Senior Data Analyst"), _job("2", title="Junior Data Analyst")]},
    "seasons_differ": {"a": [_job("1", title="Software Engineering Intern - Summer 2027"),
                             _job("2", title="Software Engineering Intern - Fall 2027")]},
    "posting_without_link": {"a": [_job("1", url=""), _job("2", title="Cloud Engineer")]},
}

# Find & Save through the endpoint: run 1 saves, run 2 returns the given
# Adzuna-shaped results (one search each).
def _adzuna(job_id, title="Backend Engineer Intern", company="Example Health", location="Baltimore, Maryland",
            url=None, description=None):
    return {
        "id": job_id, "title": title, "company": {"display_name": company},
        "location": {"display_name": location, "area": ["US", "Maryland"]},
        "description": description or ("Build Python services, write tests and review code with the backend "
                                       "group. Use SQL and Git every day. Hybrid role in Baltimore."),
        "redirect_url": url if url is not None else f"https://www.adzuna.example/land/ad/{job_id}?se=a",
        "created": "2026-12-02T08:00:00Z", "contract_time": "full_time",
    }


SAVE_CASES = {
    "found_again_same_id": ([_adzuna("5001")], [_adzuna("5001", url="https://www.adzuna.example/land/ad/5001?se=b")]),
    "found_again_other_id_same_identity": ([_adzuna("5001")], [_adzuna("5002")]),
    "found_again_description_changed": ([_adzuna("5001")], [_adzuna("5001", description=(
        "Build Python services and data pipelines, write tests and review code with the backend group. "
        "Use SQL, Airflow and Git every day. Hybrid role in Baltimore."))]),
    "same_link_other_title": ([_adzuna("5001", url="https://www.adzuna.example/land/ad/77")],
                              [_adzuna("5009", title="Frontend Engineer Intern",
                                       url="https://www.adzuna.example/land/ad/77?se=z")]),
    "case_variant_identity": ([_adzuna("5001")], [_adzuna("5003", title="BACKEND ENGINEER INTERN",
                                                          company="example health")]),
    "unicode_case_identity": ([_adzuna("5001", company="ÉCOLE Data")], [_adzuna("5004", company="école Data")]),
    "location_differs": ([_adzuna("5001")], [_adzuna("5005", location="Towson, Maryland")]),
}

APPLICATION_CASES = {
    # application (title, company, location, job_url, discovered_job_id), job
    "linked_by_id": ({"title": "A", "company": "B", "location": "C", "job_url": None, "link": True},
                     {"title": "Other", "company": "Other", "location": "", "job_url": ""}),
    "same_url_case_and_space": ({"title": "A", "company": "B", "location": "C",
                                 "job_url": " https://jobs.example.com/P/1 "},
                                {"title": "Z", "company": "Y", "location": "X", "job_url": "https://jobs.example.com/p/1"}),
    "same_title_company_location": ({"title": "Data Analyst", "company": "Example Retail", "location": "Towson, MD",
                                     "job_url": None},
                                    {"title": " data analyst", "company": "EXAMPLE RETAIL", "location": "towson, md",
                                     "job_url": "https://jobs.example.com/p/2"}),
    "suffix_variant_not_found": ({"title": "Data Analyst", "company": "Example Retail Inc.", "location": "Towson, MD",
                                  "job_url": None},
                                 {"title": "Data Analyst", "company": "Example Retail", "location": "Towson, MD",
                                  "job_url": "https://jobs.example.com/p/3"}),
}

TREND_CASES = {
    "repost_other_link": [("Data Analyst", "Example Retail", "Towson, MD", "Analyze sales data with SQL."),
                          ("Data Analyst", "Example Retail", "Towson, MD", "Analyze sales data with SQL.")],
    "same_text_other_location": [("Data Analyst", "Example Retail", "Towson, MD", "Analyze sales data with SQL."),
                                 ("Data Analyst", "Example Retail", "Austin, TX", "Analyze sales data with SQL.")],
    "one_word_changed": [("Data Analyst", "Example Retail", "Towson, MD", "Analyze sales data with SQL."),
                         ("Data Analyst", "Example Retail", "Towson, MD", "Analyze store data with SQL.")],
    "case_and_space": [("Data Analyst", "Example Retail", "Towson, MD", "Analyze sales data with SQL."),
                       ("data  analyst", "EXAMPLE RETAIL", "Towson, MD", "analyze sales data with sql.")],
}


# ---------------------------------------------------------------------------
# Recording
# ---------------------------------------------------------------------------

def record_orchestrator():
    from services.discovery.base import SearchQuery
    from services.discovery.orchestrator import run_discovery
    from services.discovery.providers.fake import FakeProvider

    out = {}
    for name, providers in ORCHESTRATOR_CASES.items():
        fakes = [FakeProvider(provider_id=pid, name=f"Board {pid.upper()}", jobs=jobs) for pid, jobs in providers.items()]
        result = run_discovery(fakes, [SearchQuery("intern")], page_size=50)
        out[name] = {
            "kept": [[job["source"], job["search_details"]["source_record"].get("provider_job_id")] for job in result.jobs],
            "duplicates_removed": result.duplicates_removed,
            "unlinked_removed": result.unlinked_removed,
        }
    return out


def _fresh_client():
    from fastapi.testclient import TestClient

    import main
    from conftest import create_all_tables
    from database import database
    from models.resume_profile import ResumeProfile

    os.chdir(tempdirs.make("p4b-legacy-"))
    create_all_tables()
    database.save_resume_profile_to_db(
        ResumeProfile(name="Synthetic Candidate", education="BS Computer Science", career_goal="Backend internship",
                      skills=["Python", "SQL", "Git"], experience=[], projects=[]),
        "Synthetic resume text: Python, SQL, Git.",
    )
    return TestClient(main.app)


def record_find_and_save(jds, replay_cls):
    from database import database

    out = {}
    for name, (first, second) in SAVE_CASES.items():
        client = _fresh_client()
        jds.requests.get = replay_cls([{"status": 200, "json": {"results": first}}])
        one = client.post("/jobs/live-discover-and-save").json()
        jds.requests.get = replay_cls([{"status": 200, "json": {"results": second}}])
        two = client.post("/jobs/live-discover-and-save").json()
        rows = database.get_discovered_jobs_from_db()
        out[name] = {
            "first_saved": one.get("saved_count"),
            "second_saved": two.get("saved_count"),
            "second_skipped": two.get("skipped_count"),
            "second_reasons": [job.get("reason") for job in two.get("skipped_jobs", [])],
            "rows": len(rows),
            "descriptions": sorted(row["description"][:60] for row in rows),
        }
    return out


def record_manual_and_sample():
    client = _fresh_client()
    body = {"title": "Data Analyst", "company": "Example Retail", "description": "Analyze data.",
            "location": "Towson, MD", "job_url": "https://jobs.example.com/p/1", "source": "Manual"}
    first = client.post("/discovered-jobs", json=body)
    again = client.post("/discovered-jobs", json={**body, "title": " data analyst "})
    suffix = client.post("/discovered-jobs", json={**body, "company": "Example Retail Inc."})
    other_location = client.post("/discovered-jobs", json={**body, "location": "Austin, TX"})
    sample_one = client.post("/jobs/discover-and-save").json()
    sample_two = client.post("/jobs/discover-and-save").json()
    return {
        "manual": [first.status_code, again.status_code, suffix.status_code, other_location.status_code],
        "manual_conflict_code": again.json().get("error", {}).get("code"),
        "sample_first": [sample_one.get("saved_count"), sample_one.get("skipped_count")],
        "sample_again": [sample_two.get("saved_count"), sample_two.get("skipped_count")],
    }


def record_applications():
    import main
    from database import database

    out = {}
    for name, (application, job) in APPLICATION_CASES.items():
        _fresh_client()
        job_id = database.save_discovered_job_to_db(job["title"], job["company"], "Text.", job["location"],
                                                    job["job_url"], "Adzuna")
        other_id = database.save_discovered_job_to_db("Unrelated", "Unrelated Co", "Text.", "", "", "Adzuna")
        database.save_application_to_db(
            title=application["title"], company=application["company"], description="Text.", status="Saved",
            job_url=application["job_url"], location=application["location"],
            discovered_job_id=job_id if application.get("link") else other_id,
        )
        found = main.find_application_for_job(database.get_discovered_job_by_id(job_id))
        out[name] = found is not None
    return out


def record_trends():
    from services import job_trends

    out = {}
    for name, rows in TREND_CASES.items():
        jobs = [{"title": t, "company": c, "location": loc, "description": d} for t, c, loc, d in rows]
        kept, reposts = job_trends.distinct_postings(jobs)
        out[name] = {"counted": len(kept), "reposts_merged": reposts}
    return out


def record_fingerprint():
    from services import job_matching

    base = {"title": "Data Analyst", "company": "Example Retail", "location": "Towson, MD",
            "description": "Analyze data with SQL.", "search_details": {"keyword": "analyst"}}
    a = {**base, "search_details": {**base["search_details"], "source_record": {"provider": "a", "provider_job_id": "1"}}}
    b = {**base, "search_details": {**base["search_details"], "source_record": {"provider": "b", "provider_job_id": "9"}}}
    return {"same_posting_two_providers_same_fingerprint": job_matching.job_fingerprint(a) == job_matching.job_fingerprint(b)}


def record():
    _safe_environment()
    backend = HERE.parent.parent
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4b-legacy-"))

    from services import job_discovery_service as jds
    from test_data.discovery.replay import FAKE_APP_ID, FAKE_APP_KEY, Replay

    jds.ADZUNA_APP_ID, jds.ADZUNA_APP_KEY = FAKE_APP_ID, FAKE_APP_KEY
    blocked = jds.requests.get
    try:
        return {
            "about": ("Duplicate handling before Phase 4B, recorded on commit 4ed9540 by "
                      "record_legacy_duplicates.py (synthetic data only)."),
            "orchestrator": record_orchestrator(),
            "find_and_save": record_find_and_save(jds, Replay),
            "manual_and_sample": record_manual_and_sample(),
            "applications": record_applications(),
            "trends": record_trends(),
            "fingerprint": record_fingerprint(),
        }
    finally:
        jds.requests.get = blocked


def main():
    result = record()
    text = json.dumps(result, indent=1, sort_keys=True, ensure_ascii=False)
    for secret in ("fake-app-id-4a", "fake-app-key-4a"):
        assert secret not in text, "a credential reached the recording"
    OUT.write_text(text + "\n")
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
