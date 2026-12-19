"""
Load the Phase 3A synthetic evaluation data.

dataset/       inputs the app would see (resume text, job postings, AI replies)
ground_truth/  expected facts and relevance, written by hand

The two are kept apart on purpose: no matching code reads ground_truth/,
and nothing in ground_truth/ was produced by matching code.
"""

import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
GROUND_TRUTH = HERE / "ground_truth"


def _load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def resume_text(candidate):
    """The text a PDF upload of this resume would give the app."""
    lines = []

    for section in candidate["resume_sections"]:
        lines.append(section["heading"])
        lines.extend(section["lines"])

    return "\n".join(lines) + "\n"


def resume_lines_by_section(candidate):
    """{line: heading} for every line under a section heading."""
    return {
        line: section["heading"]
        for section in candidate["resume_sections"]
        for line in section["lines"]
    }


def job_description(job):
    text = "\n".join(job["description_lines"])
    padding = job.get("padding")

    if padding:
        text = text + "\n" + "\n".join([padding["paragraph"]] * padding["times"])

    return text


def candidates():
    """[candidate] with resume_text added."""
    result = []

    for candidate in _load(DATASET / "candidates.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate)
        result.append(candidate)

    return result


def jobs():
    """[job] in the shape the app stores (description as one text)."""
    result = []

    for job in _load(DATASET / "jobs.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)

    return result


def ai_replies():
    return _load(DATASET / "ai_replies.json")["replies"]


def candidate_evidence():
    return _load(GROUND_TRUTH / "candidate_evidence.json")["candidates"]


def job_requirements():
    return _load(GROUND_TRUTH / "job_requirements.json")["jobs"]


def relevance():
    """{candidate_id: {job_id: grade}} - jobs not listed are grade 0."""
    data = _load(GROUND_TRUTH / "relevance.json")
    all_jobs = [job["id"] for job in jobs()]
    grades = {}

    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}

        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)

    return grades


def relevance_document():
    return _load(GROUND_TRUTH / "relevance.json")


def skill_alias_cases():
    return _load(GROUND_TRUTH / "skill_alias_cases.json")["cases"]


def preference_expectations():
    return _load(GROUND_TRUTH / "preference_expectations.json")


def ai_reply_expectations():
    return _load(GROUND_TRUTH / "ai_reply_expectations.json")["expectations"]


def ai_replies_phase3b():
    """Phase 3B regression replies (independent of the Phase 3A ones)."""
    return _load(DATASET / "ai_replies_phase3b.json")["replies"]


def ai_reply_expectations_phase3b():
    return _load(GROUND_TRUTH / "ai_reply_expectations_phase3b.json")["expectations"]


def reply_groups():
    return _load(GROUND_TRUTH / "reply_groups.json")["groups"]


def jobs_phase3c():
    """Phase 3C held-out postings, written before the extractor existed."""
    result = []

    for job in _load(DATASET / "jobs_phase3c.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)

    return result


def job_requirements_phase3c():
    return _load(GROUND_TRUTH / "job_requirements_phase3c.json")["jobs"]


def skill_alias_cases_phase3c():
    return _load(GROUND_TRUTH / "skill_alias_cases_phase3c.json")["cases"]


# Phase 3C.1. Each set comes in two splits: "dev" may be used while writing
# rules; "heldout" is frozen (hashes pinned in test_phase3c1_evaluation.py).
PHASE3C1_SPLITS = ("dev", "heldout")


def _phase3c1_split(split):
    if split not in PHASE3C1_SPLITS:
        raise ValueError(f"unknown Phase 3C.1 split: {split}")
    return split


def jobs_phase3c1(split):
    result = []

    for job in _load(DATASET / f"jobs_phase3c1_{_phase3c1_split(split)}.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)

    return result


def job_requirements_phase3c1(split):
    return _load(GROUND_TRUTH / f"job_requirements_phase3c1_{_phase3c1_split(split)}.json")["jobs"]


def skill_cases_phase3c1(split):
    return _load(GROUND_TRUTH / f"skill_cases_phase3c1_{_phase3c1_split(split)}.json")["cases"]


def requirement_cases_phase3c1(split):
    return _load(GROUND_TRUTH / f"requirement_cases_phase3c1_{_phase3c1_split(split)}.json")["cases"]


# Phase 3D: resumes and candidate evidence. Same two splits as 3C.1: "dev"
# may be used while writing rules; "heldout" is frozen (hashes pinned in
# test_phase3d_evaluation.py) and was labelled before any Phase 3D rule.
PHASE3D_SPLITS = ("dev", "heldout")


def _phase3d_split(split):
    if split not in PHASE3D_SPLITS:
        raise ValueError(f"unknown Phase 3D split: {split}")
    return split


def resumes_phase3d(split):
    return _load(DATASET / f"resumes_phase3d_{_phase3d_split(split)}.json")["resumes"]


def resume_reference_date_phase3d(split):
    return _load(DATASET / f"resumes_phase3d_{_phase3d_split(split)}.json")["reference_date"]


def resume_labels_phase3d(split):
    return _load(GROUND_TRUTH / f"resume_labels_phase3d_{_phase3d_split(split)}.json")["labels"]


def resume_cases_phase3d(split):
    return _load(GROUND_TRUTH / f"resume_cases_phase3d_{_phase3d_split(split)}.json")


def resume_pdfs_phase3d(split):
    return _load(DATASET / "pdfs_phase3d.json")["pdfs"][_phase3d_split(split)]


def resume_pdf_outcomes_phase3d():
    return _load(GROUND_TRUTH / "pdf_outcomes_phase3d.json")["outcomes"]


def resume_pdf_path_phase3d(name):
    return DATASET / "pdfs_phase3d" / name


# Phase 3E: personalized matching and ranking. 20 candidates and 80 jobs,
# written with their grades before any Phase 3E rule. "dev" may be used
# while writing rules; "heldout" (CE15-CE20, JE57-JE80) is frozen (hashes
# pinned in test_phase3e_evaluation.py). The cloud and DevOps family is
# held-out only.
PHASE3E_SPLITS = ("dev", "heldout")


def _phase3e_split(split):
    if split not in PHASE3E_SPLITS:
        raise ValueError(f"unknown Phase 3E split: {split}")
    return split


def candidates_phase3e(split):
    """[candidate] with resume_text ("" when there is no resume)."""
    result = []

    for candidate in _load(DATASET / f"candidates_phase3e_{_phase3e_split(split)}.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate) if candidate["resume_sections"] else ""
        result.append(candidate)

    return result


def jobs_phase3e(split):
    result = []

    for job in _load(DATASET / f"jobs_phase3e_{_phase3e_split(split)}.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)

    return result


def relevance_phase3e_document():
    return _load(GROUND_TRUTH / "relevance_phase3e.json")


def relevance_phase3e():
    """{candidate_id: {job_id: grade}} over all 80 jobs - jobs not listed are 0."""
    data = relevance_phase3e_document()
    all_jobs = [job_id for split in PHASE3E_SPLITS for job_id in data["splits"][split]["jobs"]]
    grades = {}

    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}

        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)

    return grades


def preference_expectations_phase3e():
    return _load(GROUND_TRUTH / "preference_expectations_phase3e.json")["expectations"]


# Phase 3F: a fresh ranking set for the preference decision (flexible and
# strict preferences) and the career-area-first question. 15 candidates
# (dev FC01-FC10, held-out FC11-FC15: whole candidates held out) and 60
# jobs, graded before any Phase 3F rule (hashes pinned in
# test_phase3f_evaluation.py). The Phase 3A and 3E sets are unchanged.
PHASE3F_SPLITS = ("dev", "heldout")


def candidates_phase3f(split):
    if split not in PHASE3F_SPLITS:
        raise ValueError(f"unknown Phase 3F split: {split}")
    result = []
    for candidate in _load(DATASET / f"candidates_phase3f_{split}.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate) if candidate["resume_sections"] else ""
        result.append(candidate)
    return result


def jobs_phase3f():
    result = []
    for job in _load(DATASET / "jobs_phase3f.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)
    return result


def relevance_phase3f_document():
    return _load(GROUND_TRUTH / "relevance_phase3f.json")


def relevance_phase3f():
    """{candidate_id: {job_id: final grade}} over all 60 jobs - jobs not listed are 0."""
    data = relevance_phase3f_document()
    all_jobs = list(data["job_facts"])
    grades = {}
    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}
        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)
    return grades


# Phase 3G: a fresh ranking set for comparing D4, D2 and D5 with grades
# that do not use D4's one-step penalty (qualification fit and user
# preference judgments are stored separately). 12 candidates (dev
# GC01-GC07, held-out GC08-GC12: whole candidates held out) and 46 jobs,
# frozen with the selection rule before any comparison (hashes pinned in
# test_phase3g_evaluation.py). Earlier sets are unchanged.
PHASE3G_SPLITS = ("dev", "heldout")


def candidates_phase3g(split):
    if split not in PHASE3G_SPLITS:
        raise ValueError(f"unknown Phase 3G split: {split}")
    result = []
    for candidate in _load(DATASET / f"candidates_phase3g_{split}.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate) if candidate["resume_sections"] else ""
        result.append(candidate)
    return result


def jobs_phase3g():
    result = []
    for job in _load(DATASET / "jobs_phase3g.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)
    return result


def relevance_phase3g_document():
    return _load(GROUND_TRUTH / "relevance_phase3g.json")


def relevance_phase3g():
    """{candidate_id: {job_id: final grade}} over all 46 jobs - jobs not listed are 0."""
    data = relevance_phase3g_document()
    all_jobs = list(data["job_facts"])
    grades = {}
    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}
        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)
    return grades


def claim_probes_phase3g(name="claim_probes_phase3g.json"):
    """The frozen Phase 3G claim probes: candidate, job and probes (mocked items).

    name="claim_probes_phase3g_fresh.json": the fresh wording, written after
    the Phase 3G checks and frozen before they were first run on it.
    """
    data = _load(DATASET / name)
    candidate = dict(data["candidate"])
    candidate["resume_text"] = resume_text(candidate)
    job = dict(data["job"])
    job["description"] = job_description(job)
    return candidate, job, data["probes"]


# Phase 3G.1: a fresh set for comparing the Phase 3G and Phase 3G.1 engines
# (career areas, skill catalogue, career inference, transferable experience)
# on identical inputs. 30 candidates (dev HC01-HC18, held-out HC19-HC30:
# whole candidates held out) and 100 jobs in 13 career areas, with hand
# requirement labels per job and hand skill labels per candidate; frozen
# with the decision rule before any Phase 3G.1 matching change (hashes
# pinned in test_phase3g1_evaluation.py). Earlier sets are unchanged.
PHASE3G1_SPLITS = ("dev", "heldout")


def candidates_phase3g1(split):
    if split not in PHASE3G1_SPLITS:
        raise ValueError(f"unknown Phase 3G.1 split: {split}")
    result = []
    for candidate in _load(DATASET / f"candidates_phase3g1_{split}.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate) if candidate["resume_sections"] else ""
        result.append(candidate)
    return result


def jobs_phase3g1():
    result = []
    for job in _load(DATASET / "jobs_phase3g1.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)
    return result


def relevance_phase3g1_document():
    return _load(GROUND_TRUTH / "relevance_phase3g1.json")


def relevance_phase3g1():
    """{candidate_id: {job_id: final grade}} over all 100 jobs - jobs not listed are 0."""
    data = relevance_phase3g1_document()
    all_jobs = list(data["job_facts"])
    grades = {}
    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}
        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)
    return grades


# Phase 3G.2: a fresh regression set for the three Phase 3G.1 held-out
# regressions (the senses of scheduling, experience accuracy, incomplete
# profiles). 18 candidates (dev RC01-RC10, held-out RC11-RC18: whole
# candidates held out) and 40 jobs, with hand labels; frozen with the
# decision rule before any Phase 3G.2 matching change (hashes pinned in
# test_phase3g2_evaluation.py). Earlier sets are unchanged.
PHASE3G2_SPLITS = ("dev", "heldout")


def candidates_phase3g2(split):
    if split not in PHASE3G2_SPLITS:
        raise ValueError(f"unknown Phase 3G.2 split: {split}")
    result = []
    for candidate in _load(DATASET / f"candidates_phase3g2_{split}.json")["candidates"]:
        candidate = dict(candidate)
        candidate["resume_text"] = resume_text(candidate) if candidate["resume_sections"] else ""
        result.append(candidate)
    return result


def jobs_phase3g2():
    result = []
    for job in _load(DATASET / "jobs_phase3g2.json")["jobs"]:
        job = dict(job)
        job["description"] = job_description(job)
        result.append(job)
    return result


def relevance_phase3g2_document():
    return _load(GROUND_TRUTH / "relevance_phase3g2.json")


def relevance_phase3g2():
    """{candidate_id: {job_id: final grade}} over all 40 jobs - jobs not listed are 0."""
    data = relevance_phase3g2_document()
    all_jobs = list(data["job_facts"])
    grades = {}
    for candidate_id, by_grade in data["grades"].items():
        grades[candidate_id] = {job_id: 0 for job_id in all_jobs}
        for grade, job_ids in by_grade.items():
            for job_id in job_ids:
                grades[candidate_id][job_id] = int(grade)
    return grades
