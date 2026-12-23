"""
Phase 4D.2: the experience attribution evaluation was written and committed
before any experience rule changed. These tests pin it: the policy, the
sets, the ranking set and its grades, and the Phase 4D.1 reader's results
recorded first. A pinned file is never rewritten; a new result goes into a
new file (docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md).
"""

import hashlib
import json
from pathlib import Path

from evaluation import make_experience_phase4d2 as maker

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4d2_experience_policy.md": "10500addc14fbe0b92c0172e2c32d2d7c966cc4cbd90c4f4db495a3fdef8f2f6",
    "dataset/experience_phase4d2_dev.json": "a86e528ea9bc28a1c85b517936f643a622e2424c6ddc90947fa28596eea8d673",
    "dataset/experience_phase4d2_heldout.json": "643b193660e4a8c0be6ac81610bc6011aa3a54fc5bc640c075e7c8c6e5f8b271",
    "dataset/experience_phase4d2_regression.json": "48f0772641d098f8c5ca815e21a3de9765caf27411c10e77deb3352068682619",
    "dataset/jobs_phase4d2_ranking.json": "7d9bd2e02a40447da1959d6b443097fc87cc7c786abd45fb05c4ad731339be96",
    "dataset/candidates_phase4d2.json": "aa0278c0933378063ed32c2245e807e7943e8f7afea009079ffacb8d4408cfdb",
    "ground_truth/relevance_phase4d2.json": "c9b80afe2b02b55003a0f31e00165531fb9025e283732128538fcbe193a67bdf",
    # The Phase 4D.1 reader (rules 4d1.2), recorded before any experience rule changed.
    "results/phase4d2_experience_before.json": "0d58b7bf8af1f74d34fcef7a8155ade3c196962b408dc4998a76238bfd46c372",
    "results/phase4d2_ranking_before.json": "e89e53278d5bd1bc54ff0e756806192c226d95b1cbc5ad4ef8eb2aa36a9d6b93",
    # The frozen reader (rules 4d2.1): dev, regression and the ONE held-out run.
    "results/phase4d2_experience.json": "2291f664af415b07dc6ac891fc833f4e8a0b6506f5b09dbd1b4d9972f8aadfb0",
    # The original reader on the held-out set, run after the frozen reader's held-out run.
    "results/phase4d2_experience_heldout_original.json": "4b5e17e9b8311c32e391b81e8f408c32b7aeaabf7cf6c0f7550f8f7bedc2717a",
}
LEVELS = set(maker.MATCHING_LEVEL) | {None}


def _load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def test_the_frozen_files_are_unchanged():
    for name, digest in PINNED.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name


def test_the_generator_reproduces_the_sets():
    for name, cases in (("dev", maker.dev_cases()), ("heldout", maker.heldout_cases()),
                        ("regression", maker.regression_cases())):
        assert _load(f"dataset/experience_phase4d2_{name}.json")["cases"] == json.loads(json.dumps(cases))
    assert _load("dataset/jobs_phase4d2_ranking.json")["jobs"] == json.loads(json.dumps(maker.ranking_jobs()))


def test_sizes_ids_and_labels():
    dev = _load("dataset/experience_phase4d2_dev.json")["cases"]
    held = _load("dataset/experience_phase4d2_heldout.json")["cases"]
    reg = _load("dataset/experience_phase4d2_regression.json")["cases"]
    assert len(dev) >= 100 and len(held) >= 100
    ids = [c["id"] for c in dev + held + reg]
    assert len(ids) == len(set(ids))
    for c in dev + held + reg:
        e = c["expected"]
        assert e["level"] in LEVELS, c["id"]
        assert e["targeted"] in (None, "negative", "positive")
        if e["targeted"] == "positive":
            assert e["level"] in {"senior", "staff", "lead", "manager", "director"}, c["id"]
        for key in ("required_years", "preferred_years"):
            assert e[key] is None or (isinstance(e[key]["min"], (int, float)) and set(e[key]) == {"min", "max"})


def test_no_sentence_template_is_shared_between_dev_and_heldout():
    from evaluation.phase4d2_experience import overlap
    result = overlap(_load("dataset/experience_phase4d2_dev.json")["cases"],
                     _load("dataset/experience_phase4d2_heldout.json")["cases"])
    assert result["most_shared_by_one_pair"] == 0, result["pair"]


def test_the_ranking_grades_follow_the_written_rule():
    jobs = {j["id"]: j for j in maker.ranking_jobs()}
    grades = _load("ground_truth/relevance_phase4d2.json")["grades"]
    for cand in maker.ranking_candidates():
        for jid, job in jobs.items():
            assert grades[cand["id"]][jid] == maker.grade(cand, job["label"])


def test_the_observed_bug_is_in_the_regression_set():
    reg = {c["id"]: c for c in _load("dataset/experience_phase4d2_regression.json")["cases"]}
    bug = reg["R-4D2-BUG"]
    assert bug["title"] == "Data Analyst Intern"
    assert "Our senior engineers earn $150,000 a year" in bug["description"]
    assert bug["expected"]["level"] == "intern"


def test_the_before_results_show_the_original_reader():
    before = _load("results/phase4d2_experience_before.json")
    assert before["reader_rules"] == "4d1.2"
    assert set(before["sets"]) == {"dev", "regression"}  # the held-out set is not run before the freeze
    rows = {r["id"]: r for r in before["sets"]["regression"]["rows"]}
    assert rows["R-4D2-BUG"]["predicted"]["level"] == "senior"  # the bug, as recorded


def test_the_held_out_set_was_run_once_with_the_frozen_reader():
    results = _load("results/phase4d2_experience.json")
    assert results["reader_rules"] == "4d2.1"
    assert results["heldout_run"]["runs"] == 1 and results["heldout_run"]["reader_rules"] == "4d2.1"
    held = results["sets"]["heldout"]["metrics"]
    # As recorded, misses included (docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md): one invented required
    # years (F072, an alternative to a degree, also missed by the original reader) misses its target of 0.
    assert held["level_accuracy_clear"] == 0.9722 and held["required_years_precision"] == 0.9848
    assert held["required_years_recall"] == 1.0 and held["false_seniority_targeted"] == 0
    assert held["invented_required_years"] == 1 and held["senior_lost_targeted"] == 0
    original = _load("results/phase4d2_experience_heldout_original.json")
    assert original["reader_rules"] == "4d1.2" and set(original["sets"]) == {"heldout"}
