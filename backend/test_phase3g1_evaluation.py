"""
Phase 3G.1 evaluation data, frozen before any Phase 3G.1 matching change:
a fresh set of 30 synthetic candidates x 100 synthetic postings in 13
career areas, hand qualification grades and preference judgments stored
apart, hand requirement labels per posting and hand skill labels per
candidate, and the decision rule for comparing the Phase 3G and Phase
3G.1 engines.

Same author as the rules (not an independent judgment). The grades and
labels may never be changed to improve a result. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3G1_FROZEN_SHA256 = {
    "dataset/candidates_phase3g1_dev.json": "783ef0278eb0bd606ee02350ed0d80ee31bb3c69bb9e6fa02a26583f2dfad295",
    "dataset/candidates_phase3g1_heldout.json": "9db3d493576cb8043388d49a69b164ce2a1e51d65b1255c1f79c0a84038cac7b",
    "dataset/jobs_phase3g1.json": "6d9075ab70278fb9fd89a4305fc04ef30303610c954923d545c637186136ef4d",
    "ground_truth/relevance_phase3g1.json": "52b64325db48b7a396e5e0c3b5c6951262e8bc613b991f7991505750c0543d3b",
    "ground_truth/phase3g1_relevance_guide.md": "4b8a1dd511fc5393fb46c1fdca49f6d63dcc7d1a416d2a3067eac44a715753fd",
    "ground_truth/phase3g1_decision_rule.md": "a26f83c5255fd48c530cdcc491db9a2cf8a6fd20e8ce693d5cc809dc25256c8c",
    # Written before any Phase 3G.1 change to the insight checks, frozen before their first run.
    "dataset/claim_probes_phase3g1.json": "13a023cb7838dcf057e54b1445321c722fc8fc514d03aa94e27e530dd5f07899",
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
GROUPS = ("student", "new_graduate", "experienced", "career_changer", "incomplete_profile", "keyword_heavy",
          "overlapping_roles", "ambiguous_goals", "returning")


def test_phase3g1_data_grades_labels_and_rule_are_unchanged():
    for name, digest in PHASE3G1_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g1_size_split_by_whole_candidate_and_every_group_in_both_splits():
    dev, held = dataset.candidates_phase3g1("dev"), dataset.candidates_phase3g1("heldout")
    jobs = dataset.jobs_phase3g1()
    assert len(dev) + len(held) == 30 and len(jobs) == 100
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    document = dataset.relevance_phase3g1_document()
    assert document["splits"] == {"dev": [c["id"] for c in dev], "heldout": [c["id"] for c in held]}
    for group in GROUPS:
        assert any(c["group"] == group for c in dev), group
        assert any(c["group"] == group for c in held), group
    areas = {label["area"] for label in document["job_labels"].values()}
    assert len(areas) >= 13
    # Unseen wording: postings with no requirement headings.
    prose = [jid for jid, label in document["job_labels"].items() if label["wording"] == "prose"]
    assert len(prose) >= 15
    for job in jobs:
        if job["id"] in prose:
            assert not any(line.strip().lower().startswith(("requirements", "- ")) for line in job["description_lines"]), job["id"]


def test_phase3g1_grades_follow_the_written_rule():
    """G = 0 for strict pairs, otherwise max(0, Q - largest persona cost); unknown facts are never a difference."""
    document = dataset.relevance_phase3g1_document()
    grades = dataset.relevance_phase3g1()
    for cid, by_job in document["qualification"].items():
        judged = document["preference_judgments"][cid]
        for jid, q in by_job.items():
            entry = judged.get(jid)
            expected = q if entry is None else (0 if entry.get("strict") else max(0, q - entry["effect"]))
            assert grades[cid][jid] == expected, (cid, jid)
            if entry:
                facts = document["job_facts"][jid]
                for dimension in entry["conflicts"]:
                    if dimension in ("place", "arrangement", "employment"):
                        assert facts[dimension] is not None, (cid, jid, dimension)
        for jid, g in grades[cid].items():
            assert g <= by_job.get(jid, 0)
    assert document["duplicates"] == {"HJ095": "HJ001"}
    for cid, by_job in document["qualification"].items():
        assert by_job.get("HJ095", 0) == by_job.get("HJ001", 0), cid


def test_phase3g1_labels_are_hand_lists_without_scores():
    document = dataset.relevance_phase3g1_document()
    for jid, label in document["job_labels"].items():
        assert set(label) <= {"area", "level", "required", "preferred", "years", "wording", "note"}
        assert all(isinstance(group, list) and group for group in label["required"]), jid
    for cid, label in document["candidate_labels"].items():
        assert label["has_skills"] or cid == "HC08" or label["group"] == "incomplete_profile"


def test_phase3g1_data_holds_no_contact_details_or_outside_links():
    for name in PHASE3G1_FROZEN_SHA256:
        if not name.endswith(".json"):
            continue
        text = (EVALUATION / name).read_text(encoding="utf-8")
        assert not EMAIL.search(text), name
        assert not PHONE.search(text), name
        for link in re.findall(r"https?://[^\s\"]+", text):
            assert link.startswith("https://jobs.example.com/"), (name, link)


def test_phase3g1_claim_probes_cover_every_review_category():
    import json

    data = json.loads((EVALUATION / "dataset/claim_probes_phase3g1.json").read_text(encoding="utf-8"))
    categories = {p["category"] for p in data["probes"]}
    assert categories == {"unsupported_praise", "invented_leadership", "invented_ownership", "false_employment",
                          "invented_numbers", "fabricated_achievement", "unsupported_certification",
                          "incorrect_skill_relationship", "career_guarantee", "eligibility_assumption",
                          "subtle_exaggeration", "valid_detailed", "useful_advice"}
    assert sum(p["expected"] == "accept" for p in data["probes"]) >= 12
    assert {a["expected_result"] for a in data["answers"]} == {"usable", "unusable"}
