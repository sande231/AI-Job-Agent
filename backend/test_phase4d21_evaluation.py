"""
Phase 4D.2.1: the qualification evaluation was written and committed before
any reader or matching rule changes. These tests pin:
- the policy, the sets and their labels;
- the Phase 4D.2 code's results, recorded first;
- the separation of the held-out sets from every development run.

A pinned file is never rewritten; a new result goes into a new file
(docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md, Phase 4D.2.1 section).
"""

import hashlib
import json
from pathlib import Path

import pytest

from evaluation import make_qualification_phase4d21 as maker
from evaluation import phase4d21_qualification as runner
from evaluation.phase4d2_experience import overlap

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4d21_qualification_policy.md": "9d5f8341615594d228f4c467d464e399af0c909384f9d86f7b0691256a03b35f",
    "dataset/qualification_phase4d21_dev.json": "697b3dc84a7c5d328cf629e4c360b385c631515e03ba9dc34cc3031b986d73fc",
    "dataset/qualification_phase4d21_regression.json": "53a6c1e2df23a57a419a2edf3faad49425caeaadaa38018cdb2e3bebed88de65",
    "dataset/qualification_phase4d21_heldout.json": "32362149807cb9520dd2116fd28ae2db3e7365173d65085a5baf31fc4427719a",
    "dataset/qualification_phase4d21_applicants_dev.json": "697cdfdb44eceb6044f0f0972f5c2f6e7cdeffbc5b021f03f2cb302208cad9e3",
    "dataset/qualification_phase4d21_applicants_heldout.json": "c8358e6dd5958848c875f2688fdc4a5d66bbdb2c3dec4605295b9ce1edd8abf5",
    # The Phase 4D.2 code (a199e85), recorded before any rule changed.
    "results/phase4d21_qualification_before.json": "30b792a715891defbfffbf361b84290046e97b0a2b7660d89595490a066f5f07",
    "results/phase4d21_ranking_before.json": "d3e0edbdb4baf7b0acafb256dd708bd76d06e3faf2866cc8f6df8942ee3365c3",
    # The frozen rules (4d21.1) on dev, regression and the dev applicants, and the
    # ranking comparison, recorded before the held-out sets were run.
    "results/phase4d21_qualification.json": "4843d19eca68063e3188cf3a9912cd7a37bc537bb932538936b6484a360c45e9",
    "results/phase4d21_ranking_after.json": "037f7286becdfe757b894f68101f96efd62944c06cdb56ba7f9f28060f9416f2",
    "results/phase4d21_ranking_comparison.json": "ac41b0e74427fa2480f8b13a6fd5b0b778dae68dadbc987da43fc240179a3e1f",
    # The ONE held-out run of the frozen rules, then the Phase 4D.2 code on the same sets.
    "results/phase4d21_qualification_heldout.json": "daf6af460b111faff029b202ef9be92313b418467288e398218323f10fbace0b",
    "results/phase4d21_qualification_heldout_original.json": "0a48076799a9e5acb7f7b509f89ba630dc2766bc81ed36a014da9c2cd0198d54",
}


def _load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def test_the_frozen_files_are_unchanged():
    for name, digest in PINNED.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name


def test_the_generator_reproduces_the_sets():
    for name, cases in (("dev", maker.dev_postings()), ("regression", maker.regression_postings()),
                        ("heldout", maker.heldout_postings()),
                        ("applicants_dev", maker.applicant_cases(maker.dev_applicant_posts(), "", 0)),
                        ("applicants_heldout", maker.applicant_cases(maker.heldout_applicant_posts(), "", 1))):
        assert _load(f"dataset/qualification_phase4d21_{name}.json")["cases"] == json.loads(json.dumps(cases)), name


def test_sizes_ids_and_kinds():
    dev = _load("dataset/qualification_phase4d21_dev.json")["cases"]
    held = _load("dataset/qualification_phase4d21_heldout.json")["cases"]
    reg = _load("dataset/qualification_phase4d21_regression.json")["cases"]
    assert len(dev) >= 60 and len(held) >= 60
    ids = [c["id"] for c in dev + held + reg]
    assert len(ids) == len(set(ids))
    for cases in (dev, held):
        structures = {c["expected"]["structure"] for c in cases}
        assert structures == {"alternative", "cumulative", "unclear", "plain"}
        kinds = {k for c in cases for k in c["kinds"]}
        assert {"combined_path", "substitution", "preferred", "other_people", "organisation", "plain", "no_experience"} <= kinds
    # The owner's examples are in the regression set, word for word, and F072 is the first case.
    assert reg[0]["id"] == "R-F072" and reg[0]["description"] == "A degree in IT, or 3 years of comparable work experience."
    texts = {c["description"] for c in reg}
    for sentence in ("In lieu of a degree, four years of experience.",
                     "A master's degree with two years of experience, or a bachelor's degree with four years.",
                     "A degree or equivalent education, together with three years of professional experience.",
                     "A year of experience would be a plus.", "Experience is helpful but not required."):
        assert sentence in texts


def test_dev_and_heldout_share_no_eight_word_sequence():
    dev = _load("dataset/qualification_phase4d21_dev.json")["cases"] + _load("dataset/qualification_phase4d21_regression.json")["cases"]
    held = _load("dataset/qualification_phase4d21_heldout.json")["cases"]
    assert overlap(dev, held)["most_shared_by_one_pair"] == 0

    def as_posting(case):
        return {"id": case["id"], "title": case["job"]["title"], "description": "\n".join(case["job"]["description_lines"])}
    apps_dev = [as_posting(c) for c in _load("dataset/qualification_phase4d21_applicants_dev.json")["cases"]]
    apps_held = [as_posting(c) for c in _load("dataset/qualification_phase4d21_applicants_heldout.json")["cases"]]
    assert overlap(apps_dev, apps_held)["most_shared_by_one_pair"] == 0


def test_applicant_labels_follow_the_written_rule():
    for name, posts in (("applicants_dev", maker.dev_applicant_posts()), ("applicants_heldout", maker.heldout_applicant_posts())):
        by_id = {p["id"]: p for p in posts}
        for case in _load(f"dataset/qualification_phase4d21_{name}.json")["cases"]:
            facts = case["candidate"]["facts"]
            assert case["expected"] == maker.applicant_label(by_id[case["job"]["id"]], facts["education"], facts["experience"])
    # The ten kinds of candidate the brief names are all there.
    kinds = {c["candidate"]["kind"] for c in _load("dataset/qualification_phase4d21_applicants_dev.json")["cases"]}
    assert len(kinds) == 10


def test_development_runs_cannot_read_the_heldout_sets():
    assert set(runner.DEV).isdisjoint(runner.HELDOUT)
    assert all("heldout" not in str(path) for path in runner.DEV.values())
    for name in runner.HELDOUT:
        with pytest.raises(SystemExit):
            runner.load(name)


def test_the_before_results_are_the_phase4d2_code():
    before = _load("results/phase4d21_qualification_before.json")
    assert before["versions"] == {"reader_rules": "4d2.1", "matching_rules": "4d2.1"}
    assert set(before["sets"]) == set(runner.DEV)
    # The bug as recorded: F072 gives 3 unconditional years.
    f072 = next(r for r in before["sets"]["postings_regression"]["rows"] if r["id"] == "R-F072")
    assert f072["predicted"]["min_years"] == 3 and f072["predicted"]["structure"] == "other"
    ranking = _load("results/phase4d21_ranking_before.json")
    assert ranking["versions"]["matching_rules"] == "4d2.1"


def test_the_frozen_rules_meet_the_development_targets():
    frozen = _load("results/phase4d21_qualification.json")
    assert frozen["versions"] == {"reader_rules": "4d21.1", "matching_rules": "4d21.1"}
    assert all(all(checks.values()) for checks in frozen["targets"].values()), frozen["targets"]
    regression = frozen["sets"]["postings_regression"]
    assert regression["metrics"]["targeted_invented_years"] == 0
    f072 = next(r for r in regression["rows"] if r["id"] == "R-F072")
    assert f072["predicted"]["min_years"] is None and f072["predicted"]["structure"] == "alternative"
    assert frozen["sets"]["applicants_dev"]["metrics"]["unsupported_claims"] == 0
    comparison = _load("results/phase4d21_ranking_comparison.json")
    assert comparison["totals"]["big_ndcg_drops"] == 0


def test_the_heldout_run_is_recorded_as_run_including_its_misses():
    held = _load("results/phase4d21_qualification_heldout.json")
    original = _load("results/phase4d21_qualification_heldout_original.json")
    assert held["heldout_run"] == {"once": True, "original_code": False}
    assert original["heldout_run"] == {"once": True, "original_code": True}
    assert held["versions"]["reader_rules"] == "4d21.1" and original["versions"]["reader_rules"] == "4d2.1"
    postings = held["sets"]["postings_heldout"]["metrics"]
    # The acceptance failure, as it was: never rewritten to look better.
    assert postings["clear_alternative_accuracy"] == 0.56 and postings["targeted_invented_years"] == 14
    assert held["sets"]["applicants_heldout"]["metrics"]["unsupported_claims"] == 0
