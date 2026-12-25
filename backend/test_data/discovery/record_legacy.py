"""
Phase 4A: records what discovery does with every frozen fixture scenario,
so the refactor can be checked against it. It was run once on the code
before the refactor (commit e961229) and its output committed as
legacy_behaviour.json; test_phase4a_legacy.py compares the new code with
that file.

    cd backend && JOB_AGENT_TESTING=1 venv/bin/python -m test_data.discovery.record_legacy

Safety: runs in a new temporary folder with JOB_AGENT_TESTING=1 (the
database module then refuses the real database), never reads backend/.env
(load_dotenv is replaced before any import), and requests.get is the
fixture replay - no request leaves the machine.
"""

import json
import os
import sys
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

HERE = Path(__file__).resolve().parent
OUT = HERE / "legacy_behaviour.json"

PROFILE_PREFERENCES = {
    "preferred_job_titles": ["Backend Engineer"],
    "preferred_locations": ["Baltimore, MD"],
    "work_arrangements": ["Remote", "Hybrid"],
    "employment_types": ["Internship"],
}

# The fields of a discovered job the refactor must keep exactly.
JOB_KEYS = ("title", "company", "location", "description", "job_url", "source", "search_details",
            "search_keyword", "preference_fit", "posting_facts", "reason")


def _safe_environment():
    os.environ["JOB_AGENT_TESTING"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *args, **kwargs: False
    for key in list(os.environ):
        if key.startswith(("OPENAI", "ADZUNA")):
            del os.environ[key]


def project(job):
    out = {key: job.get(key) for key in JOB_KEYS if key in job}
    match = job.get("local_match")
    if isinstance(match, dict):
        out["local_match"] = {"label": match.get("label"), "conflicts": match.get("conflicts"),
                              "filtered": match.get("filtered")}
    return out


def outcome_of(call):
    try:
        value = call()
    except Exception as error:  # recorded, not raised
        status = getattr(error, "status_code", None)
        return {"raised": type(error).__name__, "code": getattr(error, "code", None), "status": status}
    return {"jobs": [project(job) for job in value]}


def record_functions(jds, replay_cls, scenarios):
    from services.job_preferences import search_plan_for

    out = {}
    for name, answers in scenarios.items():
        single = replay_cls(answers)
        jds.requests.get = single
        one = outcome_of(lambda: jds.search_internships(keyword="backend intern", results_per_page=10))
        many_default = replay_cls(answers)
        jds.requests.get = many_default
        default = outcome_of(lambda: jds.search_multiple_internship_categories(
            results_per_category=1, plan=search_plan_for({})))
        many_prefs = replay_cls(answers)
        jds.requests.get = many_prefs
        prefs = outcome_of(lambda: jds.search_multiple_internship_categories(
            results_per_category=1, plan=search_plan_for(PROFILE_PREFERENCES)))
        out[name] = {
            "search_internships": {**one, "calls": single.calls},
            "multiple_default_plan": {**default, "calls": many_default.calls},
            "multiple_preferences_plan": {**prefs, "calls": many_prefs.calls},
        }
    return out


def record_endpoints(jds, replay_cls, scenarios, make_dir=None):
    from fastapi.testclient import TestClient

    import main
    from conftest import create_all_tables
    from database import database
    from models.resume_profile import ResumeProfile

    make_dir = make_dir or (lambda: tempdirs.make("p4a-record-"))

    def fresh():
        os.chdir(make_dir())
        create_all_tables()
        database.save_resume_profile_to_db(
            ResumeProfile(name="Synthetic Candidate", education="BS Computer Science",
                          career_goal="Backend internship", skills=["Python", "SQL", "Git"],
                          experience=[], projects=[], email="candidate@example.org",
                          phone="555-0100", linkedin_url="https://example.org/in/candidate"),
            "Synthetic Candidate resume text: Python, SQL, Git, FastAPI projects.",
        )
        return TestClient(main.app)

    def body_of(response):
        data = response.json()
        if response.status_code != 200:
            return {"status": response.status_code, "code": data.get("error", {}).get("code")}
        out = {"status": 200}
        for key in ("total_jobs", "jobs_checked", "saved_count", "skipped_count", "ai_requests", "search",
                    "notes", "message"):
            if key in data:
                out[key] = data[key]
        for key in ("jobs", "saved_jobs", "skipped_jobs"):
            if key in data:
                out[key] = [project(job) for job in data[key]]
        return out

    out = {}
    for name, answers in scenarios.items():
        entry = {}
        client = fresh()
        jds.requests.get = replay_cls(answers)
        entry["live_preview"] = body_of(client.get("/jobs/live-preview"))
        client = fresh()
        replay = replay_cls(answers)
        jds.requests.get = replay
        entry["live_discover_and_save"] = body_of(client.post("/jobs/live-discover-and-save"))
        entry["saved_after_discover"] = [project(job) for job in database.get_discovered_jobs_from_db()]
        out[name] = entry

    client = fresh()
    out["_sample"] = {
        "discover_preview": body_of(client.get("/jobs/discover-preview")),
        "discover_and_save": body_of(client.post("/jobs/discover-and-save")),
        "discover_and_save_again": body_of(client.post("/jobs/discover-and-save")),
    }
    return out


def record():
    _safe_environment()
    backend = HERE.parent.parent
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4a-record-"))

    from services import job_discovery_service as jds
    from test_data.discovery.replay import FAKE_APP_ID, FAKE_APP_KEY, Replay, load_scenarios

    jds.ADZUNA_APP_ID, jds.ADZUNA_APP_KEY = FAKE_APP_ID, FAKE_APP_KEY
    scenarios = load_scenarios()
    blocked_get = jds.requests.get
    try:
        result = {
            "functions": record_functions(jds, Replay, scenarios),
            "endpoints": record_endpoints(jds, Replay, scenarios),
        }
    finally:
        jds.requests.get = blocked_get
    return result


def main():
    result = record()
    text = json.dumps(result, indent=1, sort_keys=True, ensure_ascii=False, default=str)
    for secret in ("fake-app-id-4a", "fake-app-key-4a"):
        assert secret not in text, "a credential reached the recorded behaviour"
    OUT.write_text(text + "\n")
    print(f"wrote {OUT.name}: {len(result['functions'])} scenarios")


if __name__ == "__main__":
    main()
