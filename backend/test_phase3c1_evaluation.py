"""
Phase 3C.1 evaluation data: frozen held-out files, dataset sizes and label
shape.

The held-out files were written by hand, following
evaluation/ground_truth/phase3c1_label_guide.md, before the Phase 3C.1 catalog
and requirement rules were written. Their hashes are pinned here so a later
change to make the numbers look better shows up as a failing test.
"""

import hashlib
from pathlib import Path

import pytest

from evaluation import dataset


EVALUATION = Path(__file__).resolve().parent / "evaluation"

PHASE3C1_HELD_OUT_SHA256 = {
    "dataset/jobs_phase3c1_heldout.json": "be77f3384c101555bd9c2b8195a55c608470f96120c40a375ed1d64a179a2812",
    "ground_truth/job_requirements_phase3c1_heldout.json": "671dcdb6642ccf267348019cd5104d3a95a4ff1a59048b6b79336d00b1950b4b",
    "ground_truth/skill_cases_phase3c1_heldout.json": "dc4201362b2c89eae70e3b254f5775509aa8288fd5d106816fdc1c6c20d54aa2",
    "ground_truth/requirement_cases_phase3c1_heldout.json": "651f2f6fabd580de3261a15231e97bd3c1d5ffe8bd20e92994bf4b95464f1b5b",
    # The conventions the labels follow are frozen with them.
    "ground_truth/phase3c1_label_guide.md": "c7a9c5db83e1a25f03dd77b72aeef374ee2ee731e55374b10d482d4d465a1a8f",
}

REQUIREMENT_CATEGORIES = {"alternatives", "negation", "experience_education", "salary", "eligibility"}
SKILL_CLASSES = {"required", "preferred", "responsibility", "company", "not_required", "informational"}


def test_phase3c1_held_out_files_are_unchanged():
    for name, digest in PHASE3C1_HELD_OUT_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3c1_dataset_sizes_meet_the_brief():
    skills = dataset.skill_cases_phase3c1("dev") + dataset.skill_cases_phase3c1("heldout")
    snippets = dataset.requirement_cases_phase3c1("dev") + dataset.requirement_cases_phase3c1("heldout")
    jobs = dataset.jobs_phase3c1("dev") + dataset.jobs_phase3c1("heldout")

    assert sum(case["kind"] == "normalization" for case in skills) == 100
    assert sum(case["kind"] == "ambiguous" for case in skills) == 50
    assert len(jobs) == 40

    for category in REQUIREMENT_CATEGORIES:
        assert sum(case["category"] == category for case in snippets) == 20, category


def test_phase3c1_ids_are_unique_and_splits_do_not_share_text():
    for loader in (dataset.skill_cases_phase3c1, dataset.requirement_cases_phase3c1):
        dev, held_out = loader("dev"), loader("heldout")
        ids = [case["id"] for case in dev + held_out]
        assert len(ids) == len(set(ids))
        assert not {case["text"] for case in dev} & {case["text"] for case in held_out}

    dev_jobs, held_out_jobs = dataset.jobs_phase3c1("dev"), dataset.jobs_phase3c1("heldout")
    assert not {job["id"] for job in dev_jobs} & {job["id"] for job in held_out_jobs}
    earlier = {job["description"] for job in dataset.jobs() + dataset.jobs_phase3c()}
    assert all(job["description"] not in earlier for job in dev_jobs + held_out_jobs)
    assert not {job["description"] for job in dev_jobs} & {job["description"] for job in held_out_jobs}


@pytest.mark.parametrize("split", dataset.PHASE3C1_SPLITS)
def test_phase3c1_every_job_is_fully_labelled(split):
    jobs = dataset.jobs_phase3c1(split)
    truth = dataset.job_requirements_phase3c1(split)

    assert {job["id"] for job in jobs} == set(truth)

    for job in jobs:
        label = truth[job["id"]]
        assert set(label["skills"]) == SKILL_CLASSES, job["id"]
        # A skill has one class: the strongest one the posting gives it.
        named = [skill for skills in label["skills"].values() for skill in skills]
        assert len(named) == len(set(named)), job["id"]
        assert label["family"] == job["family"]
        assert job["job_url"].startswith("https://jobs.example.com/")


def test_phase3c1_covers_technical_and_nontechnical_jobs_and_formats():
    jobs = dataset.jobs_phase3c1("dev") + dataset.jobs_phase3c1("heldout")
    nontechnical = {"marketing", "warehouse", "finance", "retail", "customer_support",
                    "apprenticeship", "education", "business"}

    assert len({job["family"] for job in jobs}) >= 15
    assert sum(job["family"] in nontechnical for job in jobs) >= 10
    assert any("<li>" in job["description"] for job in jobs)
    assert any(len(job["description"]) > 8000 for job in jobs)
    assert any(len(job["description"]) < 120 for job in jobs)


def test_unknown_phase3c1_split_is_refused():
    with pytest.raises(ValueError):
        dataset.jobs_phase3c1("test")


# ---------------------------------------------------------------- results

import json  # noqa: E402

from evaluation import phase3c1  # noqa: E402

# Recorded before any held-out error was looked at (3674e99), and the
# unchanged Phase 3C code on the new data (0bfea21). Never rewritten.
PHASE3C1_FROZEN_RESULTS_SHA256 = {
    "results/phase3c1_heldout_first_run.json": "cd94fe40af8e43c8148f9d9b0b9dde5afecf4a40237af85c1df9d5ddaaf7f66c",
    "results/phase3c1_before_changes.json": "66318a05dcc2c22e4918c1ef34838c9354a72c94c27a40bd5155f10e3260e470",
}


def test_phase3c1_recorded_runs_are_unchanged():
    for name, digest in PHASE3C1_FROZEN_RESULTS_SHA256.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_phase3c1_results_are_reproduced_exactly():
    # Phase 4D.1 (changed assertion): the original results (rules 4c.1) are
    # kept byte for byte and reproduce with that version (commit 9a4c9a7);
    # the corrected salary reader's results are recorded apart, with every
    # difference, in results/phase4d1_current/ (evaluation/phase4d1_history.py).
    original = phase3c1.RESULTS_PATH.read_bytes()
    assert hashlib.sha256(original).hexdigest() == "88ad6231eb11ea804dd69699b9afdadcf8f9f376fd6b7ae490cc55fb72d48de8"
    # Phase 4D.2 (changed assertion): the Phase 4D.1 record (rules 4d1.2) is
    # kept byte for byte too; the experience attribution's results (rules
    # 4d2.1) are recorded apart, with every difference, in
    # results/phase4d2_current/ (evaluation/phase4d2_history.py).
    phase4d1 = phase3c1.RESULTS_PATH.parent / "phase4d1_current" / "phase3c1_evaluation.json"
    assert hashlib.sha256(phase4d1.read_bytes()).hexdigest() == "b64fd33ad7512f0330fb778876c3c9207105f734ee3a3528b1a694ec560b5b3d"
    # Phase 4D.2.1 (changed assertion): the Phase 4D.2 record is kept byte for
    # byte; the 4d21.1 results (the same except the recorded reader version)
    # are in results/phase4d21_current/ (evaluation/phase4d21_history.py).
    phase4d2 = phase3c1.RESULTS_PATH.parent / "phase4d2_current" / "phase3c1_evaluation.json"
    assert hashlib.sha256(phase4d2.read_bytes()).hexdigest() == "759ec45ae4bd32dcf5623da6bf29afa4b0a12a97cf3558eb1f25ee484f395ff4"
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    # The one difference besides the version: the negation snippet G04 ("Training is provided. No prior
    # Kubernetes experience is necessary.") now quotes both statements (26/26 -> 27/27 evidence exact).
    phase4d21 = phase3c1.RESULTS_PATH.parent / "phase4d21_current" / "phase3c1_evaluation.json"
    assert hashlib.sha256(phase4d21.read_bytes()).hexdigest() == "7b981b96ab64235b55d9548c18947644fac70082bbaac5dfd4f24f7d5649aa7b"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase3c1.RESULTS_PATH.parent / "phase4d22_current" / "phase3c1_evaluation.json").read_bytes()).hexdigest() == \
        "450b8c42067b99cb22f63112302c900722491d72c0f48b5329afb17267a7bde0"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase3c1.RESULTS_PATH.parent / "phase4d23_current" / "phase3c1_evaluation.json").read_bytes()).hexdigest() == \
        "e4fe4bd69b04a8b6831fae09100755adcdc92bfdc5949e03d0a37e8564c4873f"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase3c1.RESULTS_PATH.parent / "phase4d24_current" / "phase3c1_evaluation.json").read_bytes()).hexdigest() == \
        "2d226931294b6c1b53ba6f12ddff9a13a87cd7a56240d1ace7e5f819300c0b89"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase3c1.RESULTS_PATH.parent / "phase4dfinal_current" / "phase3c1_evaluation.json").read_bytes()).hexdigest() == \
        "2c6063d5163d1a8323dd5fb6873e1915e7039a170bde0107be290e82f9740919"
    current = json.loads((phase3c1.RESULTS_PATH.parent / "phase4drelease_current" / "phase3c1_evaluation.json")
                         .read_text(encoding="utf-8"))
    assert phase3c1.current() == current, (
        "Phase 3C.1 results changed. If intended, regenerate with `evaluation.phase4drelease_history` "
        "and explain the difference in docs/PHASE4D_RELEASE_PREPARATION.md."
    )


def test_phase3c1_first_held_out_run_numbers():
    """The first-run figures quoted in docs/PHASE3C1_JOB_UNDERSTANDING.md (before the fixes)."""
    first = json.loads(phase3c1.FIRST_RUN_PATH.read_text(encoding="utf-8"))["heldout"]
    assert first["skill_cases"]["normalization"]["cases_correct"] == 47
    assert first["skill_cases"]["ambiguous"]["cases_correct"] == 23
    assert first["snippets"]["alternatives"]["cases_fully_correct"] == "9/10"
    assert first["snippets"]["negation"]["cases_fully_correct"] == "8/10"
    assert first["jobs"]["evidence_exact"] == "182/182"
