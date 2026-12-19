"""
Request bodies for the redesigned Profile page (Phase 2F).

Same rules as models/profile_edit.py:
- unknown fields are refused (422), so sensitive answers (work
  authorization, visa, salary, demographics, government ids, bank
  details) can never be stored in the profile;
- every field of a section is sent (a missing key is a 422), and an
  empty value clears an optional field;
- error messages never repeat the submitted value.

Structured records (education, experience, projects, certifications)
are lists of entries. Each entry keeps an id (the server makes one when
it is missing). `legacy_text` holds a line saved by an older version of
the profile, unchanged, until the user edits that entry.
"""

import re
import uuid
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.profile_edit import (
    EMPLOYMENT_TYPES,
    WORK_ARRANGEMENTS,
    _clean_list,
    _clean_text,
    check_email_value,
    check_person_name,
    check_phone_value,
    clean_url,
)
from services.skill_catalog import dedupe_skills, skill_key


MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

EDUCATION_STATUSES = ("in_progress", "completed", "not_completed")
EXPERIENCE_TYPES = (
    "full_time", "part_time", "internship", "research", "teaching_assistant",
    "volunteer", "freelance", "other",
)
WORK_SETTINGS = ("onsite", "remote", "hybrid")
PROJECT_CATEGORIES = (
    "academic", "personal", "hackathon", "research", "open_source", "work",
    "volunteer", "other",
)
TEAM_SIZES = ("individual", "team")
CERTIFICATION_KINDS = ("certification", "award")
SKILL_CATEGORIES = (
    "programming_languages", "frameworks", "databases", "cloud_devops",
    "data_ml", "tools", "soft_skills", "other",
)
EXPERIENCE_LEVELS = ("student", "entry", "early_career", "mid", "senior")

LIMITS = {
    "education": 20,
    "experience": 30,
    "projects": 30,
    "certifications": 50,
}


def current_month():
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def clean_month(value):
    text = _clean_text(value, 7)

    if text is None:
        return None

    match = MONTH_RE.match(text)

    if not match:
        raise ValueError("must be a month like 2027-05")

    if not 1950 <= int(match.group(1)) <= date.today().year + 10:
        raise ValueError("is not a realistic year")

    return text


def new_entry_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Entry(_Strict):
    id: Optional[str] = None
    legacy_text: Optional[str] = None

    @field_validator("id", mode="before")
    @classmethod
    def check_id(cls, value):
        if value in (None, ""):
            return None
        if not isinstance(value, str) or not ID_RE.match(value):
            raise ValueError("is not a valid id")
        return value

    @field_validator("legacy_text", mode="before")
    @classmethod
    def check_legacy(cls, value):
        return _clean_text(value, 1000, single_line=False)


def _check_dates(start, end, label="The end date"):
    if start and end and end < start:
        raise ValueError(f"{label} is before the start date")


class EducationEntry(_Entry):
    school: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    minor: Optional[str] = None
    location: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    status: Optional[Literal[EDUCATION_STATUSES]] = None
    grade: Optional[str] = None
    grade_scale: Optional[str] = None
    coursework: list[str] = []
    honors: list[str] = []
    description: Optional[str] = None

    @field_validator("school", mode="before")
    @classmethod
    def check_school(cls, value):
        return _clean_text(value, 150)

    @field_validator("degree", "field_of_study", "minor", mode="before")
    @classmethod
    def check_names(cls, value):
        return _clean_text(value, 120)

    @field_validator("location", mode="before")
    @classmethod
    def check_location(cls, value):
        return _clean_text(value, 100)

    @field_validator("start", "end", mode="before")
    @classmethod
    def check_months(cls, value):
        return clean_month(value)

    @field_validator("grade", "grade_scale", mode="before")
    @classmethod
    def check_grade(cls, value):
        return _clean_text(value, 40)

    @field_validator("coursework", mode="before")
    @classmethod
    def check_coursework(cls, value):
        return _clean_list(value, 40, 100)

    @field_validator("honors", mode="before")
    @classmethod
    def check_honors(cls, value):
        return _clean_list(value, 20, 200)

    @field_validator("description", mode="before")
    @classmethod
    def check_description(cls, value):
        return _clean_text(value, 2000, single_line=False)

    @model_validator(mode="after")
    def check_entry(self):
        if not (self.school or self.degree or self.field_of_study or self.legacy_text or self.description):
            raise ValueError("needs at least the school or the qualification")
        _check_dates(self.start, self.end, "The graduation date")
        # Never claim an unfinished qualification is completed.
        if self.status == "completed" and self.end and self.end > current_month():
            raise ValueError("is marked completed but ends in the future - choose 'In progress' instead")
        return self


class ExperienceEntry(_Entry):
    organization: Optional[str] = None
    title: Optional[str] = None
    employment_type: Optional[Literal[EXPERIENCE_TYPES]] = None
    location: Optional[str] = None
    work_setting: Optional[Literal[WORK_SETTINGS]] = None
    start: Optional[str] = None
    end: Optional[str] = None
    current: bool = False
    summary: Optional[str] = None
    achievements: list[str] = []
    skills: list[str] = []

    @field_validator("organization", mode="before")
    @classmethod
    def check_organization(cls, value):
        return _clean_text(value, 150)

    @field_validator("title", mode="before")
    @classmethod
    def check_title(cls, value):
        return _clean_text(value, 120)

    @field_validator("location", mode="before")
    @classmethod
    def check_location(cls, value):
        return _clean_text(value, 100)

    @field_validator("start", "end", mode="before")
    @classmethod
    def check_months(cls, value):
        return clean_month(value)

    @field_validator("summary", mode="before")
    @classmethod
    def check_summary(cls, value):
        return _clean_text(value, 3000, single_line=False)

    @field_validator("achievements", mode="before")
    @classmethod
    def check_achievements(cls, value):
        return _clean_list(value, 20, 300)

    @field_validator("skills", mode="before")
    @classmethod
    def check_skills(cls, value):
        return dedupe_skills(_clean_list(value, 30, 50))

    @model_validator(mode="after")
    def check_entry(self):
        if not (self.title or self.organization or self.legacy_text):
            raise ValueError("needs at least the position or the organization")
        if self.current and self.end:
            raise ValueError("cannot have an end date while you still work here")
        _check_dates(self.start, self.end)
        if not self.current and self.end and self.end > current_month():
            raise ValueError("ends in the future - tick 'I currently work here' instead")
        return self


class ProjectEntry(_Entry):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[Literal[PROJECT_CATEGORIES]] = None
    team: Optional[Literal[TEAM_SIZES]] = None
    role: Optional[str] = None
    technologies: list[str] = []
    start: Optional[str] = None
    end: Optional[str] = None
    repo_url: Optional[str] = None
    demo_url: Optional[str] = None
    achievements: list[str] = []
    featured: bool = False

    @field_validator("name", mode="before")
    @classmethod
    def check_name(cls, value):
        return _clean_text(value, 150)

    @field_validator("description", mode="before")
    @classmethod
    def check_description(cls, value):
        return _clean_text(value, 2000, single_line=False)

    @field_validator("role", mode="before")
    @classmethod
    def check_role(cls, value):
        return _clean_text(value, 1000, single_line=False)

    @field_validator("technologies", mode="before")
    @classmethod
    def check_technologies(cls, value):
        return dedupe_skills(_clean_list(value, 30, 50))

    @field_validator("start", "end", mode="before")
    @classmethod
    def check_months(cls, value):
        return clean_month(value)

    @field_validator("repo_url", "demo_url", mode="before")
    @classmethod
    def check_links(cls, value):
        return clean_url(value, "link")

    @field_validator("achievements", mode="before")
    @classmethod
    def check_achievements(cls, value):
        return _clean_list(value, 20, 300)

    @model_validator(mode="after")
    def check_entry(self):
        if not (self.name or self.legacy_text or self.description):
            raise ValueError("needs a project name")
        _check_dates(self.start, self.end)
        return self


class CertificationEntry(_Entry):
    kind: Literal[CERTIFICATION_KINDS] = "certification"
    name: Optional[str] = None
    issuer: Optional[str] = None
    issued: Optional[str] = None
    expires: Optional[str] = None
    credential_url: Optional[str] = None
    credential_id: Optional[str] = None

    @field_validator("name", mode="before")
    @classmethod
    def check_name(cls, value):
        return _clean_text(value, 200)

    @field_validator("issuer", mode="before")
    @classmethod
    def check_issuer(cls, value):
        return _clean_text(value, 150)

    @field_validator("issued", "expires", mode="before")
    @classmethod
    def check_months(cls, value):
        return clean_month(value)

    @field_validator("credential_url", mode="before")
    @classmethod
    def check_link(cls, value):
        return clean_url(value, "link")

    @field_validator("credential_id", mode="before")
    @classmethod
    def check_credential_id(cls, value):
        return _clean_text(value, 100)

    @model_validator(mode="after")
    def check_entry(self):
        if not (self.name or self.legacy_text):
            raise ValueError("needs a name")
        _check_dates(self.issued, self.expires, "The expiry date")
        return self


def _check_entries(entries, limit):
    if len(entries) > limit:
        raise ValueError(f"must have at most {limit} entries")

    ids = [entry.id for entry in entries if entry.id]

    if len(ids) != len(set(ids)):
        raise ValueError("contains the same entry twice")

    return entries


def _with_ids(entries, prefix):
    """Every entry gets an id (the server makes the new ones)."""
    result = []

    for entry in entries:
        data = entry.model_dump()
        if not data["id"]:
            data["id"] = new_entry_id(prefix)
        result.append(data)

    return result


class IdentitySection(_Strict):
    name: Optional[str]
    preferred_name: Optional[str]
    headline: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    city: Optional[str]
    region: Optional[str]
    country: Optional[str]
    linkedin_url: Optional[str]
    github_url: Optional[str]
    portfolio_url: Optional[str]
    website_url: Optional[str]

    # Same rules as the original Personal section.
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

    @field_validator("preferred_name", mode="before")
    @classmethod
    def check_preferred_name(cls, value):
        text = _clean_text(value, 60)
        if text and ("@" in text or "://" in text or re.search(r"\d{3}", text)):
            raise ValueError("should be a name only")
        return text

    @field_validator("headline", mode="before")
    @classmethod
    def check_headline(cls, value):
        return _clean_text(value, 120)

    @field_validator("city", "region", "country", mode="before")
    @classmethod
    def check_place(cls, value):
        text = _clean_text(value, 80)
        if text and re.search(r"[;|<>{}]", text):
            raise ValueError("contains characters that are not allowed")
        return text

    @field_validator("linkedin_url", "github_url", "portfolio_url", "website_url", mode="before")
    @classmethod
    def check_url(cls, value, info):
        return clean_url(value, info.field_name)


class SummarySection(_Strict):
    career_goal: Optional[str]

    @field_validator("career_goal", mode="before")
    @classmethod
    def check_summary(cls, value):
        return _clean_text(value, 2000, single_line=False)


class EducationSection(_Strict):
    education_entries: list[EducationEntry]

    @field_validator("education_entries")
    @classmethod
    def check_entries(cls, value):
        return _check_entries(value, LIMITS["education"])

    def records(self):
        return _with_ids(self.education_entries, "edu")


class ExperienceSection(_Strict):
    experience_entries: list[ExperienceEntry]

    @field_validator("experience_entries")
    @classmethod
    def check_entries(cls, value):
        return _check_entries(value, LIMITS["experience"])

    def records(self):
        return _with_ids(self.experience_entries, "exp")


class ProjectsSection(_Strict):
    project_entries: list[ProjectEntry]

    @field_validator("project_entries")
    @classmethod
    def check_entries(cls, value):
        return _check_entries(value, LIMITS["projects"])

    def records(self):
        return _with_ids(self.project_entries, "prj")


class CertificationsSection(_Strict):
    certification_entries: list[CertificationEntry]

    @field_validator("certification_entries")
    @classmethod
    def check_entries(cls, value):
        return _check_entries(value, LIMITS["certifications"])

    def records(self):
        return _with_ids(self.certification_entries, "cert")


class SkillDetail(_Strict):
    category: Literal[SKILL_CATEGORIES] = "other"
    note: Optional[str] = None

    @field_validator("note", mode="before")
    @classmethod
    def check_note(cls, value):
        return _clean_text(value, 120)


class LanguageDetail(_Strict):
    note: Optional[str] = None

    @field_validator("note", mode="before")
    @classmethod
    def check_note(cls, value):
        return _clean_text(value, 120)


class SkillsetSection(_Strict):
    """Skills (with a category and an optional note) and spoken languages."""

    skills: list[str]
    skill_details: dict[str, SkillDetail]
    languages: list[str]
    language_details: dict[str, LanguageDetail]

    @field_validator("skills", mode="before")
    @classmethod
    def check_skills(cls, value):
        return dedupe_skills(_clean_list(value, 150, 50))

    @field_validator("languages", mode="before")
    @classmethod
    def check_languages(cls, value):
        return _clean_list(value, 20, 60)

    @field_validator("skill_details", "language_details", mode="before")
    @classmethod
    def check_details(cls, value):
        if value is None:
            return {}
        if not isinstance(value, dict) or len(value) > 200:
            raise ValueError("must be a list of details")
        return value

    def meta(self):
        """{"skills": {name: {category, note}}, "languages": {name: {note}}}"""
        skills = {skill_key(name): name for name in self.skills}
        languages = {name.lower(): name for name in self.languages}
        result = {"skills": {}, "languages": {}}

        for name, detail in self.skill_details.items():
            canonical = skills.get(skill_key(name))
            if canonical:
                result["skills"][canonical] = detail.model_dump()

        for name, detail in self.language_details.items():
            canonical = languages.get(name.strip().lower())
            if canonical and detail.note:
                result["languages"][canonical] = detail.model_dump()

        return result


class PreferenceModes(_Strict):
    """Phase 3F: flexible ("prefer") or strict ("only") preferences."""
    work_arrangements: Literal["prefer", "only"] = "prefer"
    employment_types: Literal["prefer", "only"] = "prefer"
    preferred_locations: Literal["prefer", "only"] = "prefer"
    excluded_keywords: Literal["exclude", "warn"] = "exclude"


class JobPreferencesSection(_Strict):
    preferred_job_titles: list[str]
    employment_types: list[str]
    experience_level: Optional[Literal[EXPERIENCE_LEVELS]]
    preferred_locations: list[str]
    work_arrangements: list[str]
    preferred_industries: list[str]
    preferred_technologies: list[str]
    excluded_keywords: list[str]
    career_areas: list[str]
    # Optional: left out, the saved modes stay as they are.
    preference_modes: Optional[PreferenceModes] = None

    @field_validator("preferred_job_titles", "preferred_locations", "preferred_industries", "career_areas", mode="before")
    @classmethod
    def check_lists(cls, value):
        return _clean_list(value, 20, 100)

    @field_validator("preferred_technologies", mode="before")
    @classmethod
    def check_technologies(cls, value):
        return dedupe_skills(_clean_list(value, 30, 50))

    @field_validator("excluded_keywords", mode="before")
    @classmethod
    def check_excluded(cls, value):
        return _clean_list(value, 30, 60)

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


RECORD_SECTIONS = {
    "education": EducationSection,
    "experience": ExperienceSection,
    "projects": ProjectsSection,
    "certifications": CertificationsSection,
}

V2_SECTION_MODELS = {
    "identity": IdentitySection,
    "summary": SummarySection,
    **RECORD_SECTIONS,
    "skillset": SkillsetSection,
    "job_preferences": JobPreferencesSection,
}


class SummarySuggestionRequest(_Strict):
    """The text to improve (may be unsaved) and the explicit confirmation."""

    confirm: bool = False
    text: Optional[str] = None
    # Phase 3G.1: the key from the confirmation preview (POST /ai/requests/preview).
    consent: Optional[str] = Field(default=None, max_length=40)

    @field_validator("text", mode="before")
    @classmethod
    def check_text(cls, value):
        return _clean_text(value, 2000, single_line=False)
