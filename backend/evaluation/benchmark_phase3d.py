"""
Phase 3D timing and memory of the resume reading (understand_resume), the
evidence view (candidate_evidence) and PDF reading (extract_pdf), on
synthetic resumes only. No network, no AI, nothing stored.

    venv/bin/python -m evaluation.benchmark_phase3d

Times are wall-clock on the machine that runs it and vary between runs;
they show the order of magnitude, not a guarantee.
"""

import io
import json
import sys
import time
import tracemalloc
from datetime import date

from evaluation import dataset, make_resume_pdfs
from services.candidate_evidence import candidate_evidence, profile_skills_from_resume
from services.resume_parser import extract_pdf
from services.resume_understanding import understand_resume
from services.skill_catalog import catalog

REFERENCE = date(2026, 12, 1)
RESULTS_PATH = dataset.HERE / "results" / "phase3d_benchmark.json"


def _texts():
    return [r["text"] for split in ("dev", "heldout") for r in dataset.resumes_phase3d(split)]


def _profile(text):
    return {"resume_text": text, "skills": profile_skills_from_resume(text, understand_resume(text, REFERENCE))}


def _seconds(fn, items, repeat):
    started = time.perf_counter()
    for _ in range(repeat):
        for item in items:
            fn(item)
    return (time.perf_counter() - started) / repeat


def _peak(fn, item):
    tracemalloc.start()
    fn(item)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return round(peak / 1024 / 1024, 2)


def _many_skills_resume(count):
    names = [item["name"] for item in catalog()][:count]
    bullets = [f"- Built a reporting service with {a} and {b}" for a, b in zip(names[0::2], names[1::2])][: count // 4]
    return "\n".join(["Synthetic Candidate B1", "EXPERIENCE", "Software Developer, Example Systems, Mar 2021 – Present",
                      *bullets, "SKILLS", ", ".join(names)])


def run():
    texts = _texts()
    understand_resume(texts[0], REFERENCE)  # warm up imports and compiled patterns
    out = {"resumes_in_dataset": len(texts), "reading": {}, "evidence_view": {}}

    for count in (1, 10, 100):
        items = [texts[i % len(texts)] for i in range(count)]
        seconds = _seconds(lambda t: understand_resume(t, REFERENCE), items, 3 if count < 100 else 1)
        out["reading"][str(count)] = {"seconds_total": round(seconds, 3), "ms_per_resume": round(seconds * 1000 / count, 2)}
        profiles = [_profile(t) for t in items]
        seconds = _seconds(lambda p: candidate_evidence(p, REFERENCE), profiles, 3 if count < 100 else 1)
        out["evidence_view"][str(count)] = {"seconds_total": round(seconds, 3), "ms_per_resume": round(seconds * 1000 / count, 2)}

    longest = max(texts, key=len)
    long_texts = {
        "3_resumes_joined": "\n".join(texts[:3]),
        "10x_longest": "\n".join([longest] * 10),
        "40x_longest": "\n".join([longest] * 40),
    }
    out["long_resumes"] = {}
    for label, text in long_texts.items():
        seconds = _seconds(lambda t: candidate_evidence(_profile(t), REFERENCE), [text], 1)
        out["long_resumes"][label] = {
            "words": len(text.split()), "evidence_view_ms": round(seconds * 1000, 1),
            "peak_memory_mb": _peak(lambda t: candidate_evidence(_profile(t), REFERENCE), text),
        }

    many = _many_skills_resume(150)
    reading = understand_resume(many, REFERENCE)
    seconds = _seconds(lambda t: candidate_evidence(_profile(t), REFERENCE), [many], 3)
    out["many_skills"] = {
        "skills_listed": 150, "skills_recognised": len(reading["skills"]),
        "evidence_view_ms": round(seconds * 1000, 1), "peak_memory_mb": _peak(lambda t: candidate_evidence(_profile(t), REFERENCE), many),
    }

    headings = {"EXPERIENCE", "SKILLS", "EDUCATION", "PROJECTS"}
    pdfs = {
        "dataset_multi_page": dataset.resume_pdf_path_phase3d("R06_multi_page.pdf").read_bytes()
        if dataset.resume_pdf_path_phase3d("R06_multi_page.pdf").exists() else None,
        "synthetic_long": make_resume_pdfs.one_column("\n".join([longest] * 24), headings),
    }
    out["pdf"] = {}
    for label, data in pdfs.items():
        if data is None:
            continue
        found = extract_pdf(io.BytesIO(data))
        seconds = _seconds(lambda d: extract_pdf(io.BytesIO(d)), [data], 3)
        out["pdf"][label] = {"pages": found["pages"], "bytes": len(data), "extract_ms": round(seconds * 1000, 1),
                             "peak_memory_mb": _peak(lambda d: extract_pdf(io.BytesIO(d)), data)}
    return out


def main(argv):
    results = run()
    RESULTS_PATH.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
