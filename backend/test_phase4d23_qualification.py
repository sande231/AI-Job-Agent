"""
Phase 4D.2.3 qualification accuracy, safety and performance (posting reader,
experience reader and matching rules 4d21.3; career areas 3g.3). The rules
are in backend/evaluation/ground_truth/phase4d23_qualification_policy.md
(R1-R10, M6, M7); the measured results in evaluation/results/.

Synthetic wording only (no real posting, no real person).
"""

import itertools
import random
import re
from datetime import date

import pytest

from services import career_areas, experience_reader, job_matching, qualification_reader
from services.job_understanding import RULES_VERSION, understand_posting

REF = date(2026, 12, 1)


def read(text, title="Analyst"):
    return understand_posting(title, text)


def alternatives(reading):
    return [g for g in reading["groups"] if g.get("type") == "alternative"]


def candidate(lines, skills=("Windows",)):
    return job_matching.build_candidate({"resume_text": "\n".join(["Synthetic Candidate"] + lines), "skills": list(skills)}, REF)


def match(lines, title, text, skills=("Windows",)):
    return job_matching.match(candidate(lines, skills), job_matching.build_job({"title": title, "description": text}), detail=True)


def degree_item(result):
    return next(i for i in result["education"] if i["topic"] == "degree")


def test_versions():
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    # Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
    assert RULES_VERSION == experience_reader.RULES_VERSION == "4d21.5" and job_matching.MATCHING_RULES_VERSION == "4d21.6"
    # Phase 4D.2.4 (changed assertion): was "3g.3"; career areas 3g.4 (occupations within a broad area, M7).
    assert career_areas.RULES_VERSION == "3g.4"


# ---------------------------------------------------------------- R1 strength of years

@pytest.mark.parametrize("text, required, preferred, unconfirmed", [
    ("Requirements:\n- 3+ years of payroll experience", 3, None, None),
    ("You must have 4 years of experience in logistics.", 4, None, None),
    ("We hire candidates with 3 years of retail experience.", 3, None, None),
    ("Python or Java, plus two years of experience.", 2, None, None),
    ("Proven ten-year track record in commercial sales.", 10, None, None),
    ("Two years of experience would be nice to have.", None, 2, None),
    ("If you have 3 years of design experience, you will stand out.", None, 3, None),
    ("We'd be thrilled if you brought 2 years of tutoring experience.", None, 2, None),
    ("Developers with 5+ years of experience are encouraged to apply.", None, None, 5),
    ("Our analysts typically have 6 years of experience.", None, None, None),
])
def test_years_need_positive_evidence_to_be_required(text, required, preferred, unconfirmed):
    exp = read(text)["experience"]
    assert exp["min_years"] == required
    assert exp["preferred_min_years"] == preferred
    assert exp["unconfirmed_min_years"] == unconfirmed


def test_unconfirmed_years_need_confirmation_never_a_gap():
    result = match(["Experience", "Office Assistant, Example Works, Jan 2025 - Dec 2025"], "Office Assistant",
                   "About the role:\nDevelopers with 5+ years of experience are encouraged to apply.\n- Windows")
    exp = result["experience"]
    assert exp["status"] == "not_stated" and exp["unconfirmed"] is True
    assert "without saying they are required" in exp["text"] and "confirmation" in exp["text"]
    assert not result["gaps"]


# ---------------------------------------------------------------- R2/R3 optional, other people's years

@pytest.mark.parametrize("text", [
    "You do not need any prior experience.",
    "Experience is not a requirement for this role.",
    "Prior experience? Not needed.",
    "No prior background needed - we train you.",
])
def test_no_experience_statements(text):
    exp = read(text)["experience"]
    assert exp["optional"] is True and exp["min_years"] is None


@pytest.mark.parametrize("text", [
    "Our team members have spent 12 years building this product.",
    "Serving the region for 25 years.",
    "You will join engineers who came with 10 years of experience.",
])
def test_years_that_are_not_the_applicants(text):
    exp = read(text)["experience"]
    assert exp["min_years"] is None and exp["unconfirmed_min_years"] is None


# ---------------------------------------------------------------- R4/R7 alternatives

@pytest.mark.parametrize("text, options", [
    ("Bachelor's degree in IT (or 3 years of help desk experience).", [{"degree": "bachelor"}, {"years": 3}]),
    ("We accept 4 years of quality control work instead of the B.S. requirement.", [{"degree": "bachelor"}, {"years": 4}]),
    ("A bachelor's degree; failing that, four years of records experience.", [{"degree": "bachelor"}, {"years": 4}]),
])
def test_clear_alternatives(text, options):
    [group] = alternatives(read(text))
    assert group["options"] == options and not group.get("unclear")


def test_a_hedged_substitution_stays_for_confirmation():
    [group] = alternatives(read("In some cases, two years of experience can stand in for the degree."))
    assert group["unresolved"] is True and group["options"] == []


def test_mandatory_degree_and_experience_are_both_required():
    reading = read("Requirements:\n- A bachelor's degree; also 3 years of dental assisting experience.")
    assert reading["experience"]["min_years"] == 3 and reading["education"]["level"] == "bachelor"
    assert not alternatives(reading)


# ---------------------------------------------------------------- R5 field, R8 completed degree

@pytest.mark.parametrize("text, majors", [
    ("Requirements:\n- A degree in Finance as well as four years of audit experience.", ["finance"]),
    ("Requirements:\n- Bachelor's degree in any field.", []),
    ("Requirements:\n- Bachelor's degree in a quantitative field required.", ["quantitative"]),
])
def test_fields(text, majors):
    assert read(text)["education"]["majors"] == majors


@pytest.mark.parametrize("text", [
    "A portfolio of websites you've built matters more to us than a degree.",
    "No degree needed.",
])
def test_a_degree_mentioned_but_not_asked_for_is_not_a_requirement(text):
    assert read("Requirements:\n- " + text)["education"] is None


def test_an_invitation_to_graduates_of_a_field_is_a_preference():
    assert read("Requirements:\n- Biology majors encouraged.")["education"]["required"] == "preferred"


def test_a_completed_degree_is_shown_as_completed():
    [group] = alternatives(read("A completed degree in IT or 1 year of help desk experience."))
    assert group["completed_required"] is True
    result = match(["Education", "B.S. Information Technology, Example University, Aug 2024 - May 2027 (expected)"],
                   "IT Support Analyst", "Requirements:\n- A completed degree in IT or 1 year of help desk experience.")
    item = degree_item(result)
    assert item["requirement"].startswith("Completed degree in IT")


# ---------------------------------------------------------------- M6 field rule

PLAIN = "Requirements:\n- Bachelor's degree in Computer Science\n- Python"


@pytest.mark.parametrize("education, status, words", [
    ("B.S. Computer Science, Example University, 2016 - 2020", "meets", "your field is Computer Science"),
    ("B.A. Music, Example University, 2016 - 2020", "gap", "your degree is in Music"),
    ("B.S. Data Science, Example University, 2016 - 2020", "unknown", "needs confirmation"),
    ("Bachelor's degree, Example University, 2016 - 2020", "unknown", "does not show the field"),
])
def test_a_degree_in_another_field_never_meets_a_named_field(education, status, words):
    item = degree_item(match(["Education", education], "Software Engineer", PLAIN, skills=("Python",)))
    assert item["status"] == status and words in item["text"]


def test_a_related_field_counts_when_the_posting_accepts_related_fields():
    text = "Requirements:\n- Bachelor's degree in Computer Science or a related field\n- Python"
    item = degree_item(match(["Education", "B.S. Data Science, Example University, 2016 - 2020"], "Software Engineer", text,
                             skills=("Python",)))
    assert item["status"] == "meets"


def test_a_field_this_app_cannot_judge_needs_confirmation_never_a_gap():
    item = degree_item(match(["Education", "B.A. Viticulture, Example University, 2016 - 2020"], "Software Engineer", PLAIN,
                             skills=("Python",)))
    assert item["status"] == "unknown"


def test_a_field_category_is_not_judged_as_a_field():
    text = "Requirements:\n- Bachelor's degree in a quantitative field required.\n- SQL"
    item = degree_item(match(["Education", "B.A. Economics, Example University, 2016 - 2020"], "Data Analyst", text,
                             skills=("SQL",)))
    assert item["status"] == "meets"


# ---------------------------------------------------------------- M7 comparable experience; career areas

def test_a_role_naming_the_kind_of_work_counts_when_areas_are_unclear():
    text = "Requirements:\n- A degree in Communications or 2 years of technical writing experience.\n- Editing"
    result = match(["Experience", "Technical Writer, Example Works, Jan 2020 - Dec 2024"], "Documentation Specialist", text,
                   skills=("Editing",))
    assert degree_item(result)["path"] == "experience"


def test_unrelated_experience_is_never_verified():
    text = "Requirements:\n- A degree in Communications or 2 years of technical writing experience.\n- Editing"
    result = match(["Experience", "Line Cook, Example Diner, Jan 2019 - Dec 2024"], "Documentation Specialist", text,
                   skills=("Editing",))
    assert degree_item(result)["path"] is None and degree_item(result)["status"] != "meets"


def test_a_security_guard_is_not_cybersecurity():
    assert career_areas.areas_in_title("Store Security Guard") == set()
    assert career_areas.areas_in_title("Security Analyst") == {"cybersecurity"}


def test_strong_needs_the_required_years_to_be_verified():
    text = "Requirements:\n- 4+ years of experience with Go\n- Go\n- PostgreSQL"
    result = match(["Experience", "Backend Engineer, Example Works, Jan 2018 - Dec 2024", "- Built Go services on PostgreSQL"],
                   "Backend Engineer", text, skills=("Go", "PostgreSQL"))
    assert result["technical_label"] != "strong"


# ---------------------------------------------------------------- performance pre-checks (exact)

WORDS = ["degree", "Bachelor's", "BS", "B.S.", "BSc", "MBA", "MS", "M.S.", "MA", "Ph.D.", "doctorate", "associate", "AAS",
         "graduates", "in", "Biology", "majors", "majoring", "undergraduate", "4-year", "two-year", "years", "yrs", "months",
         "a", "year", "of", "experience", "or", "and", "the", "work", "BArch", "MEng", "\u0130", "\u017f", "sc", "ph", "d",
         "Masters", "master's", "graduate", "Phd", "AA", "AS", "BFA", "MFA", "BBA", "BSN", "MPH", "MSW", "MPA", "BEng", ".",
         ",", "(", ")", "-", "2", "five", "full"]


def test_the_degree_precheck_never_misses_a_degree_pattern():
    rng = random.Random(4023)
    texts = [" ".join(rng.choice(WORDS) for _ in range(rng.randint(1, 7))) for _ in range(20000)]
    texts += [" ".join(p) for p in itertools.product(WORDS[:20], repeat=2)]
    for text in texts:
        assert qualification_reader.has_degree_word(text) == bool(qualification_reader._ANY_DEGREE_WORD.search(text)), text
        full = bool(qualification_reader._ANY_DEGREE_WORD.search(text))
        each = any(p.search(text) for _l, p in qualification_reader.DEGREE_PATTERNS) or bool(
            qualification_reader.ANY_DEGREE.search(text)) or bool(qualification_reader.GRADUATE.search(text))
        assert full == each, text


def test_the_years_precheck_never_misses_years():
    rng = random.Random(4024)
    for _ in range(20000):
        text = " ".join(rng.choice(WORDS) for _ in range(rng.randint(1, 8)))
        lower = text.translate(qualification_reader._CASE_FOLD_EXTRA).lower()
        if "yr" not in lower and "year" not in lower and "month" not in lower:
            assert not qualification_reader.YEARS.search(text) and not qualification_reader.A_YEAR.search(text), text


def test_the_years_memo_gives_the_same_answer_as_reading_afresh():
    text = "Requirements:\n- 3+ years of payroll experience; a bachelor's degree or 5 years of accounting work."
    qualification_reader.reset_memo()
    first = qualification_reader.years_in(text, 16, len(text), text[16:])
    again = qualification_reader.years_in(text, 16, len(text), text[16:])
    qualification_reader.reset_memo()
    fresh = qualification_reader._years_relative(text[16:], text[16:])
    assert first == again == [dict(item, start=16 + item["s"], end=16 + item["e"]) for item in fresh]
    first[0]["low"] = 99  # a caller changing its copy never changes the next answer
    assert qualification_reader.years_in(text, 16, len(text), text[16:])[0]["low"] == 3


def test_clause_spans_are_not_shared_between_texts():
    a = read("Requirements:\n- 3 years of payroll experience; ADP")
    b = read("Requirements:\n- Excel; 5 years of retail experience")
    assert a["experience"]["min_years"] == 3 and b["experience"]["min_years"] == 5


def test_the_reader_has_no_word_evaluation_rule():
    import inspect

    for module in (qualification_reader, job_matching, experience_reader):
        assert not re.search(r"\bevaluation\b", inspect.getsource(module), re.IGNORECASE)


# ---------------------------------------------------------------- the AI insight input says what every screen says

def test_the_insight_input_carries_the_same_qualification_rows():
    from services import career_insights

    text = "Requirements:\n- A completed degree in IT or 1 year of help desk experience.\n- Windows"
    cand = candidate(["Education", "B.S. Information Technology, Example University, 2016 - 2020"])
    built = job_matching.build_job({"title": "IT Support Intern", "description": text})
    result = job_matching.match(cand, built, detail=True)
    request = career_insights.build_request(cand, result, built, {"title": "IT Support Intern", "description": text})
    rows = request["payload"]["job"]["qualifications"]
    item = degree_item(result)
    assert rows[0] == {"requirement": item["requirement"], "this_app_result": item["outcome_text"]}
    assert rows[0]["requirement"] == "Completed degree in IT or 1 year of experience."
    assert item["text"] == f"{rows[0]['requirement']} {rows[0]['this_app_result']}"
    # Unconfirmed years reach the input as needing confirmation, never as required.
    text = "Join our team with 3+ years of help desk work.\nRequirements:\n- Windows"
    built = job_matching.build_job({"title": "Help Desk Technician", "description": text})
    result = job_matching.match(cand, built, detail=True)
    request = career_insights.build_request(cand, result, built, {"title": "Help Desk Technician", "description": text})
    rows = request["payload"]["job"]["qualifications"]
    assert rows == [{"requirement": "Experience", "this_app_result": result["experience"]["text"]}]
    assert "needs confirmation" in rows[0]["this_app_result"]
