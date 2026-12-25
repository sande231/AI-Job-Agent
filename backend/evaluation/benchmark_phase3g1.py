"""
Phase 3G.1 timing at 100, 500, 1,000 and 5,000 synthetic jobs (rules 3g.2):
the local engine (match, explanation, guidance, trends), the API (Discover
list cold and warm, Dashboard, job details, trends), resume evidence
processing, peak Python memory of a cold Discover list, and where the
trends time goes (Phase 3G measured 27.6 ms for /job-trends at 1,000 jobs
against Phase 3F's 18 ms). Synthetic data only; no network and no AI. The
API part runs against a temporary database in a temporary folder
(JOB_AGENT_TESTING=1), never the real one.

    venv/bin/python -m evaluation.benchmark_phase3g1

Wall-clock milliseconds on the machine that runs it; they vary between
runs and show the order of magnitude, not a guarantee. Earlier phases'
numbers came from other runs and are compared only roughly.
"""

import cProfile
import json
import os
import pstats
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

from evaluation import dataset
from evaluation.benchmark_phase3e import REFERENCE, _jobs, _ms, _timed
from evaluation.phase3e import profile_for
from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

RESULTS_PATH = dataset.HERE / "results" / "phase3g1_benchmark.json"
# The first run of this benchmark, before the posting cache was enlarged
# (2,048 -> 6,144 postings): at 5,000 saved jobs every warm request missed
# the cache. Warm timings only (the cold list then ran under tracemalloc).
BEFORE_CACHE_CHANGE_5000 = {"list_warm_ms": 3319.8, "dashboard_warm_ms": 2479.1, "job_details_ms": 2464.4,
                            "trends_api_discovered_ms": 4624.4, "engine_trends_ms": 2150.5}
# Measured once with a separate script on the same machine (median of 7,
# 1,000 saved jobs, ms): why /job-trends went from about 18 ms (Phase 3F)
# to about 28 ms (Phase 3G).
TRENDS_SPLIT = {"whole_endpoint": 27.2, "load_saved_rows": 2.8, "local_candidate": 0.3,
                "scope_places_local_matches_added_in_3g": 6.8, "trends_counting": 15.1}
SIZES = (100, 500, 1000, 5000)
REPEAT = 5


def _median_ms(fn, repeat=REPEAT):
    times = []
    for _ in range(repeat):
        _, seconds = _timed(fn)
        times.append(seconds)
    return _ms(statistics.median(times))


def _engine(profile, jobs):
    from services import job_explanation, job_matching, job_trends

    job_matching.clear_caches()
    out = {}
    (candidate, _), seconds = _timed(lambda: job_matching.candidate_for(profile, REFERENCE))
    out["candidate_ms"] = _ms(seconds)
    built, seconds = _timed(lambda: [job_matching.job_for(job)[0] for job in jobs])
    out["read_postings_cold_ms"] = _ms(seconds)
    details, seconds = _timed(lambda: [job_matching.match(candidate, b, detail=True) for b in built])
    out["match_detail_ms"] = _ms(seconds)
    _, seconds = _timed(lambda: [job_explanation.explain(d) for d in details])
    out["explain_all_ms"] = _ms(seconds)
    _, seconds = _timed(lambda: [job_explanation.guidance(candidate, d, b) for d, b in zip(details, built)])
    out["guidance_all_ms"] = _ms(seconds)
    out["trends_ms"] = _median_ms(lambda: job_trends.trends(jobs, candidate, "these postings"))
    out["trends_without_profile_ms"] = _median_ms(lambda: job_trends.trends(jobs, None, "these postings"))
    return out


def _trends_breakdown(profile, jobs):
    """Where the time of one trends call goes (cumulative ms of the main parts)."""
    from services import job_matching, job_trends

    job_matching.clear_caches()
    candidate, _ = job_matching.candidate_for(profile, REFERENCE)
    job_trends.trends(jobs, candidate, "these postings")  # postings read and cached, as in the app
    profiler = cProfile.Profile()
    profiler.enable()
    job_trends.trends(jobs, candidate, "these postings")
    profiler.disable()
    stats = pstats.Stats(profiler)
    wanted = {"trends": "total", "distinct_postings": "merge reposts", "job_for": "cached posting lookups",
              "_gaps_of": "your gaps per posting", "skill_outcome": "skill outcomes (gaps and evidence)",
              "unit_outcome": "option groups met", "_skills_of": "skills per posting", "posting_key": "repost keys"}
    out = {}
    for (filename, _, name), row in stats.stats.items():
        if name in wanted and "services" in filename:
            out[wanted[name]] = round(row[3] * 1000, 1)
    return out


def _evidence(profile):
    from services.candidate_evidence import candidate_evidence

    return {"candidate_evidence_ms": _median_ms(lambda: candidate_evidence(profile, reference_date=REFERENCE))}


def _api(sizes):
    from evaluation import make_resume_pdfs

    os.environ["JOB_AGENT_TESTING"] = "1"
    os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
    folder = tempdirs.make("phase3g1-bench-")
    os.chdir(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fastapi.testclient import TestClient

    import main
    from database import database
    from services import job_matching

    assert job_matching.MATCHING_RULES_VERSION == "3g.2"
    candidate = dataset.candidates_phase3e("dev")[0]
    client = TestClient(main.app)
    pdf = make_resume_pdfs.one_column(candidate["resume_text"], {"EXPERIENCE", "SKILLS", "EDUCATION", "PROJECTS"})
    assert client.post("/upload-resume", files={"file": ("resume.pdf", pdf, "application/pdf")}).status_code == 200
    out, saved = {}, 0
    for size in sizes:
        for job in _jobs(size)[saved:]:
            database.save_discovered_job_to_db(title=job["title"], company=job.get("company") or "Example Co",
                                               description=job["description"], location=job.get("location"),
                                               job_url=f"https://jobs.example.com/g{job['id']}", source="Synthetic",
                                               search_details=job.get("search_details"))
        saved = size
        job_matching.clear_caches()
        response, list_cold = _timed(lambda: client.get("/discovered-jobs"))
        # Memory apart: tracemalloc slows Python several times over, so it
        # never runs while a time is taken.
        job_matching.clear_caches()
        tracemalloc.start()
        client.get("/discovered-jobs")
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        row = {"list_cold_ms": _ms(list_cold), "list_cold_peak_python_mb": round(peak / 1024 / 1024, 1),
               "list_kb": round(len(response.content) / 1024, 1), "cached_postings": job_matching.cache_sizes()["jobs"]}
        row["list_warm_ms"] = _median_ms(lambda: client.get("/discovered-jobs"))
        row["dashboard_warm_ms"] = _median_ms(lambda: client.get("/dashboard"))
        assert client.get("/discovered-jobs/1").status_code == 200
        row["job_details_ms"] = _median_ms(lambda: client.get("/discovered-jobs/1"))
        ids = list(range(1, size + 1))
        row["trends_api_discovered_ms"] = _median_ms(lambda: client.post("/job-trends", json={"scope": "discovered"}))
        row["trends_api_current_ms"] = _median_ms(lambda: client.post("/job-trends", json={"scope": "current", "ids": ids}))
        out[str(size)] = row
    return out


def run():
    from evaluation.run_baseline import _make_safe

    _make_safe()
    candidates = dataset.candidates_phase3e("dev")
    first = profile_for(candidates[0])
    out = {"note": "Synthetic data; wall-clock milliseconds on one machine; order of magnitude only. No AI.",
           "engine": {}, "trends_breakdown_1000": None}
    _engine(first, _jobs(10))  # warm up imports and compiled patterns
    for size in SIZES:
        out["engine"][str(size)] = _engine(first, _jobs(size))
    out["trends_breakdown_1000"] = _trends_breakdown(first, _jobs(1000))
    out["trends_split_1000_api"] = TRENDS_SPLIT
    out["before_cache_change_5000"] = BEFORE_CACHE_CHANGE_5000
    out["evidence"] = _evidence(first)
    out["api"] = _api(SIZES)
    return out


def main(argv):
    results = run()
    RESULTS_PATH.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
