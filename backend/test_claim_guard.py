"""
AI text never keeps invented personal claims (Phase 2F.0; Phase 2G:
whole sentences are removed, not just the number).
"""

from services.claim_guard import (
    CLAIM_LABELS,
    guard_lines,
    guard_personal_claims,
    replacement_warning,
    unresolved_placeholders,
)


SUPPORTED = (
    "Python SQL React. Student data assistant at Example State University. "
    "Course planner used by 12 students. B.S. in Computer Science, expected 2027. "
    "Dean's List. Led a team of 4 students in the robotics club."
)
JOB = "Data Analyst Intern at Northwind Analytics. Requires Python, Tableau and Kubernetes. Summer 2027."


def guard(text, context=""):
    return guard_personal_claims(text, SUPPORTED, context)


def kinds(removed):
    return [item["kind"] for item in removed]


def test_whole_sentence_with_an_unsupported_result_is_removed():
    # The old guard left "That cut query time by [your real result] in my
    # project." - which still implies an achievement.
    text, removed = guard("I used HAVING COUNT(*) > 1. That cut query time by 40% in my project.")
    assert text == "I used HAVING COUNT(*) > 1."
    assert "query time" not in text and "[" not in text
    assert removed[0]["sentence"] == "That cut query time by 40% in my project."
    assert removed[0]["kind"] == "result" and removed[0]["original"] == "40%"


def test_a_follow_on_sentence_continues_the_personal_claim():
    text, removed = guard("I added an index to the reports table. This made the dashboard 3x faster.")
    assert text == "I added an index to the reports table."
    assert kinds(removed) == ["result"]


def test_general_technical_explanations_are_kept():
    for text in (
        "HTTP 404 means not found and 500 is a server error.",
        "Use GROUP BY with HAVING COUNT(*) > 1 to find duplicate rows.",
        "A good index can cut scans by 90% on large tables.",
        "For example, a team might make a query 10x faster with an index.",
        "Python 3.12 added better error messages.",
        "Use `LIMIT 100` while testing the query.",
    ):
        assert guard(text) == (text, []), text


def test_sql_duplicate_answer_keeps_the_explanation_and_drops_the_invented_result():
    answer = (
        "To find duplicate rows, group by the columns that define a duplicate and keep groups "
        "with HAVING COUNT(*) > 1. In my course planner I used this to find repeated enrolments. "
        "That reduced data errors by 35%."
    )
    text, removed = guard(answer)
    assert "HAVING COUNT(*) > 1" in text
    assert "In my course planner I used this to find repeated enrolments." in text
    assert "35%" not in text and "reduced data errors" not in text
    assert len(removed) == 1


def test_numbers_money_multipliers_and_counts():
    text, removed = guard("I saved $3,000, shipped 3x faster and onboarded 250 users with 5 teammates.")
    assert text == ""
    assert removed[0]["kinds"] == ["result", "count"]


def test_supported_values_and_years_are_kept_unsupported_years_removed():
    text = "My course planner was used by 12 students. I expect to graduate in 2027."
    assert guard(text) == (text, [])
    text, removed = guard("Since 2019 I have built web apps.")
    assert text == "" and kinds(removed) == ["date"]


def test_non_numeric_personal_claims_are_removed():
    for sentence, kind in (
        ("During my internship at Google I used React.", "organization"),
        ("My Master's degree in Data Science helps.", "degree"),
        ("As an AWS Certified Solutions Architect I design systems.", "certification"),
        ("I won first place at the State Hackathon.", "award"),
        ("I have three years of experience with SQL.", "experience_length"),
        ("I worked as a Senior Data Engineer.", "title"),
        ("I managed five interns on the data team.", "leadership"),
        ("I built the pipeline single-handedly.", "ownership"),
        ("I deployed the planner with Kubernetes.", "technology"),
    ):
        text, removed = guard(sentence)
        assert text == "", sentence
        assert kind in removed[0]["kinds"], (sentence, removed)


def test_truthful_profile_facts_survive():
    text = (
        "I worked at Example State University as a student data assistant. "
        "My B.S. in Computer Science taught me SQL. I made the Dean's List. "
        "I led a team of 4 students in the robotics club. I built the course planner with React and Python."
    )
    assert guard(text) == (text, [])


def test_the_target_company_may_be_named_but_not_claimed_as_an_employer():
    letter = "I am applying for the Data Analyst Intern role at Northwind Analytics. I would love to learn Kubernetes there."
    assert guard(letter, JOB) == (letter, [])

    text, removed = guard("I worked at Northwind Analytics last summer.", JOB)
    assert text == "" and kinds(removed) == ["organization"]

    # Job requirements are not evidence of the candidate's experience.
    text, removed = guard("I have built dashboards with Tableau.", JOB)
    assert text == "" and kinds(removed) == ["technology"]


def test_unknown_organization_is_removed_known_one_kept():
    text, removed = guard_personal_claims(
        "I improved report speed at Northwind. I study at Example State University. I code with Python.",
        "Student at Example State University. Skills: Python.",
    )
    assert text == "I study at Example State University. I code with Python."
    assert kinds(removed) == ["organization"]


def test_user_written_facts_are_supported():
    draft = "I organised a hackathon for 80 students at Riverside College."
    text, removed = guard_personal_claims(f"{draft} I enjoy teaching.", f"{SUPPORTED}\n{draft}")
    assert removed == [] and draft in text


def test_text_layout_is_preserved():
    text, _ = guard("Line one.\n\nI improved it by 40%.\n- point")
    assert text == "Line one.\n\n- point"


def test_warning_quotes_the_removed_sentences():
    _, removed = guard("I improved it by 40% at Initech. I like Python.")
    warning = replacement_warning(removed)
    assert warning["kind"] == "claim_removed"
    assert warning["removed"] == 1
    assert '"I improved it by 40% at Initech."' in warning["message"]
    assert "a result" in warning["message"] and "an organization" in warning["message"]
    assert warning["sentences"] == ["I improved it by 40% at Initech."]
    assert replacement_warning([]) is None
    assert set(CLAIM_LABELS) >= {"result", "organization", "title", "technology", "leadership", "date"}


def test_lists_drop_unsupported_items_only():
    kept, removed = guard_lines(["Add your Python projects first.", "Mention that I increased sales by 20%."], SUPPORTED)
    assert kept == ["Add your Python projects first."]
    assert len(removed) == 1


def test_second_person_suggestions_are_checked_when_asked():
    lines = ["Lead with your course planner used by 12 students.", "Say you increased revenue by 20%."]
    assert guard_lines(lines, SUPPORTED)[0] == lines  # "you" is not the candidate by default
    kept, removed = guard_lines(lines, SUPPORTED, second_person=True)
    assert kept == ["Lead with your course planner used by 12 students."]
    assert removed[0]["sentence"] == "Say you increased revenue by 20%."


def test_empty_and_non_text_input():
    assert guard("") == ("", [])
    assert guard_personal_claims(None, SUPPORTED) == (None, [])


def test_unresolved_placeholders_are_found():
    assert unresolved_placeholders("Dear [Hiring Manager], I cut costs by [your real result].") == ["[Hiring Manager]", "[your real result]"]
    assert unresolved_placeholders("See [my site](https://example.org) and arr[0].") == []
    assert unresolved_placeholders("No placeholders here. Done: [x]") == []
    assert unresolved_placeholders(None) == []
