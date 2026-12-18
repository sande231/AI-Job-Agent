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
instructions to an AI (services/posting_checks.py) are ignored.

Phase 3C: known skills are counted only where the posting's extracted
requirements name them (services/job_requirements.py), so a tag or
keyword list ("keyword stuffing"), a skill the posting says is not used
or needed, and injected text no longer count. A skill outside the catalog
is still matched as a whole word in the text.

Phase 3C.1: the same skill given twice, in another case or as an alias
("Python", "python"; "Postgres", "PostgreSQL"), counts once. The first
spelling is kept in the response.
"""

from services.job_requirements import extract_requirements, requirement_skills
from services.match_policy import category_label, match_category
from services.posting_checks import text_without_suspicious
from services.skill_catalog import SKILLS, canonical_skill, skill_key, text_supports_skill


def analyze_job(description: str, user_skills: list[str]):
    named = set(requirement_skills(extract_requirements("", description or "")))
    # Sentences that look like instructions to an AI are not job text.
    description = text_without_suspicious(description or "")

    matched_skills = []
    missing_skills = []
    seen = set()
    unique_skills = []

    for skill in user_skills:
        name = skill.strip() if isinstance(skill, str) else ""
        key = skill_key(canonical_skill(name))
        if name and key in seen:
            continue
        seen.add(key)
        unique_skills.append(skill)

    for skill in unique_skills:
        name = skill.strip() if isinstance(skill, str) else ""
        canonical = canonical_skill(name)
        found = (
            canonical in named if canonical in SKILLS
            else bool(name) and text_supports_skill(description, name)
        )
        (matched_skills if found else missing_skills).append(skill)

    match_percentage = (
        len(matched_skills) / len(unique_skills)
    ) * 100

    return {
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_count": len(matched_skills),
        "match_percentage": round(match_percentage, 2),
        "recommendation": category_label(match_category(match_percentage)),
    }
