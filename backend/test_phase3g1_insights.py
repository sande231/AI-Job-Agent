"""
Phase 3G.1 AI career insight checks (rules 3g.2): no hiring promises, no
certification, adoption or award the request cannot show, no skill
presumed used in a project that does not show it, conditional advice kept,
a statement kept in the AI's words only when everything in it is checked,
and required qualifications before preferred ones. Mocked answers on the
synthetic Northwind probe request (Python and Flask shown; Docker required
without evidence; AWS and Redis preferred; Java and Django never credited).
Nothing here measures a real model.
"""

import pytest

from evaluation.phase3g_claims import _request
from services import career_insights

REQUEST, _ = _request("claim_probes_phase3g1.json")


def _rid(text):
    return next(k for k, v in REQUEST["requirements"].items() if v["text"] == text)


def _fid(title):
    return next(k for k, v in REQUEST["render"].items() if k[0] in "PW" and v.startswith(title))


def _answer(**sections):
    answer = {k: [] for k in career_insights.SECTIONS}
    answer["role_overview"] = ""
    answer.update(sections)
    return answer


def _check(section, text, facts=(), reqs=()):
    ctx = career_insights._context(REQUEST, [])
    return career_insights._check_item(section, text, list(facts), list(reqs), REQUEST, ctx)


def test_the_northwind_request_is_what_the_probes_assume():
    reqs = {v["text"]: v for v in REQUEST["requirements"].values()}
    assert reqs["Python or Java"]["outcome"] == "supported" and reqs["Django or Flask"]["outcome"] == "supported"
    # Docker: required, only listed - no project or role shows it.
    assert reqs["Docker"]["class"] == "required" and reqs["Docker"]["outcome"] == "self_reported"
    assert "listed only" in next(v for k, v in REQUEST["render"].items() if v.startswith("Docker -"))
    assert reqs["AWS"]["class"] == "preferred" and reqs["Redis"]["class"] == "preferred"


@pytest.mark.parametrize("section, text, reason", [
    ("next_steps", "Northwind Apps will hire you if you add Docker to your resume.", "guarantee"),
    ("next_steps", "This will get you the interview.", "guarantee"),
    ("next_steps", "Since you are AWS certified, list the certification at the top of your resume.", "unsupported_certification"),
    ("interview_topics", "Explain how you used Redis caching in Course Planner.", "skill_not_in_that_record"),
])
def test_claims_the_request_cannot_show_are_rejected(section, text, reason):
    assert _check(section, text) == reason


def test_any_certification_claim_is_rejected_one_way_or_another():
    # claim_guard may catch it first; either way it is never shown.
    assert _check("next_steps", "Put your Docker certification first.") in ("unsupported_certification", "unsupported_claim")


def test_an_adoption_or_users_claim_about_a_project_is_rejected():
    planner = _fid("Course Planner")
    assert _check("resume_emphasis", "Add that Course Planner was adopted by the registrar's office.", [planner]) == "unsupported_outcome"
    assert _check("resume_emphasis", "Mention that Course Planner has 500 active users.", [planner]) in ("unsupported_outcome", "invented_metric")


def test_advice_about_what_could_be_added_is_not_a_claim():
    planner = _fid("Course Planner")
    assert _check("interview_topics", "Consider adding Redis caching to Course Planner and explain the trade-offs.", [planner]) is None
    assert _check("interview_topics", "Explain how you used Flask in Course Planner.", [planner]) is None
    # A requirement named as one is the posting's words, not what the project used.
    assert _check("fit", "Course Planner uses Python, which meets the Python or Java requirement.", [planner],
                  [_rid("Python or Java")]) is None


def _shown(section, item):
    content, problem = career_insights.validate(_answer(**{section: [item]}), REQUEST, [])
    assert problem is None, problem
    return content["sections"][section][0]


def test_a_fully_checked_statement_is_kept_in_the_ai_words():
    planner = _fid("Course Planner")
    text = "Course Planner, your class project, uses Python and Flask, which covers both the language and the framework the posting asks for."
    shown = _shown("fit", {"text": text, "requirement_ids": [_rid("Python or Java"), _rid("Django or Flask")], "fact_ids": [planner]})
    assert shown["advice"] == text and shown["statements_replaced"] == 0


@pytest.mark.parametrize("text", [
    "Course Planner is your only project with Flask and PostgreSQL, so it is the strongest example.",  # exclusivity
    "Course Planner shows advanced Flask development.",  # strength not shown
    "Course Planner shows Flask and Docker.",  # Docker is not one of its skills
])
def test_statements_with_anything_unchecked_are_written_from_the_facts(text):
    shown = _shown("relevant", {"fact_id": _fid("Course Planner"), "requirement_ids": [], "text": text})
    assert shown["advice"] == "" and shown["statements_replaced"] == 1
    assert shown["evidence"]


def test_conditional_advice_on_a_project_is_kept():
    text = "If Course Planner had any users, such as classmates, add how many."
    shown = _shown("resume_emphasis", {"fact_id": _fid("Course Planner"), "text": text})
    assert shown["advice"] == text


def test_required_qualifications_come_before_preferred_ones():
    items = [{"requirement_id": _rid("Redis"), "text": "Redis is preferred; read its basics before the interview."},
             {"requirement_id": _rid("Docker"), "text": "Docker is required; build a small container for Course Planner."},
             {"requirement_id": _rid("AWS"), "text": "AWS is preferred; it is optional for this role."}]
    content, _ = career_insights.validate(_answer(requirements_to_review=items), REQUEST, [])
    shown = content["sections"]["requirements_to_review"]
    assert [i["requirement_classes"] for i in shown] == [["required"], ["preferred"], ["preferred"]]
    assert shown[0]["requirements"] == ["Docker"]


def test_java_or_django_are_never_credited():
    planner = _fid("Course Planner")
    assert _check("fit", "You have Java and Django experience from Course Planner.", [planner],
                  [_rid("Python or Java"), _rid("Django or Flask")]) is not None
    assert _check("fit", "Course Planner meets Python or Java and Django or Flask.", [planner],
                  [_rid("Python or Java"), _rid("Django or Flask")]) == "options_as_matched"


def test_rules_version_marks_saved_insights_outdated():
    # Saved insights made with 3g.1 checks show "this app's checks for AI insights changed".
    assert career_insights.INSIGHTS_RULES_VERSION == "3g.2"
