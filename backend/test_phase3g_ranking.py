"""
Phase 3G ranking work: transferable experience for career changers
(matching rules 3g.1), the IT support and marketing catalog additions,
the D4/D2/D5 comparison script and the preserved 3f.1 results.

Synthetic data only (the Phase 3F and 3G evaluation candidates).
"""

import copy
import hashlib
import json
from pathlib import Path

from evaluation import dataset

EVALUATION = Path(__file__).resolve().parent / "evaluation"
REFERENCE = "2026-12-01"

# Results made with matching rules 3f.1, before the 3G engine changes.
RULES_3F1 = {
    "results/phase3f_dev_rules_3f1.json": "d41b198abe9e8f6143c09ada83182b83c1310d2b793eee6e0b9a3bc4a827a960",
    "results/phase3e_dev_rules_3f1.json": "abbc56c9f89e49e889898537e98a87c95a1722dfae89b40d2a4a4dd29e9014c1",
    "results/phase3e_set3a_rules_3f1.json": "f8919cd879f815ef29b9783ae40fa0bd00e306ab99612cf10d50a19129aabbb7",
    # Phase 3G dev with rules 3f.1, reproduced from 9a6f557 after the fact (see its _note).
    "results/phase3g_dev_rules_3f1.json": "468e4035ca67ffc61ad75aa59c918db6c45ec4384554c82f768ebac0b41d4255",
}


def _fc09():
    return copy.deepcopy(next(c for c in dataset.candidates_phase3f("dev") if c["id"] == "FC09"))


def _job(job_id):
    return next(j for j in dataset.jobs_phase3f() if j["id"] == job_id)


def _match(candidate, job, **profile_changes):
    from evaluation import phase3f
    from services import job_matching

    profile = phase3f.profile_for(candidate)
    profile.update(profile_changes)
    built = job_matching.build_candidate(profile, REFERENCE)
    return job_matching.match(built, job_matching.build_job(job), detail=True), built


def _with_job(job, requirement_lines):
    job = copy.deepcopy(job)
    job["description"] = job["description"].replace("- 2+ years of experience", "\n".join(requirement_lines))
    return job


def test_results_made_with_rules_3f1_are_kept_unchanged():
    for name, digest in RULES_3F1.items():
        assert hashlib.sha256((EVALUATION / name).read_bytes()).hexdigest() == digest, name


def test_fc09_accounting_work_that_used_excel_counts_as_related_years_not_skill_years():
    from services import job_matching

    # Phase 4D.2 (changed assertion): was "3g.3" (Phase 3G.2). 4d2.1 changes whose level and years matching
    # reads; the rest of this test (transferable years, the label) is unchanged and still holds.
    # Phase 4D.2.1 (changed assertion): was "4d2.1"; 4d21.1 meets an alternative qualification through either path.
    # Phase 4D.2.2 (changed assertion): was "4d21.1"; 4d21.2 explains an alternative once and applies M1.
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert job_matching.MATCHING_RULES_VERSION == "4d21.6"
    match, _ = _match(_fc09(), _job("FJ22"))
    experience = match["experience"]
    assert experience["status"] == "transferable"
    assert experience["transferable"] == [{"title": "Staff Accountant", "months": 62, "skills": ["Excel"]}]
    # Says what it is, and never turns the role into years of a skill.
    assert "used Excel, which the posting asks for" in experience["text"]
    assert "not as years of Excel" in experience["text"]
    assert "employer's call" in experience["text"]
    # Phase 3G.2 (changed assertion): was "strong". Years met only with
    # transferable work need the employer's confirmation, so the label is
    # at most "good" (the Phase 3G.1 review: "Strong alignment" next to
    # "Experience needs confirmation").
    assert match["technical_label"] == "good"
    assert match["experience_needs_confirmation"] is True
    assert "Experience could not be compared exactly" not in match["unknowns"]


def test_the_employer_question_stays_for_transferable_years():
    from services import job_explanation
    from services.job_matching import build_job

    match, _ = _match(_fc09(), _job("FJ22"))
    questions = job_explanation.interview_topics(match, build_job(_job("FJ22")), {"highlight": []})["questions"]
    assert "Would your other work count toward the years the posting asks for?" in questions


def test_a_skill_only_listed_or_from_a_project_does_not_make_the_role_transferable():
    candidate = _fc09()
    # SQL and Power BI come from the project and the skills list, not from the accounting role.
    job = copy.deepcopy(_job("FJ22"))
    job["description"] = job["description"].replace("- Excel\n", "")
    assert "Excel" not in job["description"]
    match, _ = _match(candidate, job)
    assert match["experience"]["status"] == "uncertain"
    assert "transferable" not in match["experience"]


def test_years_of_a_named_skill_are_never_filled_from_another_area():
    job = _with_job(_job("FJ22"), ["- 2+ years of Excel experience"])
    match, _ = _match(_fc09(), job)
    assert match["experience"]["status"] != "transferable"


def test_ignored_or_excluded_evidence_does_not_count():
    candidate = _fc09()
    match, built = _match(candidate, _job("FJ22"))
    role_item = next(i for i in built["skills"]["excel"]["items"] if i["kind"] == "employment")
    ignored, _ = _match(candidate, _job("FJ22"), evidence_review={role_item["id"]: {"decision": "ignored"}})
    assert ignored["experience"]["status"] == "uncertain"
    excluded, _ = _match(candidate, _job("FJ22"), matching_exclusions=["Excel"])
    assert excluded["experience"]["status"] != "transferable"


def test_too_few_months_stay_uncertain():
    candidate = _fc09()
    for section in candidate["resume_sections"]:
        section["lines"] = [line.replace("Jul 2020 - Aug 2025", "Jan 2025 - Aug 2025") for line in section["lines"]]
    candidate["resume_text"] = dataset.resume_text(candidate)
    match, _ = _match(candidate, _job("FJ22"))
    assert match["experience"]["status"] != "transferable"


def test_it_support_and_marketing_tools_are_recognised_only_in_a_skill_context():
    from services.skill_catalog import detect_skills

    assert detect_skills("Skills: CompTIA A+, Troubleshooting, Windows, Active Directory") == [
        "Windows", "Active Directory", "CompTIA A+", "Troubleshooting"]
    assert detect_skills("Canva, SEO, HubSpot and Google Analytics") == ["HubSpot", "Google Analytics", "SEO", "Canva"]
    assert detect_skills("We replaced the windows and doors.") == []
    assert detect_skills("Troubleshooting a late bus is part of the day.") == []
    assert detect_skills("Close the Windows before you leave.") == []


def test_teacher_moving_into_it_support_has_postings_with_compared_skills():
    from evaluation import phase3f
    from services import job_matching

    candidate = next(c for c in dataset.candidates_phase3g("dev") if c["id"] == "GC07")
    job = next(j for j in dataset.jobs_phase3g() if j["id"] == "GJ33")
    built = job_matching.build_candidate(phase3f.profile_for(candidate), REFERENCE)
    match = job_matching.match(built, job_matching.build_job(job))
    assert match["coverage"]["text"] == "3 of 3 required qualifications matched"
    assert match["technical_label"] in ("strong", "good")


def test_phase3g_dev_results_are_reproduced_exactly():
    from evaluation import phase3g

    # Phase 4D.2.1 (changed assertion): the saved results (rules 4d2.1) are
    # kept byte for byte and reproduce with that version (commit a199e85);
    # the 4d21.1 results are recorded apart, with every difference, in
    # results/phase4d21_current/ (evaluation/phase4d21_history.py).
    assert hashlib.sha256(phase3g.RESULTS_PATH.read_bytes()).hexdigest() == \
        "3618ac649d324a71372d5f43f7cd2d1ac13b51ee2b963e290732699f776c6110"
    # Phase 4D.2.2 (changed assertion): the Phase 4D.2.1 record (rules 4d21.1) is kept byte for byte and
    # reproduces with that version (commit 99ef84b); the 4d21.2 results are recorded apart, with every
    # difference, in results/phase4d22_current/ (evaluation/phase4d22_history.py).
    assert hashlib.sha256((phase3g.RESULTS_PATH.parent / "phase4d21_current" / "phase3g_dev.json").read_bytes()).hexdigest() == \
        "b5288a8eb8c5b3696dc39dbd8a3a89548874e7a2c28ad53095ced8df054a9143"
    # Phase 4D.2.3 (changed assertion): the Phase 4D.2.2 record (rules 4d21.2) is kept byte for byte and
    # reproduces with that version (commit af499b9); the 4d21.3 results are recorded apart, with every
    # difference, in results/phase4d23_current/ (evaluation/phase4d23_history.py).
    assert hashlib.sha256((phase3g.RESULTS_PATH.parent / "phase4d22_current" / "phase3g_dev.json").read_bytes()).hexdigest() == \
        "194d0346f2b5587e9a9d2f5dc1b4e59124e5e33c002998f46ead32beb38afb38"
    # Phase 4D.2.4 (changed assertion): the Phase 4D.2.3 record (rules 4d21.3) is kept byte for byte and
    # reproduces with that version (commit 3c8dbd3); the 4d21.4 results are recorded apart, with every
    # difference, in results/phase4d24_current/ (evaluation/phase4d24_history.py).
    assert hashlib.sha256((phase3g.RESULTS_PATH.parent / "phase4d23_current" / "phase3g_dev.json").read_bytes()).hexdigest() == \
        "a8e23deb8b0a8472c0dde3f5368dfef438d984d3e67fbe013cdfac2854284470"
    # Phase 4D FINAL (changed assertion): the Phase 4D.2.4 record (rules 4d21.4) is kept byte for byte and
    # reproduces with that version (commit 89a3a62); the 4d21.5 results are recorded apart, with every
    # difference, in results/phase4dfinal_current/ (evaluation/phase4dfinal_history.py).
    assert hashlib.sha256((phase3g.RESULTS_PATH.parent / "phase4d24_current" / "phase3g_dev.json").read_bytes()).hexdigest() == \
        "a8e23deb8b0a8472c0dde3f5368dfef438d984d3e67fbe013cdfac2854284470"
    # Phase 4D release preparation (changed assertion): the Phase 4D FINAL record (rules 4d21.5) is kept byte for byte and
    # reproduces with that version (commit 65f5739); the 4d21.6 results (F1) are recorded apart, with every
    # difference, in results/phase4drelease_current/ (evaluation/phase4drelease_history.py).
    assert hashlib.sha256((phase3g.RESULTS_PATH.parent / "phase4dfinal_current" / "phase3g_dev.json").read_bytes()).hexdigest() == \
        "a8e23deb8b0a8472c0dde3f5368dfef438d984d3e67fbe013cdfac2854284470"
    current = json.loads((phase3g.RESULTS_PATH.parent / "phase4drelease_current" / "phase3g_dev.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(phase3g.dev_results())) == current, (
        "Phase 3G results changed: rerun `evaluation.phase4drelease_history` and explain it in "
        "docs/PHASE4D_RELEASE_PREPARATION.md."
    )


def test_the_comparison_keeps_c2_c9_and_has_no_strict_violations():
    from evaluation import phase3g

    data = json.loads(phase3g.RESULTS_PATH.read_text(encoding="utf-8"))
    set3a = data["regression"]["set3a"]["means"]["D4_flexible_steps"]
    assert set3a["C2"]["ndcg_at_10"] == 0.972 and set3a["C9"]["mrr"] == 1.0
    for block in (data["phase3g_dev"]["final"], *data["regression"].values()):
        for name in phase3g.SHOWN:
            if name != "A_3e":
                assert block["means"][name]["strict_violations_in_main"] == 0, (block["label"], name)


# Written before the held-out run (9e18c60), then the one held-out run.
DECISION_SHA256 = "20af7aadb677f10b2a18a568f32bc5ee10d199ff62f19e2d67d00fdba4869cfc"
HELDOUT_FIRST_RUN_SHA256 = "f23293468a062d9aabb656537818674d46e635e1dd33cd7f4f9a18e18453abf6"


def test_decision_and_first_heldout_run_are_kept_and_d4_stays():
    from evaluation import phase3g

    assert hashlib.sha256(phase3g.DECISION_PATH.read_bytes()).hexdigest() == DECISION_SHA256
    assert hashlib.sha256(phase3g.HELDOUT_FIRST_PATH.read_bytes()).hexdigest() == HELDOUT_FIRST_RUN_SHA256
    decision = json.loads(phase3g.DECISION_PATH.read_text(encoding="utf-8"))
    assert decision["proposal"] is None and decision["default"] == "D4_flexible_steps"
    from services import job_ranking

    assert job_ranking.POLICIES["default"] == job_ranking.POLICIES["flexible_steps"]


def test_the_first_heldout_run_and_the_decision_are_never_rewritten(capsys):
    from evaluation import phase3g

    assert phase3g.main(["phase3g", "--heldout-first-run"]) == 1
    assert "never rewritten" in capsys.readouterr().out
    assert hashlib.sha256(phase3g.HELDOUT_FIRST_PATH.read_bytes()).hexdigest() == HELDOUT_FIRST_RUN_SHA256
