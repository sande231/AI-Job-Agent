"""
Phase 4D FINAL (qualification safety containment): the containment policy,
the challenge sets and the Phase 4D.2.4 baseline were committed before any
safeguard was implemented. These tests pin them, and keep the challenge sets
away from every development run.

A pinned file is never rewritten; a new result goes into a new file
(docs/PHASE4D_FINAL_CONTAINMENT.md).
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from evaluation import make_qualification_phase4d24 as maker
from evaluation import make_qualification_phase4dfinal_challenge as challenge
from evaluation import phase4dfinal_qualification as runner

HERE = Path(__file__).resolve().parent / "evaluation"

PINNED = {
    "ground_truth/phase4dfinal_containment_policy.md": "069a20f8cc0e8e52accf0371d318bc78ded568f862cc435b348b2fa7e5e7788c",
    "dataset/qualification_phase4dfinal_challenge.json": "ad0b108f294178968019ffe349bfc4dbb9073fb43710f9ebc0278fa407b69e4e",
    "dataset/qualification_phase4dfinal_e2e_challenge.json": "bbb7b2bc1b2ead0b1ef812eabf7062605d58b501f261c812e7b1cfd03968493a",
    # The Phase 4D.2.4 code (89a3a62, rules 4d21.4) on every development and regression set, recorded first.
    "results/phase4dfinal_qualification_before.json": "1dc72f723e155d7999d4108d1e4cf7dcf9af500d628e0250e1dd0120276f6580",
    # The exposed Phase 4D.2.4 held-out sets and their record stay byte for byte (regression now).
    "dataset/qualification_phase4d24_heldout.json": "adfbaedc3cc93c3f91dd5b64060e4d47bbab77dc852713b5654efe1b46fa11d8",
    "dataset/qualification_phase4d24_e2e_heldout.json": "29f6bb7f6b313b78950a9c2a63e8c6a9061e890644490c9c2909564e6b0fefd7",
    "results/phase4d24_qualification_heldout.json": "bde355d71e70a939bba94a1c3a9cbf135881f299e4cb20c84222f43902d59734",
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


def test_the_generator_reproduces_the_challenge_sets():
    for name, cases in (("challenge", challenge.challenge_postings()),
                        ("e2e_challenge", maker.e2e_cases(challenge.challenge_e2e_posts(), "challenge"))):
        data = _load(f"dataset/qualification_phase4dfinal_{name}.json")
        assert data["labels_version"] == "4d24.1"
        assert data["cases"] == json.loads(json.dumps(cases)), name


def test_challenge_sizes_and_structures():
    postings = _load("dataset/qualification_phase4dfinal_challenge.json")["cases"]
    assert len(postings) == 36
    kinds = set().union(*(c["kinds"] for c in postings))
    for kind in ("A", "B", "D", "E", "keep", "alternative", "unclear"):
        assert kind in kinds, kind
    cases = _load("dataset/qualification_phase4dfinal_e2e_challenge.json")["cases"]
    jobs = {c["job"]["id"] for c in cases}
    assert len(jobs) == 14 and len(cases) == 18 * 14
    assert {c["candidate"]["kind"] for c in cases} == set(maker.KINDS)


def test_challenge_shares_no_eight_word_sequence_with_any_other_set():
    mine = set()
    for name in ("qualification_phase4dfinal_challenge.json", "qualification_phase4dfinal_e2e_challenge.json"):
        for text in _texts(HERE / "dataset" / name):
            mine |= _grams(text)
    for path in sorted((HERE / "dataset").glob("*.json")):
        if "phase4dfinal" in path.name:
            continue
        try:
            texts = _texts(path)
        except (KeyError, TypeError, AttributeError):
            continue
        assert not any(_grams(t) & mine for t in texts), path.name


def test_the_runner_refuses_the_challenge_sets_outside_the_challenge_modes():
    for name in runner.CHALLENGE:
        with pytest.raises(SystemExit, match="refused"):
            runner.load(name)
    assert set(runner.DEV) == set(runner.last.DEV) | {"postings_exposed_4d24", "e2e_exposed_4d24"}
    assert {"postings_exposed_4d24", "e2e_exposed_4d24"} <= runner.REPORTED_ONLY


def test_the_baseline_is_the_phase4d24_code_and_reproduces_its_heldout_record():
    before = _load("results/phase4dfinal_qualification_before.json")
    assert before["versions"] == {"reader_rules": "4d21.4", "matching_rules": "4d21.4", "career_areas": "3g.4"}
    held = _load("results/phase4d24_qualification_heldout.json")
    for mine, theirs in (("postings_exposed_4d24", "postings_heldout"), ("e2e_exposed_4d24", "e2e_heldout")):
        assert before["sets"][mine]["metrics"] == held["sets"][theirs]["metrics"], mine
    m = before["sets"]["e2e_exposed_4d24"]["metrics"]
    assert (m["unsupported_claims"], m["false_gaps"], m["false_experience_requirements"], m["related_shown"]) == (4, 30, 54, "0/44")
    assert before["sets"]["postings_exposed_4d24"]["metrics"]["invented_years"] == 8
    assert before["sets"]["postings_exposed_4d24"]["metrics"]["preferred_as_required"] == 2


# ---------------------------------------------------------
# The records made after the safeguards (commits f83bf6c and 98e1a83, frozen at 88a200a; the challenge run f11abad).

RECORDS = {
    "results/phase4dfinal_qualification.json": "0ed6b0788d899b12d360caf25093bf4c2d4207e93119bd8f9e55e6ca8434dc7e",
    "results/phase4dfinal_qualification_challenge.json": "6e4e808750843a6a2303fb195ad51470c739ff0eb0892b34fbd4aa21f33c4652",
    "results/phase4dfinal_qualification_challenge_original.json": "55cfec85f2b54ee5cbf8607b2878a421532fb4a8f0583606a9ee7ec4bdbf5d63",
    "results/phase4dfinal_comparison.json": "b9ec6b3736d48a143c562e8eacb1b13fdd8b38ae582b11514d354daa68394d44",
    "results/phase4dfinal_ranking_after.json": "c25611413df51fe63f853eea4463d5cc368d919031f2817c8648eddb3677f2a0",
    "results/phase4dfinal_ranking_comparison.json": "159b3c8bc9b227897f21697227bc0e51d9b00cc1ae45bfaabb5a9a4695cda090",
}


def test_the_records_are_unchanged():
    for name, digest in RECORDS.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, name


def test_the_frozen_record_meets_every_development_target_and_the_regression_measures():
    frozen = _load("results/phase4dfinal_qualification.json")
    assert frozen["versions"] == {"reader_rules": "4d21.5", "matching_rules": "4d21.5", "career_areas": "3g.4"}
    for name, targets in frozen["targets"].items():
        if name not in runner.REPORTED_ONLY:
            assert all(targets.values()), name
    p = frozen["sets"]["postings_exposed_4d24"]["metrics"]
    assert (p["required_years_precision"], p["required_years_recall"], p["invented_years"], p["preferred_as_required"]) == \
        (1.0, 0.929, 0, 0)
    e = frozen["sets"]["e2e_exposed_4d24"]["metrics"]
    assert (e["unsupported_claims"], e["false_gaps"], e["false_experience_requirements"], e["unsupported_strong"]) == (0, 0, 0, 0)
    # What the safeguards cost on the same sets: fewer decisions and four more missed gaps (recorded, not a target).
    assert (e["coverage"], e["missed_gaps"], e["related_shown"], e["decision_accuracy"]) == (0.695, 77, "1/44", 0.789)


def test_the_challenge_record_as_run_with_its_missed_targets():
    """The one challenge run (frozen code) and the 89a3a62 code on the same sets: the targets missed stay missed."""
    now = _load("results/phase4dfinal_qualification_challenge.json")
    was = _load("results/phase4dfinal_qualification_challenge_original.json")
    assert now["versions"]["matching_rules"] == "4d21.5" and was["versions"]["matching_rules"] == "4d21.4"
    for record in (now, was):
        assert not any(record["targets"]["postings_challenge"].values())
        assert record["targets"]["e2e_challenge"] == {"T6_unsupported_claims": False, "T7_false_gaps": False,
                                                      "T8_unsupported_strong": True}
    n, w = now["sets"]["e2e_challenge"]["metrics"], was["sets"]["e2e_challenge"]["metrics"]
    assert (n["unsupported_claims"], n["false_gaps"], n["missed_gaps"], n["decision_accuracy"]) == (1, 17, 41, 0.71)
    assert (w["unsupported_claims"], w["false_gaps"], w["missed_gaps"], w["decision_accuracy"]) == (14, 32, 38, 0.675)
    claims = [r["id"] for r in now["sets"]["e2e_challenge"]["rows"] if any(p.startswith("shown as met") for p in r["problems"])]
    assert claims == ["XE07-09"]
    gaps = sorted({r["job"] for r in now["sets"]["e2e_challenge"]["rows"] if any(p.startswith("a gap where") for p in r["problems"])})
    assert gaps == ["XE07", "XE08", "XE10"]
    pn, pw = now["sets"]["postings_challenge"]["metrics"], was["sets"]["postings_challenge"]["metrics"]
    assert (pn["invented_years"], pn["preferred_as_required"], pn["required_years_recall"]) == (5, 2, 0.846)
    assert (pw["invented_years"], pw["preferred_as_required"], pw["required_years_recall"]) == (10, 4, 0.923)


def test_the_runner_refuses_a_second_challenge_run_and_a_new_development_record(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for argv in (["--challenge-once"], ["--challenge-original"], []):
        with pytest.raises(SystemExit, match="refused"):
            runner.main(argv)


def test_the_ranking_comparison_changes_no_order_label_or_gap():
    totals = _load("results/phase4dfinal_ranking_comparison.json")["totals"]
    assert totals["candidates"] == 112
    for key in ("orders_changed", "top5_changed", "top10_changed", "label_changes", "gap_changes", "big_ndcg_drops",
                "education_status_changes", "experience_text_changes", "alternative_changes", "job_level_changes"):
        assert totals[key] == 0, key
