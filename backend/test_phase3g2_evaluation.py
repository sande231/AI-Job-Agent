"""
Phase 3G.2 evaluation data, frozen before any Phase 3G.2 matching change:
a fresh regression set of 18 synthetic candidates x 40 synthetic postings
for the three Phase 3G.1 held-out regressions (the senses of scheduling,
experience accuracy, incomplete profiles), hand labels and the decision
rule for comparing the Phase 3G.1 and Phase 3G.2 engines.

Same author as the rules (not an independent judgment). The grades and
labels may never be changed to improve a result. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3G2_FROZEN_SHA256 = {
    "dataset/candidates_phase3g2_dev.json": "a3382ae4014cadba6c1df484699fb4e0e25ad1345a481ea162689292a79b5a8b",
    "dataset/candidates_phase3g2_heldout.json": "1d268d0d7a9f64d7dd76705855e895d7efe02c5dc1753ee33aba73a29b183b4f",
    "dataset/jobs_phase3g2.json": "e41247ba7f8ebe60a0e553a395a8eff0028858e0251a4fcab7086d1681d32de4",
    "ground_truth/relevance_phase3g2.json": "24458216f4919ee82585aeb8ed64a424f19a1dedb46f8df36bc6859644bfe5dc",
    "ground_truth/phase3g2_label_guide.md": "f543cb11dfb16471f7e16fb7c34c0445f1ba1a14448f6a9034866463049ff82a",
    "ground_truth/phase3g2_decision_rule.md": "198af78e55671d48059856583b5584a99d772d64bcf69e42ba5f2ffae15e3c02",
    # The Phase 3G.1 engine on the development data, recorded before any Phase 3G.2 change.
    "results/phase3g2_dev_engine_3g1.json": "f99a60d69dd254dd758b11de7f53d7fb7dad39a5c2f941a769f16a7d4a81cd3a",
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
FOCUS_BOTH_SPLITS = ("scheduling_positive", "scheduling_negative", "thin_profile", "control_verified",
                     "coursework_not_certification")


def test_phase3g2_data_labels_rule_and_baseline_are_unchanged():
    for name, digest in PHASE3G2_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3g2_split_by_whole_candidate_covering_each_regression_in_both_splits():
    dev, held = dataset.candidates_phase3g2("dev"), dataset.candidates_phase3g2("heldout")
    assert len(dev) == 10 and len(held) == 8 and len(dataset.jobs_phase3g2()) == 40
    assert not {c["id"] for c in dev} & {c["id"] for c in held}
    document = dataset.relevance_phase3g2_document()
    assert document["splits"] == {"dev": [c["id"] for c in dev], "heldout": [c["id"] for c in held]}
    labels = document["candidate_labels"]
    for focus in FOCUS_BOTH_SPLITS:
        assert any(focus in labels[c["id"]]["focus"] for c in dev), focus
        assert any(focus in labels[c["id"]]["focus"] for c in held), focus
    # Experience in a neighbouring area, in both splits and several areas.
    neighbour = [f for c in labels.values() for f in c["focus"] if "_vs_" in f]
    assert len(set(neighbour)) >= 5
    assert len({c["area"] for c in dev}) >= 5 and len({c["area"] for c in held}) >= 5


def test_phase3g2_grades_and_experience_labels_follow_the_written_rule():
    document = dataset.relevance_phase3g2_document()
    for cid, by_grade in document["grades"].items():
        strict = set(document["strict_violations"].get(cid, ()))
        for job, q in document["qualification"][cid].items():
            final = 0 if job in strict else q
            assert (job in by_grade.get(str(final), [])) == bool(final), (cid, job)
    for cid, rows in document["experience"].items():
        months = document["candidate_labels"][cid]["months_by_area"]
        for jid, verified in rows.items():
            label = document["job_labels"][jid]
            have = sum(months.values()) if label["years_area"] == "general" else months.get(label["years_area"], 0)
            assert verified == (have >= label["years"] * 12), (cid, jid)
    # Ambiguous skills are never also listed as skills the person has.
    for cid, row in document["candidate_labels"].items():
        assert not set(row["has_skills"]) & set(row["ambiguous_skills"]), cid


def test_phase3g2_incomplete_profiles_are_never_graded_highly_relevant():
    document = dataset.relevance_phase3g2_document()
    for cid, row in document["candidate_labels"].items():
        if row["group"] == "incomplete_profile":
            assert max(document["qualification"][cid].values()) <= 2, cid


def test_phase3g2_data_holds_no_contact_details_or_outside_links():
    for name in ("dataset/candidates_phase3g2_dev.json", "dataset/candidates_phase3g2_heldout.json",
                 "dataset/jobs_phase3g2.json", "ground_truth/relevance_phase3g2.json"):
        text = (EVALUATION / name).read_text(encoding="utf-8")
        assert not EMAIL.search(text), name
        assert not PHONE.search(text), name
        for url in re.findall(r"https?://[^\s\"]+", text):
            assert url.startswith("https://jobs.example.com/"), url


# ---------------------------------------------------------------- after the corrections

# The decision (development data only), every attempt, and the one
# held-out run: written once, never rewritten.
PHASE3G2_RECORDED_SHA256 = {
    "results/phase3g2_decision.json": "408f747987e55c774fb58a5583960b6e1a91ec426c5f1d3817410817c8ce91cb",
    "results/phase3g2_dev_attempts.json": "ed396c62405858820dcbef3659daff3b7d82061a15ffada8efa8e5bb2601b7b8",
    "results/phase3g2_heldout_first_run.json": "51ee4943110c3b0eb18e15844b6161223eaf7bf44490a5e27ecf3d7166efbae3",
}

# Results made with matching rules 3g.2 (Phase 3G.1), kept when Phase 3G.2
# changed the rules to 3g.3; the files without the suffix hold the current
# rules (the precedent of the _rules_3e1, _rules_3f1 and _rules_3g1 files).
RULES_3G2 = {
    "results/phase3e_dev_rules_3g2.json": "022bcf4ae53c056b39ca32b18e61877a4180f7fd1505927705499d4e3cdb36c8",
    "results/phase3e_set3a_rules_3g2.json": "bc0c4f697d1e020f69bc722e15c62261caffa2a1178e76be69303e6b6651fdc2",
    "results/phase3f_dev_rules_3g2.json": "d444ff10fe186f8085c367e1adffaad39e4bd86416f7f916579c8354479473b4",
    "results/phase3g_dev_rules_3g2.json": "6657ce94654098ba437053cc765b62d730494cff2baab3b1f38bcccc2c5d4aec",
    "results/phase3g1_dev_rules_3g2.json": "82c44865daa10b810f44e4c577346ba3abf81fd6608c5dc436da5c6f80e63c55",
}


def test_the_decision_attempts_and_held_out_run_are_kept_unchanged():
    for name, digest in {**PHASE3G2_RECORDED_SHA256, **RULES_3G2}.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_the_decision_was_recorded_before_the_held_out_run():
    import json

    decision = json.loads((EVALUATION / "results/phase3g2_decision.json").read_text(encoding="utf-8"))
    held = json.loads((EVALUATION / "results/phase3g2_heldout_first_run.json").read_text(encoding="utf-8"))
    assert decision["kept"] is True and all(check["pass"] for check in decision["checks"].values())
    assert held["decision_before_heldout"] == decision["decision"]
    # Reported as it is: one held-out candidate (RC15, an incomplete profile)
    # is lower by more than the development limit of 0.100.
    assert held["change_per_candidate"]["RC15"] == -0.232


def test_phase3g2_dev_results_are_reproduced_exactly():
    import json

    from evaluation import phase3g2

    # Phase 4D.2 (changed assertion): the saved results (matching rules 3g.3)
    # are kept byte for byte. With rules 4d2.1 they are the same except the
    # recorded version (results/phase4d2_current/phase3g2_dev.json).
    import hashlib

    assert hashlib.sha256(phase3g2.RESULTS_PATH.read_bytes()).hexdigest() == "0774d5f86e8201ab76258d8f71b099b5b674f61de988b934380180ef9595751a"
    # Phase 4D.2.1 (changed assertion): the Phase 4D.2 record is kept byte for
    # byte too, and still differs from the saved results only in the version
    # (checked on the files); the 4d21.1 results are recorded apart, with
    # every difference, in results/phase4d21_current/ (evaluation/phase4d21_history.py).
    phase4d2_path = phase3g2.RESULTS_PATH.parent / "phase4d2_current" / "phase3g2_dev.json"
    assert hashlib.sha256(phase4d2_path.read_bytes()).hexdigest() == "61e602add7d114725b5d05402da98ba3969e4b33d62a3ed1a07deb704e6af5f7"
    phase4d2 = json.loads(phase4d2_path.read_text(encoding="utf-8"))
    saved = json.loads(phase3g2.RESULTS_PATH.read_text(encoding="utf-8"))
    assert saved["phase3g2_dev"]["engine"]["matching_rules"] == "3g.3"
    assert phase4d2["phase3g2_dev"]["engine"]["matching_rules"] == "4d2.1"
    saved["phase3g2_dev"]["engine"]["matching_rules"] = "4d2.1"
    assert phase4d2 == saved
    current = json.loads(json.dumps(phase3g2.dev_results()))
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    # Was: matching_rules "4d21.1" and a comparison with results/phase4d21_current/.
    assert hashlib.sha256((phase3g2.RESULTS_PATH.parent / "phase4d21_current" / "phase3g2_dev.json").read_bytes()).hexdigest() == \
        "97c8f6fa181440562ba9c3d34079da9b8fd3282b8127e5d89d919b71b186b6d6"
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; matching rules 4d21.3.
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; matching rules 4d21.4.
    # Phase 4D FINAL (changed assertion): was "4d21.4"; matching rules 4d21.5.
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert current["phase3g2_dev"]["engine"]["matching_rules"] == "4d21.6"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase3g2.RESULTS_PATH.parent / "phase4d22_current" / "phase3g2_dev.json").read_bytes()).hexdigest() == \
        "0120e99e66d03c97f0dee098b3de3045fc9898a8b118db3b0f1d17af23e868ab"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase3g2.RESULTS_PATH.parent / "phase4d23_current" / "phase3g2_dev.json").read_bytes()).hexdigest() == \
        "0497054f25d27348abdbd79e2d0e85bd61795f02879909b7ed76c65f0236d78d"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase3g2.RESULTS_PATH.parent / "phase4d24_current" / "phase3g2_dev.json").read_bytes()).hexdigest() == \
        "4f002c0ea4b30cb6ca4592142baa261c92ae0445c2f4681be1154261e50d8f74"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase3g2.RESULTS_PATH.parent / "phase4dfinal_current" / "phase3g2_dev.json").read_bytes()).hexdigest() == \
        "0f02942da82e26367a080107ebd06eaf3d8976d6786cb219d740ce5c1d3a8b62"
    assert current == json.loads((phase3g2.RESULTS_PATH.parent / "phase4drelease_current" / "phase3g2_dev.json").read_text(encoding="utf-8")), (
        "Phase 3G.2 dev results changed: rerun `evaluation.phase4drelease_history` and explain it in "
        "docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md (never after the held-out run to tune a rule)."
    )
