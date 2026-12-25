"""
Phase 3E evaluation data: 20 synthetic candidates and 80 synthetic jobs
with relevance grades, all written before any Phase 3E matching or ranking
rule existed. Every Phase 3E data and label file is frozen: the grades may
never be changed to improve a ranking. Synthetic data only.
"""

import hashlib
import re
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3E_FROZEN_SHA256 = {
    "dataset/candidates_phase3e_dev.json": "73a5859fa149e244812fbedfedb0e7380239c7e9306e7667a403ad8453525d2f",
    "dataset/candidates_phase3e_heldout.json": "e28dd7eeaf8b3131f00837a89a360bfbd3779e087e8acc766f142173554e053c",
    "dataset/jobs_phase3e_dev.json": "2801b56ee9eb73d99f727e9987cde9efaa9de23ca2ade221599935609288558b",
    "dataset/jobs_phase3e_heldout.json": "9c3931444b6a3daf5348f1cf3fb811f65b28616edacc25ffd1c41ce9a6eb318a",
    "ground_truth/phase3e_relevance_guide.md": "17831e958a303c5dbc7638d430c9c91dbdb255f002692f71aa562190ce8f5d11",
    "ground_truth/preference_expectations_phase3e.json": "f21931670db354e1b46bbbf1429b934b4cd6bd5cdf40b6232a876ba81d431bf3",
    "ground_truth/relevance_phase3e.json": "90f2689bd785a47b22d67c84dc68e967ad8a01907dde89e1090f8f7e50ddf156",
}


def test_phase3e_data_and_labels_are_unchanged():
    for name, digest in PHASE3E_FROZEN_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3e_sizes_and_splits_do_not_overlap():
    dev_c, held_c = dataset.candidates_phase3e("dev"), dataset.candidates_phase3e("heldout")
    dev_j, held_j = dataset.jobs_phase3e("dev"), dataset.jobs_phase3e("heldout")
    assert len(dev_c) + len(held_c) >= 20 and len(dev_j) + len(held_j) >= 80
    assert not {c["id"] for c in dev_c} & {c["id"] for c in held_c}
    assert not {j["id"] for j in dev_j} & {j["id"] for j in held_j}
    splits = dataset.relevance_phase3e_document()["splits"]
    assert splits["dev"]["candidates"] == [c["id"] for c in dev_c]
    assert splits["heldout"]["jobs"] == [j["id"] for j in held_j]


def test_phase3e_every_candidate_has_relevant_and_irrelevant_jobs():
    grades = dataset.relevance_phase3e()
    assert len(grades) == 20
    for candidate_id, by_job in grades.items():
        assert len(by_job) == 80
        assert any(g >= 2 for g in by_job.values()), candidate_id
        assert sum(1 for g in by_job.values() if g == 0) >= 40, candidate_id


def test_phase3e_covers_the_required_groups():
    groups = {c["group"] for split in dataset.PHASE3E_SPLITS for c in dataset.candidates_phase3e(split)}
    assert {"student", "recent_graduate", "career_changer", "experienced", "nontechnical",
            "keyword_heavy", "incomplete"} <= groups


def test_phase3e_preference_expectations_refer_to_known_ids():
    grades = dataset.relevance_phase3e()
    for item in dataset.preference_expectations_phase3e():
        assert item["candidate"] in grades and item["job"] in grades[item["candidate"]]
        assert item["expected"] in ("aligned", "conflict", "uncertain")


def test_phase3e_data_holds_no_personal_details():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")
    for split in dataset.PHASE3E_SPLITS:
        for candidate in dataset.candidates_phase3e(split):
            text = candidate["resume_text"] + str(candidate["profile"])
            assert not email.search(text) and not phone.search(text) and "http" not in text
            if candidate["resume_text"]:
                assert candidate["resume_text"].startswith(f"Synthetic Candidate {candidate['id']}\n")
        for job in dataset.jobs_phase3e(split):
            assert job["job_url"].startswith("https://jobs.example.com/")
            assert not email.search(job["description"]) and not phone.search(job["description"])


# ---------------------------------------------------------------------------
# Recorded results (evaluation/phase3e.py)

PHASE3E_HELDOUT_FIRST_RUN_SHA256 = "2f0b41ac3722ad105f46ae8369b55961ba9d76d9a35b068454e13546190c5ecc"


def test_phase3e_first_held_out_run_is_never_rewritten():
    from evaluation import phase3e

    digest = hashlib.sha256(phase3e.HELDOUT_FIRST_PATH.read_bytes()).hexdigest()
    assert digest == PHASE3E_HELDOUT_FIRST_RUN_SHA256
    assert phase3e.main(["phase3e", "--heldout-first-run"]) == 1  # refuses to write again
    assert hashlib.sha256(phase3e.HELDOUT_FIRST_PATH.read_bytes()).hexdigest() == digest


def test_phase3e_first_held_out_run_numbers():
    """The figures quoted in docs/PHASE3E_EVALUATION.md (rules 3e.1, default policy, tie-aware)."""
    import json

    from evaluation import phase3e

    first = json.loads(phase3e.HELDOUT_FIRST_PATH.read_text(encoding="utf-8"))
    e = first["means"]["E_full"]["tie_aware"]
    assert (e["precision_at_5"], e["ndcg_at_10"], e["mrr"], e["recall_at_10"]) == (0.533, 0.901, 1.0, 0.972)
    a = first["means"]["A_legacy_keyword"]["tie_aware"]
    assert (a["precision_at_5"], a["ndcg_at_10"], a["mrr"]) == (0.472, 0.693, 0.81)
    assert first["preference_expectations"]["agree"] == first["preference_expectations"]["total"] == 8


def test_phase3e_dev_results_are_reproduced_exactly():
    import json

    from evaluation import phase3e

    # Phase 4D.2.1 (changed assertion): the saved results (matching rules
    # 4d2.1, identical to results/phase4d2_current/phase3e_dev.json) are kept
    # byte for byte and reproduce with that version (commit a199e85). Rules
    # 4d21.1 change two postings' degree-or-equivalent comparison for
    # students with a degree in progress (JE09, JE52); the current results
    # are recorded apart, with every difference, in results/phase4d21_current/
    # (evaluation/phase4d21_history.py).
    import hashlib

    assert hashlib.sha256(phase3e.RESULTS_PATH.read_bytes()).hexdigest() == \
        "0b135c20831baea3ca0539a5440465948fa597ca26a46edefa7e26d438ee077e"
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    # Set 3A was unchanged by 4d21.1 (the saved file); 4d21.2 changes it (one posting, J40, now has its
    # "2+ years" read), so its current results are recorded there too.
    folder = phase3e.RESULTS_PATH.parent
    assert hashlib.sha256((folder / "phase4d21_current" / "phase3e_dev.json").read_bytes()).hexdigest() == \
        "b2d0b79f38cc4d5af04fd556c99431af700ff82b7461d28934f7ecfee77368cb"
    assert hashlib.sha256((folder / "phase4d21_current" / "phase3e_set3a.json").read_bytes()).hexdigest() == \
        "efbb519bf03e2cf0f68db990dfc329a8de90dd8feb3fc4923137228f7561de3f"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((folder / "phase4d22_current" / "phase3e_dev.json").read_bytes()).hexdigest() == \
        "b2d0b79f38cc4d5af04fd556c99431af700ff82b7461d28934f7ecfee77368cb"
    assert hashlib.sha256((folder / "phase4d22_current" / "phase3e_set3a.json").read_bytes()).hexdigest() == \
        "f3914caf68ecac9dfdfa801e857e7e741a4d36eb0446f9b2f7acae029c892855"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((folder / "phase4d23_current" / "phase3e_dev.json").read_bytes()).hexdigest() == \
        "8f5658e44ab38e644992f62e146ddc795d918532fe4ed0410ea403a197daff68"
    assert hashlib.sha256((folder / "phase4d23_current" / "phase3e_set3a.json").read_bytes()).hexdigest() == \
        "756633d639e5c07ba0ba044792d55d3d2d10778e8b2b1495dde3607abd1bf9cd"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((folder / "phase4d24_current" / "phase3e_dev.json").read_bytes()).hexdigest() == \
        "8f5658e44ab38e644992f62e146ddc795d918532fe4ed0410ea403a197daff68"
    assert hashlib.sha256((folder / "phase4d24_current" / "phase3e_set3a.json").read_bytes()).hexdigest() == \
        "756633d639e5c07ba0ba044792d55d3d2d10778e8b2b1495dde3607abd1bf9cd"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((folder / "phase4dfinal_current" / "phase3e_dev.json").read_bytes()).hexdigest() == \
        "8f5658e44ab38e644992f62e146ddc795d918532fe4ed0410ea403a197daff68"
    assert hashlib.sha256((folder / "phase4dfinal_current" / "phase3e_set3a.json").read_bytes()).hexdigest() == \
        "756633d639e5c07ba0ba044792d55d3d2d10778e8b2b1495dde3607abd1bf9cd"
    current = json.loads((folder / "phase4drelease_current" / "phase3e_dev.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(phase3e.dev_results())) == current, (
        "Phase 3E results changed: rerun `evaluation.phase4drelease_history` and explain it in "
        "docs/PHASE4D_RELEASE_PREPARATION.md."
    )
    assert json.loads(json.dumps(phase3e.run_set3a())) == \
        json.loads((folder / "phase4drelease_current" / "phase3e_set3a.json").read_text(encoding="utf-8"))


# The Phase 3E record made with rules 3e.1 (kept when Phase 3F changed the
# rules; evaluation/results/phase3e_dev.json now holds the current rules).
PHASE3E_DEV_RULES_3E1_SHA256 = "f75f59cab987172f9e1cf81806d84af4c515b58a7e412fb7a80645da9baf2128"


def test_phase3e_results_made_with_rules_3e1_are_kept_unchanged():
    path = EVALUATION / "results" / "phase3e_dev_rules_3e1.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PHASE3E_DEV_RULES_3E1_SHA256
