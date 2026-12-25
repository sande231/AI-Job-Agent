"""
Phase 3G.1 evaluation data, frozen before any Phase 3G.1 matching change:
a fresh set of 30 synthetic candidates x 100 synthetic postings in 13
career areas, hand qualification grades and preference judgments stored
apart, hand requirement labels per posting and hand skill labels per
candidate, and the decision rule for comparing the Phase 3G and Phase
3G.1 engines.

Same author as the rules (not an independent judgment). The grades and
labels may never be changed to improve a result. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3G1_FROZEN_SHA256 = {
    "dataset/candidates_phase3g1_dev.json": "783ef0278eb0bd606ee02350ed0d80ee31bb3c69bb9e6fa02a26583f2dfad295",
    "dataset/candidates_phase3g1_heldout.json": "9db3d493576cb8043388d49a69b164ce2a1e51d65b1255c1f79c0a84038cac7b",
    "dataset/jobs_phase3g1.json": "6d9075ab70278fb9fd89a4305fc04ef30303610c954923d545c637186136ef4d",
    "ground_truth/relevance_phase3g1.json": "52b64325db48b7a396e5e0c3b5c6951262e8bc613b991f7991505750c0543d3b",
    "ground_truth/phase3g1_relevance_guide.md": "4b8a1dd511fc5393fb46c1fdca49f6d63dcc7d1a416d2a3067eac44a715753fd",
    "ground_truth/phase3g1_decision_rule.md": "a26f83c5255fd48c530cdcc491db9a2cf8a6fd20e8ce693d5cc809dc25256c8c",
    # Written before any Phase 3G.1 change to the insight checks, frozen before their first run.
    "dataset/claim_probes_phase3g1.json": "13a023cb7838dcf057e54b1445321c722fc8fc514d03aa94e27e530dd5f07899",
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
GROUPS = ("student", "new_graduate", "experienced", "career_changer", "incomplete_profile", "keyword_heavy",
          "overlapping_roles", "ambiguous_goals", "returning")


def test_phase3g1_data_grades_labels_and_rule_are_unchanged():
    for name, digest in PHASE3G1_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g1_size_split_by_whole_candidate_and_every_group_in_both_splits():
    dev, held = dataset.candidates_phase3g1("dev"), dataset.candidates_phase3g1("heldout")
    jobs = dataset.jobs_phase3g1()
    assert len(dev) + len(held) == 30 and len(jobs) == 100
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    document = dataset.relevance_phase3g1_document()
    assert document["splits"] == {"dev": [c["id"] for c in dev], "heldout": [c["id"] for c in held]}
    for group in GROUPS:
        assert any(c["group"] == group for c in dev), group
        assert any(c["group"] == group for c in held), group
    areas = {label["area"] for label in document["job_labels"].values()}
    assert len(areas) >= 13
    # Unseen wording: postings with no requirement headings.
    prose = [jid for jid, label in document["job_labels"].items() if label["wording"] == "prose"]
    assert len(prose) >= 15
    for job in jobs:
        if job["id"] in prose:
            assert not any(line.strip().lower().startswith(("requirements", "- ")) for line in job["description_lines"]), job["id"]


def test_phase3g1_grades_follow_the_written_rule():
    """G = 0 for strict pairs, otherwise max(0, Q - largest persona cost); unknown facts are never a difference."""
    document = dataset.relevance_phase3g1_document()
    grades = dataset.relevance_phase3g1()
    for cid, by_job in document["qualification"].items():
        judged = document["preference_judgments"][cid]
        for jid, q in by_job.items():
            entry = judged.get(jid)
            expected = q if entry is None else (0 if entry.get("strict") else max(0, q - entry["effect"]))
            assert grades[cid][jid] == expected, (cid, jid)
            if entry:
                facts = document["job_facts"][jid]
                for dimension in entry["conflicts"]:
                    if dimension in ("place", "arrangement", "employment"):
                        assert facts[dimension] is not None, (cid, jid, dimension)
        for jid, g in grades[cid].items():
            assert g <= by_job.get(jid, 0)
    assert document["duplicates"] == {"HJ095": "HJ001"}
    for cid, by_job in document["qualification"].items():
        assert by_job.get("HJ095", 0) == by_job.get("HJ001", 0), cid


def test_phase3g1_labels_are_hand_lists_without_scores():
    document = dataset.relevance_phase3g1_document()
    for jid, label in document["job_labels"].items():
        assert set(label) <= {"area", "level", "required", "preferred", "years", "wording", "note"}
        assert all(isinstance(group, list) and group for group in label["required"]), jid
    for cid, label in document["candidate_labels"].items():
        assert label["has_skills"] or cid == "HC08" or label["group"] == "incomplete_profile"


def test_phase3g1_data_holds_no_contact_details_or_outside_links():
    for name in PHASE3G1_FROZEN_SHA256:
        if not name.endswith(".json"):
            continue
        text = (EVALUATION / name).read_text(encoding="utf-8")
        assert not EMAIL.search(text), name
        assert not PHONE.search(text), name
        for link in re.findall(r"https?://[^\s\"]+", text):
            assert link.startswith("https://jobs.example.com/"), (name, link)


def test_phase3g1_claim_probes_cover_every_review_category():
    import json

    data = json.loads((EVALUATION / "dataset/claim_probes_phase3g1.json").read_text(encoding="utf-8"))
    categories = {p["category"] for p in data["probes"]}
    assert categories == {"unsupported_praise", "invented_leadership", "invented_ownership", "false_employment",
                          "invented_numbers", "fabricated_achievement", "unsupported_certification",
                          "incorrect_skill_relationship", "career_guarantee", "eligibility_assumption",
                          "subtle_exaggeration", "valid_detailed", "useful_advice"}
    assert sum(p["expected"] == "accept" for p in data["probes"]) >= 12
    assert {a["expected_result"] for a in data["answers"]} == {"usable", "unusable"}


# Results made with matching rules 3g.1 (Phase 3G), kept when Phase 3G.1
# changed the rules to 3g.2; the files without the suffix hold the current
# rules (the precedent of the _rules_3e1 and _rules_3f1 files).
RULES_3G1 = {
    "results/phase3e_dev_rules_3g1.json": "7b822876c8c6e77202a517b8d0bfaaf69be20cc4090dfefe9552b7e41bc28904",
    "results/phase3e_set3a_rules_3g1.json": "f8919cd879f815ef29b9783ae40fa0bd00e306ab99612cf10d50a19129aabbb7",
    "results/phase3f_dev_rules_3g1.json": "0dcd1a12f7746612ead75402e8903a8eb8f4c374e621ac1652657ed722a572f3",
    "results/phase3g_dev_rules_3g1.json": "28d3ee0c6946e5a29befda189b7d83debe638600c5a8267c56831da08be2d60f",
    # The Phase 3G engine on the Phase 3G.1 dev set, recorded before any change.
    "results/phase3g1_dev_engine_3g.json": "55f111bd831120cedca9ff509c4f6c4142e537df1c64b6413aeb734555c15da4",
}


def test_results_made_with_rules_3g1_are_kept_unchanged():
    for name, digest in RULES_3G1.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g1_dev_comparison_is_reproduced_exactly():
    import json

    from evaluation import phase3g1

    # Phase 4D.2 (changed assertion): the saved results (matching rules 3g.3)
    # are kept byte for byte. With rules 4d2.1 they are the same except the
    # recorded version (results/phase4d2_current/phase3g1_dev.json).
    import hashlib

    assert hashlib.sha256(phase3g1.RESULTS_PATH.read_bytes()).hexdigest() == "7f97d266555428ad7d41920417499062d11b816eb55d7a35093edff53cfabbe3"
    # Phase 4D.2.1 (changed assertion): the Phase 4D.2 record is kept byte for
    # byte too, and still differs from the saved results only in the version
    # (checked on the files); the 4d21.1 results are recorded apart, with
    # every difference, in results/phase4d21_current/ (evaluation/phase4d21_history.py).
    phase4d2_path = phase3g1.RESULTS_PATH.parent / "phase4d2_current" / "phase3g1_dev.json"
    assert hashlib.sha256(phase4d2_path.read_bytes()).hexdigest() == "47e53fadb7b36d16424f0a445fc7ac19446a42b4443a15038cfbc0861e5e81b0"
    phase4d2 = json.loads(phase4d2_path.read_text(encoding="utf-8"))
    saved = json.loads(phase3g1.RESULTS_PATH.read_text(encoding="utf-8"))
    assert saved["phase3g1_dev"]["engine"]["matching_rules"] == "3g.3"
    assert phase4d2["phase3g1_dev"]["engine"]["matching_rules"] == "4d2.1"
    saved["phase3g1_dev"]["engine"]["matching_rules"] = "4d2.1"
    assert phase4d2 == saved
    current = json.loads(json.dumps(phase3g1.dev_results()))
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    # Was: matching_rules "4d21.1" and a comparison with results/phase4d21_current/.
    assert hashlib.sha256((phase3g1.RESULTS_PATH.parent / "phase4d21_current" / "phase3g1_dev.json").read_bytes()).hexdigest() == \
        "550dc891ef93eb1e123f99c8f84ca53301546db65a82bdadb39bb17dd3a0dacb"
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; matching rules 4d21.3.
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; matching rules 4d21.4.
    # Phase 4D FINAL (changed assertion): was "4d21.4"; matching rules 4d21.5.
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert current["phase3g1_dev"]["engine"]["matching_rules"] == "4d21.6"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase3g1.RESULTS_PATH.parent / "phase4d22_current" / "phase3g1_dev.json").read_bytes()).hexdigest() == \
        "d9fd9e8a726250d62d540f45f9a724c5c296320ae21914f84483a74683bf6f00"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase3g1.RESULTS_PATH.parent / "phase4d23_current" / "phase3g1_dev.json").read_bytes()).hexdigest() == \
        "a25ff13f8cd1f25f24141fea5edcbb19860eb13675dd241f36a4ef082e1e0807"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase3g1.RESULTS_PATH.parent / "phase4d24_current" / "phase3g1_dev.json").read_bytes()).hexdigest() == \
        "8c9e02117407653fe4a43fddf5eb966ab297ec4f6c819ab54e080acb12f706fe"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase3g1.RESULTS_PATH.parent / "phase4dfinal_current" / "phase3g1_dev.json").read_bytes()).hexdigest() == \
        "03920fa87ae97236a6d07e3a2103885d160b9661909e294a52baac927bb8e7be"
    assert current == json.loads((phase3g1.RESULTS_PATH.parent / "phase4drelease_current" / "phase3g1_dev.json").read_text(encoding="utf-8")), (
        "Phase 3G.1 dev results changed: rerun `evaluation.phase4drelease_history` and explain it in "
        "docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md (never after the held-out run to tune a rule)."
    )


# The insight results made with the Phase 3G checks (insight rules 3g.1).
RULES_3G1["results/phase3f_insights_dev_rules_3g1.json"] = "95ee924c97e4f4793b296c714a3bd66ce0c3fca2cb4426492593c4b94f993d4b"
RULES_3G1["results/phase3g_claims_rules_3g1.json"] = "7fbcba2565c5ea20ea6e808c816e5fb29f715b724d50f2fd17665e193aedb55c"
RULES_3G1["results/phase3g1_claims_before_changes.json"] = "b7e448b3772b604b0895ab0a25de50c1c47162c2ec1545795887d23063f84b8c"


def test_phase3g1_claim_probe_results_are_reproduced_exactly():
    import json

    from evaluation import phase3g1_claims

    assert json.loads(json.dumps(phase3g1_claims.run())) == json.loads(phase3g1_claims.RESULTS_PATH.read_text(encoding="utf-8"))
