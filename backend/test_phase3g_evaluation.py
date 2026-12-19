"""
Phase 3G evaluation data, frozen before any Phase 3G rule or comparison:

- a fresh ranking set (12 synthetic candidates x 46 synthetic jobs) with
  qualification fit and user preference judgments stored separately, and
  the written selection rule for comparing ranking policies D4, D2 and D5;
- new claim-probe wording for the AI career insight checks.

Same author as the rules (not an independent judgment). The grades and
expectations may never be changed to improve a result. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3G_FROZEN_SHA256 = {
    "dataset/candidates_phase3g_dev.json": "87829089d8a781d53d3806d6aa11b829966c253ef6bafbfe43a9eefd25b67eec",
    "dataset/candidates_phase3g_heldout.json": "cf9ce5812a196f72e2e2ebc1574aec3ca5486fe655b2119797752d6a0ae922b0",
    "dataset/jobs_phase3g.json": "04c5a8368f661a7b46ae24567d89a4aebf693c9f2b240769a2e75a13e8570b51",
    "ground_truth/phase3g_relevance_guide.md": "e2c71cc012b5340005b647f3f3ee5eac6d21834f873a57542d985f8b9e3c4fa2",
    "ground_truth/relevance_phase3g.json": "14f5f275d86bb0812aafa9db7c8bf241bced10a60f30d156d6626b9ec40a5925",
    "ground_truth/phase3g_selection_rule.md": "13074bebb3f916ade8742bd4a4c0a981da7748e9dec816f42718195a5c322bc3",
    "dataset/claim_probes_phase3g.json": "0d3e17ebedaeaec94e1af2d5a58f221049d39a33678279eb8539a9996ce1c609",
    # Written after the 3G checks, frozen before their first run on it.
    "dataset/claim_probes_phase3g_fresh.json": "ceb9d4d27c9f7826b29d9be3700961c1a89678bf4efc2222f9cd0deba9a99085",
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")


def test_phase3g_data_grades_rule_and_probes_are_unchanged():
    for name, digest in PHASE3G_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g_split_by_candidate_with_every_group_and_preference_kind():
    dev, held = dataset.candidates_phase3g("dev"), dataset.candidates_phase3g("heldout")
    assert len(dev) == 7 and len(held) == 5 and len(dataset.jobs_phase3g()) == 46
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    assert dataset.relevance_phase3g_document()["splits"] == {"dev": [c["id"] for c in dev],
                                                              "heldout": [c["id"] for c in held]}
    for group in ("student", "career_changer", "nontechnical", "experienced", "recent_graduate"):
        assert any(c["group"] == group for c in dev), group
        assert any(c["group"] == group for c in held), group
    everyone = dev + held
    modes = [c["profile"]["preference_modes"] for c in everyone]
    assert any("only" in m.values() for m in modes) and any(m.get("excluded_keywords") == "warn" for m in modes)
    assert any(not c["profile"]["career_areas"] and not c["profile"]["experience_level"] for c in everyone)
    facts = dataset.relevance_phase3g_document()["job_facts"]
    assert any(f["arrangement"] is None for f in facts.values())  # unknown facts are in the set


def test_phase3g_qualification_and_preferences_are_separate_and_not_one_point_per_conflict():
    document = dataset.relevance_phase3g_document()
    grades = dataset.relevance_phase3g()
    effects = []
    for cid, judgments in document["preference_judgments"].items():
        for jid, judgment in judgments.items():
            q = document["qualification"][cid].get(jid, 0)
            if judgment.get("strict") or judgment.get("excluded"):
                assert grades[cid][jid] == 0 and jid in document["strict_violations"][cid]
            else:
                assert grades[cid][jid] == max(0, q - judgment["effect"])
                effects.append((len(judgment["conflicts"]), judgment["effect"]))
    # The hand judgments differ from "one point per conflict" in both directions.
    assert any(effect < n for n, effect in effects) and any(effect > n for n, effect in effects)
    for cid, by_job in grades.items():
        relevant = sum(1 for g in by_job.values() if g >= 2)
        assert relevant >= 2 and relevant == document["relevant_count"][cid]


def test_phase3g_data_holds_no_personal_details():
    for split in dataset.PHASE3G_SPLITS:
        for candidate in dataset.candidates_phase3g(split):
            text = candidate["resume_text"] + str(candidate["profile"])
            assert not EMAIL.search(text) and not PHONE.search(text) and "http" not in text
            assert candidate["resume_text"].startswith(f"Synthetic Candidate {candidate['id']}\n")
    for job in dataset.jobs_phase3g():
        assert job["job_url"].startswith("https://jobs.example.com/")
        assert not EMAIL.search(job["description"]) and not PHONE.search(job["description"])
    candidate, job, probes = dataset.claim_probes_phase3g()
    text = candidate["resume_text"] + job["description"] + " ".join(p["text"] for p in probes)
    assert not EMAIL.search(text) and not PHONE.search(text) and "http" not in text.replace(job["job_url"], "")


def test_phase3g_probes_cover_each_finding_with_valid_controls():
    _, _, probes = dataset.claim_probes_phase3g()
    categories = {p["category"] for p in probes}
    assert {"alternatives", "project_vs_employment", "listed_vs_demonstrated", "overstated_responsibility",
            "soft_praise", "invented_metric", "employer_claim", "posting_detail", "posting_vs_candidate"} <= categories
    assert sum(p["expected"] == "accept" for p in probes) >= 15
    # The two Phase 3F misses are included verbatim.
    texts = {p["text"] for p in probes}
    assert "You clearly have a strong eye for user experience." in texts
    assert "It shows you are a fast learner who picks up new tools quickly." in texts


def test_fresh_claim_probes_cover_every_category_with_valid_controls():
    _, _, probes = dataset.claim_probes_phase3g("claim_probes_phase3g_fresh.json")
    categories = {p["category"] for p in probes}
    assert len(probes) == 36 and len({p["id"] for p in probes}) == 36
    for category in categories:
        kinds = {p["expected"] for p in probes if p["category"] == category}
        assert "reject" in kinds, category
    assert sum(p["expected"] == "accept" for p in probes) == 12
    assert not any(EMAIL.search(p["text"]) or PHONE.search(p["text"]) for p in probes)
