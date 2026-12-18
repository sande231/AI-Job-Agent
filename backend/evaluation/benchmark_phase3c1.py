"""
Phase 3C.1 timing and memory of the posting reader (extract_requirements),
on synthetic postings only. No network, no AI, nothing stored.

    venv/bin/python -m evaluation.benchmark_phase3c1

Times are wall-clock on the machine that runs it and vary between runs;
they show the order of magnitude, not a guarantee.
"""

import json
import sys
import time
import tracemalloc

from evaluation import dataset
from services.job_requirements import extract_requirements
from services.skill_catalog import detect_skills


def _postings():
    jobs = dataset.jobs() + dataset.jobs_phase3c() + dataset.jobs_phase3c1("dev") + dataset.jobs_phase3c1("heldout")
    return [(job["title"], job["description"], job.get("location"), job.get("search_details")) for job in jobs]


def _time(postings, repeat=1):
    started = time.perf_counter()
    for _ in range(repeat):
        for title, description, location, details in postings:
            extract_requirements(title, description, details, location)
    return (time.perf_counter() - started) / repeat


def _peak_memory(postings):
    tracemalloc.start()
    for title, description, location, details in postings:
        extract_requirements(title, description, details, location)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


def run():
    base = _postings()
    # Warm up regex compilation and imports so the first size is not penalised.
    _time(base[:5])
    sizes = {}
    for count in (1, 44, 100, 500, 1000):
        postings = [base[i % len(base)] for i in range(count)]
        seconds = _time(postings, repeat=3 if count <= 100 else 1)
        sizes[str(count)] = {
            "seconds_total": round(seconds, 3),
            "ms_per_posting": round(seconds * 1000 / count, 2),
        }

    paragraph = base[0][1]
    long = {}
    for label, text in (
        ("20_000_chars", (paragraph + "\n") * (20_000 // len(paragraph) + 1)),
        ("60_000_chars", (paragraph + "\n") * (60_000 // len(paragraph) + 1)),
        ("1_000_000_chars_unique_lines", "\n".join(
            f"Line {i}: we build tools with Python and talk to customers about item {i}." for i in range(14_000))),
        ("1_000_000_chars_one_line", "word " * 200_000),
        ("html_50_000_chars", "<ul>" + "".join(f"<li>Experience with Python and SQL, item {i}</li>" for i in range(1_100)) + "</ul>"),
    ):
        started = time.perf_counter()
        result = extract_requirements("Engineer", text)
        long[label] = {
            "input_chars": len(text), "seconds": round(time.perf_counter() - started, 3),
            "truncated": result["truncated"],
        }

    # For comparison: the skill detection that already runs for every job.
    started = time.perf_counter()
    for _, description, _, _ in base:
        detect_skills(description)
    detect_ms = (time.perf_counter() - started) * 1000 / len(base)

    return {
        "postings_in_rotation": len(base),
        "by_number_of_postings": sizes,
        "long_descriptions": long,
        "peak_memory_mb_44_postings": round(_peak_memory(base[:44]) / 1_000_000, 2),
        "peak_memory_mb_1000_postings": round(_peak_memory([base[i % len(base)] for i in range(1000)]) / 1_000_000, 2),
        "detect_skills_ms_per_posting": round(detect_ms, 2),
    }


if __name__ == "__main__":
    json.dump(run(), sys.stdout, indent=1)
    print()
