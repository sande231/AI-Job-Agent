"""
Phase 3E evaluation data: 20 synthetic candidates and 80 synthetic jobs
with relevance grades, all written before any Phase 3E matching or ranking
rule existed. Every Phase 3E data and label file is frozen: the grades may
never be changed to improve a ranking. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3E_FROZEN_SHA256 = {
    "dataset/candidates_phase3e_dev.json": "73a5859fa149e244812fbedfedb0e7380239c7e9306e7667a403ad8453525d2f",
    "dataset/candidates_phase3e_heldout.json": "e28dd7eeaf8b3131f00837a89a360bfbd3779e087e8acc766f142173554e053c",
    "dataset/jobs_phase3e_dev.json": "2801b56ee9eb73d99f727e9987cde9efaa9de23ca2ade221599935609288558b",
    "dataset/jobs_phase3e_heldout.json": "9c3931444b6a3daf5348f1cf3fb811f65b28616edacc25ffd1c41ce9a6eb318a",
    "ground_truth/phase3e_relevance_guide.md": "17831e958a303c5dbc7638d430c9c91dbdb255f002692f71aa562190ce8f5d11",
    "ground_truth/preference_expectations_phase3e.json": "f21931670db354e1b46bbbf1429b934b4cd6bd5cdf40b6232a876ba81d431bf3",
    "ground_truth/relevance_phase3e.json": "90f2689bd785a47b22d67c84dc68e967ad8a01907dde89e1090f8f7e50ddf156",
}


def test_phase3e_data_and_labels_are_unchanged():
    for name, digest in PHASE3E_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3e_sizes_and_splits_do_not_overlap():
    dev_c, held_c = dataset.candidates_phase3e("dev"), dataset.candidates_phase3e("heldout")
    dev_j, held_j = dataset.jobs_phase3e("dev"), dataset.jobs_phase3e("heldout")
    assert len(dev_c) + len(held_c) >= 20 and len(dev_j) + len(held_j) >= 80
    assert not {c["id"] for c in dev_c} & {c["id"] for c in held_c}
    assert not {j["id"] for j in dev_j} & {j["id"] for j in held_j}
    splits = dataset.relevance_phase3e_document()["splits"]
    assert splits["dev"]["candidates"] == [c["id"] for c in dev_c]
    assert splits["heldout"]["jobs"] == [j["id"] for j in held_j]


def test_phase3e_every_candidate_has_relevant_and_irrelevant_jobs():
    grades = dataset.relevance_phase3e()
    assert len(grades) == 20
    for candidate_id, by_job in grades.items():
        assert len(by_job) == 80
        assert any(g >= 2 for g in by_job.values()), candidate_id
        assert sum(1 for g in by_job.values() if g == 0) >= 40, candidate_id


def test_phase3e_covers_the_required_groups():
    groups = {c["group"] for split in dataset.PHASE3E_SPLITS for c in dataset.candidates_phase3e(split)}
    assert {"student", "recent_graduate", "career_changer", "experienced", "nontechnical",
            "keyword_heavy", "incomplete"} <= groups


def test_phase3e_preference_expectations_refer_to_known_ids():
    grades = dataset.relevance_phase3e()
    for item in dataset.preference_expectations_phase3e():
        assert item["candidate"] in grades and item["job"] in grades[item["candidate"]]
        assert item["expected"] in ("aligned", "conflict", "uncertain")


def test_phase3e_data_holds_no_personal_details():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
    for split in dataset.PHASE3E_SPLITS:
        for candidate in dataset.candidates_phase3e(split):
            text = candidate["resume_text"] + str(candidate["profile"])
            assert not email.search(text) and not phone.search(text) and "http" not in text
            if candidate["resume_text"]:
                assert candidate["resume_text"].startswith(f"Synthetic Candidate {candidate['id']}\n")
        for job in dataset.jobs_phase3e(split):
            assert job["job_url"].startswith("https://jobs.example.com/")
            assert not email.search(job["description"]) and not phone.search(job["description"])
