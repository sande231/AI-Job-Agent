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
