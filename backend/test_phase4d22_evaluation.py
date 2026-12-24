"""
Phase 4D.2.2: the qualification evaluation was written and committed before
any reader or matching rule changed. These tests pin:
- the policy, the sets and their labels;
- the 4d21.1 code's results, recorded first;
- the separation of the fresh held-out sets from every development run.

A pinned file is never rewritten; a new result goes into a new file
(docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md).
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from evaluation import make_qualification_phase4d22 as maker
from evaluation import phase4d22_qualification as runner

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4d22_qualification_policy.md": "bf1024008736dd1c024c87df4e914593c036fb4eb44a8131dcc4fbb10e7dd76b",
    "dataset/qualification_phase4d22_dev.json": "a9bcb97078da469c198134f819ee2417851503bc3eba6476b4db2db1ff6348ea",
    "dataset/qualification_phase4d22_regression.json": "41f6696053916737b4f8c6a56af7dd1ec9060b0bc6527dc45017466c34a27694",
    "dataset/qualification_phase4d22_e2e_dev.json": "38bab76ea89115cc550be5dc3f60a71f0635a97c8baaceaace3b785e28b5b93b",
    "dataset/qualification_phase4d22_heldout.json": "917b79bd88534dccd6fc79d0a77df93efdeed1113382c5c909621aa89963f0cc",
    "dataset/qualification_phase4d22_e2e_heldout.json": "9d1f1629438abe58aeb7734e987972f7a32ed63b316a772c77e23a81ba93ee36",
    # The 4d21.1 code (99ef84b), recorded before any Phase 4D.2.2 rule changed.
    "results/phase4d22_qualification_before.json": "eca17b2be9733d3161c9069e05d4bcd6382c910e68373be583c68eae76dc0657",
}


def _load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def _grams(text, size=8):
    words = re.findall(r"[a-z0-9$+%-]+", text.lower())
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def _as_postings(e2e):
    return list({c["job"]["id"]: c["job"]["title"] + " " + c["job"]["description"] for c in e2e}.values())


def test_the_frozen_files_are_unchanged():
    for name, digest in PINNED.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name


def test_the_generators_reproduce_the_sets():
    for name, cases in (("dev", maker.dev_postings()), ("regression", maker.regression_postings()),
                        ("e2e_dev", maker.e2e_cases(maker.dev_e2e_posts(), "dev"))):
        assert _load(f"dataset/qualification_phase4d22_{name}.json")["cases"] == json.loads(json.dumps(cases)), name
    # The held-out generator is a separate module; only this test and the held-out modes touch its output.
    from evaluation import make_qualification_phase4d22_heldout as held
    for name, cases in (("heldout", held.heldout_postings()), ("e2e_heldout", maker.e2e_cases(held.heldout_e2e_posts(), "heldout"))):
        assert _load(f"dataset/qualification_phase4d22_{name}.json")["cases"] == json.loads(json.dumps(cases)), name


def test_sizes_ids_and_coverage():
    dev = _load("dataset/qualification_phase4d22_dev.json")["cases"]
    held = _load("dataset/qualification_phase4d22_heldout.json")["cases"]
    reg = _load("dataset/qualification_phase4d22_regression.json")["cases"]
    assert len(dev) >= 100 and len(held) >= 100
    assert sum(c["expected"]["clear"] for c in held) >= 50
    ids = [c["id"] for c in dev + held + reg + _load("dataset/qualification_phase4d21_dev.json")["cases"]
           + _load("dataset/qualification_phase4d21_heldout.json")["cases"]]
    assert len([i for i in ids if not i.startswith("X-")]) == len(set(i for i in ids if not i.startswith("X-")))
    for cases in (dev, held):
        assert {c["expected"]["structure"] for c in cases} == {"alternative", "nested", "cumulative", "unclear", "plain"}
        kinds = {k for c in cases for k in c["kinds"]}
        assert {"either", "alternatively", "in_lieu", "instead", "in_place", "substitution", "condition", "question", "however",
                "parentheses", "adjacent_sentences", "bullets", "three_paths", "combined_path", "equivalent", "mba",
                "four_year_degree", "preferred", "optional", "training_not_waiver", "organisation", "other_people",
                "not_alternative", "skill_or", "arrangement", "possessive", "hyphenated"} <= kinds
    for e2e in ("e2e_dev", "e2e_heldout"):
        cases = _load(f"dataset/qualification_phase4d22_{e2e}.json")["cases"]
        assert len({c["job"]["id"] for c in cases}) >= 30
        assert len({c["candidate"]["kind"] for c in cases}) == 10


def test_the_regression_set_holds_the_owner_examples_and_the_exposed_misses():
    reg = {c["id"]: c for c in _load("dataset/qualification_phase4d22_regression.json")["cases"]}
    assert reg["R-F072"]["description"] == "A degree in IT, or 3 years of comparable work experience."
    texts = {c["description"] for c in reg.values()}
    for sentence in ("A master's degree and two years of experience, or a bachelor's degree and four years.",
                     "No degree? Two years of relevant experience also qualifies.", "Remote or hybrid.",
                     "Training is provided.", "Learn from veterans with 15 years of experience.",
                     "Join a company with 50 years in business.\nApplicants must have two years of experience.",
                     "A degree or three years of experience is acceptable.\nLearn from veterans with fifteen years."):
        assert sentence in texts, sentence
    exposed = [i for i in reg if i.startswith("X-")]
    assert len(exposed) == 20
    original = {c["id"]: c for c in _load("dataset/qualification_phase4d21_heldout.json")["cases"]}
    for cid in exposed:
        assert reg[cid]["description"] == original[cid[2:]]["description"]


def test_dev_and_heldout_share_no_eight_word_sequence():
    dev = [c["title"] + " " + c["description"] for name in ("qualification_phase4d22_dev", "qualification_phase4d22_regression",
                                                            "qualification_phase4d21_dev", "qualification_phase4d21_heldout")
           for c in _load(f"dataset/{name}.json")["cases"]]
    dev += _as_postings(_load("dataset/qualification_phase4d22_e2e_dev.json")["cases"])
    held = [c["title"] + " " + c["description"] for c in _load("dataset/qualification_phase4d22_heldout.json")["cases"]]
    held += _as_postings(_load("dataset/qualification_phase4d22_e2e_heldout.json")["cases"])
    held_grams = set().union(*(_grams(t) for t in held))
    assert sum(1 for t in dev if _grams(t) & held_grams) == 0


def test_e2e_labels_follow_the_written_rule():
    from evaluation import make_qualification_phase4d22_heldout as held
    for name, posts in (("e2e_dev", maker.dev_e2e_posts()), ("e2e_heldout", held.heldout_e2e_posts())):
        by_id = {p["id"]: p for p in posts}
        for case in _load(f"dataset/qualification_phase4d22_{name}.json")["cases"]:
            facts = case["candidate"]["facts"]
            label = maker.applicant_label(by_id[case["job"]["id"]], facts["education"], facts["experience"])
            assert {k: case["expected"][k] for k in ("outcome", "path")} == label
    # M1: an unfinished degree never meets an explicit completed-degree requirement, even for an internship.
    rows = [c for c in _load("dataset/qualification_phase4d22_e2e_dev.json")["cases"]
            if c["job"]["id"] == "ED12" and c["candidate"]["kind"] == "degree_in_progress"]
    assert rows and rows[0]["expected"]["outcome"] == "not_met"
    rows = [c for c in _load("dataset/qualification_phase4d22_e2e_dev.json")["cases"]
            if c["job"]["id"] == "ED23" and c["candidate"]["kind"] == "degree_in_progress"]
    assert rows and rows[0]["expected"]["outcome"] == "met"


def test_development_runs_cannot_read_the_heldout_sets():
    assert set(runner.DEV).isdisjoint(runner.HELDOUT)
    assert all("phase4d22_heldout" not in str(p) and "e2e_heldout" not in str(p) for p in runner.DEV.values())
    for name in runner.HELDOUT:
        with pytest.raises(SystemExit):
            runner.load(name)
    # No development module imports the held-out generator.
    for path in (HERE / "make_qualification_phase4d22.py", HERE / "phase4d22_qualification.py"):
        assert "make_qualification_phase4d22_heldout" not in path.read_text(encoding="utf-8").replace(
            "evaluation/make_qualification_phase4d22_heldout.py", "")


def test_the_e2e_runner_reads_raw_text_only():
    # The structure labels ride along for scoring; the posting given to matching is the raw job dict.
    case = _load("dataset/qualification_phase4d22_e2e_dev.json")["cases"][0]
    assert set(case["job"]) == {"id", "title", "company", "location", "source", "job_url", "description", "search_details"}


def test_the_before_results_are_the_4d21_code():
    before = _load("results/phase4d22_qualification_before.json")
    assert before["versions"] == {"reader_rules": "4d21.1", "matching_rules": "4d21.1"}
    assert set(before["sets"]) == set(runner.DEV)
    exposed = before["sets"]["postings_exposed_4d21"]["counts"]
    # The 4D.2.1 held-out baseline, reproduced exactly.
    assert (exposed["clear_correct"], exposed["clear"]) == (14, 25)
    assert (exposed["req_correct"], exposed["req_predicted"], exposed["req_expected"]) == (16, 30, 18)
    assert (exposed["pref_correct"], exposed["pref_expected"]) == (3, 6)
    assert exposed["targeted_invented"] == 14 and exposed["preferred_as_required"] == 1


def test_the_frozen_rules_on_the_development_sets():
    """The rules frozen before the held-out run (4d21.2), as recorded: every development posting target
    met; on the end-to-end dev set one unsupported claim remains (ED29-09, a frozen label that counts a
    role in the job's own career area as transferable; documented, not relabelled)."""
    frozen = json.loads((HERE / "results" / "phase4d22_qualification.json").read_text(encoding="utf-8"))
    assert frozen["versions"] == {"reader_rules": "4d21.2", "matching_rules": "4d21.2"}
    for name in ("postings_dev", "postings_regression", "postings_4d21_dev"):
        assert all(frozen["targets"][name].values()), (name, frozen["targets"][name])
    exposed = frozen["sets"]["postings_exposed_4d21"]["metrics"]
    assert exposed["clear_alternative_accuracy"] == 1.0 and exposed["targeted_invented_years"] == 0
    e2e = frozen["sets"]["e2e_dev"]["metrics"]
    assert e2e["decision_accuracy"] == 0.917 and e2e["false_experience_requirements"] == 0 and e2e["false_gaps"] == 0
    assert e2e["unsupported_claims"] == 1 and frozen["targets"]["e2e_dev"] == {"unsupported_claims": False}
    assert frozen["phase4d2_sets"]["dev"]["changed_from_phase4d2"] == []
    comparison = json.loads((HERE / "results" / "phase4d22_ranking_comparison.json").read_text(encoding="utf-8"))
    assert comparison["totals"]["big_ndcg_drops"] == 0 and comparison["investigate"] == []
    assert all(w["order_same"] for w in comparison["watched"].values())


def test_the_heldout_run_is_recorded_as_run_including_its_misses():
    held = _load("results/phase4d22_qualification_heldout.json")
    original = _load("results/phase4d22_qualification_heldout_original.json")
    assert held["heldout_run"] == {"once": True, "original_code": False}
    assert original["heldout_run"] == {"once": True, "original_code": True}
    assert held["versions"]["reader_rules"] == "4d21.2" and original["versions"]["reader_rules"] == "4d21.1"
    postings = held["sets"]["postings_heldout"]["metrics"]
    # The acceptance failure, as it was: never rewritten to look better.
    assert postings["clear_alternative_accuracy"] == 0.95 and postings["required_years_precision"] == 0.882
    assert postings["targeted_invented_years"] == 4 and postings["preferred_as_required"] == 2
    assert held["targets"]["postings_heldout"]["required_years_precision"] is False
    e2e = held["sets"]["e2e_heldout"]["metrics"]
    assert e2e["unsupported_claims"] == 3 and e2e["false_gaps"] == 0 and e2e["false_experience_requirements"] == 0
    assert original["sets"]["postings_heldout"]["metrics"]["clear_alternative_accuracy"] == 0.417
    assert original["sets"]["e2e_heldout"]["metrics"]["false_experience_requirements"] == 110
