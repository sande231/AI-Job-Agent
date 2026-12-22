"""
Phase 4D.1: the salary evaluation's policy, generator and three sets
(labels version 4d1.1) are frozen before the reader is changed. A changed
file fails here. The Phase 4D salary files stay as they were.
"""

import hashlib
import json
from pathlib import Path

from evaluation import make_salary_phase4d1 as make

HERE = Path(__file__).parent / "evaluation"
FROZEN = {
    "ground_truth/phase4d1_salary_policy.md": "cfa5d611b2b04181ae6c577bb42de638e98ed53fbc84d68c968f60121aa41028",
    "dataset/salary_phase4d1_dev.json": "300841642fcf77e297d2d048d759a16e39a88922d10263d872f5a5cb4565133d",
    "dataset/salary_phase4d1_heldout.json": "e8449f11a98cc41051363f0962da0c1cfb50637fb6c8191406f5bf22aacaccab",
    "dataset/salary_phase4d1_regression.json": "b6dda33802c4dceefdfab7d1d58c71bbee10598da1c9208bc3ec7a9b6423a2b9",
}
# Phase 4D's own files: unchanged by Phase 4D.1.
PHASE4D = {
    "ground_truth/phase4d_salary_label_guide.md": "4427907f15a4e72f9d0ab43e1bbc79b16126b18129c5f4a3343d1452513dcfc3",
    "dataset/salary_phase4d_dev.json": "4abd966960cf927c1c20027dc349ba2cefcd78841d75042c2759e9aadd08a12a",
    "dataset/salary_phase4d_heldout.json": "6b20315e74fd6994df71577be0a3e0524cac0001951abcefd6d2348a7b892ee8",
}


def sets():
    return make.build()


def test_the_policy_and_sets_are_frozen_and_phase4d_is_unchanged():
    for path, digest in {**FROZEN, **PHASE4D}.items():
        assert hashlib.sha256((HERE / path).read_bytes()).hexdigest() == digest, path


def test_the_generator_reproduces_every_set():
    built = sets()
    for name, path in make.OUT.items():
        assert json.loads(path.read_text(encoding="utf-8")) == json.loads(json.dumps(built[name], ensure_ascii=False))


def test_dev_and_heldout_are_large_cover_every_area_and_share_no_wording():
    built = sets()
    for name in ("dev", "heldout"):
        postings = [case for case in built[name]["cases"] if "members" not in case]
        assert len(postings) >= 100, name
        covered = {area for case in built[name]["cases"] for area in case["areas"]}
        assert set(make.AREAS) <= covered, (name, set(make.AREAS) - covered)

    def texts(name):
        cases = built[name]["cases"]
        return ({case.get("description") for case in cases if case.get("description")}
                | {m["description"] for case in cases for m in case.get("members", [])})
    assert texts("dev") & texts("heldout") == set()
    assert {c["title"] for c in built["dev"]["cases"]} & {c["title"] for c in built["heldout"]["cases"]} == set()


def test_every_label_follows_the_policy():
    from services.job_understanding import posting_text
    for name, data in sets().items():
        for case in data["cases"]:
            if "members" in case:
                continue
            text = posting_text(case["description"])["text"]
            for label in case["labels"]:
                assert label["kind"] in make.KINDS and label["period"] in make.PERIODS, case["id"]
                assert label["min"] is not None or label["max"] is not None, case["id"]
                if label["origin"] != "description":
                    continue
                # The amount is quoted from the posting, once.
                assert text.count(label["span"]) == 1, (case["id"], label["span"])
                span = label["span"]
                # No currency from "$" alone, "dollars" alone, "Rs." or "¥".
                if label["currency"] == "USD":
                    assert "USD" in span or "US$" in span or "US dollars" in span, case["id"]
                if label["currency"] is None:
                    assert not any(code in span for code in ("USD", "EUR", "GBP", "CAD", "AUD", "INR", "€", "£", "₹")), \
                        case["id"]
            if case["commission_only"]:
                assert not any(label["kind"] in make.PAY_KINDS for label in case["labels"]), case["id"]


def test_the_regression_set_is_phase4d_relabelled_and_names_the_four_false_claims():
    from evaluation import make_salary_phase4d as phase4d
    old = phase4d.build()
    regression = sets()["regression"]
    old_cases = {c["id"]: c for name in ("dev", "heldout") for c in old[name]["cases"]}
    assert [c["id"] for c in regression["cases"]] == list(old_cases)
    for case in regression["cases"]:
        assert case.get("description") == old_cases[case["id"]].get("description")
    assert regression["false_claims"] == ["D14", "D18", "H18", "H29"]
    by_id = {c["id"]: c for c in regression["cases"]}
    for case_id in regression["false_claims"]:
        assert not any(label["kind"] in make.PAY_KINDS for label in by_id[case_id]["labels"])
