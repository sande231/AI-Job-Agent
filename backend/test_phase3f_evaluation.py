"""
Phase 3F ranking evaluation data: 15 fresh synthetic candidates and 60
fresh synthetic jobs, graded before any Phase 3F matching or ranking
change (same author - not an independent judgment). Frozen: the grades
may never be changed to improve a ranking. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3F_FROZEN_SHA256 = {
    "dataset/candidates_phase3f_dev.json": "9432d6feb63eb3dc4c8f06bef9c834e5a9eb9953e27debaf2475e89dbf2cd38e",
    "dataset/candidates_phase3f_heldout.json": "a925063a26c11e1cf3f00418f1f203ae213e996fa9dba02e944e7c6c6cf9f765",
    "dataset/jobs_phase3f.json": "01c436671dc52c23f25ca58c66db2a08aac44cc861ac123f0f81a58cc0940967",
    "ground_truth/phase3f_relevance_guide.md": "9c4835ee73f079a5491899a01f89bbda504c756c54c9aed4f018c747b0316307",
    "ground_truth/relevance_phase3f.json": "442575e8f43cf0703036f4dffd7d4f4b9148726395aaaf0436c01b46ffbb7566",
}


def test_phase3f_data_and_grades_are_unchanged():
    for name, digest in PHASE3F_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3f_sizes_splits_and_groups():
    dev, held = dataset.candidates_phase3f("dev"), dataset.candidates_phase3f("heldout")
    jobs = dataset.jobs_phase3f()
    assert len(dev) + len(held) >= 15 and len(jobs) >= 60
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    splits = dataset.relevance_phase3f_document()["splits"]
    assert splits == {"dev": [c["id"] for c in dev], "heldout": [c["id"] for c in held]}
    groups = {c["group"] for c in dev + held}
    assert {"student", "recent_graduate", "experienced", "career_changer", "nontechnical"} <= groups
    modes = [c["profile"].get("preference_modes") or {} for c in dev + held]
    assert any(m.get("preferred_locations") == "only" for m in modes)
    assert any(m.get("employment_types") == "only" for m in modes)
    assert any(not c["profile"]["preferred_locations"] and not c["profile"]["work_arrangements"] for c in dev + held)


def test_phase3f_every_candidate_has_relevant_jobs_and_a_ceiling():
    grades = dataset.relevance_phase3f()
    document = dataset.relevance_phase3f_document()
    for candidate_id, by_job in grades.items():
        assert len(by_job) == 60
        relevant = sum(1 for g in by_job.values() if g >= 2)
        assert relevant >= 1 and relevant == document["relevant_count"][candidate_id]
        # A strictly filtered job is never relevant.
        assert all(by_job[j] == 0 for j in document["strict_violations"][candidate_id])


def test_phase3f_data_holds_no_personal_details():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
    for split in dataset.PHASE3F_SPLITS:
        for candidate in dataset.candidates_phase3f(split):
            text = candidate["resume_text"] + str(candidate["profile"])
            assert not email.search(text) and not phone.search(text) and "http" not in text
            assert candidate["resume_text"].startswith(f"Synthetic Candidate {candidate['id']}\n")
    for job in dataset.jobs_phase3f():
        assert job["job_url"].startswith("https://jobs.example.com/")
        assert not email.search(job["description"]) and not phone.search(job["description"])
