"""
Phase 4D.2.3: the qualification evaluation was written and committed before
any reader, matching or display rule of Phase 4D.2.3 changed. These tests pin:
- the policy, the sets and their labels (labels 4d23.1);
- the 4d21.2 code's results, recorded first;
- the separation of the fresh held-out sets from every development run.

A pinned file is never rewritten; a new result goes into a new file
(docs/PHASE4D23_QUALIFICATION_FINALIZATION.md).
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from evaluation import make_qualification_phase4d23 as maker
from evaluation import phase4d23_qualification as runner

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4d23_qualification_policy.md": "5406a69323b88bf8ff1f56b5766e6c82af3767ebb3ad6e1d166a0b8b1d6dbf5e",
    "dataset/qualification_phase4d23_dev.json": "2a88b04f1b3ab4ecae092188ae9f791391fd7bf903521bd20a3c1e061ad26664",
    "dataset/qualification_phase4d23_e2e_dev.json": "c97194a4145aebafc11cf45c0ad2893401c6c47ff05e03c8e9610a90622abbb1",
    "dataset/qualification_phase4d23_heldout.json": "6932fe5de27acd751facf80dcfa72ebbf1af51eeea5cbd94cf8fef923c98822e",
    "dataset/qualification_phase4d23_e2e_heldout.json": "fb3f92831f0d04bea52841a0563d1383432f6fe34d384c0e4ae4d2f0f48a6fd9",
    # The 4d21.2 code (af499b9), recorded before any Phase 4D.2.3 rule changed.
    "results/phase4d23_qualification_before.json": "43e6cc93082dae69c5c7176471074a91e0c1431d2201f31b3d70bc92896f1d21",
    # Every earlier qualification set stays byte for byte (also pinned by its own phase's tests).
    "dataset/qualification_phase4d22_heldout.json": "917b79bd88534dccd6fc79d0a77df93efdeed1113382c5c909621aa89963f0cc",
    "dataset/qualification_phase4d22_e2e_heldout.json": "9d1f1629438abe58aeb7734e987972f7a32ed63b316a772c77e23a81ba93ee36",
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
        assert _load(f"dataset/qualification_phase4d23_{name}.json")["cases"] == json.loads(json.dumps(cases)), name
    # The held-out generator is a separate module; only this test and the held-out modes touch its output.
    from evaluation import make_qualification_phase4d23_heldout as held
    for name, cases in (("heldout", held.heldout_postings()), ("e2e_heldout", maker.e2e_cases(held.heldout_e2e_posts(), "heldout"))):
        assert _load(f"dataset/qualification_phase4d23_{name}.json")["cases"] == json.loads(json.dumps(cases)), name


def test_sizes_kinds_and_coverage():
    held = _load("dataset/qualification_phase4d23_heldout.json")["cases"]
    assert len(held) >= 120
    assert sum(1 for c in held if c["expected"]["clear"] and c["expected"]["structure"] == "alternative") >= 60
    for name in ("e2e_dev", "e2e_heldout"):
        cases = _load(f"dataset/qualification_phase4d23_{name}.json")["cases"]
        jobs = {c["job"]["id"] for c in cases}
        assert len(jobs) >= 30
        assert len(cases) == 14 * len(jobs)
        assert {c["candidate"]["kind"] for c in cases} == set(maker.KINDS)
    # Every category of policy section 1 is in the development postings.
    kinds = set().union(*(c["kinds"] for c in _load("dataset/qualification_phase4d23_dev.json")["cases"]))
    for kind in ("preferred", "optional", "ownership", "parenthetical", "field", "cumulative", "substitution", "completed",
                 "spent_working", "unconfirmed", "nested", "unclear"):
        assert kind in kinds, kind


def test_heldout_shares_no_eight_word_sequence_with_any_other_set():
    held = set()
    for name in ("qualification_phase4d23_heldout.json", "qualification_phase4d23_e2e_heldout.json"):
        for text in _texts(HERE / "dataset" / name):
            held |= _grams(text)
    for path in sorted((HERE / "dataset").glob("*.json")):
        if "phase4d23_heldout" in path.name or "phase4d23_e2e_heldout" in path.name:
            continue
        try:
            texts = _texts(path)
        except (KeyError, TypeError, AttributeError):
            continue
        assert not any(_grams(t) & held for t in texts), path.name


def test_e2e_labels_follow_the_written_rules():
    from evaluation import make_qualification_phase4d23_heldout as held
    for name, posts in (("e2e_dev", maker.dev_e2e_posts()), ("e2e_heldout", held.heldout_e2e_posts())):
        by_id = {p["id"]: p for p in posts}
        for case in _load(f"dataset/qualification_phase4d23_{name}.json")["cases"]:
            facts = case["candidate"]["facts"]
            lab = maker.applicant_label(by_id[case["job"]["id"]], facts["education"], facts["experience"])
            assert {k: case["expected"][k] for k in ("outcome", "path")} == lab
    rows = {(c["job"]["id"], c["candidate"]["kind"]): c["expected"]["outcome"]
            for c in _load("dataset/qualification_phase4d23_e2e_dev.json")["cases"]}
    # M6: an unrelated discipline never meets a named field; a related one needs information unless the posting opens it.
    assert rows[("DE07", "different_discipline")] == "not_met"
    assert rows[("DE07", "related_field")] == "needs_information"
    assert rows[("DE08", "related_field")] == "met"
    assert rows[("DE07", "field_not_shown")] == "needs_information"
    # M1: a completed degree is required, so one in progress does not meet it, even for an internship.
    assert rows[("DE05", "degree_in_progress")] == "not_met"
    assert rows[("DE28", "degree_in_progress")] == "met"
    # M7: six years in the job's own occupation meet a years path; unrelated work does not.
    assert rows[("DE01", "experience_no_degree")] == "met"
    assert rows[("DE01", "experience_unrelated")] == "not_met"


def test_development_runs_cannot_read_the_heldout_sets():
    assert set(runner.DEV).isdisjoint(runner.HELDOUT)
    assert all("phase4d23_heldout" not in str(p) and "phase4d23_e2e_heldout" not in str(p) for p in runner.DEV.values())
    for name in runner.HELDOUT:
        with pytest.raises(SystemExit):
            runner.load(name)
    for path in (HERE / "make_qualification_phase4d23.py", HERE / "phase4d23_qualification.py"):
        assert "make_qualification_phase4d23_heldout" not in path.read_text(encoding="utf-8")


def test_the_e2e_runner_reads_raw_text_only():
    case = _load("dataset/qualification_phase4d23_e2e_dev.json")["cases"][0]
    assert set(case["job"]) == {"id", "title", "company", "location", "source", "job_url", "description", "search_details"}


def test_the_before_results_are_the_4d21_2_code():
    before = _load("results/phase4d23_qualification_before.json")
    assert before["versions"] == {"reader_rules": "4d21.2", "matching_rules": "4d21.2"}
    assert set(before["sets"]) == set(runner.DEV)
    # The exposed 4D.2.2 held-out record, reproduced exactly by the 4d21.2 code.
    exposed = before["sets"]["postings_exposed_4d22"]["metrics"]
    assert (exposed["clear_alternative_accuracy"], exposed["required_years_precision"], exposed["preferred_as_required"],
            exposed["invented_years"]) == (0.95, 0.882, 2, 4)
    e2e = before["sets"]["e2e_exposed_4d22"]["metrics"]
    assert (e2e["unsupported_claims"], e2e["explanation_consistency"], e2e["by_kind"]["experience_no_degree"]) == (3, "250/280", "13/30")
