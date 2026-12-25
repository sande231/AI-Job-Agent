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
