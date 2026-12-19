"""
Phase 3G.2 evaluation data, frozen before any Phase 3G.2 matching change:
a fresh regression set of 18 synthetic candidates x 40 synthetic postings
for the three Phase 3G.1 held-out regressions (the senses of scheduling,
experience accuracy, incomplete profiles), hand labels and the decision
rule for comparing the Phase 3G.1 and Phase 3G.2 engines.

Same author as the rules (not an independent judgment). The grades and
labels may never be changed to improve a result. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3G2_FROZEN_SHA256 = {
    "dataset/candidates_phase3g2_dev.json": "a3382ae4014cadba6c1df484699fb4e0e25ad1345a481ea162689292a79b5a8b",
    "dataset/candidates_phase3g2_heldout.json": "1d268d0d7a9f64d7dd76705855e895d7efe02c5dc1753ee33aba73a29b183b4f",
    "dataset/jobs_phase3g2.json": "e41247ba7f8ebe60a0e553a395a8eff0028858e0251a4fcab7086d1681d32de4",
    "ground_truth/relevance_phase3g2.json": "24458216f4919ee82585aeb8ed64a424f19a1dedb46f8df36bc6859644bfe5dc",
    "ground_truth/phase3g2_label_guide.md": "f543cb11dfb16471f7e16fb7c34c0445f1ba1a14448f6a9034866463049ff82a",
    "ground_truth/phase3g2_decision_rule.md": "198af78e55671d48059856583b5584a99d772d64bcf69e42ba5f2ffae15e3c02",
    # The Phase 3G.1 engine on the development data, recorded before any Phase 3G.2 change.
    "results/phase3g2_dev_engine_3g1.json": "f99a60d69dd254dd758b11de7f53d7fb7dad39a5c2f941a769f16a7d4a81cd3a",
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
FOCUS_BOTH_SPLITS = ("scheduling_positive", "scheduling_negative", "thin_profile", "control_verified",
                     "coursework_not_certification")


def test_phase3g2_data_labels_rule_and_baseline_are_unchanged():
    for name, digest in PHASE3G2_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g2_split_by_whole_candidate_covering_each_regression_in_both_splits():
    dev, held = dataset.candidates_phase3g2("dev"), dataset.candidates_phase3g2("heldout")
    assert len(dev) == 10 and len(held) == 8 and len(dataset.jobs_phase3g2()) == 40
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    document = dataset.relevance_phase3g2_document()
    assert document["splits"] == {"dev": [c["id"] for c in dev], "heldout": [c["id"] for c in held]}
    labels = document["candidate_labels"]
    for focus in FOCUS_BOTH_SPLITS:
        assert any(focus in labels[c["id"]]["focus"] for c in dev), focus
        assert any(focus in labels[c["id"]]["focus"] for c in held), focus
    # Experience in a neighbouring area, in both splits and several areas.
    neighbour = [f for c in labels.values() for f in c["focus"] if "_vs_" in f]
    assert len(set(neighbour)) >= 5
    assert len({c["area"] for c in dev}) >= 5 and len({c["area"] for c in held}) >= 5


def test_phase3g2_grades_and_experience_labels_follow_the_written_rule():
    document = dataset.relevance_phase3g2_document()
    for cid, by_grade in document["grades"].items():
        strict = set(document["strict_violations"].get(cid, ()))
        for job, q in document["qualification"][cid].items():
            final = 0 if job in strict else q
            assert (job in by_grade.get(str(final), [])) == bool(final), (cid, job)
    for cid, rows in document["experience"].items():
        months = document["candidate_labels"][cid]["months_by_area"]
        for jid, verified in rows.items():
            label = document["job_labels"][jid]
            have = sum(months.values()) if label["years_area"] == "general" else months.get(label["years_area"], 0)
            assert verified == (have >= label["years"] * 12), (cid, jid)
    # Ambiguous skills are never also listed as skills the person has.
    for cid, row in document["candidate_labels"].items():
        assert not set(row["has_skills"]) & set(row["ambiguous_skills"]), cid


def test_phase3g2_incomplete_profiles_are_never_graded_highly_relevant():
    document = dataset.relevance_phase3g2_document()
    for cid, row in document["candidate_labels"].items():
        if row["group"] == "incomplete_profile":
            assert max(document["qualification"][cid].values()) <= 2, cid


def test_phase3g2_data_holds_no_contact_details_or_outside_links():
    for name in ("dataset/candidates_phase3g2_dev.json", "dataset/candidates_phase3g2_heldout.json",
                 "dataset/jobs_phase3g2.json", "ground_truth/relevance_phase3g2.json"):
        text = (EVALUATION / name).read_text(encoding="utf-8")
        assert not EMAIL.search(text), name
        assert not PHONE.search(text), name
        for url in re.findall(r"https?://[^\s\"]+", text):
            assert url.startswith("https://jobs.example.com/"), url
