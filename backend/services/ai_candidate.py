"""
What an external AI service is told about the candidate.

Every AI feature (job matching, discovery, re-analysis, application
materials, interview preparation, form assistance) uses
candidate_text_for_ai(), so they all see the same, current profile:

1. the resume text with the name, contact details, location and
   profile links removed, and
2. a short block of the profile facts the candidate confirmed or
   edited on the Profile page: headline, career objective, education,
   expected graduation, skills, work experience, projects,
   certifications and spoken languages.

Never sent: name, email, phone, location, links and job preferences
(the AI does not need them), and nothing sensitive - work
authorization, sponsorship, demographics, salary and legal answers are
never stored in the profile at all.

ai_profile_fingerprint() is stored with each saved analysis, so an
edit to these facts marks the analysis as possibly outdated. It never
triggers a new (paid) AI call by itself.
"""

import json

from services.candidate_profile import SKILL_DISMISSED
from services.contact_extractor import extract_contact_info
from services.job_analysis import fingerprint
from services.privacy import private_values_for, redact_personal_details
from services.profile_extractor import extract_basic_profile


PROFILE_BLOCK_HEADER = (
    "Candidate profile confirmed by the candidate (use these facts; "
    "where they differ from the resume text, these are current):"
)

# (field, label, kind) in the order the AI sees them.
AI_PROFILE_FIELDS = (
    ("headline", "Headline", "text"),
    ("career_goal", "Career objective", "text"),
    ("education", "Education", "text"),
    ("expected_graduation", "Expected graduation (YYYY-MM)", "text"),
    ("skills", "Skills", "inline"),
    ("experience", "Work experience", "list"),
    ("projects", "Projects", "list"),
    ("certifications", "Certifications", "list"),
    ("languages", "Spoken languages", "inline"),
)

LOCATION_PLACEHOLDER = "[location]"


def dismissed_skills(profile):
    """Skills the candidate removed although the resume mentions them."""
    sources = (profile or {}).get("skill_sources") or {}

    return sorted(
        skill for skill, source in sources.items()
        if source == SKILL_DISMISSED
    )


def ai_profile_facts(profile):
    """The profile values the AI is given (and that are fingerprinted)."""
    profile = profile or {}
    facts = {}

    for field, _, kind in AI_PROFILE_FIELDS:
        value = profile.get(field)

        if kind == "text":
            facts[field] = (value or "").strip() if isinstance(value, str) else ""
        else:
            facts[field] = [
                item.strip() for item in (value or [])
                if isinstance(item, str) and item.strip()
            ]

    facts["not_claimed_skills"] = dismissed_skills(profile)

    return facts


def ai_profile_fingerprint(profile):
    """Changes only when a fact the AI sees changes."""
    return fingerprint(
        json.dumps(ai_profile_facts(profile), sort_keys=True)
    )


def private_values_for_ai(profile):
    """
    Values to remove before anything goes to the AI: the current
    profile's name, contacts and location, and also those found in the
    resume text (they differ when the candidate edited them by hand).
    """
    profile = profile or {}
    values = list(private_values_for(profile))

    resume_text = profile.get("resume_text") or ""

    if resume_text.strip():
        from_resume = {
            "name": extract_basic_profile(resume_text).get("name"),
            **extract_contact_info(resume_text),
        }
        values.extend(private_values_for(from_resume))

    location = profile.get("location")

    if isinstance(location, str) and location.strip():
        values.append((location.strip(), LOCATION_PLACEHOLDER))

    return values


def profile_block(profile):
    """The confirmed profile facts as plain text ("" when there are none)."""
    facts = ai_profile_facts(profile)
    lines = []

    for field, label, kind in AI_PROFILE_FIELDS:
        value = facts[field]

        if not value:
            continue

        if kind == "text":
            lines.append(f"{label}: {value}")
        elif kind == "inline":
            lines.append(f"{label}: {', '.join(value)}")
        else:
            lines.append(f"{label}:")
            lines.extend(f"- {item}" for item in value)

    if facts["not_claimed_skills"]:
        lines.append(
            "Do not claim these skills (the candidate removed them): "
            + ", ".join(facts["not_claimed_skills"])
        )

    if not lines:
        return ""

    return "\n".join([PROFILE_BLOCK_HEADER, *lines])


def candidate_text_for_ai(profile):
    """
    The one text about the candidate that AI features may send:
    redacted resume text plus the confirmed profile facts (redacted
    the same way, in case a fact repeats the name or a link).
    """
    profile = profile or {}
    private_values = private_values_for_ai(profile)

    parts = []
    resume = redact_personal_details(
        profile.get("resume_text") or "", private_values,
    ).strip()

    if resume:
        parts.append("Resume:\n" + resume)

    block = profile_block(profile)

    if block:
        parts.append(redact_personal_details(block, private_values))

    return "\n\n".join(parts)
