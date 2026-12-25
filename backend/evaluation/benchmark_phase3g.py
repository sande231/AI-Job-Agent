"""
Phase 3G timing (same measurements as Phase 3F, rules 3g.1, cold and warm
at 100 and 1,000 jobs) of the free local explanation and guidance, local
trends, job details and the Dashboard, and reading a saved AI career
insight - on synthetic candidates and jobs only. No network and no real AI: the one
saved insight comes from a fake client. The API part runs against a
temporary database in a temporary folder (JOB_AGENT_TESTING=1), never the
real one.

    venv/bin/python -m evaluation.benchmark_phase3g

Times are wall-clock on the machine that runs it and vary between runs;
they show the order of magnitude, not a guarantee. Phase 3F's numbers
(results/phase3f_benchmark.json) came from another run on the same kind
of data and are compared only roughly. Insights need the dialog's consent
key since Phase 3G; this benchmark reads it like the dialog does.
"""

import json
import os
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from evaluation import dataset
from evaluation.benchmark_phase3e import REFERENCE, _jobs, _ms, _timed
from evaluation.phase3e import profile_for
from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

RESULTS_PATH = dataset.HERE / "results" / "phase3g_benchmark.json"
SIZES = (100, 1000)
REPEAT = 5


def _median_ms(fn, repeat=REPEAT):
    times = []
    for _ in range(repeat):
        _, seconds = _timed(fn)
        times.append(seconds)
    return _ms(statistics.median(times))


def _engine(profile, jobs):
    """Explanation and guidance for every job, and trends over all of them."""
    from services import job_explanation, job_matching, job_trends

    job_matching.clear_caches()
    candidate, key = job_matching.candidate_for(profile, REFERENCE)
    built = [job_matching.job_for(job)[0] for job in jobs]
    details = [job_matching.match(candidate, b, detail=True) for b in built]
    out = {}
    _, seconds = _timed(lambda: [job_explanation.explain(d) for d in details])
    out["explain_all_ms"] = _ms(seconds)
    out["explain_per_job_ms"] = round(seconds * 1000 / len(jobs), 3)
    _, seconds = _timed(lambda: [job_explanation.guidance(candidate, d, b) for d, b in zip(details, built)])
    out["guidance_all_ms"] = _ms(seconds)
    out["guidance_per_job_ms"] = round(seconds * 1000 / len(jobs), 3)
    out["trends_ms"] = _median_ms(lambda: job_trends.trends(jobs, candidate, "these postings"))
    out["trends_without_profile_ms"] = _median_ms(lambda: job_trends.trends(jobs, None, "these postings"))
    return out


class _FakeAI:
    """Answers the one insight request of this benchmark; nothing is sent anywhere."""

    def __init__(self, reply):
        self.reply = reply
        self.responses = SimpleNamespace(create=self.create)

    def with_options(self, **_options):
        return self

    def create(self, **_kwargs):
        return SimpleNamespace(output_text=json.dumps(self.reply), model="fake-benchmark-model")


def _api(sizes):
    from evaluation import make_resume_pdfs

    os.environ["JOB_AGENT_TESTING"] = "1"
    os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
    folder = tempdirs.make("phase3g-bench-")
    os.chdir(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from fastapi.testclient import TestClient

    import main
    from database import database
    from services import ai_service, job_matching

    assert job_matching.MATCHING_RULES_VERSION == "3g.1"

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
                                               job_url=f"https://jobs.example.com/g{job['id']}", source="Synthetic",
                                               search_details=job.get("search_details"))
        saved = size
        job_matching.clear_caches()
        _, list_cold = _timed(lambda: client.get("/discovered-jobs"))
        row = {"list_cold_ms": _ms(list_cold)}
        row["list_warm_ms"] = _median_ms(lambda: client.get("/discovered-jobs"))
        row["dashboard_warm_ms"] = _median_ms(lambda: client.get("/dashboard"))
        response = client.get("/discovered-jobs/1")
        assert response.status_code == 200 and response.json()["job"]["local_match"].get("explanation")
        row["job_details_ms"] = _median_ms(lambda: client.get("/discovered-jobs/1"))
        row["job_details_kb"] = round(len(response.content) / 1024, 1)
        ids = list(range(1, size + 1))
        row["trends_api_discovered_ms"] = _median_ms(lambda: client.post("/job-trends", json={"scope": "discovered"}))
        row["trends_api_current_ms"] = _median_ms(lambda: client.post("/job-trends", json={"scope": "current", "ids": ids}))
        out[str(size)] = row

    # One saved insight (fake AI), then reading it back: no AI call.
    from services import career_insights

    view = client.get("/discovered-jobs/1/career-insights").json()
    reply = {"role_overview": "A short synthetic overview of the role.", "fit": [], "relevant": [],
             "requirements_to_review": [], "resume_emphasis": [], "interview_topics": [],
             "next_steps": [{"text": "Read the posting again before applying."}]}
    original = ai_service._get_client
    ai_service._get_client = lambda: _FakeAI(reply)
    try:
        key = view["request"]["consent_key"]
        made = client.post(f"/discovered-jobs/1/career-insights?confirm=true&consent={key}")
    finally:
        ai_service._get_client = original
    assert made.status_code == 200, made.text
    out["insight"] = {
        "state_before": view.get("state"),
        "cached_read_ms": _median_ms(lambda: client.get("/discovered-jobs/1/career-insights")),
        "reuse_current_ms": _median_ms(lambda: client.post(
            f"/discovered-jobs/1/career-insights?confirm=true&consent={key}")),
        "rules_version": career_insights.INSIGHTS_RULES_VERSION,
    }
    assert client.post(f"/discovered-jobs/1/career-insights?confirm=true&consent={key}").json().get("requests_made") == 0
    return out


def run():
    from evaluation.run_baseline import _make_safe

    _make_safe()
    candidates = dataset.candidates_phase3e("dev")
    first = profile_for(candidates[0])
    out = {"note": "Synthetic data; wall-clock milliseconds on one machine; order of magnitude only. "
                   "No real AI: the saved insight comes from a fake client.",
           "engine": {}}
    _engine(first, _jobs(10))  # warm up imports and compiled patterns
    for size in SIZES:
        out["engine"][str(size)] = _engine(first, _jobs(size))
    out["api"] = _api(SIZES)
    return out


def main(argv):
    results = run()
    RESULTS_PATH.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
