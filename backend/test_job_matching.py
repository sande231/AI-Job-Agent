"""
Phase 3E local matching engine (services/job_matching.py): requirement
units, evidence strength, ignore and exclude, experience, education,
location, preferences, labels and order. Synthetic data, no AI, no network.
"""

import json

import pytest

from services import career_areas, job_matching, job_ranking, locations
from services.candidate_profile import normalize_profile

REF = "2026-12-01"


def profile(**fields):
    resume = fields.pop("resume", "")
    data = normalize_profile(fields)
    data["resume_text"] = resume
    data["evidence_review"] = fields.get("evidence_review") or {}
    data["skill_sources"] = fields.get("skill_sources") or {}
    for key in ("experience_level", "career_areas", "preferred_technologies", "excluded_keywords",
                "matching_exclusions", "evidence_review", "preference_modes"):
        if key in fields:
            data[key] = fields[key]
    return data


def job(title="Software Engineer", description="", location="Remote", **extra):
    return {"title": title, "description": description, "location": location, "company": "Example Co", **extra}


def run(prof, posting, detail=True):
    candidate = job_matching.build_candidate(prof, REF)
    return job_matching.match(candidate, job_matching.build_job(posting), detail=detail)


STUDENT_RESUME = "\n".join([
    "Synthetic Candidate",
    "Education",
    "B.S. Computer Science, Example State University, Expected May 2028",
    "Projects",
    "Course Planner - Built a Flask web app in Python that stores plans in PostgreSQL",
    "Skills",
    "Python, Git, HTML",
])


def student(**extra):
    fields = dict(resume=STUDENT_RESUME, skills=["Python", "Git", "HTML", "Flask", "PostgreSQL"],
                  education="B.S. Computer Science, Example State University", expected_graduation="2028-05",
                  career_areas=["Software engineering"], experience_level="student")
    fields.update(extra)
    return profile(**fields)


def unit(result, text):
    return next(u for u in result["requirements"] if u["text"] == text)


# ---------------------------------------------------------------- requirement units

def test_python_or_java_is_one_requirement_and_java_is_not_missing():
    result = run(student(), job("Software Engineering Intern",
                                "Requirements:\n- Experience with Python or Java\n- Familiarity with Git"))
    group = unit(result, "Python or Java")
    assert group["outcome"] == "supported" and group["satisfied_by"] == ["Python"]
    assert result["coverage"]["required"]["missing"] == 0
    assert not any(u["text"] == "Java" for u in result["requirements"])


def test_and_requirements_are_checked_one_by_one():
    result = run(student(skills=["React"]), job("Frontend Developer", "Requirements: React and TypeScript."))
    texts = {u["text"]: u["label"] for u in result["requirements"]}
    assert texts == {"React": "Listed skill", "TypeScript": "No evidence found"}
    assert result["coverage"]["required"]["total"] == 2 and result["coverage"]["required"]["covered"] == 1


def test_at_least_two_of_three_needs_two():
    posting = job("Software Engineer Intern", "Requirements: At least two of Python, Java and C++.")
    one = run(student(), posting)
    group = one["requirements"][0]
    assert group["type"] == "at_least" and group["outcome"] == "partially"
    two = run(student(skills=["Python", "Java"]), posting)
    assert two["requirements"][0]["outcome"] in ("supported", "self_reported")


def test_degree_or_equivalent_experience_is_one_requirement_with_alternatives():
    result = run(profile(skills=["Java"], career_areas=["Software engineering"]),
                 job("Software Engineer", "Requirements: Bachelor's degree in Computer Science or equivalent experience. Java."))
    degree = [e for e in result["education"] if e["topic"] == "degree"]
    assert len(degree) == 1 and degree[0]["status"] == "alternative"
    assert result["gaps"] == 0


def test_a_repeated_skill_and_its_alias_count_once():
    posting = job("Backend Engineer", "Requirements: PostgreSQL. Postgres experience. PostgreSQL again.")
    result = run(student(), posting)
    assert [u["text"] for u in result["requirements"]].count("PostgreSQL") == 1
    assert result["coverage"]["required"]["total"] == 1


# ---------------------------------------------------------------- evidence

def test_project_evidence_is_a_verified_match_and_a_listed_skill_is_self_reported():
    result = run(student(), job("Backend Engineer", "Requirements: Python, Git."))
    assert unit(result, "Python")["label"] == "Verified match"
    assert unit(result, "Git")["label"] == "Listed skill"
    assert unit(result, "Python")["your_evidence"][0]["kind"] == "Project"


def test_keyword_list_only_needs_review_and_does_not_count():
    resume = "Synthetic Candidate\nExperience\nSales Representative, Example Co, 2022 - Present\nKeywords\nPython Java Kubernetes AWS Docker"
    prof = profile(resume=resume, skills=["Python", "Kubernetes"], career_areas=["Sales"])
    result = run(prof, job("Platform Engineer", "Requirements: Kubernetes."))
    assert unit(result, "Kubernetes")["label"] == "Needs review"
    assert result["coverage"]["required"]["covered"] == 0 and result["coverage"]["required"]["review"] == 1
    confirmed = run(profile(resume=resume, skills=["Python", "Kubernetes"], career_areas=["Sales"],
                            evidence_review={"skill:kubernetes": {"decision": "confirmed", "at": "x"}}),
                    job("Platform Engineer", "Requirements: Kubernetes."))
    assert unit(confirmed, "Kubernetes")["label"] == "Listed skill"


def test_ignoring_one_evidence_item_keeps_the_skill_when_other_evidence_remains():
    resume = STUDENT_RESUME + "\nExperience\nTeaching Assistant, Example State University, Jan 2025 - Present\n- Graded Python assignments for 40 students"
    prof = student(resume=resume)
    candidate = job_matching.build_candidate(prof, REF)
    items = candidate["skills"]["python"]["items"]
    assert len(items) >= 2
    first = items[0]["id"]
    assert first.startswith("ev:python:")
    ignored = student(resume=resume, evidence_review={first: {"decision": "ignored", "at": "x"}})
    after = job_matching.build_candidate(ignored, REF)
    assert first not in {i["id"] for i in after["skills"]["python"]["items"]}
    assert after["skills"]["python"]["strength"] == "demonstrated"
    # Ignoring every piece of resume evidence leaves only what the person listed.
    all_ids = {i["id"]: {"decision": "ignored", "at": "x"} for i in items}
    none_left = job_matching.build_candidate(student(resume=resume, evidence_review=all_ids), REF)
    assert none_left["skills"]["python"]["items"] == []
    assert none_left["skills"]["python"]["strength"] != "demonstrated"


def test_evidence_ids_are_stable_across_re_upload_and_spacing():
    one = job_matching.evidence_item_id("Python", "project", "Built a  Flask app in Python")
    two = job_matching.evidence_item_id("python", "project", "built a flask app in python")
    assert one == two and one.startswith("ev:python:project:")
    from services.candidate_evidence import valid_item_id
    assert valid_item_id(one)


def test_an_excluded_skill_is_not_used_and_can_be_restored():
    posting = job("Backend Engineer", "Requirements: Python.")
    excluded = run(student(matching_exclusions=["python"]), posting)
    assert unit(excluded, "Python")["label"] == "Excluded from matching"
    assert excluded["coverage"]["required"]["covered"] == 0
    restored = run(student(matching_exclusions=[]), posting)
    assert unit(restored, "Python")["label"] == "Verified match"


def test_coursework_supports_a_skill_but_never_skill_years():
    resume = "Synthetic Candidate\nEducation\nB.S. Statistics, Example University, Expected May 2027\nRelevant coursework: Machine Learning, Statistics"
    prof = profile(resume=resume, skills=[], career_areas=["Data science"], experience_level="student",
                   expected_graduation="2027-05")
    result = run(prof, job("Data Scientist", "Requirements: 3+ years of Machine Learning experience. Machine Learning."))
    assert unit(result, "Machine Learning")["outcome"] == "supported"
    years = result["experience"]["items"]
    assert years and years[0]["status"] == "unknown"
    assert "does not work out years" in years[0]["text"]


def test_related_skill_is_related_not_matched():
    result = run(profile(skills=["MySQL"], career_areas=["Backend"]), job("Backend Engineer", "Requirements: PostgreSQL."))
    assert unit(result, "PostgreSQL")["label"] == "Related skill"
    assert result["coverage"]["required"]["covered"] == 0


# ---------------------------------------------------------------- experience and education

def test_role_length_is_never_turned_into_skill_years():
    resume = "Synthetic Candidate\nExperience\nSoftware Engineer, Example Co, Jan 2015 - Jan 2025\n- Built services in Java"
    prof = profile(resume=resume, skills=["Java"], career_areas=["Backend"])
    result = run(prof, job("Backend Engineer", "Requirements: 5+ years of Java experience. Java."))
    assert all(item["status"] == "unknown" for item in result["experience"]["items"])


def test_an_expected_degree_is_not_a_completed_one():
    prof = profile(resume="Synthetic Candidate\nEducation\nB.S. Computer Science, Example University, Expected May 2027",
                   skills=["Python"], career_areas=["Data analysis"], expected_graduation="2027-05")
    result = run(prof, job("Data Analyst", "Requirements: Bachelor's degree in Computer Science. Python and SQL."))
    degree = next(e for e in result["education"] if e["topic"] == "degree")
    assert degree["status"] == "in_progress"
    assert "not a completed one" in degree["text"]
    assert result["gaps"] >= 1


def test_graduation_window_by_month_and_year_only_is_uncertain():
    posting = job("Software Engineering Intern",
                  "Requirements: Currently pursuing a Bachelor's degree, graduating between December 2027 and June 2028. Python.")
    inside = run(student(), posting)
    assert next(e for e in inside["education"] if e["topic"] == "graduation")["status"] == "meets"
    outside = run(student(expected_graduation="2027-05",
                          resume=STUDENT_RESUME.replace("Expected May 2028", "Expected May 2027")), posting)
    assert next(e for e in outside["education"] if e["topic"] == "graduation")["status"] == "gap"
    year_only = run(student(expected_graduation="2028",
                            resume=STUDENT_RESUME.replace("Expected May 2028", "Expected 2028")), posting)
    assert next(e for e in year_only["education"] if e["topic"] == "graduation")["status"] == "uncertain"


def test_an_experienced_person_is_not_removed_from_internships():
    resume = "Synthetic Candidate\nExperience\nSenior Software Engineer, Example Co, Jan 2015 - Present\n- Built Python services"
    prof = profile(resume=resume, skills=["Python"], career_areas=["Backend"])
    result = run(prof, job("Backend Engineer Intern", "Requirements: Python. Git."))
    assert not result["excluded"]
    assert result["label"] != "insufficient"
    assert result["preference_conflicts"] == []


def test_a_chosen_level_marks_a_much_lower_job_as_a_conflict_but_keeps_it():
    # Only the user's own choice makes an internship a conflict for an
    # experienced person; the job is still listed, never excluded.
    resume = "Synthetic Candidate\nExperience\nSenior Software Engineer, Example Co, Jan 2015 - Present\n- Built Python services"
    prof = profile(resume=resume, skills=["Python"], career_areas=["Backend"], experience_level="senior")
    result = run(prof, job("Backend Engineer Intern", "Requirements: Python. Git."))
    assert result["preference_detail"]["experience_level"]["status"] == "conflict"
    # Phase 3F: the label stays the qualifications match; the conflict is a
    # separate, flexible dimension (Phase 3E made it the label).
    assert result["label"] == result["technical_label"] != "preference_conflict"
    assert result["label_3e"] == "preference_conflict"
    assert result["flexible_conflicts"] == ["experience_level"]
    assert not result["excluded"] and not result["filtered"]


# ---------------------------------------------------------------- career areas

def test_a_marketer_who_used_python_once_is_not_a_software_candidate():
    resume = ("Synthetic Candidate\nExperience\nMarketing Manager, Example Brands, 2019 - Present\n- Ran campaigns\n"
              "Projects\nPricing - Used a short Python script to collect prices")
    prof = profile(resume=resume, skills=["Python"], career_areas=["Marketing"])
    result = run(prof, job("Software Engineer", "Requirements: Python."))
    assert result["career"]["status"] == "different"
    assert result["label"] == "limited"


def test_career_changer_choice_wins_over_the_resume():
    prof = profile(resume="Synthetic Candidate\nExperience\nStaff Accountant, Example Co, 2019 - Present",
                   skills=["React"], career_areas=["Frontend development"])
    areas = career_areas.candidate_areas(prof, ["Staff Accountant"])
    assert areas["targets"] == ["frontend"] and areas["background"] == ["accounting"]
    accounting = run(prof, job("Staff Accountant", "Requirements: Excel. 2+ years of accounting experience."))
    assert accounting["career"]["status"] == "background"


def test_unknown_job_family_is_not_forced_into_an_area():
    assert career_areas.job_areas("Wildlife Ranger", "Patrol the park.")["areas"] == []


# ---------------------------------------------------------------- location and preferences

def test_state_names_and_codes_are_the_same_place():
    assert locations.compare(locations.parse_place("Baltimore, MD"), locations.parse_place("Baltimore, Maryland")) == "same_city"
    result = run(student(preferred_locations=["Baltimore, MD"], work_arrangements=["Onsite"]),
                 job("Software Engineer Intern", "Onsite. Requirements: Python.", location="Baltimore, Maryland"))
    assert result["preference_detail"]["preferred_locations"]["status"] == "aligned"


def test_remote_limited_to_a_state_stays_uncertain_and_visible():
    result = run(student(preferred_locations=["Baltimore, MD"]),
                 job("Software Engineer", "Remote, but you must reside in California. Requirements: Python.", location="Remote"))
    assert result["preference_detail"]["preferred_locations"]["status"] == "unknown"
    assert "California" in result["location_note"]
    no_prefs = run(student(), job("Software Engineer", "Remote, but you must reside in California. Python.", location="Remote"))
    assert "California" in no_prefs["location_note"]


def test_empty_preferences_are_not_configured_and_cost_nothing():
    bare = run(profile(skills=["Python", "Git"], career_areas=["Software engineering"]),
               job("Software Engineer", "Requirements: Python and Git.", location="Austin, TX"))
    statuses = {f: v["status"] for f, v in bare["preference_detail"].items()}
    assert statuses["preferred_locations"] == "not_set" and statuses["work_arrangements"] == "not_set"
    assert bare["preference_conflicts"] == []


def test_a_flexible_preference_conflict_keeps_the_label_and_never_hides_the_job():
    posting = job("Software Engineering Intern", "Onsite in New York. Requirements: Python and Git.", location="New York, NY")
    result = run(student(work_arrangements=["Remote"]), posting)
    assert result["label"] == result["technical_label"] in ("strong", "good", "review")
    assert "work_arrangements" in result["preference_conflicts"]
    assert result["flexible_conflicts"] == ["work_arrangements"] and not result["filtered"]
    assert result["reasons"][0] == "Ranked lower: it conflicts with your work arrangement preference."


def test_excluded_keywords_move_a_job_to_excluded_but_keep_its_label():
    posting = job("Senior Software Engineer", "Requirements: Python.", location="Remote")
    result = run(student(excluded_keywords=["Senior"]), posting)
    assert result["excluded"] and result["excluded_by"][0]["where"] == "title"
    assert result["label"] in job_matching.LABELS


def test_all_nine_preferences_are_reported():
    result = run(student(), job("Software Engineer", "Requirements: Python."))
    assert set(result["preference_detail"]) == set(job_matching.PREFERENCE_FIELDS)
    assert len(job_matching.PREFERENCE_FIELDS) == 9


def test_preferences_change_the_order():
    jobs = [("J1", job("Software Engineering Intern", "Onsite. Requirements: Python and Git.", location="Chicago, IL")),
            ("J2", job("Software Engineering Intern", "Remote. Requirements: Python and Git.", location="Remote"))]
    def order(prof):
        candidate = job_matching.build_candidate(prof, REF)
        items = [(jid, "2026-11-01", job_matching.match(candidate, job_matching.build_job(p))) for jid, p in jobs]
        return job_ranking.rank(items)
    assert order(student(work_arrangements=["Remote"])) == ["J2", "J1"]
    assert order(student(work_arrangements=["Onsite"])) == ["J1", "J2"]


# ---------------------------------------------------------------- labels, eligibility, order

def test_a_one_skill_posting_is_never_strong():
    result = run(student(), job("Junior Python Developer", "Remote, entry-level role. Requirements: Python."))
    assert result["technical_label"] != "strong"


def test_a_posting_with_no_text_is_not_enough_information():
    assert run(student(), job("Software Engineer", "Great opportunity! Apply now."))["label"] == "insufficient"
    assert run(student(), job("Data Analyst", ""))["label"] == "insufficient"


def test_an_empty_profile_gets_not_enough_information():
    assert run(profile(), job("Data Analyst", "Requirements: SQL and Excel. 2+ years."))["label"] == "insufficient"


def test_eligibility_statements_are_quoted_and_never_change_the_result():
    base = "Hybrid. Requirements: Python and Git. Currently pursuing a Bachelor's degree."
    plain = run(student(), job("Software Engineering Intern", base))
    quoted = run(student(), job("Software Engineering Intern", base + " U.S. citizenship required."))
    assert any(e["topic"] == "citizenship" and "citizenship" in e["quote"] for e in quoted["eligibility"])
    for key in ("label", "technical_label", "coverage", "gaps", "career", "preference_summary"):
        assert plain[key] == quoted[key], key


def test_no_percentages_or_probabilities_in_results():
    result = run(student(), job("Software Engineer", "Requirements: Python, Git, SQL. 2+ years of experience."))
    text = json.dumps(result)
    assert "%" not in text and "probab" not in text.lower()


def test_results_are_deterministic():
    posting = job("Software Engineer", "Requirements: Python or Java. Git. 2+ years.")
    assert json.dumps(run(student(), posting), sort_keys=True) == json.dumps(run(student(), posting), sort_keys=True)


def test_ties_are_broken_by_date_then_id_and_reported():
    posting = job("Software Engineer", "Requirements: Python and Git.")
    candidate = job_matching.build_candidate(student(), REF)
    a = job_matching.match(candidate, job_matching.build_job(posting))
    b = job_matching.match(candidate, job_matching.build_job(posting))
    c = job_matching.match(candidate, job_matching.build_job(posting))
    order = job_ranking.rank([("2", "2026-11-01", b), ("1", "2026-11-01", a), ("3", "2026-11-20", c)])
    assert order == ["3", "1", "2"]
    assert a["tied_with_next"] and c["tied_with_next"] and not b["tied_with_next"]


# ---------------------------------------------------------------- freshness and caches

def test_fingerprint_ignores_contact_details_and_follows_matching_inputs():
    base = student()
    key = job_matching.candidate_fingerprint(base, "2026-12")
    assert job_matching.candidate_fingerprint({**base, "email": "x", "name": "y", "phone": "z"}, "2026-12") == key
    for change in ({"skills": ["Python"]}, {"work_arrangements": ["Remote"]}, {"matching_exclusions": ["python"]},
                   {"evidence_review": {"ev:python:project:abc": {"decision": "ignored"}}},
                   {"resume_text": "other"}, {"experience_level": "entry"}):
        assert job_matching.candidate_fingerprint({**base, **change}, "2026-12") != key, change


def test_caches_hold_only_the_current_candidate_and_can_be_cleared():
    job_matching.clear_caches()
    first, key1 = job_matching.candidate_for(student(), REF)
    posting = job("Software Engineer", "Requirements: Python.")
    job_matching.match_saved(first, key1, posting)
    assert job_matching.cache_sizes() == {"jobs": 1, "candidate": 1, "results": 1}
    second, key2 = job_matching.candidate_for(student(skills=["Java"]), REF)
    assert key2 != key1 and job_matching.cache_sizes()["results"] == 0
    job_matching.clear_caches(candidate_only=True)
    assert job_matching.cache_sizes() == {"jobs": 1, "candidate": 0, "results": 0}
    job_matching.clear_caches()


@pytest.mark.parametrize("title,expected", [
    ("Senior Backend Engineer", 3), ("Software Engineering Intern", 0), ("Staff Software Engineer", 4),
    ("Software Engineer II", 2), ("Engineering Manager, Platform", 5), ("Staff Accountant", None),
])
def test_job_level_from_the_title(title, expected):
    built = job_matching.build_job(job(title, "Requirements: Python."))
    assert built["level"] == expected


def test_evidence_shown_once_when_two_options_rest_on_it():
    result = run(student(), job(description="Requirements:\n- Experience with Flask or Django\n"))
    shown = [item["id"] for item in result["requirements"][0]["your_evidence"]]
    assert shown and len(shown) == len(set(shown))


def test_years_below_the_ask_say_when_other_work_was_not_counted():
    resume = ("Synthetic Candidate\nExperience\nTeaching Assistant, Example University, Aug 2026 - Present\n"
              "- Lead Python labs")
    result = run(profile(resume=resume, skills=["Python"]),
                 job("Software Engineer", "Requirements: Python. 2+ years of professional software engineering experience."))
    assert result["experience"]["status"] == "below"
    # Phase 3F wording (visual review): never "your roles cover no time".
    assert result["experience"]["text"] == ("The posting asks for 2+ years; no relevant employment duration was verified "
                                            "(other work: 5 months, not in this area).")



# ---------------------------------------------------------------- Phase 3F: flexible and strict preferences

ONSITE_NY = job("Software Engineering Intern", "Onsite in New York. Requirements: Python and Git.", location="New York, NY")


def test_existing_profiles_keep_flexible_preferences_and_excluded_keywords_out():
    assert job_matching.preference_modes({}) == job_matching.DEFAULT_PREFERENCE_MODES
    assert job_matching.preference_modes({"preference_modes": {"work_arrangements": "always", "excluded_keywords": "warn"}}) \
        == {**job_matching.DEFAULT_PREFERENCE_MODES, "excluded_keywords": "warn"}


def test_a_strict_preference_filters_the_job_out_but_keeps_it():
    result = run(student(work_arrangements=["Remote"], preference_modes={"work_arrangements": "only"}), ONSITE_NY)
    assert result["filtered"] and result["filtered_by"] == ["work_arrangements"]
    assert result["flexible_conflicts"] == [] and not result["excluded"]
    assert result["label"] in ("strong", "good", "review")
    assert result["reasons"][0] == "Filtered out: it breaks your strict work arrangement preference."


def test_unknown_details_never_break_a_strict_preference():
    unclear = job("Software Engineering Intern", "Requirements: Python and Git.", location="")
    result = run(student(work_arrangements=["Hybrid"], preferred_locations=["Baltimore, MD"], employment_types=["Internship"],
                         preference_modes={"work_arrangements": "only", "preferred_locations": "only",
                                           "employment_types": "only"}), unclear)
    assert not result["filtered"], result["preference_detail"]


def test_an_excluded_keyword_can_warn_instead_of_filtering():
    posting = job("Senior Software Engineer", "Requirements: Python.", location="Remote")
    warned = run(student(excluded_keywords=["Senior"], preference_modes={"excluded_keywords": "warn"}), posting)
    assert not warned["excluded"] and warned["warned_by"][0]["word"] == "Senior"
    assert "excluded_keywords" in warned["flexible_conflicts"]
    assert "Shown with a warning" in warned["preference_detail"]["excluded_keywords"]["text"]
    excluded = run(student(excluded_keywords=["Senior"]), posting)
    assert excluded["excluded"] and "under Filtered out" in excluded["preference_detail"]["excluded_keywords"]["text"]


def _ranked(results):
    items = [(name, "2026-11-01", result) for name, result in results.items()]
    return job_ranking.rank(items)


def test_a_strong_job_with_one_flexible_conflict_ranks_above_worth_reviewing():
    prof = student(work_arrangements=["Remote"])
    strong = run(prof, ONSITE_NY, detail=False)
    review = run(prof, job("Backend Engineer", "Remote. Requirements: Python, Docker, Kubernetes, AWS.", location="Remote"),
                 detail=False)
    assert strong["technical_label"] == "strong" and review["label"] == "review" and not review["preference_conflicts"]
    assert _ranked({"strong_conflict": strong, "review": review}) == ["strong_conflict", "review"]
    # Phase 3E put every conflict after every Worth reviewing job.
    keyed = sorted([("strong_conflict", strong), ("review", review)], key=lambda x: job_ranking.tie_key(x[1], "3e"))
    assert [name for name, _ in keyed] == ["review", "strong_conflict"]


def test_each_flexible_conflict_is_one_step_and_strict_ones_come_last():
    prof = student(work_arrangements=["Remote"], preferred_locations=["Baltimore, MD"])
    two = run(prof, ONSITE_NY, detail=False)
    assert len(two["flexible_conflicts"]) == 2 and two["_order"]["tier_steps"] == 2
    strict = run(student(work_arrangements=["Remote"], preference_modes={"work_arrangements": "only"}), ONSITE_NY, detail=False)
    limited = run(prof, job("Payroll Clerk", "Remote. Requirements: payroll and bookkeeping.", location="Remote"), detail=False)
    assert _ranked({"strict": strict, "limited": limited, "two": two}) == ["two", "limited", "strict"]


def test_enrollment_without_a_degree_level_is_compared():
    posting = job("Data Analyst Intern", "Requirements:\n- Currently enrolled in a degree program\n- SQL\n- Excel")
    graduate = profile(resume="Synthetic Candidate\nEducation\nB.S. Accounting, Example University, 2020\nSkills\nSQL, Excel",
                       skills=["SQL", "Excel"], education="B.S. Accounting, Example University")
    result = run(graduate, posting)
    assert {"topic": "degree", "status": "gap",
            "text": "The posting asks for current students; your profile shows no studies in progress."} in result["education"]
    assert run(student(skills=["SQL", "Excel"]), posting)["education"][0]["status"] == "meets"


def test_education_typed_on_the_profile_counts_without_a_resume():
    # Phase 3F fix: the level of a profile education entry was stored as a
    # (level, match) pair and never compared.
    prof = profile(skills=["Python"], education="B.S. Computer Science, Example University")
    candidate = job_matching.build_candidate(prof, REF)
    assert [r["level"] for r in candidate["education"] if r["source"] == "profile"] == ["bachelor"]
    result = run(prof, job("Software Engineer", "Requirements:\n- Bachelor's degree in Computer Science\n- Python"))
    assert result["education"][0]["status"] == "meets"


def test_a_profile_degree_without_a_status_never_overrides_the_resumes_expected_one():
    # Phase 3F fix: the same degree saved on the profile without a status
    # must not turn "Expected May 2028" into a completed degree.
    result = run(student(), job("Senior Software Engineer", "Requirements:\n- Bachelor's degree in Computer Science\n- Python"))
    degree = next(item for item in result["education"] if item["topic"] == "degree")
    assert degree["status"] != "meets" and "expected degree is not a completed one" in degree["text"]
