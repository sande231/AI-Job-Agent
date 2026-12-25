"""
Phase 3G.1 matching rules (3g.2): nontechnical skills without ordinary-word
matches, credentials only when earned, tool relations as hints, career
areas for office, service, HR and healthcare administration work, career
inference that says how sure it is, "transferable" alignment, and years
from an unrelated role only when more than one common skill links it.
Synthetic text only.
"""

import pytest

from services import career_areas, job_matching
from services.candidate_evidence import candidate_evidence
from services.skill_catalog import CREDENTIAL_SKILLS, SUPPORTS, detect_skills, skill_relation

REFERENCE = "2026-12-01"


@pytest.mark.parametrize("text", [
    "Flexible scheduling available.",
    "- Reporting to the office manager",
    "We are recruiting a friendly person for our front desk.",
    "Paid onboarding and benefits.",
    "Our sales team is growing.",
    "Attend networking events with local employers.",
    "An epic launch for the whole team.",
    "The outlook for 2027 is strong.",
    "Follow us on social media.",
    "Exam scheduled for May.",
    "Teaching Assistant, Example University",
    "troubleshooting a late bus",
])
def test_ordinary_words_are_not_skills(text):
    assert detect_skills(text) == []


@pytest.mark.parametrize("text, skill", [
    ("- Scheduling and calendar management for two managers", "Scheduling"),
    ("- Scheduling client meetings", "Scheduling"),
    ("- 1+ year of customer service experience", "Customer Service"),
    ("Strong customer support skills", "Customer Service"),  # one kind of work, two names
    ("- CRM software such as Salesforce or Zendesk", "CRM"),
    ("Experience with Epic", "Epic"),
    ("- Data entry with high accuracy", "Data Entry"),
    ("Skills: Sales, Negotiation", "Sales"),
    ("- Budgeting for two departments", "Budgeting"),
    ("- Windows troubleshooting", "Troubleshooting"),
    ("- Hardware and software troubleshooting", "Troubleshooting"),
    ("- Scheduled appointments and entered policy data", "Scheduling"),
    ("Prospected small businesses by phone", "Prospecting"),
    ("Requirements:\n- Social media", "Social Media Management"),
])
def test_skills_in_a_skill_context(text, skill):
    assert skill in detect_skills(text)


def test_past_tense_verbs_count_only_where_a_resume_says_what_someone_did():
    assert detect_skills("Skills: Scheduled, Python") == ["Python"]
    assert detect_skills("The exam was scheduled and Python was next") == ["Python"]


def test_a_tool_is_a_hint_for_the_general_skill_never_credit():
    # The hand labels (and plain sense) do not treat Salesforce use as CRM
    # experience, Microsoft 365 as Outlook, Epic as EHR experience.
    for have, need in [("Salesforce", "CRM"), ("Microsoft 365", "Microsoft Outlook"), ("Epic", "Electronic Health Records"),
                       ("Patient Scheduling", "Scheduling"), ("Zendesk", "Ticket Management"), ("QuickBooks", "Bookkeeping")]:
        assert skill_relation(have, need) == "related", (have, need)
    assert skill_relation("Mailchimp", "Email Marketing") == "supports"
    assert skill_relation("B2B Sales", "Sales") == "supports"
    assert skill_relation("Sales", "B2B Sales") == "related"
    for name in CREDENTIAL_SKILLS:
        assert name not in SUPPORTS


def _evidence(text):
    # The first line of a resume is read as the person's name.
    ev = candidate_evidence({"resume_text": "Synthetic Candidate T\n" + text}, reference_date=REFERENCE)
    return {s["name"]: s for s in ev["skills"]}


def test_a_course_toward_a_certification_is_not_the_certification():
    skills = _evidence("Experience\nOffice Administrator, Example Agency, Mar 2021 - Present\n- Set up staff accounts\n"
                       "Training\nCompTIA A+ preparation course (in progress)\nITIL 4 Foundation course, 2025\n"
                       "Skills\nTroubleshooting")
    # The training line is not part of the job above it (Training is a heading).
    assert "CompTIA A+" not in skills or skills["CompTIA A+"]["kinds"] == []
    assert skills["ITIL"]["kinds"] == []
    assert skills["ITIL"]["not_credited"][0]["reason"] == "credential_course"
    earned = _evidence("Certifications\nCompTIA A+ certified, 2025\nSkills\nTroubleshooting")
    assert earned["CompTIA A+"]["kinds"] == ["certification"]


_COURSE_WORDINGS = {
    "training": "Training\n{c} preparation course (in progress)\n",
    "education coursework": "Education\nB.S. Information Technology, Example University, May 2026\n"
                            "Relevant coursework: {c} exam preparation, Network Security\n",
    "review course": "Courses\n{c} review course, 2025\n",
    "job bullet": "Experience\nIT Support Technician, Example Co, Jan 2024 - Present\n"
                  "- Completed {c} coursework through the employer\n- Reset passwords\n",
    "project bullet": "Projects\nHome Lab, 2025\n- Built a lab while studying for {c}\n",
}


@pytest.mark.parametrize("credential", sorted(CREDENTIAL_SKILLS))
@pytest.mark.parametrize("wording", sorted(_COURSE_WORDINGS))
def test_coursework_alone_never_credits_a_certification(credential, wording):
    resume = _COURSE_WORDINGS[wording].format(c=credential) + "Skills\nTroubleshooting"
    skill = _evidence(resume).get(credential)
    assert skill is None or skill["kinds"] == [], (credential, wording, skill and skill["kinds"])
    # ...so a posting that requires it does not count it as met.
    built = job_matching.build_candidate({"resume_text": "Synthetic Candidate T\n" + resume}, REFERENCE)
    job = {"id": "T1", "title": "IT Support Specialist", "company": "Example Co", "location": "Remote",
           "description": f"Requirements:\n- {credential} certification\n- Troubleshooting"}
    assert credential not in job_matching.match(built, job_matching.build_job(job), detail=True)["matched_skills"]


@pytest.mark.parametrize("credential", sorted(CREDENTIAL_SKILLS))
def test_an_earned_certification_still_counts_in_any_section(credential):
    assert _evidence(f"Certifications\n{credential} certified, 2025\n")[credential]["kinds"] == ["certification"]
    work = _evidence(f"Experience\nIT Support Technician, Example Co, Jan 2024 - Present\n- Earned {credential} certification\n")
    assert work[credential]["kinds"] == ["employment"]


def test_using_a_framework_at_work_is_not_a_course():
    skills = _evidence("Experience\nService Desk Analyst, Example Co, Jan 2023 - Present\n- Applied ITIL incident management to tickets\n")
    assert skills["ITIL"]["kinds"] == ["employment"]


@pytest.mark.parametrize("title, areas", [
    ("Administrative Assistant", {"administrative"}),
    ("Medical Receptionist", {"administrative", "healthcare_admin"}),
    ("Medical Billing Specialist", {"healthcare_admin"}),
    ("Customer Service Representative", {"customer_service"}),
    ("Technical Support Representative", {"it_support"}),
    ("Customer Support Specialist", {"customer_service"}),
    ("HR Coordinator", {"human_resources"}),
    ("Recruiter", {"human_resources"}),
    ("Accounts Payable Clerk", {"accounting"}),
    ("Customer Account Manager", {"sales"}),
    ("Paraeducator", {"education"}),
    ("Inventory Control Specialist", {"operations"}),
    ("Systems Administrator", {"it_support"}),
    ("Office Manager", {"administrative"}),
])
def test_job_titles_name_their_areas(title, areas):
    assert career_areas.areas_in_title(title) == areas


@pytest.mark.parametrize("entry, keys", [
    ("Administrative support", {"administrative"}),
    ("Office work", {"administrative"}),
    ("HR", {"human_resources"}),
    ("Healthcare administration", {"healthcare_admin"}),
    ("Healthcare", {"nursing", "healthcare_admin"}),
    ("Customer support", {"customer_service"}),
    ("Logistics", {"operations"}),
])
def test_saved_career_area_words(entry, keys):
    assert career_areas.saved_area_keys(entry) == keys


def _row(title, end="present", kind="employment", part_time=False):
    return {"title": title, "kind": kind, "end": end, "part_time": part_time}


NOW = 2026 * 12 + 11  # December 2026 as a month index


def test_an_explicit_choice_always_wins():
    result = career_areas.candidate_areas({"career_areas": ["Human resources"], "headline": "Teacher"},
                                          [_row("English Teacher")], reference=NOW)
    assert result["targets"] == ["human_resources"] and result["confidence"] == "stated"
    assert result["background"] == ["education"]


def test_a_recent_role_decides_and_agreeing_signals_keep_it_inferred():
    result = career_areas.candidate_areas({"headline": "Marketing coordinator"}, [_row("Marketing Coordinator")],
                                          reference=NOW, fields=["B.A. Communications"])
    assert result["targets"] == ["marketing"] and result["confidence"] == "inferred"


def test_an_old_role_never_decides_the_direction_when_anything_else_is_known():
    result = career_areas.candidate_areas({"headline": "Data analyst in training"}, [_row("Teacher", end="2019-06")],
                                          reference=NOW)
    assert result["targets"] == ["data_analysis"] and result["confidence"] == "uncertain"
    assert result["background"] == ["education"]


def test_with_nothing_else_an_old_role_is_only_an_uncertain_guess():
    result = career_areas.candidate_areas({}, [_row("Sales Intern", end="2024-08")], reference=NOW)
    assert result["targets"] == ["sales"] and result["confidence"] == "uncertain"
    assert "guess" in result["text"]


def test_a_students_campus_job_only_supports_and_the_field_of_study_counts():
    # GC06 (Phase 3G): a statistics student's research job made the area
    # "research" and a Data Analyst Intern posting Limited.
    result = career_areas.candidate_areas({"headline": "Statistics student"}, [_row("Research Assistant", kind="research")],
                                          reference=NOW, fields=["B.S. Statistics"], enrolled=True)
    assert set(result["targets"]) >= {"data_analysis", "research"} and result["confidence"] == "uncertain"


def test_disagreeing_signals_are_kept_and_marked_uncertain():
    result = career_areas.candidate_areas({"headline": "Aspiring UX designer"}, [_row("Accountant")], reference=NOW)
    assert set(result["targets"]) == {"accounting", "design"} and result["confidence"] == "uncertain"


def test_transferable_is_weaker_than_related_and_needs_something_to_compare():
    candidate = {"targets": ["customer_service"], "background": [], "unrecognized": [], "confidence": "stated"}
    assert career_areas.alignment(candidate, {"areas": ["sales"]})["status"] == "different"
    assert career_areas.alignment(candidate, {"areas": ["administrative"]})["status"] == "transferable"
    assert career_areas.alignment(candidate, {"areas": ["customer_service"]})["status"] == "aligned"
    order = career_areas.ALIGNMENT_ORDER
    assert order["aligned"] < order["related"] < order["transferable"] < order["background"] < order["unknown"] < order["different"]


def _match(profile, title, lines):
    built = job_matching.build_candidate(profile, REFERENCE)
    job = {"id": "T1", "title": title, "company": "Example Co", "location": "Remote", "description": "\n".join(lines)}
    return job_matching.match(built, job_matching.build_job(job), detail=True)


def test_a_transferable_job_that_names_no_skills_is_not_worth_reviewing():
    match = _match({"career_areas": ["Customer service"], "skills": ["Customer service"]}, "Office Assistant",
                   ["Keep our office running smoothly every day and greet everyone who comes in."])
    assert match["career"]["status"] == "transferable" and match["technical_label"] == "limited"


def test_a_saved_expected_graduation_without_an_education_record_no_longer_crashes():
    # Before Phase 3G.1 this raised TypeError (the reference is a month index).
    built = job_matching.build_candidate({"expected_graduation": "2027-05", "skills": ["Python"]}, REFERENCE)
    assert built["enrolled"] is True
    assert job_matching.build_candidate({"expected_graduation": "2025-05", "skills": ["Python"]}, REFERENCE)["enrolled"] is False


BARISTA = "\n".join([
    "Synthetic Candidate T",
    "Experience",
    "Barista, Example Coffee House, Jan 2019 - Present",
    "- Served customers and handled the register with customer service",
    "Skills",
    "Customer service, SQL",
])


def test_one_common_skill_does_not_make_an_unrelated_role_count_toward_years():
    match = _match({"resume_text": BARISTA, "career_areas": ["Data analysis"]}, "Data Analyst",
                   ["Requirements:", "- SQL", "- Customer service", "- 3+ years of experience"])
    experience = match["experience"]
    assert experience["status"] != "transferable"
    assert experience["durations"]["transferable_months"] == 0
    # A barista title names no area: its years still count (as before
    # Phase 3G.1) but are not verified as this kind of work.
    assert experience["durations"]["verified_months"] == 0
    # Phase 4D.2.4 (changed assertion): was unclear_area_months > 36. Under the owner-approved comparable-experience
    # rule M7 a barista is recognised work of another kind (food service), not work whose kind is unclear: its time is
    # other work, which still only needs confirmation ("whether that counts is the employer's call"), never a gap.
    assert experience["durations"]["unclear_area_months"] == 0
    assert experience["status"] == "uncertain"
    assert experience["needs_confirmation"] is True


ACCOUNTANT = "\n".join([
    "Synthetic Candidate T",
    "Experience",
    "Staff Accountant, Example CPA Firm, Jan 2020 - Present",
    "- Built monthly reports in Excel",
    "Skills",
    "Excel",
])


def test_years_from_work_that_carries_over_count_as_related_and_need_confirmation():
    match = _match({"resume_text": ACCOUNTANT, "career_areas": ["Data analysis"]}, "Data Analyst",
                   ["Requirements:", "- Excel", "- 3+ years of experience"])
    experience = match["experience"]
    assert experience["status"] == "transferable" and experience["needs_confirmation"] is True
    assert experience["durations"]["transferable_months"] > 36 and experience["durations"]["verified_months"] == 0
    assert "not as years of Excel" in experience["text"]


def test_verified_years_need_no_confirmation():
    match = _match({"resume_text": ACCOUNTANT.replace("Staff Accountant", "Data Analyst"), "career_areas": ["Data analysis"]},
                   "Data Analyst", ["Requirements:", "- Excel", "- 3+ years of experience"])
    assert match["experience"]["status"] == "meets" and match["experience"]["needs_confirmation"] is False
    assert match["experience"]["durations"]["verified_months"] > 36


def test_the_posting_cache_holds_5000_saved_jobs():
    # Phase 3G.1: a list request reads postings in order, so a cache smaller
    # than the list misses every time (measured: warm Discover list 3.3 s and
    # Dashboard 2.5 s at 5,000 jobs with 2,048; 0.9 s and 0.07 s with 6,144).
    assert job_matching._JOB_CACHE_SIZE >= 5000 and job_matching._RESULT_CACHE_SIZE >= 5000
