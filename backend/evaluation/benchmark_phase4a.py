"""
Phase 4A benchmark: discovery before and after the provider architecture,
on synthetic Adzuna-shaped answers (no network, no real data).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4a OUT.json [--backend DIR] [--runs 3]

--backend runs the same measurements on another copy of the backend (the
commit before Phase 4A, extracted with git archive), so both are measured
on this machine, with the same Python and the same inputs, alternately.

Measured at 100, 500, 1,000 and 5,000 jobs, median of --runs runs:
- normalize_ms: one provider answer with N results -> job dictionaries
  (search_internships: JSON decode, validation, normalization)
- orchestrate_ms: a 4-search plan, N/4 results each -> deduplicated jobs
  (search_multiple_internship_categories)
- save_new_ms / save_peak_mb: POST /jobs/live-discover-and-save with N new
  jobs - duplicate checks, persistence and local matching of the saved jobs
- save_again_ms: the same discovery again (every job already saved: the
  duplicate checks)
- match_cold_ms / match_warm_ms: local matching of all saved jobs
- list_ms / list_kb / list_peak_mb: GET /discovered-jobs (what Discover loads)

The provider limits of Phase 4A (at most 50 results per search, 100 per
answer) would stop these sizes; for the measurement only, they are raised
on the benchmark's own provider objects. Nothing here changes the app's
limits.

Safety: JOB_AGENT_TESTING=1, a new temporary folder for every run (the
database module refuses the real database), load_dotenv replaced before
any import (no .env is read), requests.get replaced (nothing is sent).
"""

import argparse
import gc
import json
import os
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

SIZES = (100, 500, 1000, 5000)

DESCRIPTIONS = (
    "Build Python services, write tests and review code with the backend group. Use SQL and Git every day. "
    "Hybrid role, 2 days on site.",
    "Analyze data with SQL and Python, build dashboards in Tableau and present findings to the product team. "
    "Excel and statistics required.",
    "Help desk support: reset passwords in Active Directory, image laptops and document fixes in the ticket "
    "system. On-site position.",
    "Frontend work in React and TypeScript with accessibility reviews, unit tests and design handoffs. Remote "
    "within the US.",
)


def synthetic_result(n):
    return {
        "id": str(5_000_000_000 + n),
        "title": ("Software Engineering Intern", "Data Analyst Intern", "IT Support Technician",
                  "Frontend Developer Intern")[n % 4] + f" {n}",
        "company": {"display_name": f"Example Company {n % 97}"},
        "location": {"display_name": ("Baltimore, Maryland", "Remote", "Towson, Maryland")[n % 3],
                     "area": ["US", "Maryland"]},
        "description": DESCRIPTIONS[n % 4] + f" Posting {n}.",
        "redirect_url": f"https://www.adzuna.example/land/ad/{n}?se=bench",
        "category": {"label": "IT Jobs"},
        "contract_time": ("full_time", None, "part_time")[n % 3],
        "created": f"2026-12-{1 + n % 28:02d}T08:00:00Z",
        "salary_min": 40000 + n % 9 * 1000, "salary_max": 50000 + n % 9 * 1000, "salary_is_predicted": "0",
    }


class FakeGet:
    """requests.get: answers the n-th request with the n-th list of results."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = 0

    def __call__(self, url, params=None, timeout=None, **kwargs):
        import requests

        response = requests.Response()
        response.status_code = 200
        index = min(self.calls, len(self.pages) - 1)
        response._content = json.dumps({"count": len(self.pages[index]), "results": self.pages[index]}).encode()
        self.calls += 1
        return response


def plan_pages(size):
    per = max(1, size // 4)
    return [[synthetic_result(i * per + j) for j in range(per)] for i in range(4)], per


def raise_limits(jds):
    """New code only: lift the per-answer caps on the benchmark's provider objects."""
    if not hasattr(jds, "adzuna_provider"):
        return  # the code before Phase 4A has no caps
    from services.discovery.providers import adzuna
    original = jds.adzuna_provider

    def provider():
        p = original()
        limits = p.limits
        for name, value in (("max_results_per_search", 10_000), ("max_items_per_response", 10_000),
                            ("max_results_per_run", 100_000), ("max_response_bytes", 500_000_000)):
            object.__setattr__(limits, name, value)
        return p

    adzuna.AdzunaProvider.limits = adzuna.ProviderLimits(max_results_per_search=50)
    jds.adzuna_provider = provider


def peak_mb(fn):
    gc.collect()
    tracemalloc.start()
    started = time.perf_counter()
    value = fn()
    elapsed = (time.perf_counter() - started) * 1000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return value, elapsed, peak / 1_000_000


def timed(fn):
    gc.collect()
    started = time.perf_counter()
    value = fn()
    return value, (time.perf_counter() - started) * 1000


def one_run(size):
    from fastapi.testclient import TestClient

    import main
    from conftest import create_all_tables
    from database import database
    from models.resume_profile import ResumeProfile
    from services import job_discovery_service as jds
    from services import job_matching

    out = {}
    os.chdir(tempdirs.make("p4a-bench-"))
    create_all_tables()
    database.save_resume_profile_to_db(
        ResumeProfile(name="Synthetic Candidate", education="BS Computer Science", career_goal="Backend internship",
                      skills=["Python", "SQL", "Git", "React"], experience=[], projects=[],
                      email="candidate@example.org", phone="555-0100", linkedin_url="https://example.org/in/c"),
        "Synthetic Candidate resume: Python, SQL, Git, React, FastAPI projects and a data dashboard.",
    )
    jds.ADZUNA_APP_ID, jds.ADZUNA_APP_KEY = "bench-id", "bench-key"

    single = [synthetic_result(n) for n in range(size)]
    jds.requests.get = FakeGet([single])
    jobs, out["normalize_ms"] = timed(lambda: jds.search_internships(keyword="intern", results_per_page=size))
    assert len(jobs) == size, (len(jobs), size)

    pages, per = plan_pages(size)
    jds.requests.get = FakeGet(pages)
    plan = {"searches": [{"keyword": f"k{i}", "where": None} for i in range(4)], "params": {}}
    jobs, out["orchestrate_ms"] = timed(lambda: jds.search_multiple_internship_categories(
        results_per_category=per, plan=plan))
    assert len(jobs) == per * 4

    real = jds.search_multiple_internship_categories

    def endpoint_search(results_per_category=1, plan=None, **kwargs):
        return real(results_per_category=per, plan=plan)

    main.search_multiple_internship_categories = endpoint_search
    client = TestClient(main.app)
    job_matching.clear_caches()
    jds.requests.get = FakeGet(pages)
    response, out["save_new_ms"], out["save_peak_mb"] = peak_mb(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.status_code == 200 and response.json()["saved_count"] == per * 4, response.text[:300]
    jds.requests.get = FakeGet(pages)
    response, out["save_again_ms"] = timed(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.json()["saved_count"] == 0

    saved = database.get_discovered_jobs_from_db()
    job_matching.clear_caches()
    _, out["match_cold_ms"] = timed(lambda: main.local_matches(saved))
    _, out["match_warm_ms"] = timed(lambda: main.local_matches(saved))
    job_matching.clear_caches()
    response, out["list_ms"], out["list_peak_mb"] = peak_mb(lambda: client.get("/discovered-jobs"))
    out["list_kb"] = round(len(response.content) / 1024, 1)
    _, out["list_warm_ms"] = timed(lambda: client.get("/discovered-jobs"))
    return out


def main_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--backend", default=None)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--sizes", default=",".join(map(str, SIZES)))
    args = parser.parse_args(argv)

    os.environ["JOB_AGENT_TESTING"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *a, **k: False
    for key in list(os.environ):
        if key.startswith(("OPENAI", "ADZUNA")):
            del os.environ[key]

    backend = Path(args.backend).resolve() if args.backend else Path(__file__).resolve().parent.parent
    out_path = Path(args.out).resolve()
    if args.backend:
        # Only the other copy is importable: "services" is a namespace
        # package, so both copies on the path would mix their modules.
        here = Path(__file__).resolve().parent.parent
        sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != here]
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4a-bench-"))
    import logging
    logging.disable(logging.CRITICAL)

    from services import job_discovery_service as jds
    assert Path(jds.__file__).resolve().is_relative_to(backend), "measuring the wrong copy"
    raise_limits(jds)

    sizes = [int(s) for s in args.sizes.split(",")]
    results = {}
    for size in sizes:
        runs = [one_run(size) for _ in range(args.runs)]
        results[str(size)] = {key: round(statistics.median(run[key] for run in runs), 1) for key in runs[0]}
        print(size, results[str(size)], flush=True)
    out_path.write_text(json.dumps({"backend": "phase4a" if (backend / "services" / "discovery").exists()
                                    else "before_phase4a", "runs": args.runs, "results": results}, indent=1) + "\n")


if __name__ == "__main__":
    main_cli()
