"""
Phase 4C: the frozen policy, test matrix and preserved evaluation files.

The policy, the matrix and its metamorphic variants were written and
frozen before any Phase 4C rule was implemented; the Phase 3C.1 results
files as they were under the 3c1.2 rules are kept under that name before
the salary rules change. None of these files may change.
"""

import hashlib
import json
from pathlib import Path

from evaluation import make_freshness_phase4c, phase4c_salary_changes

BACKEND = Path(__file__).parent
EVALUATION = BACKEND / "evaluation"

PHASE4C_FROZEN_SHA256 = {
    "evaluation/ground_truth/phase4c_freshness_policy.md":
        "9887ca6aefd843e80b314118cb6561784511229abc9d1c28cad7cfa1d8369295",
    "evaluation/dataset/freshness_phase4c.json":
        "c98a4e968501e904f90f5c0f8c844aaae991c33987f505647ac9a058fe76366b",
    "evaluation/dataset/freshness_phase4c_variants.json":
        "b4a26a45258479a349e2922a128787314278f70bc71d5975b9aadabfed6c9db8",
    # The Phase 3C.1 "current" results under the 3c1.2 reading rules,
    # before Phase 4C removed the guessed salary currency and period.
    "evaluation/results/phase3c1_results_rules_3c1_2.json":
        "eea0537bef5f1055176dfbf12d2f7da642a06a30e4a4723d9d2e31e1acb9064a",
    "evaluation/results/phase3c1_evaluation_rules_3c1_2.json":
        "db22e0e01042fab1a4ac09cb66a9b649d2308f4675ca98c670548059ead9413a",
    # The schema the end of Phase 4B created (populated-migration tests).
    "test_data/legacy_schemas/13_c6ae6de.sql":
        "21ab2b8c7273ec3ae1b2f281d31e2b7bf69e50a83b7de262d10840e29e497737",
}


def test_phase4c_frozen_files_are_unchanged():
    for name, digest in PHASE4C_FROZEN_SHA256.items():
        assert hashlib.sha256((BACKEND / name).read_bytes()).hexdigest() == digest, name


def test_the_matrix_is_reproduced_by_its_generator():
    matrix, variants = make_freshness_phase4c.build()
    assert json.loads(make_freshness_phase4c.OUT.read_text(encoding="utf-8")) == matrix
    assert json.loads(make_freshness_phase4c.VARIANTS_OUT.read_text(encoding="utf-8")) == variants


def test_the_matrix_covers_every_required_area():
    matrix = json.loads(make_freshness_phase4c.OUT.read_text(encoding="utf-8"))
    areas = {item["area"] for item in matrix["scenarios"]}
    assert areas >= {
        "new_and_old", "missing_dates", "expiration", "reappearing", "limited_results", "possibly_closed",
        "failed_searches", "partial_runs", "changed_preferences", "time_zones", "conflicting_sources",
        "grouping", "applications", "preview", "sample", "migration", "salary", "salary_conflicts",
    }
    # Every variant keeps its base's expectations, transformed only.
    variants = json.loads(make_freshness_phase4c.VARIANTS_OUT.read_text(encoding="utf-8"))
    assert len(variants["scenarios"]) == 4 * len(matrix["scenarios"])


def test_the_phase4c_evaluation_passed_with_no_unsafe_outcome():
    """results/phase4c_freshness.json (base matrix) and the variants, run once each."""
    for name, scenarios in (("phase4c_freshness.json", 53), ("phase4c_freshness_variants.json", 212)):
        report = json.loads((EVALUATION / "results" / name).read_text(encoding="utf-8"))
        assert (report["scenarios"], report["scenarios_passed"]) == (scenarios, scenarios), name
        assert report["checks_passed"] == report["checks"], name
        acceptance = report["acceptance"]
        for key in ("false_closed", "false_possibly_closed", "closed_without_explicit_evidence",
                    "invented_posting_dates", "invented_salary_terms", "missed_closed", "missed_possibly_closed"):
            assert acceptance[key] == 0, (name, key)


def test_the_salary_before_and_after_report_is_reproduced():
    saved = json.loads(phase4c_salary_changes.OUT.read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(phase4c_salary_changes.report()))
    # Every changed compensation reading is a currency or period that the
    # text does not state (labels unchanged); none is another difference.
    for entry in saved["files"].values():
        for reasons in (entry.get("compensation_error_reasons") or {}).values():
            assert "other" not in reasons
