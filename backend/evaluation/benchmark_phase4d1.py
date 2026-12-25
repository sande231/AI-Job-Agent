"""
Phase 4D.1 benchmark: Phase 4D (commit 9a4c9a7) and Phase 4D.1 on the same
synthetic answers as the Phase 4D benchmark (no network, no real data, no AI).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4d1 OUT.json [--backend DIR] [--runs 3]

--backend measures another copy of the backend (9a4c9a7, extracted with
git archive) on this machine with the same Python and the same inputs.

Per size (100 ... 20,000 saved postings), everything the Phase 4D benchmark
measures (benchmark_phase4d.one_run: Find & Save, the full-1 and compact-1
lists, details, dashboard, trends, duplicate review, grouping, GET /sources,
hide and restore), and the salary reading:
- salary_saved_ms: salary.statements() for every saved posting (the pay each
  details view shows), the posting reader's caches cleared first
- pay_text_ms: the posting reader on `size` pay-heavy texts (the 107 Phase 4D.1
  dev postings, repeated), the same texts for both versions
- pay_text_statements: how many pay statements it found (not a speed measure)

Safety: as the Phase 4D benchmark (JOB_AGENT_TESTING=1, a new temporary
folder for every run, no .env, requests.get replaced, no AI).
"""

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

SIZES = (100, 1000, 5000, 10000, 20000)
DEV = Path(__file__).resolve().parent / "dataset" / "salary_phase4d1_dev.json"


def clear_reader_caches():
    from services import job_understanding
    for name in dir(job_understanding):
        cache_clear = getattr(getattr(job_understanding, name), "cache_clear", None)
        if callable(cache_clear):
            cache_clear()


def one_run(size, cases):
    from evaluation.benchmark_phase4d import one_run as phase4d_run

    out = phase4d_run(size)
    from database import database
    from services import job_matching, salary
    from services.job_understanding import understand_posting

    jobs = database.get_discovered_jobs_from_db()
    job_matching.clear_caches()
    clear_reader_caches()
    start = time.perf_counter()
    for job in jobs:
        salary.statements(job)
    out["salary_saved_ms"] = round((time.perf_counter() - start) * 1000, 2)

    texts = [cases[index % len(cases)] for index in range(size)]
    clear_reader_caches()
    found = 0
    start = time.perf_counter()
    for case in texts:
        found += len(understand_posting(case["title"], case["description"], {}, location=case.get("location"))
                     ["compensation"])
    out["pay_text_ms"] = round((time.perf_counter() - start) * 1000, 2)
    out["pay_text_statements"] = found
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

    # The single postings (multi-source cases have one text per source).
    cases = [case for case in json.loads(DEV.read_text(encoding="utf-8"))["cases"] if "description" in case]
    here = Path(__file__).resolve().parent.parent
    backend = Path(args.backend).resolve() if args.backend else here
    out_path = Path(args.out).resolve()
    if args.backend:
        sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != here]
        # The benchmark helpers (benchmark_phase4c/4d, unchanged since 4D) come from this copy.
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4d1-bench-"))
    import logging
    logging.disable(logging.CRITICAL)

    from services import job_discovery_service as jds
    assert Path(jds.__file__).resolve().is_relative_to(backend), "measuring the wrong copy"
    from evaluation.benchmark_phase4c import raise_limits
    raise_limits(jds)
    from services import job_understanding
    label = f"rules {job_understanding.RULES_VERSION}"

    results = {}
    for size in [int(s) for s in args.sizes.split(",")]:
        count = args.runs if size < 10000 else 1
        runs = [one_run(size, cases) for _ in range(count)]
        merged = {}
        for key in runs[0]:
            values = [run[key] for run in runs]
            merged[key] = round(statistics.median(values), 2) if isinstance(values[0], (int, float)) else values[0]
        merged["runs"] = count
        results[str(size)] = merged
        print(label, size, {k: merged[k] for k in ("save_new_ms", "compact_ms", "salary_saved_ms", "pay_text_ms")},
              flush=True)
        out_path.write_text(json.dumps({"backend": label, "python": sys.version.split()[0], "runs": args.runs,
                                        "results": results}, indent=1) + "\n")


if __name__ == "__main__":
    main_cli()
