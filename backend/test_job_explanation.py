"""
Phase 3F: the free local explanation and guidance (services/job_explanation.py).
Built from structured results only, so the text cannot contradict them
(visual review items 2, 3 and 8). No AI is involved anywhere here.
"""

import re

from services import job_explanation, job_matching
from test_job_matching import REF, job, profile, student

INTERN = ("Requirements:\n- Python or Java\n- PostgreSQL\n- Docker\nPreferred:\n- React\n"
          "Currently pursuing a degree in Computer Science. You will work in a team with our customers.")


def both(prof, posting):
    candidate = job_matching.build_candidate(prof, REF)
    built = job_matching.build_job(posting)
    match = job_matching.match(candidate, built, detail=True)
    return match, job_explanation.explain(match), job_explanation.guidance(candidate, match, built)


def text_of(explanation):
    return " ".join(explanation["summary"])


def test_a_gap_is_never_described_as_no_gap_found():
    match, explanation, _ = both(student(), job("Software Engineering Intern", INTERN))
    summary = text_of(explanation)
    assert match["coverage"]["required"]["covered"] == 2 and match["coverage"]["required"]["total"] == 3
    assert "2 of 3 required qualifications are matched" in summary
    assert "no gap" not in summary.lower()
    assert "Docker has no evidence in your profile - that does not mean you lack it." in summary
    # An "or" group names the skill that met it.
    assert "Python (for Python or Java) and PostgreSQL shown in your work" in summary


def test_an_or_group_counts_once_and_technologies_are_counted_separately():
    match, explanation, _ = both(student(), job("Software Engineering Intern", INTERN))
    counts = explanation["counts"]
    assert counts["required_groups"] == 3          # "Python or Java", PostgreSQL, Docker
    assert counts["required_technologies"] == 4    # Python, Java, PostgreSQL, Docker
    assert counts["preferred_groups"] == 1


def test_the_summary_names_where_a_skill_is_shown_and_never_a_score():
    _, explanation, _ = both(student(), job("Software Engineering Intern", INTERN))
    supported = {row["text"]: row for row in explanation["supported"]}
    assert supported["PostgreSQL"]["shown_in"] == ["Course Planner (project)"]
    summary = text_of(explanation)
    assert not re.search(r"\d+\s*%|\bscore\b|probab|ATS", summary, re.IGNORECASE)
    assert "rules 3f" not in summary  # rule versions are technical details, not the summary


def test_summaries_differ_between_jobs():
    _, first, _ = both(student(), job("Software Engineering Intern", INTERN))
    _, second, _ = both(student(), job("Data Intern", "Requirements:\n- Python\n- Excel\nCurrently pursuing a degree."))
    assert text_of(first) != text_of(second)


def test_a_flexible_conflict_explains_why_the_job_is_lower_and_keeps_the_skills_view():
    prof = student(work_arrangements=["Remote"])
    posting = job("Software Engineering Intern", "Requirements:\n- Python\n- PostgreSQL\nThis is an on-site role.",
                  location="Towson, MD")
    match, explanation, _ = both(prof, posting)
    assert match["label"] == "strong" and match["flexible_conflicts"] == ["work_arrangements"]
    assert "ranked one step lower than its qualifications alone would place it" in text_of(explanation)
    assert explanation["ranking_note"].startswith("Ranked lower because of 1 preference conflict")
    prefs = explanation["preferences"]
    assert prefs["conflicts"][0]["name"] == "work arrangement" and not prefs["conflicts"][0]["strict"]
    assert "1 conflict" in prefs["text"]


def test_a_strict_conflict_says_filtered_out_and_kept():
    prof = student(work_arrangements=["Remote"], preference_modes={"work_arrangements": "only"})
    posting = job("Software Engineering Intern", "Requirements:\n- Python\nThis is an on-site role.", location="Towson, MD")
    match, explanation, _ = both(prof, posting)
    assert match["filtered"]
    assert "filtered out of your main list" in text_of(explanation) and "kept, not deleted" in text_of(explanation)
    assert not explanation["recommended"]
    assert explanation["preferences"]["conflicts"][0]["strict"]


def test_compact_preferences_hide_unconfigured_rows_and_keep_important_unknowns():
    prof = student(work_arrangements=["Remote"])
    _, explanation, _ = both(prof, job("Software Engineering Intern", "Requirements:\n- Python", location=""))
    prefs = explanation["preferences"]
    assert "Job titles" not in prefs["text"] and "job titles" in prefs["not_configured"]
    assert [u["field"] for u in prefs["important_unknowns"]] == ["work_arrangements"]


def test_guidance_never_presents_a_suggestion_as_done_and_names_only_real_projects():
    _, _, guide = both(student(), job("Software Engineering Intern", INTERN))
    gaps = {g["text"]: g for g in guide["skill_gaps"]}
    assert gaps["Docker"]["kind"] == "insufficient" and "do not claim experience" in gaps["Docker"]["step"]
    assert gaps["React"]["kind"] == "preferred_missing" and gaps["React"]["step"].startswith("Optional")
    assert [p["project"] for p in guide["projects"]["highlight"]] == ["Course Planner"]
    expand = guide["projects"]["expand"][0]
    assert "only describe it once you have done it" in expand["text"]
    assert guide["projects"]["learning"][0]["skill"] == "React"
    topics = {t["topic"] for t in guide["interview"]["topics"]}
    assert {"PostgreSQL", "Docker", "Course Planner", "Working in a team"} <= topics
    every = " ".join(str(v) for v in guide.values())
    assert not re.search(r"https?://|certificate|course link|\$\d", every, re.IGNORECASE)


def test_a_new_project_is_suggested_only_when_no_existing_project_fits():
    prof = profile(resume="Synthetic Person\nSkills\nExcel", skills=["Excel"])
    _, _, guide = both(prof, job("Data Analyst", "Requirements:\n- SQL\n- Tableau"))
    assert guide["projects"]["highlight"] == []
    suggestion = guide["projects"]["new_project"][0]
    assert suggestion["text"].startswith("Suggested practice (not completed work)")


def test_ignored_evidence_and_left_out_skills_are_not_used_for_projects():
    base = student()
    candidate = job_matching.build_candidate(base, REF)
    sentence = next(item for item in candidate["skills"]["postgresql"]["items"] if item["kind"] == "project")
    ignored = student(evidence_review={sentence["id"]: {"decision": "ignored"}}, matching_exclusions=["Python"])
    _, _, guide = both(ignored, job("Software Engineering Intern", "Requirements:\n- Python\n- PostgreSQL"))
    # Python is left out of matching and the PostgreSQL sentence is ignored:
    # Course Planner no longer shows either.
    assert guide["projects"]["highlight"] == []
    assert not any("Course Planner" in item["text"] for item in guide["resume_emphasis"])


def test_questions_for_the_employer_come_from_what_the_posting_leaves_open():
    prof = student(work_arrangements=["Remote"], employment_types=["Internship"])
    _, _, guide = both(prof, job("Software Engineering Intern", "Requirements:\n- Python", location=""))
    questions = guide["interview"]["questions"]
    assert "Is the role remote, hybrid or onsite?" in questions


def test_experience_wording_never_says_no_time():
    prof = student()
    match, _, _ = both(prof, job("Software Engineer", "Requirements:\n- 2+ years of experience\n- Python"))
    assert "no time" not in match["experience"]["text"]
