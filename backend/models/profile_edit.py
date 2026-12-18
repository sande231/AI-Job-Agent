"""
Request bodies for editing the candidate profile, one per section.

- Unknown fields are rejected (422). Sensitive answers (work
  authorization, visa, demographics, legal declarations, salary...)
  therefore can never be stored in the profile.
- Every field of the section must be sent (a missing key is a 422),
  so nothing is cleared by accident. An empty value ("", null or [])
  means "clear this field" - allowed for every optional field. Name
  and email are required.
- Lists are trimmed, empty items dropped and duplicates removed.
- Error messages never repeat the submitted value.
"""

import re
from datetime import date
from typing import Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, field_validator

from services.skill_catalog import dedupe_skills


EMPLOYMENT_TYPES = ("Internship", "Full-time")
WORK_ARRANGEMENTS = ("Remote", "Hybrid", "Onsite")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_CHARS_RE = re.compile(r"^[0-9+()\-.\s/xext]+$", re.IGNORECASE)
GRADUATION_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _clean_text(value, max_length, single_line=True):
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("must be text")

    text = value.strip()

    if not text:
        return None

    if single_line and ("\n" in text or "\r" in text):
        raise ValueError("must be a single line")

    if len(text) > max_length:
        raise ValueError(f"must be at most {max_length} characters")

    return text


def _clean_list(value, max_items, max_length):
    if value is None:
        return []

    if not isinstance(value, list):
        raise ValueError("must be a list")

    items = []
    seen = set()

    for item in value:
        text = _clean_text(item, max_length)

        if text is None:
            continue

        key = text.lower()

        if key not in seen:
            seen.add(key)
            items.append(text)

    if len(items) > max_items:
        raise ValueError(f"must have at most {max_items} items")

    return items


def clean_url(value, field):
    """https URL (scheme added if missing); LinkedIn/GitHub checked."""
    text = _clean_text(value, 300)

    if text is None:
        return None

    if not re.match(r"^[a-z][a-z0-9+.-]*://", text, re.IGNORECASE):
        if re.match(r"^[a-z][a-z0-9+.-]*:", text, re.IGNORECASE):
            raise ValueError("must be a web link (https://...)")
        text = "https://" + text

    parsed = urlparse(text)
    host = (parsed.hostname or "").lower()

    if parsed.scheme not in ("http", "https") or "." not in host or " " in text:
        raise ValueError("must be a web link (https://...)")

    if field == "linkedin_url" and not (
        host == "linkedin.com" or host.endswith(".linkedin.com")
    ):
        raise ValueError("must be a linkedin.com link")

    if field == "github_url" and host not in ("github.com", "www.github.com"):
        raise ValueError("must be a github.com link")

    return text


def check_person_name(value):
    text = _clean_text(value, 100)

    if text is None:
        raise ValueError("is required")

    if "@" in text or "://" in text or re.search(r"\d{3}", text):
        raise ValueError("should be your name only, not contact details")

    return text


def check_email_value(value):
    text = _clean_text(value, 254)

    if text is None:
        raise ValueError("is required")

    if not EMAIL_RE.match(text):
        raise ValueError("is not a valid email address")

    return text


def check_phone_value(value):
    """International numbers are fine: +, spaces, dots, dashes, brackets,
    an extension; 7 to 15 digits."""
    text = _clean_text(value, 40)

    if text is None:
        return None

    digits = re.sub(r"\D", "", text)

    if not PHONE_CHARS_RE.match(text) or not 7 <= len(digits) <= 15:
        raise ValueError("is not a valid phone number")

    return text


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PersonalSection(_Section):
    name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    linkedin_url: Optional[str]
    github_url: Optional[str]
    portfolio_url: Optional[str]

    @field_validator("name", mode="before")
    @classmethod
    def check_name(cls, value):
        return check_person_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value):
        return check_email_value(value)

    @field_validator("phone", mode="before")
    @classmethod
    def check_phone(cls, value):
        return check_phone_value(value)

    @field_validator("location", mode="before")
    @classmethod
    def check_location(cls, value):
        return _clean_text(value, 100)

    @field_validator("linkedin_url", "github_url", "portfolio_url", mode="before")
    @classmethod
    def check_url(cls, value, info):
        return clean_url(value, info.field_name)


class ProfessionalSection(_Section):
    headline: Optional[str]
    career_goal: Optional[str]
    education: Optional[str]
    expected_graduation: Optional[str]
    experience: list[str]
    projects: list[str]
    certifications: list[str]
    languages: list[str]

    @field_validator("headline", mode="before")
    @classmethod
    def check_headline(cls, value):
        return _clean_text(value, 120)

    @field_validator("career_goal", mode="before")
    @classmethod
    def check_career_goal(cls, value):
        return _clean_text(value, 1000, single_line=False)

    @field_validator("education", mode="before")
    @classmethod
    def check_education(cls, value):
        return _clean_text(value, 300)

    @field_validator("expected_graduation", mode="before")
    @classmethod
    def check_graduation(cls, value):
        text = _clean_text(value, 7)

        if text is None:
            return None

        match = GRADUATION_RE.match(text)

        if not match:
            raise ValueError("must be a month like 2027-05")

        if not 1950 <= int(match.group(1)) <= date.today().year + 10:
            raise ValueError("is not a realistic year")

        return text

    @field_validator("experience", "projects", mode="before")
    @classmethod
    def check_long_lists(cls, value):
        return _clean_list(value, 30, 1000)

    @field_validator("certifications", mode="before")
    @classmethod
    def check_certifications(cls, value):
        return _clean_list(value, 30, 200)

    @field_validator("languages", mode="before")
    @classmethod
    def check_languages(cls, value):
        return _clean_list(value, 20, 60)


class SkillsSection(_Section):
    skills: list[str]

    @field_validator("skills", mode="before")
    @classmethod
    def check_skills(cls, value):
        return dedupe_skills(_clean_list(value, 100, 50))


class PreferencesSection(_Section):
    preferred_job_titles: list[str]
    employment_types: list[str]
    preferred_locations: list[str]
    work_arrangements: list[str]
    preferred_industries: list[str]

    @field_validator(
        "preferred_job_titles", "preferred_locations", "preferred_industries",
        mode="before",
    )
    @classmethod
    def check_lists(cls, value):
        return _clean_list(value, 20, 100)

    @field_validator("employment_types", mode="before")
    @classmethod
    def check_employment_types(cls, value):
        items = _clean_list(value, len(EMPLOYMENT_TYPES), 20)

        if any(item not in EMPLOYMENT_TYPES for item in items):
            raise ValueError("must be Internship and/or Full-time")

        return [item for item in EMPLOYMENT_TYPES if item in items]

    @field_validator("work_arrangements", mode="before")
    @classmethod
    def check_work_arrangements(cls, value):
        items = _clean_list(value, len(WORK_ARRANGEMENTS), 20)

        if any(item not in WORK_ARRANGEMENTS for item in items):
            raise ValueError("must be Remote, Hybrid and/or Onsite")

        return [item for item in WORK_ARRANGEMENTS if item in items]


SECTION_MODELS = {
    "personal": PersonalSection,
    "professional": ProfessionalSection,
    "skills": SkillsSection,
    "preferences": PreferencesSection,
}


# Fields a resume re-upload can propose (skills are decided one by one).
IMPORT_FIELDS = (
    "name", "email", "phone", "linkedin_url", "github_url",
    "portfolio_url", "education", "experience", "projects",
)


class SkillDecision(_Section):
    skill: str
    action: Literal["add", "remove"]

    @field_validator("skill", mode="before")
    @classmethod
    def check_skill(cls, value):
        text = _clean_text(value, 50)

        if text is None:
            raise ValueError("is required")

        return text


class ImportItemDecision(_Section):
    """Add one record found in the new resume (education, experience, project)."""

    field: Literal["education", "experience", "projects", "certifications"]
    key: str

    @field_validator("key", mode="before")
    @classmethod
    def check_key(cls, value):
        text = _clean_text(value, 64)

        if text is None:
            raise ValueError("is required")

        return text


class FieldEdit(_Section):
    """'Edit manually': the user's own value for a field the resume changed."""

    field: Literal["name", "email", "phone", "linkedin_url", "github_url", "portfolio_url"]
    value: Optional[str]


class ResumeImportDecision(_Section):
    """Which changes from a re-uploaded resume the user accepts."""

    accept_fields: list[str] = []
    accept_skills: list[SkillDecision] = []
    accept_items: list[ImportItemDecision] = []
    edited_fields: list[FieldEdit] = []

    @field_validator("accept_fields")
    @classmethod
    def check_fields(cls, value):
        unknown = [field for field in value if field not in IMPORT_FIELDS]

        if unknown:
            raise ValueError("contains a field that a resume cannot change")

        return value


class EvidenceReviewDecision(_Section):
    """Confirm or ignore one item of the Resume understanding view (Phase 3D)."""

    item: str
    decision: Literal["confirmed", "ignored", "undo"]

    @field_validator("item", mode="before")
    @classmethod
    def check_item(cls, value):
        from services.candidate_evidence import valid_item_id

        text = _clean_text(value, 100)
        if text is None or not valid_item_id(text):
            raise ValueError("is not a known item")
        return text


class EvidenceAddRecord(_Section):
    """Add one record found in the saved resume to the profile (Phase 3D)."""

    item: str

    @field_validator("item", mode="before")
    @classmethod
    def check_item(cls, value):
        text = _clean_text(value, 64)
        if text is None or not re.fullmatch(r"(?:experience|project|education|certification):[0-9a-f]{12}", text):
            raise ValueError("is not a known record")
        return text


class MatchingExclusionChange(_Section):
    """Leave one skill out of local job matching, or bring it back (Phase 3E)."""

    skill: str
    action: Literal["exclude", "restore"]

    @field_validator("skill", mode="before")
    @classmethod
    def check_skill(cls, value):
        text = _clean_text(value, 100)
        if text is None:
            raise ValueError("is required")
        return text
