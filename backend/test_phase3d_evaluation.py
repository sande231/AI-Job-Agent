"""
Phase 3D evaluation data: the held-out resumes, labels, cases and PDFs are
frozen (labelled before any Phase 3D rule existed). Synthetic data only.
"""

import hashlib
import json
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3D_FROZEN_SHA256 = {
    "dataset/resumes_phase3d_heldout.json": "09715504aa6d1b31f6cdb06b0d426df603141448ead49eb30c199137b22cc747",
    "ground_truth/resume_labels_phase3d_heldout.json": "d21a5defeab52c08989f6e6c408f28744e66385df2130f45bf1ab64316163f46",
    "ground_truth/resume_cases_phase3d_heldout.json": "5391ece91cfed8b21e3ae48e93c4b6408f0124dceb48fe8336afaca97fe69bbb",
    "ground_truth/phase3d_label_guide.md": "0d7c04f39e2b546e16740b565ef4c6672a1910a6fea968955a941e636f179cec",
    "ground_truth/pdf_outcomes_phase3d.json": "40ef9fa78deb5503b852da71e3da7a6648fb56672bd81403462370ae8024ac19",
    "dataset/pdfs_phase3d.json": "cea6e952bec5549a14faf9f66e82f3604d63119775ffc6cf44bfdabe9cdbfac3",
    "dataset/pdfs_phase3d/T01_two_column.pdf": "8eba4dfed84007d71bbf24a77f490f7fb6c6309e44b57e8f963c693971e27d57",
    "dataset/pdfs_phase3d/T02_multi_page.pdf": "033d2b5ac916ff2083d77e981005536f40afb09d89613ab80ebd17dc83b995e0",
    "dataset/pdfs_phase3d/T03_missing_headings.pdf": "29874a2d390238f912b17b503f1a5be2a22f5ed15f3c400deaf9489ec903b560",
    "dataset/pdfs_phase3d/T05_one_column.pdf": "e8482654d3a931b1e0ecf44fb2e9b08c6b1ffa1be8b0348fb00982b1aa65ad0a",
    "dataset/pdfs_phase3d/T09_unusual_spacing.pdf": "4b96d2f431fa877d626faa52d677ebf218504c52ba4792400b1f7f09e2e3ef1e",
    "dataset/pdfs_phase3d/T12_bullets.pdf": "f53306efd0ac5706423a5f3999748e7550605c5fa54d9ea826cda9083ff48cea",
    "dataset/pdfs_phase3d/heldout_corrupted.pdf": "cadc4bb6c95ae4d61c5db1a11b8aca0a90b722a76ca4be8950d79f3d64a0972b",
    "dataset/pdfs_phase3d/heldout_empty.pdf": "cd0f1be20df2fdf0270a49fba5187625afee1a7b0787b62a095245a64915dd94",
    "dataset/pdfs_phase3d/heldout_image_only.pdf": "2c8a4cf75465c7a6aa05bb7bcd674d43bf5028533d636979c0dc726ee4968a81",
}


def test_phase3d_held_out_files_are_unchanged():
    for name, digest in PHASE3D_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3d_dataset_sizes_and_splits():
    dev, held = dataset.resumes_phase3d("dev"), dataset.resumes_phase3d("heldout")
    assert len(dev) == 20 and len(held) == 12
    assert not {r["id"] for r in dev} & {r["id"] for r in held}
    for split in dataset.PHASE3D_SPLITS:
        labels = dataset.resume_labels_phase3d(split)
        assert set(labels) == {r["id"] for r in dataset.resumes_phase3d(split)}
        assert dataset.resume_reference_date_phase3d(split) == "2026-12-01"
        cases = dataset.resume_cases_phase3d(split)
        for name in ("skill_evidence", "dates", "overlaps", "projects", "education", "certifications", "unsupported", "stuffing"):
            assert cases[name], name


def test_phase3d_labels_use_catalog_names_and_known_kinds():
    from services.skill_catalog import SKILLS

    kinds = {"listed", "keyword_list", "project", "employment", "internship", "research", "teaching", "volunteer",
             "coursework", "certification", "summary"}
    reasons = {"interest", "learning", "negated", "team_context", "planned", "ambiguous"}
    for split in dataset.PHASE3D_SPLITS:
        for rid, label in dataset.resume_labels_phase3d(split).items():
            for skill, found in label["skills"].items():
                assert skill in SKILLS and set(found) <= kinds and found, (rid, skill)
            for skill, reason in label["not_credited"].items():
                assert skill in SKILLS and reason in reasons, (rid, skill)


def test_phase3d_pdfs_exist_for_both_splits_and_have_outcomes():
    outcomes = dataset.resume_pdf_outcomes_phase3d()
    for split in dataset.PHASE3D_SPLITS:
        layouts = {item["layout"] for item in dataset.resume_pdfs_phase3d(split)}
        assert layouts == {"one_column", "two_column", "multi_page", "bullets", "unusual_spacing", "missing_headings",
                           "empty", "image_only", "corrupted"}
        for item in dataset.resume_pdfs_phase3d(split):
            assert dataset.resume_pdf_path_phase3d(item["file"]).exists()
            assert item["file"] in outcomes


def test_phase3d_resumes_hold_no_personal_details():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
    for split in dataset.PHASE3D_SPLITS:
        for resume in dataset.resumes_phase3d(split):
            assert resume["text"].startswith(f"Synthetic Candidate {resume['id']}\n")
            assert not email.search(resume["text"]) and not phone.search(resume["text"])
            assert "http" not in resume["text"]


# ---------------------------------------------------------------- results

from evaluation import phase3d  # noqa: E402

# The pre-3D extractors on the new data, and the first held-out run of the
# Phase 3D rules (3d.1) before any held-out error was looked at. Never
# rewritten.
PHASE3D_FROZEN_RESULTS_SHA256 = {
    "results/phase3d_baseline_dev.json": "b2a578d489811f647c08735b3a7e998f2ffd2d2422d67bfa51dbfd6065c0666a",
    "results/phase3d_baseline_heldout.json": "7dbf9999f20e9e6d8ef7a123465369273b7c8bf7ab3f75a56d5d0f2031e6579c",
    "results/phase3d_heldout_first_run.json": "5601b9731d6a0972b13dfecc35e78a18dc27dabd2baf54b289f1e1512ac1e790",
}


def test_phase3d_recorded_runs_are_unchanged():
    for name, digest in PHASE3D_FROZEN_RESULTS_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3d_results_are_reproduced_exactly():
    saved = json.loads(phase3d.CURRENT_PATH.read_text(encoding="utf-8"))
    assert phase3d.current() == saved, (
        "Phase 3D results changed. If intended, regenerate with `venv/bin/python -m evaluation.phase3d current` "
        "and explain the difference in docs/PHASE3D_EVALUATION.md."
    )


def test_phase3d_first_held_out_run_numbers():
    """The first-run figures quoted in docs/PHASE3D_EVALUATION.md (before the post-run fixes)."""
    first = json.loads(phase3d.FIRST_RUN_PATH.read_text(encoding="utf-8"))
    assert first["rules_version"] == "3d.1"
    text = first["plain_text"]
    assert (text["education"]["tp"], text["education"]["fp"], text["education"]["fn"]) == (13, 1, 1)
    assert (text["certifications"]["tp"], text["certifications"]["fp"], text["certifications"]["fn"]) == (8, 2, 2)
    assert text["evidence_kinds"]["tp"] == 103 and text["evidence_kinds"]["fn"] == 0
    assert first["cases"]["skill_evidence"] == {"correct": 22, "total": 23}
    assert first["cases"]["education"] == {"correct": 7, "total": 8}
    assert first["pdf"]["by_layout"]["two_column"]["errors"] == 2


def test_phase3d_baseline_numbers():
    """What the extractors that existed before Phase 3D give (docs/PHASE3D_EVALUATION.md)."""
    dev = json.loads((EVALUATION / "results/phase3d_baseline_dev.json").read_text(encoding="utf-8"))["plain_text"]
    assert (dev["experience"]["tp"], dev["experience"]["fp"], dev["experience"]["fn"]) == (26, 28, 13)
    assert (dev["projects"]["tp"], dev["projects"]["fp"], dev["projects"]["fn"]) == (4, 9, 8)
    assert dev["certifications"]["tp"] == 0 and dev["evidence_kinds"]["tp"] == 0


# ---------------------------------------------------------------------------
# Offline ranking experiment (evaluation/phase3d_ranking.py)

def test_phase3d_ranking_is_reproduced_exactly():
    from evaluation import phase3d_ranking

    saved = json.loads(phase3d_ranking.RESULTS_PATH.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(phase3d_ranking.run())) == saved, (
        "Ranking experiment changed: rerun `venv/bin/python -m evaluation.phase3d_ranking` and explain it in "
        "docs/PHASE3D_EVALUATION.md."
    )


def test_ranking_experiment_input_a_is_the_production_formula_unchanged():
    from evaluation import phase3d_ranking

    saved = json.loads(phase3d_ranking.RESULTS_PATH.read_text(encoding="utf-8"))
    production = json.loads((phase3d_ranking.dataset.HERE / "results" / "phase3c1_results.json").read_text(encoding="utf-8"))
    for formula in ("legacy_keyword_matcher", "catalog_overlap_probe"):
        a = saved["formulas"][formula]["A_profile_skills"]
        b = production["ranking"][formula]
        for key in ("mean_precision_at_5", "mean_ndcg_at_10", "mean_mrr", "tie_aware_means", "means_without_C9"):
            assert a[key] == b[key], (formula, key)


def test_ranking_experiment_only_drops_keyword_only_skills_of_c9():
    from evaluation import phase3d_ranking

    saved = json.loads(phase3d_ranking.RESULTS_PATH.read_text(encoding="utf-8"))
    dropped = {cid: items["B_without_unsupported"] for cid, items in saved["skills_dropped"].items() if items["B_without_unsupported"]}
    assert list(dropped) == ["C9"]
    assert len(dropped["C9"]) == 13 and all(item.endswith("(only in a keyword list)") for item in dropped["C9"])
    # Unfilled places (score 0) are reported apart from wrong recommendations.
    legacy_b = saved["formulas"]["legacy_keyword_matcher"]["B_without_unsupported"]
    assert legacy_b["per_candidate"]["C9"]["top5_explained"]["top5_unfilled_score_0"] == 5
    assert legacy_b["per_candidate"]["C9"]["top5_explained"]["top5_irrelevant_scored_above_0"] == 0
