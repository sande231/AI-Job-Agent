"""
Phase 3E timing of local matching and ranking, on synthetic candidates
and jobs only. No network, no AI; the API part runs against a temporary
database in a temporary folder (JOB_AGENT_TESTING=1), never the real one.

    venv/bin/python -m evaluation.benchmark_phase3e

"Cold" = the matching caches are empty (every posting read, every match
worked out); "warm" = the same request again (cached postings and
results). Times are wall-clock on the machine that runs it and vary
between runs; they show the order of magnitude, not a guarantee.
"""

import json
import os
import sys
import time
import tracemalloc
from pathlib import Path

from evaluation import dataset
from evaluation.phase3e import profile_for
from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

REFERENCE = "2026-12-01"
RESULTS_PATH = dataset.HERE / "results" / "phase3e_benchmark.json"
SIZES = (44, 100, 500, 1000)


def _jobs(count, long=False):
    """count distinct postings: the 80 synthetic ones, each repeated with a different reference line."""
    base = dataset.jobs_phase3e("dev") + dataset.jobs_phase3e("heldout")
    jobs = []
    for index in range(count):
        job = dict(base[index % len(base)])
        text = job["description"] * (8 if long else 1)
        job["description"] = f"{text}\nReference R{index:05d}."
        job["id"] = index + 1
        jobs.append(job)
    return jobs


def _ms(seconds):
    return round(seconds * 1000, 1)


def _timed(fn):
    started = time.perf_counter()
    value = fn()
    return value, time.perf_counter() - started


def _engine(profile, jobs):
    """Cold and warm in-process timings with a breakdown."""
    from services import job_matching, job_ranking

    job_matching.clear_caches()
    out = {}
    candidate_key, seconds = _timed(lambda: job_matching.candidate_for(profile, REFERENCE))
    candidate, key = candidate_key
    out["candidate_evidence_ms"] = _ms(seconds)
    _, seconds = _timed(lambda: [job_matching.job_for(job) for job in jobs])
    out["read_postings_ms"] = _ms(seconds)
    results, seconds = _timed(lambda: [(job["id"], None, dict(job_matching.match_saved(candidate, key, job)))
                                       for job in jobs])
    out["match_ms"] = _ms(seconds)
    _, seconds = _timed(lambda: job_ranking.rank(results))
    out["rank_ms"] = _ms(seconds)
    public = [{k: v for k, v in r.items() if not k.startswith("_")} for _, _, r in results]
    _, seconds = _timed(lambda: json.dumps(public))
    out["serialize_ms"] = _ms(seconds)
    out["cold_total_ms"] = round(sum(out.values()), 1)

    def warm():
        c, k = job_matching.candidate_for(profile, REFERENCE)
        items = [(job["id"], None, dict(job_matching.match_saved(c, k, job))) for job in jobs]
        job_ranking.rank(items)
        json.dumps([{key: v for key, v in r.items() if not key.startswith("_")} for _, _, r in items])

    _, seconds = _timed(warm)
    out["warm_total_ms"] = _ms(seconds)
    _, seconds = _timed(lambda: job_matching.match(candidate, job_matching.job_for(jobs[0])[0], detail=True))
    out["one_job_detail_ms"] = _ms(seconds)
    out["response_kb"] = round(len(json.dumps(public)) / 1024, 1)
    return out


def _peak(fn):
    tracemalloc.start()
    fn()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return round(peak / 1024 / 1024, 1)


def _many_skills_profile():
    from services.skill_catalog import catalog

    names = [item["name"] for item in catalog()][:120]
    bullets = [f"- Built a reporting service with {a} and {b}" for a, b in zip(names[0::2], names[1::2])][:30]
    text = "\n".join(["Synthetic Candidate B2", "EXPERIENCE", "Software Developer, Example Systems, Mar 2021 - Present",
                      *bullets, "SKILLS", ", ".join(names)])
    return {"resume_text": text, "skills": names, "evidence_review": {}, "skill_sources": {}}


def _api(sizes):
    """GET /discovered-jobs and /dashboard against a temporary database (cold, then warm)."""
    from evaluation import make_resume_pdfs

    os.environ["JOB_AGENT_TESTING"] = "1"
    folder = tempdirs.make("phase3e-bench-")
    os.chdir(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fastapi.testclient import TestClient

    import main
    from database import database
    from services import job_matching

    candidate = dataset.candidates_phase3e("dev")[0]
    client = TestClient(main.app)
    pdf = make_resume_pdfs.one_column(candidate["resume_text"], {"EXPERIENCE", "SKILLS", "EDUCATION", "PROJECTS"})
    assert client.post("/upload-resume", files={"file": ("resume.pdf", pdf, "application/pdf")}).status_code == 200
    out = {}
    saved = 0
    for size in sizes:
        for job in _jobs(size)[saved:]:
            database.save_discovered_job_to_db(title=job["title"], company=job.get("company") or "Example Co",
                                               description=job["description"], location=job.get("location"),
                                               job_url=f"https://jobs.example.com/b{job['id']}", source="Synthetic",
                                               search_details=job.get("search_details"))
        saved = size
        _, db_seconds = _timed(database.get_discovered_jobs_from_db)
        job_matching.clear_caches()
        response, cold = _timed(lambda: client.get("/discovered-jobs"))
        assert response.status_code == 200 and len(response.json()["jobs"]) == size
        _, warm = _timed(lambda: client.get("/discovered-jobs"))
        _, dashboard = _timed(lambda: client.get("/dashboard"))
        _, detail = _timed(lambda: client.get("/discovered-jobs/1"))
        out[str(size)] = {"db_read_ms": _ms(db_seconds), "list_cold_ms": _ms(cold), "list_warm_ms": _ms(warm),
                          "dashboard_warm_ms": _ms(dashboard), "job_details_ms": _ms(detail),
                          "list_response_kb": round(len(response.content) / 1024, 1)}
    return out


def run():
    from evaluation.run_baseline import _make_safe

    _make_safe()
    candidates = dataset.candidates_phase3e("dev") + dataset.candidates_phase3e("heldout")
    profiles = {c["id"]: profile_for(c) for c in candidates}
    first = profiles[candidates[0]["id"]]
    out = {"note": "Synthetic data; wall-clock milliseconds on one machine; order of magnitude only.",
           "one_candidate": {}, "profiles_500_jobs": {}, "stress": {}}
    _engine(first, _jobs(10))  # warm up imports and compiled patterns
    for size in SIZES:
        out["one_candidate"][str(size)] = _engine(first, _jobs(size))
    jobs = _jobs(500)
    for candidate in candidates[:6]:
        row = _engine(profiles[candidate["id"]], jobs)
        out["profiles_500_jobs"][candidate["id"]] = {key: row[key] for key in ("cold_total_ms", "warm_total_ms")}
    out["stress"]["long_descriptions_500"] = _engine(first, _jobs(500, long=True))
    large = dict(first, resume_text="\n".join([first["resume_text"]] * 20))
    out["stress"]["large_resume_500"] = _engine(large, jobs)
    out["stress"]["skills_120_500"] = _engine(_many_skills_profile(), jobs)
    out["stress"]["peak_memory_mb_1000_cold"] = _peak(lambda: _engine(first, _jobs(1000)))
    out["api"] = _api(SIZES)
    return out


def main(argv):
    results = run()
    RESULTS_PATH.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
