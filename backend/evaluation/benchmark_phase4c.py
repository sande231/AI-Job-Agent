"""
Phase 4C benchmark: Phase 4B (commit c6ae6de) and Phase 4C on the same
synthetic Adzuna-shaped answers (the Phase 4A/4B benchmark inputs; no
network, no real data).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4c OUT.json [--backend DIR] [--runs 3]

--backend measures another copy of the backend (c6ae6de, extracted with
git archive) on this machine with the same Python and the same inputs.
Added for Phase 4C (both versions unless marked):
- search_ms: the searches alone (the orchestrator, no saving)
- freshness_ms (4C only): the freshness of every saved posting and
  opportunity, computed from the observation records
- observations / searches_recorded (4C only): rows after the two runs
- freshness_tables_ms (4C only): the start-up upgrade on a database of N
  postings (two tables and two indexes; nothing is backfilled)

Per size (100 ... 20,000 saved postings), median of --runs runs (one run
from 10,000 up):

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit
- save_new_ms / save_new_peak_mb: Find & Save with N new postings (4 searches)
- save_again_ms: the same Find & Save again (every posting already saved:
  N duplicate lookups) - the Phase 4A figure was 3.57 s at 5,000
- lookup_identity_ms / lookup_url_ms: one duplicate lookup (median of 400:
  half found, half not), with the query plan used
- copies: N/10 extra postings from a second source (same posting, another
  board) are then saved directly, and with them:
- list_ms / list_kb / list_peak_mb: GET /discovered-jobs with cold caches
  (matching and, in 4B, grouping); the time without tracemalloc, the peak
  memory from a second cold read under tracemalloc
- list_warm_ms, detail_ms (GET /discovered-jobs/{id}), dashboard_ms,
  trends_ms (POST /job-trends), review_ms (GET /duplicates/review, 4B only)
- grouping_ms / grouping_cold_ms / comparisons: the groups of every saved
  posting, read again (cached) and computed from scratch (4B only)
- migration_ms: upgrading a Phase 4A database with N postings (4B only)

Safety: JOB_AGENT_TESTING=1, a new temporary folder for every run (the
database module refuses the real database), load_dotenv replaced before
any import (no .env), requests.get replaced (nothing is sent), no AI.
"""

import argparse
import gc
import json
import os
import random
import sqlite3
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

SIZES = (100, 1000, 5000, 10000, 20000)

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

OLD_IDENTITY_SQL = """SELECT id FROM discovered_jobs WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))
    AND LOWER(TRIM(company)) = LOWER(TRIM(?)) AND LOWER(TRIM(COALESCE(location, ''))) = LOWER(TRIM(COALESCE(?, '')))
    ORDER BY id LIMIT 1"""
OLD_URL_SQL = """SELECT id FROM discovered_jobs WHERE LOWER(job_url) = LOWER(?) OR LOWER(job_url) LIKE LOWER(?) ESCAPE '\\'
    ORDER BY id LIMIT 1"""
NEW_IDENTITY_SQL = "SELECT id FROM discovered_jobs WHERE identity_key = ? ORDER BY id LIMIT 1"
NEW_URL_SQL = "SELECT id FROM discovered_jobs WHERE legacy_url_key = ? ORDER BY id LIMIT 1"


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
    from services.discovery.providers import adzuna
    original = jds.adzuna_provider

    def provider():
        p = original()
        for name, value in (("max_results_per_search", 100_000), ("max_items_per_response", 100_000),
                            ("max_results_per_run", 100_000), ("max_response_bytes", 2_000_000_000),
                            ("max_seconds", 3_000)):
            object.__setattr__(p.limits, name, value)
        return p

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


def plan_text(sql, params):
    connection = sqlite3.connect("applications.db")
    try:
        return " | ".join(row[-1] for row in connection.execute("EXPLAIN QUERY PLAN " + sql, params))
    finally:
        connection.close()


def measure_lookups(database, saved, new_code):
    rng = random.Random(11)
    picks = rng.sample(saved, min(200, len(saved)))
    probes = [(j["title"], j["company"], j["location"], j["job_url"]) for j in picks]
    probes += [(f"Missing title {i}", "Nobody Inc", "Nowhere", f"https://www.adzuna.example/land/ad/x{i}")
               for i in range(len(picks))]
    identity, url = [], []
    for title, company, location, link in probes:
        started = time.perf_counter()
        database.find_discovered_job(title, company, location)
        identity.append((time.perf_counter() - started) * 1000)
        started = time.perf_counter()
        database.find_discovered_job_by_url(link)
        url.append((time.perf_counter() - started) * 1000)
    if new_code:
        from services.duplicates.normalize import legacy_identity_key, legacy_url_base
        plans = (plan_text(NEW_IDENTITY_SQL, (legacy_identity_key("a", "b", "c"),)),
                 plan_text(NEW_URL_SQL, (legacy_url_base("https://x.example/1"),)))
    else:
        plans = (plan_text(OLD_IDENTITY_SQL, ("a", "b", "c")), plan_text(OLD_URL_SQL, ("x", "x?%")))
    return statistics.median(identity), statistics.median(url), plans


def add_second_source_copies(database, saved, share=10):
    """Every share-th saved posting also listed by another board (same text)."""
    added = 0
    for job in saved[::share]:
        database.save_discovered_job_to_db(
            job["title"], job["company"], job["description"], job["location"],
            job["job_url"].replace("www.adzuna.example/land/ad/", "board-b.example/view/1000") + "&copy=1",
            "Board B", None, "Discovered",
            search_details={"source_record": {"provider": "board_b", "kind": "live", "source_type": "aggregator",
                                              "provider_job_id": f"b-{job['id']}", "description_partial": True,
                                              "posted_at": "2026-12-02T08:00:00Z"}})
        added += 1
    return added


def one_run(size):
    from fastapi.testclient import TestClient

    import main
    from conftest import create_all_tables
    from database import database
    from models.resume_profile import ResumeProfile
    from services import job_discovery_service as jds
    from services import job_matching

    new_code = hasattr(database, "migrate_discovered_job_identity")
    phase4c = Path(main.__file__).with_name("services").joinpath("freshness.py").exists()
    out = {}
    os.chdir(tempdirs.make("p4c-bench-"))
    create_all_tables()
    database.save_resume_profile_to_db(
        ResumeProfile(name="Synthetic Candidate", education="BS Computer Science", career_goal="Backend internship",
                      skills=["Python", "SQL", "Git", "React"], experience=[], projects=[],
                      email="candidate@example.org", phone="555-0100", linkedin_url="https://example.org/in/c"),
        "Synthetic Candidate resume: Python, SQL, Git, React, FastAPI projects and a data dashboard.",
    )
    jds.ADZUNA_APP_ID, jds.ADZUNA_APP_KEY = "bench-id", "bench-key"
    pages, per = plan_pages(size)
    real = jds.search_multiple_internship_categories

    def endpoint_search(results_per_category=1, plan=None, **kwargs):
        # The report too, as the app passes it (run summary; in 4C the search records).
        return real(results_per_category=per, plan=plan, report=kwargs.get("report"))

    main.search_multiple_internship_categories = endpoint_search
    client = TestClient(main.app)

    jds.requests.get = FakeGet(pages)
    _, out["search_ms"] = timed(lambda: real(results_per_category=per, plan=None))

    job_matching.clear_caches()
    jds.requests.get = FakeGet(pages)
    response, out["save_new_ms"], out["save_new_peak_mb"] = peak_mb(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.status_code == 200 and response.json()["saved_count"] == per * 4, response.text[:300]
    jds.requests.get = FakeGet(pages)
    response, out["save_again_ms"] = timed(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.status_code == 200 and response.json()["saved_count"] == 0, response.text[:300]

    saved = database.get_discovered_jobs_from_db()
    out["lookup_identity_ms"], out["lookup_url_ms"], plans = measure_lookups(database, saved, new_code)
    out["plan_identity"], out["plan_url"] = plans

    out["second_source_copies"] = add_second_source_copies(database, saved)
    total = len(saved) + out["second_source_copies"]
    out["saved_postings"] = total

    def cold():
        job_matching.clear_caches()
        if new_code:
            from services.duplicates import service as duplicates
            duplicates.clear_cache()

    # Time without tracemalloc (it slows allocation-heavy code several
    # times over); peak memory from a second cold read under tracemalloc.
    cold()
    response, out["list_ms"] = timed(lambda: client.get("/discovered-jobs"))
    assert response.status_code == 200
    cold()
    _, _, out["list_peak_mb"] = peak_mb(lambda: client.get("/discovered-jobs"))
    body = response.json()
    out["list_kb"] = round(len(response.content) / 1024, 1)
    if "duplicate_summary" in body:
        out["opportunities"] = body["duplicate_summary"]["opportunities"]
        out["grouped_opportunities"] = body["duplicate_summary"]["grouped_opportunities"]
        out["opportunities_to_review"] = body["duplicate_summary"]["opportunities_to_review"]
    _, out["list_warm_ms"] = timed(lambda: client.get("/discovered-jobs"))
    target = saved[len(saved) // 2]["id"]
    response, out["detail_ms"] = timed(lambda: client.get(f"/discovered-jobs/{target}"))
    assert response.status_code == 200
    response, out["dashboard_ms"] = timed(lambda: client.get("/dashboard"))
    assert response.status_code == 200
    response, out["trends_ms"] = timed(lambda: client.post("/job-trends", json={"scope": "discovered"}))
    assert response.status_code == 200
    if new_code:
        response, out["review_ms"] = timed(lambda: client.get("/duplicates/review"))
        assert response.status_code == 200
        from services.duplicates import service as duplicates
        result, out["grouping_ms"] = timed(lambda: duplicates.current_opportunities())
        duplicates.clear_cache()
        _, out["grouping_cold_ms"] = timed(lambda: duplicates.current_opportunities())
        out["comparisons"] = result.result.comparisons
        out["skipped_blocks"] = result.result.skipped_blocks

        # Upgrading a Phase 4A database of the same size: drop the new
        # columns' values and run the upgrade again.
        connection = sqlite3.connect("applications.db")
        connection.execute("UPDATE discovered_jobs SET identity_version = NULL")
        connection.commit()
        connection.close()
        _, out["migration_ms"] = timed(database.migrate_discovered_job_identity)
        _, out["migration_again_ms"] = timed(database.migrate_discovered_job_identity)
    if phase4c:
        from services import freshness
        from services.duplicates import service as duplicates
        jobs_now = database.get_discovered_jobs_from_db()
        opportunities = duplicates.current_opportunities(jobs_now)
        _, out["freshness_ms"] = timed(lambda: freshness.freshness_for(jobs_now, opportunities.members))
        connection = sqlite3.connect("applications.db")
        out["observations"] = connection.execute("SELECT COUNT(*) FROM posting_observations").fetchone()[0]
        out["searches_recorded"] = connection.execute("SELECT COUNT(*) FROM discovery_searches").fetchone()[0]
        connection.execute("DROP TABLE posting_observations")
        connection.execute("DROP TABLE discovery_searches")
        connection.commit()
        connection.close()
        from database.freshness import create_freshness_tables
        _, out["freshness_tables_ms"] = timed(create_freshness_tables)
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
        here = Path(__file__).resolve().parent.parent
        sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != here]
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4c-bench-"))
    import logging
    logging.disable(logging.CRITICAL)

    from services import job_discovery_service as jds
    assert Path(jds.__file__).resolve().is_relative_to(backend), "measuring the wrong copy"
    raise_limits(jds)
    from database import database
    label = "phase4c" if (backend / "services" / "freshness.py").exists() else "phase4b"

    results = {}
    for size in [int(s) for s in args.sizes.split(",")]:
        runs = [one_run(size) for _ in range(args.runs if size < 10000 else 1)]
        merged = {}
        for key in runs[0]:
            values = [run[key] for run in runs]
            merged[key] = round(statistics.median(values), 2) if isinstance(values[0], (int, float)) else values[0]
        results[str(size)] = merged
        print(label, size, {k: v for k, v in merged.items() if not k.startswith("plan")}, flush=True)
        out_path.write_text(json.dumps({"backend": label, "python": sys.version.split()[0], "runs": args.runs,
                                        "results": results}, indent=1) + "\n")


if __name__ == "__main__":
    main_cli()
