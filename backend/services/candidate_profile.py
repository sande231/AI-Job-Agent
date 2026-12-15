"""
The candidate profile - one place that loads, cleans and merges it.

Every feature (resume upload, AI matching, job discovery, prepare
application, form assistance, the Profile page) gets the profile from
load_candidate_profile(), so they always see the same complete data.

The profile is read from the database every time (there is no
in-memory copy), so a backend restart never loses or changes it.

Rules:
- Missing values are None (text) or [] (lists). Placeholders the old
  extractor wrote ("Unknown", "Not detected") count as missing.
- Nothing is invented. Missing contact details are only filled from the
  candidate's own saved resume text.
- On re-upload, an empty value from the new resume never overwrites a
  saved value (see merge_profiles).
"""

import re

from database.database import get_resume_profile_from_db
from models.resume_profile import ResumeProfile
from services.contact_extractor import extract_contact_info


CONTACT_FIELDS = (
    "email",
    "phone",
    "linkedin_url",
    "github_url",
    "portfolio_url",
)

TEXT_FIELDS = (
    "name",
    "education",
    "career_goal",
) + CONTACT_FIELDS

LIST_FIELDS = (
    "skills",
    "experience",
    "projects",
)

PROFILE_FIELDS = TEXT_FIELDS + LIST_FIELDS

PLACEHOLDER_VALUES = {
    "name": {"unknown"},
    "education": {"not detected"},
}


def _looks_like_contact_details(text):
    """True if a "name" is really a contact line (email, link, number)."""
    return (
        "@" in text
        or "http" in text.lower()
        or "www." in text.lower()
        or re.search(r"\d{3}", text) is not None
    )


def clean_text_value(field, value):
    if not isinstance(value, str):
        return None

    text = value.strip()

    if not text:
        return None

    if text.lower() in PLACEHOLDER_VALUES.get(field, set()):
        return None

    if field == "name" and _looks_like_contact_details(text):
        return None

    return text


def clean_list_value(value):
    if not isinstance(value, list):
        return []

    return [
        item.strip()
        for item in value
        if isinstance(item, str) and item.strip()
    ]


def normalize_profile(data):
    """Return a dict with every profile field, cleaned."""
    data = data or {}

    profile = {
        field: clean_text_value(field, data.get(field))
        for field in TEXT_FIELDS
    }

    profile.update({
        field: clean_list_value(data.get(field))
        for field in LIST_FIELDS
    })

    return profile


def _is_missing(value):
    return value is None or value == []


def merge_profiles(new_profile, previous_profile):
    """
    Combine a newly extracted profile with the saved one.

    New values win. If the new resume did not provide a field (None or
    an empty list) but the saved profile has it, the saved value is
    kept. Returns (merged_profile, kept_fields).
    """
    merged = {
        field: new_profile.get(field)
        for field in PROFILE_FIELDS
    }

    kept_fields = []

    if not previous_profile:
        return merged, kept_fields

    for field in PROFILE_FIELDS:
        if (
            _is_missing(merged.get(field))
            and not _is_missing(previous_profile.get(field))
        ):
            merged[field] = previous_profile[field]
            kept_fields.append(field)

    return merged, kept_fields


def load_candidate_profile():
    """
    The complete saved profile plus "resume_text", or None if no
    resume has been uploaded.

    Contact details that are not stored (e.g. resumes uploaded before
    those columns existed) are filled from the saved resume text. The
    database row itself is not changed.
    """
    row = get_resume_profile_from_db()

    if row is None:
        return None

    profile = normalize_profile(row)
    resume_text = row.get("resume_text") or ""

    found = extract_contact_info(resume_text)

    for field in CONTACT_FIELDS:
        if profile[field] is None and found.get(field):
            profile[field] = found[field]

    profile["resume_text"] = resume_text

    return profile


def public_profile(profile):
    """The profile fields shown to the user (without the resume text)."""
    return {
        field: profile.get(field)
        for field in PROFILE_FIELDS
    }


def to_resume_profile(profile):
    """
    Convert a profile dict to the ResumeProfile model for saving.

    name, education and career_goal are NOT NULL columns, so a missing
    value is stored as an empty string (never a made-up value).
    """
    return ResumeProfile(
        name=profile.get("name") or "",
        education=profile.get("education") or "",
        career_goal=profile.get("career_goal") or "",
        skills=profile.get("skills") or [],
        experience=profile.get("experience") or [],
        projects=profile.get("projects") or [],
        email=profile.get("email"),
        phone=profile.get("phone"),
        linkedin_url=profile.get("linkedin_url"),
        github_url=profile.get("github_url"),
        portfolio_url=profile.get("portfolio_url"),
    )
