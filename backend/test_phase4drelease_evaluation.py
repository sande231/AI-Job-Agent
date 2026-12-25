"""
Phase 4D release preparation: the F1 records (synthetic data; labels 4d24.1 unchanged).

- results/phase4drelease_qualification.json: every Phase 4D FINAL development and regression set, and the Phase 4D
  FINAL challenge sets as regression sets (examined there, reported apart), run with the F1 code.
- results/phase4drelease_comparison.json: every measure and every changed case against the Phase 4D FINAL records.
- results/phase4drelease_ranking_after.json and _comparison.json: every ranking set, against the Phase 4D FINAL
  after-record.
"""

import hashlib
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent / "evaluation" / "results"
RECORDS = {
    "phase4drelease_qualification.json": "cf4707a2a035ac2a808ffcd1df726dbca43fe6af29b20072a1b223d86988c0c8",
    "phase4drelease_comparison.json": "d71ae13f29c8f0ab63db98101fdba6e647d7cdec6150e347c5dcd69736f43bdb",
    "phase4drelease_ranking_after.json": "b74592ca2e1b0ca58537e698833df3a148a979681b6cbe9ef9685c3ea3bb0966",
    "phase4drelease_ranking_comparison.json": "13c8d069c0b3896c98bb2d79eefb3ff9e98afa6aadecfac5140eac5e2011291c",
}
# The Phase 4D FINAL records these are compared with (kept byte for byte).
FINAL = {
    "phase4dfinal_qualification.json": "0ed6b078",
    "phase4dfinal_qualification_challenge.json": "6e4e8087",
    "phase4dfinal_ranking_after.json": "c2561141",
}


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def sha(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def test_the_records_are_kept_byte_for_byte():
    for name, digest in RECORDS.items():
        assert sha(name) == digest, name
    for name, prefix in FINAL.items():
        assert sha(name).startswith(prefix), name


def test_versions():
    record = load("phase4drelease_qualification.json")
    assert record["versions"] == {"reader_rules": "4d21.5", "matching_rules": "4d21.6", "career_areas": "3g.4"}
    comparison = load("phase4drelease_comparison.json")
    assert comparison["before_versions"]["matching_rules"] == "4d21.5"


def test_every_development_target_is_still_met_and_the_regression_sets_are_reported_apart():
    targets = load("phase4drelease_qualification.json")["targets"]
    reported = {name for name, checks in targets.items() if checks.get("reported_only")}
    assert {"postings_exposed_challenge", "e2e_exposed_challenge", "postings_exposed_4d24", "e2e_exposed_4d24"} <= reported
    assert all(all(checks.values()) for name, checks in targets.items() if name not in reported)


def test_no_unsupported_claim_and_no_unsupported_strong_on_any_set():
    record = load("phase4drelease_qualification.json")
    comparison = load("phase4drelease_comparison.json")
    for name, result in record["sets"].items():
        if name.startswith("e2e"):
            assert result["metrics"]["unsupported_claims"] == 0, name
            assert result["metrics"]["unsupported_strong"] == 0, name
            assert comparison["sets"][name]["strong_without_met"] == {"before": [], "after": []}, name


def test_xe07_09_is_contained_and_no_new_claim_gap_or_strong_appears():
    comparison = load("phase4drelease_comparison.json")
    totals = comparison["totals"]
    assert totals["claims_removed"] == ["XE07-09"]
    challenge = comparison["sets"]["e2e_exposed_challenge"]["problem_ids"]
    assert challenge["unsupported_claims"] == {"before": ["XE07-09"], "after": []}
    for name, block in comparison["sets"].items():
        if not name.startswith("e2e"):
            assert block["changed_cases"] == [], name  # the posting reader is unchanged
            continue
        for key in ("unsupported_claims", "false_gaps", "unsupported_strong", "false_experience_requirements"):
            ids = block["problem_ids"][key]
            assert set(ids["after"]) <= set(ids["before"]), (name, key)
    # The only new problem: an expected-met case now shown as needing confirmation (its explanation no longer says met).
    assert {p for item in totals["new_problems"] for p in item["problems"]} == {"explanation inconsistent"}
    assert sorted(item["id"] for item in totals["new_problems"]) == sorted(totals["legitimate_met_now_needs_confirmation"])


def test_the_earlier_named_claims_and_false_gaps_stay_fixed():
    record = load("phase4drelease_qualification.json")
    rows = {r["id"]: r for r in record["sets"]["e2e_exposed_4d24"]["rows"]}
    for cid in ("EW12-09", "EW22-02", "EW22-16", "EW22-17"):
        assert not any("shown as met" in p for p in rows[cid]["problems"]), cid
    assert record["sets"]["e2e_exposed_4d24"]["metrics"]["false_gaps"] == 0
    held = json.loads((HERE / "phase4d24_qualification_heldout.json").read_text(encoding="utf-8"))
    false_gaps = [r["id"] for r in held["sets"]["e2e_heldout"]["rows"] if any("a gap where" in p for p in r["problems"])]
    assert len(false_gaps) == 30
    assert not any(any("a gap where" in p for p in rows[cid]["problems"]) for cid in false_gaps)


def test_the_cost_legitimate_met_results_that_now_need_confirmation():
    totals = load("phase4drelease_comparison.json")["totals"]
    lost = totals["legitimate_met_now_needs_confirmation"]
    assert len(lost) == 39 and totals["legitimate_met_now_other"] == []
    # Every one is a comparable-duties candidate (-16) or the 4D.2.3 comparable-duties kind (-11).
    assert all(cid.endswith(("-16", "-11")) for cid in lost)
    assert totals["cases"] == 3805 and totals["changed"] == 53


def test_ranking_order_labels_and_gaps_are_unchanged():
    comparison = load("phase4drelease_ranking_comparison.json")
    totals = comparison["totals"]
    for key in ("orders_changed", "top5_changed", "top10_changed", "label_changes", "gap_changes", "big_ndcg_drops",
                "education_status_changes", "conflict_changes", "job_level_changes"):
        assert totals[key] == 0, key
    assert totals["experience_text_changes"] == 6
    assert comparison["investigate"] == []


def test_the_record_is_made_once(tmp_path, monkeypatch):
    from evaluation import phase4drelease_qualification as runner
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="refused"):
        runner.main([])


def test_the_record_is_reproduced_exactly(tmp_path, monkeypatch):
    from evaluation import phase4drelease_qualification as runner
    monkeypatch.chdir(tmp_path)
    assert runner.main(["--check"]) == 0
