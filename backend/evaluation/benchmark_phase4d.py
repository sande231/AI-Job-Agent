"""
Phase 4D benchmark: Phase 4C.1 (commit c3bc26c) and Phase 4D on the same
synthetic Adzuna-shaped answers as the Phase 4A-4C benchmarks (no network,
no real data, no AI).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4d OUT.json [--backend DIR] [--runs 3] [--dump DIR]

--backend measures another copy of the backend (c3bc26c, extracted with
git archive) on this machine with the same Python and the same inputs.
--dump writes the list responses of the first run of each size (full and,
in 4D, compact) for the frontend benchmark (benchmark_phase4d_frontend.mjs).

Per size (100 ... 20,000 saved postings; N/10 more postings from a second
source), median of --runs runs (one run from 10,000 up). "cold" = the
matching and grouping caches cleared first; "warm" = read again at once.
Times are measured without tracemalloc; each peak memory comes from a
second cold read under tracemalloc.
- save_new_ms / save_new_peak_mb: Find & Save saving N new postings
- save_again_ms: the same Find & Save again (every posting found again)
- list_ms / list_warm_ms / list_kb / list_peak_mb: GET /discovered-jobs (full)
- compact_* (4D): GET /discovered-jobs?view=compact
- detail_ms, dashboard_ms, trends_ms, review_ms, grouping_ms, grouping_cold_ms
- sources_ms / sources_warm_ms / sources_kb / sources_peak_mb (4D): GET /sources
  (the Manage sources drawer's only read)
- evidence_ms (4D): GET /sources/{key}/evidence for one count
- hide_ms / restore_ms (4D): POST hide and restore of the second source;
  hidden_compact_ms: the compact list read cold with that source hidden
- provider_runs (4D): rows recorded after the two Find & Save runs

Safety: JOB_AGENT_TESTING=1, a new temporary folder for every run (the
database module refuses the real database), load_dotenv replaced before
any import (no .env), requests.get replaced (nothing is sent), no AI.
"""

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

SIZES = (100, 1000, 5000, 10000, 20000)


def one_run(size, dump=None):
    from fastapi.testclient import TestClient

    import main
    from conftest import create_all_tables
    from database import database
    from evaluation.benchmark_phase4c import FakeGet, add_second_source_copies, peak_mb, plan_pages, timed
    from models.resume_profile import ResumeProfile
    from services import job_discovery_service as jds
    from services import job_matching
    from services.duplicates import service as duplicates

    phase4d = Path(main.__file__).with_name("services").joinpath("source_reliability.py").exists()
    out = {}
    os.chdir(tempdirs.make("p4d-bench-"))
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
        return real(results_per_category=per, plan=plan, report=kwargs.get("report"))

    main.search_multiple_internship_categories = endpoint_search
    client = TestClient(main.app)

    def cold():
        job_matching.clear_caches()
        duplicates.clear_cache()

    cold()
    jds.requests.get = FakeGet(pages)
    response, out["save_new_ms"], out["save_new_peak_mb"] = peak_mb(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.status_code == 200 and response.json()["saved_count"] == per * 4, response.text[:300]
    jds.requests.get = FakeGet(pages)
    response, out["save_again_ms"] = timed(lambda: client.post("/jobs/live-discover-and-save"))
    assert response.status_code == 200 and response.json()["saved_count"] == 0, response.text[:300]

    saved = database.get_discovered_jobs_from_db()
    out["second_source_copies"] = add_second_source_copies(database, saved)
    out["saved_postings"] = len(saved) + out["second_source_copies"]

    def read(name, path, method="get"):
        call = (lambda: client.get(path)) if method == "get" else (lambda: client.post(path))
        cold()
        response, out[f"{name}_ms"] = timed(call)
        assert response.status_code == 200, (path, response.text[:300])
        cold()
        _, _, out[f"{name}_peak_mb"] = peak_mb(call)
        out[f"{name}_kb"] = round(len(response.content) / 1024, 1)
        _, out[f"{name}_warm_ms"] = timed(call)
        return response

    full = read("list", "/discovered-jobs")
    body = full.json()
    out["opportunities"] = body["duplicate_summary"]["opportunities"]
    if dump:
        (Path(dump) / f"full_{size}.json").write_bytes(full.content)
    if phase4d:
        compact = read("compact", "/discovered-jobs?view=compact")
        out["compact_rows"] = compact.json()["total_jobs"]
        if dump:
            (Path(dump) / f"compact_{size}.json").write_bytes(compact.content)

    target = saved[len(saved) // 2]["id"]
    response, out["detail_ms"] = timed(lambda: client.get(f"/discovered-jobs/{target}"))
    assert response.status_code == 200
    cold()
    response, out["dashboard_ms"] = timed(lambda: client.get("/dashboard"))
    assert response.status_code == 200
    response, out["trends_ms"] = timed(lambda: client.post("/job-trends", json={"scope": "discovered"}))
    assert response.status_code == 200
    response, out["review_ms"] = timed(lambda: client.get("/duplicates/review"))
    assert response.status_code == 200
    _, out["grouping_ms"] = timed(lambda: duplicates.current_opportunities())
    duplicates.clear_cache()
    _, out["grouping_cold_ms"] = timed(lambda: duplicates.current_opportunities())

    if phase4d:
        import sqlite3
        read("sources", "/sources")
        response, out["evidence_ms"] = timed(lambda: client.get("/sources/adzuna/evidence?fact=description.partial"))
        assert response.status_code == 200, response.text[:300]
        response, out["hide_ms"] = timed(lambda: client.post("/sources/board_b/hide"))
        assert response.status_code == 200, response.text[:300]
        cold()
        response, out["hidden_compact_ms"] = timed(lambda: client.get("/discovered-jobs?view=compact"))
        assert response.status_code == 200 and response.json()["visibility"]["hidden_postings"] == out["second_source_copies"]
        response, out["restore_ms"] = timed(lambda: client.post("/sources/board_b/restore"))
        assert response.status_code == 200
        connection = sqlite3.connect("applications.db")
        out["provider_runs"] = connection.execute("SELECT COUNT(*) FROM provider_runs").fetchone()[0]
        connection.close()
    return out


def main_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--backend", default=None)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--sizes", default=",".join(map(str, SIZES)))
    parser.add_argument("--dump", default=None)
    args = parser.parse_args(argv)

    os.environ["JOB_AGENT_TESTING"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *a, **k: False
    for key in list(os.environ):
        if key.startswith(("OPENAI", "ADZUNA")):
            del os.environ[key]

    here = Path(__file__).resolve().parent.parent
    backend = Path(args.backend).resolve() if args.backend else here
    out_path = Path(args.out).resolve()
    dump = Path(args.dump).resolve() if args.dump else None
    if args.backend:
        sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != here]
        # The shared helpers (unchanged since Phase 4C) come from the measured copy.
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4d-bench-"))
    import logging
    logging.disable(logging.CRITICAL)

    from services import job_discovery_service as jds
    assert Path(jds.__file__).resolve().is_relative_to(backend), "measuring the wrong copy"
    from evaluation.benchmark_phase4c import raise_limits
    raise_limits(jds)
    label = "phase4d" if (backend / "services" / "source_reliability.py").exists() else "phase4c1"

    results = {}
    for size in [int(s) for s in args.sizes.split(",")]:
        count = args.runs if size < 10000 else 1
        runs = [one_run(size, dump if index == 0 else None) for index in range(count)]
        merged = {}
        for key in runs[0]:
            values = [run[key] for run in runs]
            merged[key] = round(statistics.median(values), 2) if isinstance(values[0], (int, float)) else values[0]
        merged["runs"] = count
        results[str(size)] = merged
        print(label, size, merged, flush=True)
        out_path.write_text(json.dumps({"backend": label, "python": sys.version.split()[0], "runs": args.runs,
                                        "results": results}, indent=1) + "\n")


if __name__ == "__main__":
    main_cli()
