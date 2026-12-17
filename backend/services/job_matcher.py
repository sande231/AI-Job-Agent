"""
Legacy keyword matcher behind POST /match-job (deprecated; no screen uses
it - the app's match score comes from services/ai_service.py).

Until Phase 3B this compared lower-cased substrings, so "Java" matched
"JavaScript", "C" matched any word containing a "c", "R" matched almost
every posting and "RAG" matched "storage". It now uses the same
whole-word skill matching as the rest of the app
(services/skill_catalog.text_supports_skill): known technologies by
their catalog spellings and aliases ("C", "R" and "Go" only as list
items), any other skill as a whole word.

The response keeps its fields; "recommendation" now uses the app's one
score policy (services/match_policy.py): Strong / Moderate / Low match.
The percentage is the share of the given skills the text mentions - a
keyword count, not a judgement of fit. Sentences that look like
instructions to an AI (services/posting_checks.py) are ignored. A keyword
list in an unrelated posting ("keyword stuffing") still counts: telling
requirements from mentions needs requirement extraction (Phase 3C).
"""

from services.match_policy import category_label, match_category
from services.posting_checks import text_without_suspicious
from services.skill_catalog import text_supports_skill


def analyze_job(description: str, user_skills: list[str]):
    # Sentences that look like instructions to an AI are not job text.
    description = text_without_suspicious(description or "")

    matched_skills = []
    missing_skills = []

    for skill in user_skills:
        if isinstance(skill, str) and skill.strip() and text_supports_skill(description, skill.strip()):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    match_percentage = (
        len(matched_skills) / len(user_skills)
    ) * 100

    return {
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_count": len(matched_skills),
        "match_percentage": round(match_percentage, 2),
        "recommendation": category_label(match_category(match_percentage)),
    }
