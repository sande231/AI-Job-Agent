"""
Phase 4D.2.4: the qualification evaluation was written and committed before
any reader, matching, career-area or display rule of Phase 4D.2.4 changed.
These tests pin:
- the policy, the sets and their labels (labels 4d24.1);
- the 4d21.3 code's results, recorded first;
- the separation of the fresh held-out sets from every development run.

A pinned file is never rewritten; a new result goes into a new file
(docs/PHASE4D24_QUALIFICATION_SAFETY.md).
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from evaluation import make_qualification_phase4d24 as maker
from evaluation import phase4d24_qualification as runner

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4d24_qualification_policy.md": "36ba530d6d6413dee34cd47586a6350fde85784c0d1b75ea63206b74cc3935e1",
    "dataset/qualification_phase4d24_dev.json": "053a5e50f5361cc9f2236ec95e510a4e6275dd99f54a5cb4e9e4c9c8e622494c",
    "dataset/qualification_phase4d24_e2e_dev.json": "a13be6f084efd1e50e3622d526e070a6f88eb4d496cbc734d3f1b95174de582c",
    "dataset/qualification_phase4d24_heldout.json": "adfbaedc3cc93c3f91dd5b64060e4d47bbab77dc852713b5654efe1b46fa11d8",
    "dataset/qualification_phase4d24_e2e_heldout.json": "29f6bb7f6b313b78950a9c2a63e8c6a9061e890644490c9c2909564e6b0fefd7",
    # The 4d21.3 code (3c8dbd3), recorded before any Phase 4D.2.4 rule changed.
    "results/phase4d24_qualification_before.json": "8ee6ac77f64bee8d61148df014a2d04c026ba643db476b4b84706303f1c704fa",
    # The exposed 4D.2.3 held-out sets (regression now) stay byte for byte.
    "dataset/qualification_phase4d23_heldout.json": "6932fe5de27acd751facf80dcfa72ebbf1af51eeea5cbd94cf8fef923c98822e",
    "dataset/qualification_phase4d23_e2e_heldout.json": "fb3f92831f0d04bea52841a0563d1383432f6fe34d384c0e4ae4d2f0f48a6fd9",
    # The implementation frozen before the held-out run (02269d8), the held-out run (once) and the same held-out
    # sets with the Phase 4D.2.3 code (once), kept as run.
    "results/phase4d24_qualification.json": "e83ff4691a0bcaf7a73a7246715db2f5e9e7ee9304365ed818d3177283e2c49c",
    "results/phase4d24_qualification_heldout.json": "bde355d71e70a939bba94a1c3a9cbf135881f299e4cb20c84222f43902d59734",
    "results/phase4d24_qualification_heldout_original.json": "9b526f327fad8ad5ca0e480e4707645366c4df640351859c6798163c3fa3753a",
    "results/phase4d24_ranking_after.json": "32d979f4c0cefd8dc08ee96b05f57535baddedc275a089e0b76f436d60d54245",
    "results/phase4d24_ranking_comparison.json": "99d5897cf903509c200e8182c6af26c1c78ac071e8dfc6e56cb58057f912f463",
}


def _load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def _grams(text, size=8):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def _texts(path):
    out = []
    for case in json.loads(path.read_text(encoding="utf-8"))["cases"]:
        if "description" in case:
            out.append(case["description"])
        elif "job" in case:
            out.append(case["job"].get("description") or "\n".join(case["job"].get("description_lines") or []))
    return out


def test_the_frozen_files_are_unchanged():
    for name, digest in PINNED.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name


def test_the_generators_reproduce_the_sets():
    for name, cases in (("dev", maker.dev_postings()), ("e2e_dev", maker.e2e_cases(maker.dev_e2e_posts(), "dev"))):
        assert _load(f"dataset/qualification_phase4d24_{name}.json")["cases"] == json.loads(json.dumps(cases)), name
    # The held-out generator is a separate module; only this test and the held-out modes touch its output.
    from evaluation import make_qualification_phase4d24_heldout as held
    for name, cases in (("heldout", held.heldout_postings()), ("e2e_heldout", maker.e2e_cases(held.heldout_e2e_posts(), "heldout"))):
        assert _load(f"dataset/qualification_phase4d24_{name}.json")["cases"] == json.loads(json.dumps(cases)), name


def test_sizes_kinds_categories_and_coverage():
    held = _load("dataset/qualification_phase4d24_heldout.json")["cases"]
    assert len(held) >= 130
    assert sum(1 for c in held if c["expected"]["clear"] and c["expected"]["structure"] == "alternative") >= 60
    for name in ("e2e_dev", "e2e_heldout"):
        cases = _load(f"dataset/qualification_phase4d24_{name}.json")["cases"]
        jobs = {c["job"]["id"] for c in cases}
        assert len(jobs) >= 32
        assert len(cases) == 18 * len(jobs)
        assert {c["candidate"]["kind"] for c in cases} == set(maker.KINDS)
        assert {c["expected"]["category"] for c in cases} == set(maker.CATEGORIES)
        assert all(c["expected"]["category"] == maker.CATEGORY_OF[c["candidate"]["kind"]] for c in cases)
    # Every category of policy section 1, and the earlier failure categories, are in the development postings.
    kinds = set().union(*(c["kinds"] for c in _load("dataset/qualification_phase4d24_dev.json")["cases"]))
    for kind in ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F10",
                 "M7", "nested", "unclear", "cumulative"):
        assert kind in kinds, kind
    # The runner's category table is the policy's.
    assert runner.CATEGORY_OF == maker.CATEGORY_OF


def test_heldout_shares_no_eight_word_sequence_with_any_other_set():
    held = set()
    for name in ("qualification_phase4d24_heldout.json", "qualification_phase4d24_e2e_heldout.json"):
        for text in _texts(HERE / "dataset" / name):
            held |= _grams(text)
    for path in sorted((HERE / "dataset").glob("*.json")):
        if "phase4d24_heldout" in path.name or "phase4d24_e2e_heldout" in path.name:
            continue
        try:
            texts = _texts(path)
        except (KeyError, TypeError, AttributeError):
            continue
        assert not any(_grams(t) & held for t in texts), path.name


def test_e2e_labels_follow_the_written_rules():
    from evaluation import make_qualification_phase4d24_heldout as held
    for name, posts in (("e2e_dev", maker.dev_e2e_posts()), ("e2e_heldout", held.heldout_e2e_posts())):
        by_id = {p["id"]: p for p in posts}
        for case in _load(f"dataset/qualification_phase4d24_{name}.json")["cases"]:
            facts = case["candidate"]["facts"]
            post = by_id[case["job"]["id"]]
            lab = maker.applicant_label(post, facts["education"], facts["experience"])
            assert {k: case["expected"][k] for k in ("outcome", "path")} == lab
            assert case["expected"]["related_shown"] == maker.related_only(post, facts["education"], facts["experience"], lab)
    rows = {(c["job"]["id"], c["candidate"]["kind"]): c["expected"]["outcome"]
            for c in _load("dataset/qualification_phase4d24_e2e_dev.json")["cases"]}
    # M7 (changed): a different occupation in the same field (a pharmacy cashier for a medical assistant, a warehouse
    # clerk for a logistics planner) and a neighbouring area (IT support for cybersecurity) are related experience:
    # needs information, never met.
    assert rows[("DF01", "same_area_other_occupation")] == "needs_information"
    assert rows[("DF02", "same_area_other_occupation")] == "needs_information"
    assert rows[("DF03", "same_area_other_occupation")] == "needs_information"
    # M7 (c): duties that describe the kind of work count; unrelated work (a security guard for cybersecurity) never.
    assert rows[("DF01", "comparable_duties")] == "met"
    assert rows[("DF03", "experience_unrelated")] == "not_met"
    # Related experience leaves a years path needing information, never met; a degree-and-years requirement with high
    # school only is still not met.
    assert rows[("DF14", "transferable")] == "not_met"
    assert rows[("DF01", "transferable")] == "needs_information"
    # Students and career changers.
    assert rows[("DF01", "student_with_experience")] == "met"
    assert rows[("DF01", "changer_new_degree")] == "met"
    assert rows[("DF10", "degree_in_progress")] == "not_met"
    # M6 / G9: a degree in another field never meets "Biology majors who have completed their degree".
    assert rows[("DF10", "different_discipline")] == "not_met"
    # An unclear statement (the slash) needs information for everyone.
    assert rows[("DF09", "both")] == "needs_information"


def test_development_runs_cannot_read_the_heldout_sets():
    assert set(runner.DEV).isdisjoint(runner.HELDOUT)
    assert all("phase4d24_heldout" not in str(p) and "phase4d24_e2e_heldout" not in str(p) for p in runner.DEV.values())
    for name in runner.HELDOUT:
        with pytest.raises(SystemExit):
            runner.load(name)
    for path in (HERE / "make_qualification_phase4d24.py", HERE / "phase4d24_qualification.py"):
        assert "make_qualification_phase4d24_heldout" not in path.read_text(encoding="utf-8")


def test_the_e2e_runner_reads_raw_text_only():
    case = _load("dataset/qualification_phase4d24_e2e_dev.json")["cases"][0]
    assert set(case["job"]) == {"id", "title", "company", "location", "source", "job_url", "description", "search_details"}


def test_the_before_results_are_the_4d21_3_code():
    before = _load("results/phase4d24_qualification_before.json")
    assert before["versions"] == {"reader_rules": "4d21.3", "matching_rules": "4d21.3", "career_areas": "3g.3"}
    assert set(before["sets"]) == set(runner.DEV)
    # The exposed 4D.2.3 held-out record, reproduced exactly by the 4d21.3 code.
    exposed = before["sets"]["postings_exposed_4d23"]["metrics"]
    assert (exposed["clear_alternative_accuracy"], exposed["required_years_precision"], exposed["required_years_recall"],
            exposed["invented_years"]) == (0.936, 0.923, 0.889, 2)
    e2e = before["sets"]["e2e_exposed_4d23"]["metrics"]
    assert (e2e["decision_accuracy"], e2e["unsupported_claims"], e2e["false_gaps"], e2e["unsupported_strong"]) == (0.806, 5, 8, 1)
    dev = before["sets"]["e2e_dev"]["metrics"]
    assert (dev["unsupported_claims"], dev["false_gaps"], dev["related_shown"]) == (16, 32, "0/36")


def test_the_frozen_rules_on_the_development_and_regression_sets():
    """The implementation frozen before the held-out run (4d21.4), as recorded."""
    frozen = _load("results/phase4d24_qualification.json")
    assert frozen["versions"] == {"reader_rules": "4d21.4", "matching_rules": "4d21.4", "career_areas": "3g.4"}
    for name, checks in frozen["targets"].items():
        assert checks == {"reported_only": True} or all(checks.values()), (name, checks)
    e2e = frozen["sets"]["e2e_dev"]["metrics"]
    assert (e2e["decision_accuracy"], e2e["unsupported_claims"], e2e["false_gaps"], e2e["unsupported_strong"],
            e2e["false_experience_requirements"], e2e["related_shown"]) == (0.938, 0, 0, 0, 0, "7/36")
    assert {k: v["correct"] for k, v in e2e["by_category"].items()} == {
        "career_changer": "134/160", "experienced": "153/160", "incomplete_profile": "63/64", "recent_graduate": "127/128",
        "student": "63/64"}
    assert all(v["unsupported_claims"] == 0 and v["false_gaps"] == 0 for v in e2e["by_category"].values())
    # The exposed 4D.2.3 held-out set (reported only): one false gap, EZ08-09, where the 4d23.1 label makes every
    # transferable applicant need information; under 4d24.1 six related years for a ten-year path are not met.
    exposed = frozen["sets"]["e2e_exposed_4d23"]
    assert exposed["metrics"]["unsupported_claims"] == 0 and exposed["metrics"]["false_gaps"] == 1
    assert [r["id"] for r in exposed["rows"] if any("a gap where" in p for p in r["problems"])] == ["EZ08-09"]


def test_the_heldout_run_is_recorded_as_run_including_its_misses():
    held = _load("results/phase4d24_qualification_heldout.json")
    original = _load("results/phase4d24_qualification_heldout_original.json")
    assert held["heldout_run"] == {"once": True, "original_code": False}
    assert original["heldout_run"] == {"once": True, "original_code": True}
    assert held["versions"] == {"reader_rules": "4d21.4", "matching_rules": "4d21.4", "career_areas": "3g.4"}
    assert original["versions"] == {"reader_rules": "4d21.3", "matching_rules": "4d21.3", "career_areas": "3g.3"}
    postings = held["sets"]["postings_heldout"]["metrics"]
    # The acceptance result, as it was: never rewritten to look better.
    assert (postings["clear_alternative_accuracy"], postings["required_years_precision"], postings["required_years_recall"],
            postings["invented_years"], postings["preferred_as_required"], postings["field_accuracy"]) == \
        (0.84, 0.765, 0.929, 8, 2, 0.944)
    assert held["targets"]["postings_heldout"] == {
        "T1_clear_alternative_accuracy": False, "T2_required_years_precision": False, "T3_required_years_recall": False,
        "T4_invented_mandatory_years": False, "T5_preferred_as_mandatory": False}
    e2e = held["sets"]["e2e_heldout"]["metrics"]
    assert (e2e["decision_accuracy"], e2e["unsupported_claims"], e2e["false_gaps"], e2e["unsupported_strong"],
            e2e["false_experience_requirements"], e2e["missed_gaps"], e2e["related_shown"]) == (0.783, 4, 30, 0, 54, 73, "0/44")
    assert held["targets"]["e2e_heldout"] == {"T6_unsupported_claims": False, "T7_false_gaps": False,
                                              "T8_unsupported_strong": True}
    # Every false gap and false experience requirement is on three postings whose wording the reader did not know
    # ("is our standard; ... is an accepted alternative", "exempt from the associate degree requirement",
    # "Short of a degree?"); the claims are EW22 (a degree written "Instructional Technology degree" with no article,
    # not read) and EW12-09 (a duty line "Booked private events" for event planning years: "planning" is a generic word).
    rows = held["sets"]["e2e_heldout"]["rows"]
    gaps = {r["job"] for r in rows if any("a gap where" in p or "does not make" in p for p in r["problems"])}
    assert gaps == {"EW02", "EW11", "EW28"}
    assert sorted(r["id"] for r in rows if any("without the evidence" in p for p in r["problems"])) == \
        ["EW12-09", "EW22-02", "EW22-16", "EW22-17"]
    old = original["sets"]["e2e_heldout"]["metrics"]
    assert (old["decision_accuracy"], old["unsupported_claims"], old["false_gaps"], old["false_experience_requirements"]) == \
        (0.616, 19, 82, 108)
    assert original["sets"]["postings_heldout"]["metrics"]["invented_years"] == 12


def test_the_ranking_comparison():
    comparison = _load("results/phase4d24_ranking_comparison.json")
    assert comparison["totals"]["big_ndcg_drops"] == 0 and comparison["investigate"] == []  # T9
    assert (comparison["totals"]["label_changes"], comparison["totals"]["top10_changed"], comparison["totals"]["gap_changes"]) == \
        (3, 1, 0)
    # Every candidate named in the briefs keeps its order.
    assert [name for name, w in comparison["watched"].items() if not w["order_same"]] == []

