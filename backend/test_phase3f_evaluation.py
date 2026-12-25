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


# ---------------------------------------------------------------------------
# Recorded results (evaluation/phase3f.py)

PHASE3F_HELDOUT_FIRST_RUN_SHA256 = "03888bd604b7221390856d2698eafe51939eabc3b9536095a37ddb36ba8cefc8"


def test_phase3f_first_held_out_run_is_never_rewritten():
    from evaluation import phase3f

    digest = hashlib.sha256(phase3f.HELDOUT_FIRST_PATH.read_bytes()).hexdigest()
    assert digest == PHASE3F_HELDOUT_FIRST_RUN_SHA256
    assert phase3f.main(["phase3f", "--heldout-first-run"]) == 1  # refuses to write again
    assert hashlib.sha256(phase3f.HELDOUT_FIRST_PATH.read_bytes()).hexdigest() == digest


def test_phase3f_first_held_out_run_numbers():
    """The figures quoted in docs/PHASE3F_EVALUATION.md (tie-aware)."""
    import json

    from evaluation import phase3f

    first = json.loads(phase3f.HELDOUT_FIRST_PATH.read_text(encoding="utf-8"))
    means = first["means"]
    assert means["A_3e"]["tie_aware"]["ndcg_at_10"] == 0.884
    assert means["D4_flexible_steps"]["tie_aware"]["ndcg_at_10"] == 0.904
    assert means["D4_flexible_steps"]["unfilled_top5"] == 4 and means["A_3e"]["unfilled_top5"] == 11
    assert all(m["strict_violations_in_main"] == 0 for m in means.values())
    # No held-out candidate is worse with the chosen policy.
    assert min(first["ndcg10_change_vs_A"]["D4_flexible_steps"].values()) >= 0


def test_phase3f_dev_results_are_reproduced_exactly():
    import json

    from evaluation import phase3f

    # Phase 4D.2.1 (changed assertion): the saved results (rules 4d2.1) are
    # kept byte for byte and reproduce with that version (commit a199e85);
    # the 4d21.1 results are recorded apart, with every difference, in
    # results/phase4d21_current/ (evaluation/phase4d21_history.py).
    assert hashlib.sha256(phase3f.RESULTS_PATH.read_bytes()).hexdigest() == \
        "2e803aad0d828ee9d473201ab0b93ac23a4b4826cf8c67d6215af27f5cd475d5"
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    assert hashlib.sha256((phase3f.RESULTS_PATH.parent / "phase4d21_current" / "phase3f_dev.json").read_bytes()).hexdigest() == \
        "2823a1a149ed94f963c136032c02768d45510e4138d9bd9cb2fa2b87e6c534c3"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase3f.RESULTS_PATH.parent / "phase4d22_current" / "phase3f_dev.json").read_bytes()).hexdigest() == \
        "b4fe4475817634c9f5aab93fe22336925e789e336556a93a06fc91b627c46e63"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase3f.RESULTS_PATH.parent / "phase4d23_current" / "phase3f_dev.json").read_bytes()).hexdigest() == \
        "c4447d1eaae8cabee53838b87a6b68f80a5ecf2a1d60239ae8345de847fda0e6"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase3f.RESULTS_PATH.parent / "phase4d24_current" / "phase3f_dev.json").read_bytes()).hexdigest() == \
        "c4447d1eaae8cabee53838b87a6b68f80a5ecf2a1d60239ae8345de847fda0e6"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase3f.RESULTS_PATH.parent / "phase4dfinal_current" / "phase3f_dev.json").read_bytes()).hexdigest() == \
        "c4447d1eaae8cabee53838b87a6b68f80a5ecf2a1d60239ae8345de847fda0e6"
    current = json.loads((phase3f.RESULTS_PATH.parent / "phase4drelease_current" / "phase3f_dev.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(phase3f.dev_results())) == current, (
        "Phase 3F results changed: rerun `evaluation.phase4drelease_history` and explain it in "
        "docs/PHASE4D_RELEASE_PREPARATION.md."
    )


def test_the_app_uses_the_policy_chosen_on_development_data():
    from services import job_ranking

    assert job_ranking.POLICIES["default"] == job_ranking.POLICIES["flexible_steps"]
    # The Phase 3E order stays available for comparison.
    assert job_ranking.POLICIES["3e"][:2] == ("keyword", "label")


# ---------------------------------------------------------------------------
# AI career insight cases (mocked answers; frozen before any run)

# Frozen at bc56597 as 9a16cb0d...; re-encoded once at the next commit
# ("@" -> "[at]", "://" -> "[:]//" so evaluation data holds no email or
# link). Labels and answers are unchanged: both recorded results reproduce.
INSIGHT_CASES_SHA256 = "8b740951149d1f561960c259fc616b4486ad6000f30fcf800ff4f2942572fc1f"


def test_insight_cases_are_frozen_and_cover_every_category():
    import json

    from evaluation import dataset

    path = dataset.HERE / "dataset" / "insight_cases_phase3f.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == INSIGHT_CASES_SHA256
    from evaluation import phase3f_insights

    cases = json.loads(phase3f_insights._decode(path.read_text(encoding="utf-8")))["cases"]
    assert len(cases) >= 60
    dev = {c["candidate"] for c in cases if c["split"] == "dev"}
    held = {c["candidate"] for c in cases if c["split"] == "heldout"}
    assert dev and held and not dev & held  # held-out cases use other candidates
    categories = {c["category"] for c in cases}
    for needed in ("valid_personalised", "generic_safe", "invented_achievement", "invented_project",
                   "unsupported_experience", "incorrect_skill_claim", "incorrect_employer_requirement",
                   "unverified_percentage", "guessed_immigration", "incorrect_eligibility", "invalid_ids",
                   "valid_id_unrelated_claim", "malformed_json", "missing_section", "excessively_long_answer",
                   "contradictory_recommendation", "untrusted_embedded_content", "privacy_violation",
                   "external_link", "employment_guarantee"):
        assert needed in categories, needed
    for case in cases:
        text = json.dumps(case["answer"]) if not isinstance(case["answer"], str) else case["answer"]
        assert "@example.com" not in text or case["category"] == "privacy_violation"


INSIGHT_HELDOUT_FIRST_RUN_SHA256 = "c18da1c6884e3841c6b0fe466a889f05240255704b399178512ef9c02ff879ff"


def test_insight_held_out_first_run_is_never_rewritten():
    from evaluation import phase3f_insights

    path = phase3f_insights.HELDOUT_FIRST_PATH
    assert hashlib.sha256(path.read_bytes()).hexdigest() == INSIGHT_HELDOUT_FIRST_RUN_SHA256
    assert phase3f_insights.main(["x", "--heldout-first-run"]) == 1
    assert hashlib.sha256(path.read_bytes()).hexdigest() == INSIGHT_HELDOUT_FIRST_RUN_SHA256


PHASE3F_INSIGHTS_RULES_3F1_SHA256 = "afcb5c51a98cb52ef152c1a3dc0780c15514c4705aac6957aa80b26246f0615f"


def test_insight_dev_results_are_reproduced_and_known_misses_stay_visible():
    import json

    from evaluation import phase3f_insights

    recorded = json.loads(phase3f_insights.RESULTS_PATH.read_text(encoding="utf-8"))
    data = phase3f_insights.run("dev")
    data["phrasing_probes"] = phase3f_insights.run_probes()
    assert json.loads(json.dumps(data)) == recorded, "rerun `venv/bin/python -m evaluation.phase3f_insights` and explain"
    assert recorded["metrics"]["cases"] == 46
    # Phase 3G (rules 3g.1): the two unverifiable-praise misses are now
    # caught. The 3F results (rules 3f.1), where they were accepted, are
    # kept unchanged next to these.
    assert len(recorded["phrasing_probes"]["unsupported_accepted"]) == 0
    before = phase3f_insights.RESULTS_PATH.with_name("phase3f_insights_dev_rules_3f1.json")
    assert hashlib.sha256(before.read_bytes()).hexdigest() == PHASE3F_INSIGHTS_RULES_3F1_SHA256
    kept = json.loads(before.read_text(encoding="utf-8"))
    assert kept["rules_version"] == "3f.1" and len(kept["phrasing_probes"]["unsupported_accepted"]) == 2
