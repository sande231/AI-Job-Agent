"""Phase 2F.0: AI text never keeps invented personal achievements."""

from services.claim_guard import PLACEHOLDERS, guard_personal_claims, replacement_warning


SUPPORTED = (
    "Python SQL React. Student data assistant at Example State University. "
    "Course planner used by 12 students. B.S. in Computer Science, expected 2027. "
    "Dean's List."
)


def guard(text):
    return guard_personal_claims(text, SUPPORTED)


def test_unsupported_percentage_in_a_personal_sentence_is_replaced():
    text, replaced = guard("I used HAVING COUNT(*) > 1. That cut query time by 40% in my project.")
    assert "40%" not in text
    assert "HAVING COUNT(*) > 1" in text, "technical numbers stay"
    assert PLACEHOLDERS["result"] in text
    assert replaced == [{"kind": "result", "original": "40%", "placeholder": PLACEHOLDERS["result"]}]


def test_technical_facts_are_not_changed():
    for text in (
        "HTTP 404 means not found and 500 is a server error.",
        "Use GROUP BY with HAVING COUNT(*) > 1 to find duplicate rows.",
        "A good index can cut scans by 90% on large tables.",
        "Python 3.12 added better error messages.",
        "Use `LIMIT 100` while testing the query.",
    ):
        assert guard(text) == (text, []), text


def test_numbers_money_multipliers_and_counts():
    text, replaced = guard("I saved $3,000, shipped 3x faster and onboarded 250 users with 5 teammates.")
    kinds = [item["kind"] for item in replaced]
    assert kinds == ["result", "result", "count", "count"]
    for value in ("$3,000", "3x", "250 users", "5 teammates"):
        assert value not in text


def test_supported_values_and_years_are_kept():
    text = "My course planner was used by 12 students. In 2024 I joined the club."
    assert guard(text) == (text, [])


def test_non_numeric_personal_claims_are_replaced():
    text, replaced = guard(
        "During my internship at Google I used React. "
        "My Master's degree in Data Science helps. "
        "As an AWS Certified Solutions Architect I won first place at the State Hackathon. "
        "I have three years of experience with SQL."
    )
    kinds = {item["kind"]: item["original"] for item in replaced}
    organizations = [item["original"] for item in replaced if item["kind"] == "organization"]
    assert "Google" in organizations
    assert "State Hackathon" not in text  # covered by the award placeholder
    assert kinds["degree"].startswith("Master")
    assert kinds["certification"] == "AWS Certified Solutions Architect"
    assert kinds["award"].startswith("first place")
    assert kinds["experience_length"] == "three years of experience"
    for value in ("Google", "Master", "AWS Certified", "first place", "three years"):
        assert value not in text


def test_truthful_profile_facts_survive():
    text = (
        "I worked at Example State University as a student data assistant. "
        "My B.S. in Computer Science taught me SQL. I made the Dean's List."
    )
    assert guard(text) == (text, [])


def test_text_layout_is_preserved():
    text, _ = guard("Line one.\n\nI improved it by 40%.\n- point")
    assert text == "Line one.\n\nI improved it by [your real result].\n- point"


def test_warning_names_what_was_replaced():
    _, replaced = guard("I improved it by 40% at Initech.")
    warning = replacement_warning(replaced)
    assert warning["kind"] == "claim_replaced"
    assert "40%" in warning["message"]
    assert replacement_warning([]) is None


def test_empty_and_non_text_input():
    assert guard("") == ("", [])
    assert guard_personal_claims(None, SUPPORTED) == (None, [])


def test_unsupported_place_after_at_is_replaced_but_supported_one_kept():
    text, replacements = guard_personal_claims(
        "I improved report speed at Northwind. I study at Example State University. I code with Python.",
        "Student at Example State University. Skills: Python.",
    )
    assert "Northwind" not in text
    assert "at [organization]" in text
    assert "at Example State University" in text
    assert "with Python" in text
    assert [item["kind"] for item in replacements] == ["organization"]
