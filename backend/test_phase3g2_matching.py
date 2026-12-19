"""
Phase 3G.2: final matching corrections.

- The senses of scheduling: arranging other people's time counts as the
  skill Scheduling; automated software scheduling, project scheduling,
  one's own interviews and taking part in a scheduled interview do not.
- Experience accuracy: general, relevant, transferable, domain-specific
  and named-technology experience are kept apart. A shared skill never
  turns an unrelated role into verified specialist years.
- Incomplete profiles: missing information is unknown, not missing; no
  Strong label without enough to compare; what to add is listed.
- A saved profile skill with the vendor in front ("Microsoft Excel").
- Unknowns in kinds kept apart; one sentence for supported skills next to
  unresolved experience; an AI next step that repeats a requirement's
  learning advice is not shown twice.

Synthetic data only; no AI, no network.
"""

import pytest

from services import job_explanation, job_matching
from services.skill_catalog import canonical_skill, detect_skills
from test_career_insights import GOOD, ai, post_insight, save_job, student  # noqa: F401 (pytest fixtures)
from test_job_matching import job, profile, run

# ---------------------------------------------------------------- scheduling

POSITIVE = [
    "- Scheduled candidate interviews across five hiring managers' calendars",   # recruiting duty
    "- Scheduled client meetings and managed the partners' calendars",           # several people's calendars
    "- Scheduled patient appointments for three dentists",                       # appointments, professionally
    "- Scheduled shifts for a team of 18 associates",                            # workforce scheduling
    "- Scheduled orientation sessions for new hires",
    "- Scheduling client meetings",
    "- Interview scheduling for hiring teams",
    "- Scheduled service jobs for 12 technicians",                               # dispatch work, not software jobs
]
NEGATIVE = [
    "- Scheduled nightly database backups with cron",                             # automated software scheduling
    "- Scheduled automated reports with SQL Server Agent",
    "- Scheduled automated dashboard refreshes in Tableau Server",
    "- Scheduled posts in Hootsuite for four brand accounts",                     # automated content scheduling
    "- Scheduling nightly backups",
    "- Scheduled informational interviews with alumni for my own job search",    # one's own interviews
    "- Attended scheduled mock interviews at the career center",                 # taking part
    "- Participated in scheduled interviews with three employers",
]
AMBIGUOUS = [
    "- Scheduled project milestones and subcontractor work in Smartsheet",        # project scheduling
    "- Scheduled project timelines for the renovation",
]


@pytest.mark.parametrize("line", POSITIVE)
def test_arranging_other_peoples_time_is_the_scheduling_skill(line):
    assert "Scheduling" in detect_skills(line)


@pytest.mark.parametrize("line", NEGATIVE)
def test_automated_scheduling_own_interviews_and_attending_are_not_the_skill(line):
    assert "Scheduling" not in detect_skills(line)


@pytest.mark.parametrize("line", AMBIGUOUS)
def test_project_scheduling_is_not_credited_as_office_scheduling(line):
    # Documented as ambiguous (labelled neither way in the evaluation); the
    # engine stays conservative and does not credit the office skill.
    assert "Scheduling" not in detect_skills(line)


def test_other_skills_on_a_negative_line_still_count():
    assert detect_skills("- Scheduled automated reports with SQL Server Agent") == ["SQL Server"]
    assert detect_skills("- Scheduled posts in Hootsuite for four brand accounts") == ["Hootsuite"]


def test_a_plain_list_item_and_a_skills_line_still_count():
    assert detect_skills("- Scheduling") == ["Scheduling"]
    assert "Scheduling" in detect_skills("Skills: Scheduling, Data entry")
    assert detect_skills("- Workforce scheduling") == ["Staff Scheduling"]


def _office_job():
    return job("Administrative Assistant", "Requirements:\n- Scheduling\n- Data entry\nFull-time, onsite.",
               location="Baltimore, MD")


def test_a_developers_cron_line_never_meets_a_scheduling_requirement():
    dev = profile(resume="Synthetic Candidate\nExperience\nJunior Developer, Example Apps, Jun 2023 - Present\n"
                         "- Scheduled nightly database backups with cron\nSkills\nPython, SQL",
                  skills=["Python", "SQL"], career_areas=["Software engineering"])
    result = run(dev, _office_job())
    scheduling = next(u for u in result["requirements"] if u["text"] == "Scheduling")
    assert scheduling["outcome"] == "none"


def test_a_recruiting_coordinators_interviews_meet_a_scheduling_requirement():
    recruiter = profile(resume="Synthetic Candidate\nExperience\nRecruiting Coordinator, Example Health, Jan 2024 - Present\n"
                               "- Scheduled candidate interviews across five hiring managers' calendars\nSkills\nGreenhouse",
                        skills=["Greenhouse"], career_areas=["Human resources"])
    result = run(recruiter, _office_job())
    scheduling = next(u for u in result["requirements"] if u["text"] == "Scheduling")
    assert scheduling["outcome"] == "supported"
    assert scheduling["your_evidence"][0]["quote"].startswith("Scheduled candidate interviews")


# ---------------------------------------------------------------- experience

def _role(title, dates, *bullets, skills=(), areas=(), extra=""):
    lines = ["Synthetic Candidate", "Experience", f"{title}, Example Organization, {dates}", *bullets]
    if extra:
        lines += extra.split("\n")
    if skills:
        lines += ["Skills", ", ".join(skills)]
    return profile(resume="\n".join(lines), skills=list(skills), career_areas=list(areas))


def _posting(title, *requirements):
    return job(title, "Requirements:\n" + "\n".join(f"- {r}" for r in requirements) + "\nFull-time.",
               location="Baltimore, MD")


SECURITY = _posting("Information Security Analyst", "3+ years in information security", "Splunk", "Vulnerability management")


def test_it_support_years_are_related_never_verified_security_years():
    helpdesk = _role("Help Desk Technician", "Mar 2020 - Present", "- Reset passwords in Active Directory",
                     "- Triage phishing emails reported by staff", skills=["Active Directory", "Splunk"],
                     areas=["Cybersecurity"])
    result = run(helpdesk, SECURITY)
    experience = result["experience"]
    assert experience["status"] == "transferable" and experience["needs_confirmation"] is True
    assert experience["durations"]["verified_months"] == 0
    assert "related area" in experience["text"] and "employer's call" in experience["text"]
    assert "Cybersecurity" in experience["text"]
    assert result["technical_label"] != "strong"


def test_time_in_a_role_of_unclear_kind_is_never_called_time_in_this_area():
    # Found in the Phase 3G.2 screenshots: the lab assistant months were
    # called "your roles in this area".
    helpdesk = profile(resume="Synthetic Candidate\nExperience\nHelp Desk Technician, Example Medical Center, Mar 2022 - Present\n"
                              "- Reset passwords in Active Directory\nComputer Lab Assistant, Example Community College, "
                              "Sep 2020 - Feb 2022\n- Helped students with printers\nSkills\nSplunk, Active Directory",
                       skills=["Splunk", "Active Directory"], career_areas=["Cybersecurity"])
    text = run(helpdesk, SECURITY)["experience"]["text"]
    assert "your roles in this area" not in text
    assert "no role in this area was verified; roles whose kind of work is unclear add up to 1 year 6 months" in text


def test_security_analyst_years_are_verified():
    analyst = _role("Security Analyst", "Jan 2022 - Present", "- Investigate SIEM alerts in Splunk",
                    "- Run vulnerability scans", skills=["Splunk", "Vulnerability management"], areas=["Cybersecurity"])
    experience = run(analyst, SECURITY)["experience"]
    assert experience["status"] == "meets" and experience["needs_confirmation"] is False
    assert experience["durations"]["verified_months"] >= 36


def test_marketing_with_excel_is_not_professional_data_analysis():
    marketer = _role("Marketing Coordinator", "Feb 2021 - Present", "- Tracked campaign results in Excel",
                     skills=["Excel", "SQL"], areas=["Data analysis"])
    result = run(marketer, _posting("Data Analyst", "2+ years in data analysis", "SQL", "Excel"))
    assert result["experience"]["status"] not in ("meets", "above_range")
    assert result["technical_label"] != "strong"


def test_a_data_analysts_years_are_verified():
    analyst = _role("Data Analyst", "Jul 2022 - Present", "- Wrote SQL queries for monthly reports",
                    skills=["SQL", "Excel"], areas=["Data analysis"])
    experience = run(analyst, _posting("Data Analyst", "2+ years in data analysis", "SQL", "Excel"))["experience"]
    assert experience["status"] == "meets" and not experience["needs_confirmation"]


def test_teaching_programming_is_not_professional_software_development():
    teacher = _role("Computer Science Teacher", "Aug 2020 - Present", "- Taught Python and Java to 120 students a year",
                    skills=["Python", "Java", "Git"], areas=["Software engineering"])
    result = run(teacher, _posting("Software Engineer", "3+ years of professional software development", "Python",
                                   "Java", "Git"))
    experience = result["experience"]
    # Transferable at most (the role itself shows the skills), never verified.
    assert experience["status"] == "transferable" and experience["needs_confirmation"] is True
    assert experience["durations"]["verified_months"] == 0
    assert "not as years of" in experience["text"]
    assert result["technical_label"] == "good"  # was Strong before Phase 3G.2


def test_teaching_years_are_verified_for_a_teaching_job():
    teacher = _role("Computer Science Teacher", "Aug 2020 - Present", "- Taught Python", skills=["Python"],
                    areas=["Teaching and education"])
    experience = run(teacher, _posting("Computer Science Teacher", "2+ years of teaching experience", "Python"))["experience"]
    assert experience["status"] == "meets" and experience["items"] == []


def test_office_administration_is_not_accounting_experience():
    office = _role("Office Administrator", "Aug 2019 - Present", "- Entered invoices in QuickBooks",
                   skills=["QuickBooks"], areas=["Accounting"])
    experience = run(office, _posting("Staff Accountant", "2+ years of accounting experience", "QuickBooks"))["experience"]
    assert experience["status"] not in ("meets", "above_range")
    assert experience["durations"]["verified_months"] == 0


def test_office_administration_next_to_healthcare_administration_needs_confirmation():
    office = _role("Office Administrator", "Aug 2019 - Present", "- Scheduled client meetings", skills=["Scheduling"],
                   areas=["Healthcare administration"])
    experience = run(office, _posting("Clinic Coordinator", "2+ years in healthcare administration",
                                      "Patient scheduling"))["experience"]
    assert experience["status"] == "transferable" and experience["needs_confirmation"] is True


def test_general_professional_experience_counts_every_role():
    marketer = _role("Marketing Coordinator", "Feb 2021 - Present", "- Wrote newsletters", skills=["Excel"])
    experience = run(marketer, _posting("Business Operations Analyst", "2+ years of professional experience", "Excel"))["experience"]
    assert experience["status"] == "meets" and experience["needs_confirmation"] is False
    assert "work experience" in experience["text"]


def test_years_of_a_named_technology_are_never_worked_out_from_a_job():
    dev = _role("Software Developer", "Jun 2020 - Present", "- Built services in Python", skills=["Python"],
                areas=["Software engineering"])
    experience = run(dev, _posting("Backend Engineer", "5+ years of Python experience", "Python"))["experience"]
    assert experience["items"] and experience["items"][0]["status"] == "unknown"
    assert "does not work out years" in experience["items"][0]["text"]


def test_coursework_never_becomes_a_certification_or_years():
    learner = _role("Help Desk Technician", "Mar 2024 - Present", "- Reset passwords", skills=["Troubleshooting"],
                    extra="Training\nCompTIA Security+ prep course (in progress)")
    result = run(learner, _posting("SOC Analyst", "CompTIA Security+", "Troubleshooting"))
    security = next(u for u in result["requirements"] if u["text"] == "CompTIA Security+")
    assert security["outcome"] == "none"


@pytest.mark.parametrize("quote,kind,areas", [
    ("3+ years in information security", "area", ["cybersecurity"]),
    ("2+ years of help desk or IT support experience", "area", ["it_support"]),
    ("1+ years of recruiting or HR experience", "area", ["human_resources"]),
    ("2+ years of professional experience", "general", []),
    ("3+ years of work experience", "general", []),
])
def test_what_the_years_are_of_comes_from_the_postings_own_words(quote, kind, areas):
    scope = job_matching._years_scope({"experience": {"min_years": 1, "evidence": [
        {"rule": "years_of_experience", "quote": quote}]}})
    assert scope["kind"] == kind and scope["areas"] == areas


@pytest.mark.parametrize("quote", ["3+ years experience", "3+ years of Python experience", "5 years of SQL"])
def test_bare_or_skill_years_keep_the_jobs_own_areas(quote):
    assert job_matching._years_scope({"experience": {"min_years": 3, "evidence": [
        {"rule": "years_of_experience", "quote": quote}]}}) is None


# ---------------------------------------------------------------- incomplete profiles

THIN = dict(resume="Synthetic Candidate\nEducation\nB.S. Supply Chain Management, Example Valley College, May 2026",
            skills=["Microsoft Excel"], education="B.S. Supply Chain Management, Example Valley College",
            career_areas=["Operations"])
OPERATIONS = job("Operations Coordinator", "Requirements:\n- Scheduling\n- Vendor management\n- Microsoft Excel\n"
                 "- Project coordination\nFull-time, onsite.", location="Baltimore, MD")


def test_a_saved_skill_with_the_vendor_in_front_meets_the_posting():
    assert canonical_skill("Microsoft Excel") == canonical_skill("MS Excel") == "Excel"
    assert canonical_skill("Microsoft Power BI") == "Power BI" and canonical_skill("Microsoft Azure") == "Azure"
    result = run(profile(**THIN), OPERATIONS)
    excel = next(u for u in result["requirements"] if u["text"] == "Excel")
    assert excel["outcome"] == "self_reported"


def test_a_thin_profile_is_worth_reviewing_in_its_own_area_and_never_strong():
    candidate = job_matching.build_candidate(profile(**THIN), "2026-12-01")
    assert candidate["thin"] is True
    result = job_matching.match(candidate, job_matching.build_job(OPERATIONS), detail=True)
    assert result["technical_label"] == "review"  # was "limited" with 4 skills named
    # Skills it does not show are unknown, not missing: they do not lower the order.
    assert result["_order"]["missing"] == 0


def test_a_thin_profile_lists_what_would_improve_the_comparison():
    result = run(profile(**THIN), OPERATIONS)
    hints = result["profile_hints"]
    assert any("Scheduling" in h and "None is assumed missing" in h for h in hints)
    assert any("project, course or role" in h for h in hints)
    assert not any("lack" in h.lower() for h in hints)


def test_one_unshown_skill_is_named_in_the_singular():
    posting = job("Logistics Coordinator", "Requirements:\n- Scheduling\n- Excel", location="Baltimore, MD")
    hints = run(profile(**THIN), posting)["profile_hints"]
    assert "If you have Scheduling, add it to your skills or resume. It is not assumed missing" in hints[0]


def test_a_thin_profile_without_work_history_shows_no_experience_gap():
    posting = job("Logistics Coordinator", "Requirements:\n- 2+ years of logistics experience\n- Scheduling\n- Excel",
                  location="Baltimore, MD")
    result = run(profile(**THIN), posting)
    assert result["experience"]["status"] == "unknown" and result["gaps"] == 0
    assert any(h.startswith("If you have work history, add it") for h in result["profile_hints"])


def test_a_full_profile_is_not_thin_and_gets_no_extra_hints():
    full = _role("Data Analyst", "Jul 2022 - Present", "- Wrote SQL queries", skills=["SQL", "Excel", "Tableau"],
                 areas=["Data analysis"])
    candidate = job_matching.build_candidate(full, "2026-12-01")
    assert candidate["thin"] is False
    assert run(full, _posting("Data Analyst", "SQL", "Excel"))["profile_hints"] == []


def test_strong_still_needs_verified_years():
    analyst = _role("Data Analyst", "Jul 2022 - Present", "- Wrote SQL queries in Tableau and Excel",
                    skills=["SQL", "Excel", "Tableau"], areas=["Data analysis"])
    result = run(analyst, _posting("Data Analyst", "2+ years in data analysis", "SQL", "Excel", "Tableau"))
    assert result["technical_label"] == "strong"


# ---------------------------------------------------------------- unknowns and guidance

def test_stated_years_that_need_confirmation_are_never_not_stated_in_the_posting():
    helpdesk = _role("Help Desk Technician", "Mar 2020 - Present", "- Reset passwords", skills=["Splunk"],
                     areas=["Cybersecurity"])
    result = run(helpdesk, SECURITY)
    groups = {g["key"]: g for g in result["unknown_groups"]}
    assert "not_stated" not in groups or all("years" not in line for line in groups["not_stated"]["items"])
    assert groups["experience"]["title"] == "Experience needs confirmation"
    assert groups["experience"]["shown_with"] == "experience"


def test_guidance_separates_supported_skills_from_unresolved_experience():
    accountant = profile(resume="Synthetic Candidate\nExperience\nOffice Administrator, Example Law Group, Aug 2019 - Present\n"
                                "- Entered invoices in QuickBooks\n- Built reports in Excel\nSkills\nQuickBooks, Excel",
                         skills=["QuickBooks", "Excel"], career_areas=["Accounting"])
    posting = _posting("Staff Accountant", "2+ years of accounting experience", "QuickBooks", "Excel")
    result = run(accountant, posting)
    assert result["experience"]["needs_confirmation"] is True
    status = job_explanation.requirements_status(result)
    assert status["key"] == "experience_to_confirm"
    assert status["text"].startswith("Your required technical skills are supported.")
    assert "employer may still need to confirm" in status["text"]
    candidate = job_matching.build_candidate(accountant, "2026-12-01")
    guidance = job_explanation.guidance(candidate, result, job_matching.build_job(posting))
    assert guidance["requirements_status"]["key"] == "experience_to_confirm"
    assert guidance["next_steps"][0].startswith("Be ready to explain how your earlier work meets")
    assert "Every requirement" not in str(guidance)


def test_guidance_says_every_required_skill_only_when_nothing_is_open():
    # ("2+ years in data analysis" is also read as the skill Data Analysis.)
    analyst = _role("Data Analyst", "Jul 2022 - Present", "- Wrote SQL queries in Excel for data analysis",
                    skills=["SQL", "Excel", "Data Analysis"], areas=["Data analysis"])
    result = run(analyst, _posting("Data Analyst", "2+ years in data analysis", "SQL", "Excel"))
    assert job_explanation.requirements_status(result)["key"] == "all_shown"


# ---------------------------------------------------------------- AI next steps that repeat

def test_a_next_step_that_repeats_a_requirements_learning_advice_is_not_shown_twice(student, ai):
    ai.reply = {**GOOD, "next_steps": [{"text": "Review the basics of Docker before applying."},
                                       {"text": "Learn the basics of React."},
                                       {"text": "Write down two questions to ask the employer."}]}
    content = post_insight(student, save_job()).json()["insight"]["content"]
    steps = [item["advice"] for item in content["sections"]["next_steps"]]
    # Docker's review item already says to review the basics; React has no
    # review item, so its step stays; a step without learning words stays.
    assert steps == ["Learn the basics of React.", "Write down two questions to ask the employer."]
    assert content["repeated_count"] == 1 and content["rejected"] == []
