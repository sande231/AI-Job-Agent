"""
The candidate profile - one place that loads, edits, cleans and merges it.

Every feature (resume upload, AI matching, job discovery, prepare
application, form assistance, the Profile page) gets the profile from
load_candidate_profile(), so they always see the same complete data,
including the user's manual edits.

The profile is read from the database every time (there is no
in-memory copy), so a backend restart never loses or changes it.

Rules:
- Missing values are None (text) or [] (lists). Placeholders older
  versions wrote ("Unknown", "Not detected", the fixed career goal)
  count as missing.
- Each field remembers where its value came from: "resume" (extracted
  from an uploaded resume) or "manual" (typed, changed or cleared by
  the user). A field the user cleared stays cleared.
- Nothing is invented. Missing contact details are only filled from the
  candidate's own resume text, and never over a manual edit.
- Re-uploading a resume never silently changes the profile: the
  differences are stored as a pending import and the user chooses
  which ones to accept (import_changes / apply_import).
- Sensitive answers (work authorization, visa, demographics, legal
  declarations, salary) are not part of the profile at all.
"""

import re

from database.database import (
    get_pending_resume_import,
    get_resume_profile_from_db,
    upsert_resume_profile,
)
from models.resume_profile import ResumeProfile
from services.contact_extractor import extract_contact_info
from services.experience_extractor import extract_experience
from services.job_analysis import now_utc
from services.profile_extractor import extract_basic_profile
from services.project_extractor import extract_projects
from services.skill_catalog import (
    dedupe_skills,
    detect_skills,
    skill_key,
    text_supports_skill,
)


SOURCE_RESUME = "resume"
SOURCE_MANUAL = "manual"
# A skill the resume mentions but the user removed: it is not shown and,
# on a later upload, it is offered again but not pre-selected.
SKILL_DISMISSED = "dismissed"

CONTACT_FIELDS = (
    "email",
    "phone",
    "linkedin_url",
    "github_url",
    "portfolio_url",
)

SECTIONS = {
    "personal": (
        "name", "email", "phone", "location",
        "linkedin_url", "github_url", "portfolio_url",
    ),
    "professional": (
        "headline", "career_goal", "education", "expected_graduation",
        "experience", "projects", "certifications", "languages",
    ),
    "skills": ("skills",),
    "preferences": (
        "preferred_job_titles", "employment_types", "preferred_locations",
        "work_arrangements", "preferred_industries",
    ),
}

TEXT_FIELDS = (
    "name", "email", "phone", "location",
    "linkedin_url", "github_url", "portfolio_url",
    "headline", "career_goal", "education", "expected_graduation",
)

LIST_FIELDS = (
    "skills", "experience", "projects", "certifications", "languages",
    "preferred_job_titles", "employment_types", "preferred_locations",
    "work_arrangements", "preferred_industries",
)

PROFILE_FIELDS = TEXT_FIELDS + LIST_FIELDS

FIELD_LABELS = {
    "name": "Full name",
    "email": "Email",
    "phone": "Phone",
    "location": "Location",
    "linkedin_url": "LinkedIn",
    "github_url": "GitHub",
    "portfolio_url": "Portfolio",
    "headline": "Professional headline",
    "career_goal": "Career objective",
    "education": "Education",
    "expected_graduation": "Expected graduation",
    "skills": "Technical skills",
    "experience": "Work experience",
    "projects": "Projects",
    "certifications": "Certifications",
    "languages": "Languages",
    "preferred_job_titles": "Preferred job titles",
    "employment_types": "Internship or full-time",
    "preferred_locations": "Preferred locations",
    "work_arrangements": "Remote, hybrid or onsite",
    "preferred_industries": "Preferred industries",
}

# Fields the resume extractor can fill in. Everything else is only ever
# entered by the user.
EXTRACTED_FIELDS = (
    "name", "email", "phone", "linkedin_url", "github_url",
    "portfolio_url", "education", "skills", "experience", "projects",
)

# Fields that change what the AI is told about the candidate. Saved AI
# analyses are flagged as possibly outdated when one changes. Contact
# details, location and job preferences are never sent to the AI.
AI_RELEVANT_FIELDS = (
    "headline", "career_goal", "education", "expected_graduation",
    "skills", "experience", "projects", "certifications", "languages",
)

# The fixed text older versions stored as career goal on every upload
# (it never came from the resume).
OLD_DEFAULT_CAREER_GOAL = (
    "software engineering, ai, machine learning, or genai internship"
)

PLACEHOLDER_VALUES = {
    "name": {"unknown"},
    "education": {"not detected"},
    "career_goal": {OLD_DEFAULT_CAREER_GOAL},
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

    profile["skills"] = dedupe_skills(profile["skills"])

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


# ---------------------------------------------------------
# Loading
# ---------------------------------------------------------

def effective_sources(profile, stored_sources):
    """
    field -> "resume" / "manual" / None (missing and never set).
    Values saved before sources existed came from a resume upload.
    An empty field marked "manual" was cleared on purpose.
    """
    sources = {}

    for field in PROFILE_FIELDS:
        stored = (stored_sources or {}).get(field)

        if _is_missing(profile.get(field)):
            sources[field] = SOURCE_MANUAL if stored == SOURCE_MANUAL else None
        elif stored in (SOURCE_RESUME, SOURCE_MANUAL):
            sources[field] = stored
        else:
            sources[field] = SOURCE_RESUME

    return sources


def _stored_state():
    """(profile, sources, skill_sources, resume_text) as stored."""
    row = get_resume_profile_from_db()

    if row is None:
        return normalize_profile({}), effective_sources({}, {}), {}, ""

    profile = normalize_profile(row)
    sources = effective_sources(profile, row.get("field_sources"))

    return (
        profile,
        sources,
        dict(row.get("skill_sources") or {}),
        row.get("resume_text") or "",
    )


def load_candidate_profile():
    """
    The complete saved profile plus "resume_text", "sources",
    "skill_sources" and timestamps, or None if there is no profile.

    Contact details that are not stored (e.g. resumes uploaded before
    those columns existed) are filled from the saved resume text - but
    never over a manual edit or a field the user cleared on purpose.
    The database row itself is not changed.
    """
    row = get_resume_profile_from_db()

    if row is None:
        return None

    profile = normalize_profile(row)
    resume_text = row.get("resume_text") or ""
    sources = effective_sources(profile, row.get("field_sources"))

    found = extract_contact_info(resume_text)

    for field in CONTACT_FIELDS:
        if (
            profile[field] is None
            and sources[field] != SOURCE_MANUAL
            and found.get(field)
        ):
            profile[field] = found[field]
            sources[field] = SOURCE_RESUME

    profile["resume_text"] = resume_text
    profile["sources"] = sources
    profile["skill_sources"] = row.get("skill_sources") or {}
    profile["updated_at"] = row.get("updated_at")
    profile["version"] = row.get("version") or 0
    profile["ai_profile_updated_at"] = row.get("ai_profile_updated_at")

    return profile


def _skill_sources_by_key(skill_sources):
    return {
        skill_key(name): source
        for name, source in (skill_sources or {}).items()
    }


def skill_details(profile):
    """Each skill, where it came from and whether the resume mentions it."""
    resume_text = profile.get("resume_text") or ""
    stored = _skill_sources_by_key(profile.get("skill_sources"))

    details = []

    for skill in profile.get("skills") or []:
        source = stored.get(skill_key(skill))

        details.append({
            "name": skill,
            "source": source if source == SOURCE_MANUAL else SOURCE_RESUME,
            "in_resume": text_supports_skill(resume_text, skill),
        })

    return details


COMPLETENESS_ITEMS = (
    ("name", "Full name"),
    ("email", "Email"),
    ("phone", "Phone"),
    ("location", "Location"),
    ("linkedin_url", "LinkedIn"),
    ("headline", "Professional headline"),
    ("career_goal", "Career objective"),
    ("education", "Education"),
    ("expected_graduation", "Expected graduation"),
    ("skills", "At least 3 technical skills"),
    ("experience_or_projects", "Work experience or projects"),
    ("preferred_job_titles", "Preferred job titles"),
    ("employment_types", "Internship or full-time"),
    ("work_arrangements", "Remote, hybrid or onsite"),
    ("resume", "An uploaded resume"),
)


def completeness(profile):
    def done(key):
        if key == "skills":
            return len(profile.get("skills") or []) >= 3
        if key == "experience_or_projects":
            return bool(profile.get("experience") or profile.get("projects"))
        if key == "resume":
            return bool((profile.get("resume_text") or "").strip())
        return not _is_missing(profile.get(key))

    missing = [label for key, label in COMPLETENESS_ITEMS if not done(key)]
    total = len(COMPLETENESS_ITEMS)
    completed = total - len(missing)

    return {
        "percent": round(100 * completed / total),
        "completed": completed,
        "total": total,
        "missing": missing,
    }


def public_profile(profile):
    """The profile shown to the user (without the resume text)."""
    result = {
        field: profile.get(field)
        for field in PROFILE_FIELDS
    }

    result["sources"] = profile.get("sources") or {}
    result["skill_details"] = skill_details(profile)
    result["completeness"] = completeness(profile)
    result["has_resume"] = bool((profile.get("resume_text") or "").strip())
    result["updated_at"] = profile.get("updated_at")
    # Send back with every edit (expected_version): a stale one is refused.
    result["version"] = profile.get("version") or 0
    result["pending_resume_import"] = get_pending_resume_import() is not None

    return result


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


# ---------------------------------------------------------
# Editing
# ---------------------------------------------------------

def _same(field, old, new):
    if field == "skills":
        return [skill_key(s) for s in old or []] == [skill_key(s) for s in new or []]

    if field in LIST_FIELDS:
        return (old or []) == (new or [])

    return (old or None) == (new or None)


def _skill_sources_after_edit(old_skills, new_skills, skill_sources, resume_text):
    """
    Sources after the user edited the skill list:
    - kept skills keep their source ("resume" if unknown)
    - added skills are "manual" (the user confirmed them)
    - removed skills the resume mentions become "dismissed", so a
      later upload does not quietly bring them back.
    """
    stored = _skill_sources_by_key(skill_sources)
    old_keys = {skill_key(s) for s in old_skills}
    new_keys = {skill_key(s) for s in new_skills}
    result = {}

    for skill in new_skills:
        key = skill_key(skill)

        if key in old_keys:
            result[skill] = SOURCE_MANUAL if stored.get(key) == SOURCE_MANUAL else SOURCE_RESUME
        else:
            result[skill] = SOURCE_MANUAL

    for name, source in (skill_sources or {}).items():
        if skill_key(name) not in new_keys and source == SKILL_DISMISSED:
            result[name] = SKILL_DISMISSED

    for skill in old_skills:
        if skill_key(skill) not in new_keys and text_supports_skill(resume_text, skill):
            result[skill] = SKILL_DISMISSED

    return result


def save_profile_section(section, values, expected_version=None):
    """
    Save one section (values already validated). Only fields whose
    value really changed are marked "manual". Returns the changed
    field names ([] = nothing changed, nothing written).
    """
    profile, sources, skill_sources, resume_text = _stored_state()

    changed = [
        field for field in SECTIONS[section]
        if not _same(field, profile.get(field), values.get(field))
    ]

    if not changed:
        return []

    update = {}

    for field in changed:
        update[field] = values.get(field)
        sources[field] = SOURCE_MANUAL

    if "skills" in changed:
        update["skill_sources"] = _skill_sources_after_edit(
            profile["skills"], values["skills"], skill_sources, resume_text,
        )

    now = now_utc()
    update["field_sources"] = {f: s for f, s in sources.items() if s}
    update["updated_at"] = now

    if any(field in AI_RELEVANT_FIELDS for field in changed):
        update["ai_profile_updated_at"] = now

    upsert_resume_profile(update, expected_version=expected_version)

    return changed


# ---------------------------------------------------------
# Resume upload and re-upload review
# ---------------------------------------------------------

def extract_profile_from_resume(resume_text):
    """Only the fields a resume can provide, cleaned. Nothing guessed."""
    basic = extract_basic_profile(resume_text)

    extracted = normalize_profile({
        "name": basic["name"],
        "education": basic["education"],
        "skills": detect_skills(resume_text),
        "experience": extract_experience(resume_text),
        "projects": extract_projects(resume_text),
        **extract_contact_info(resume_text),
    })

    return {field: extracted[field] for field in EXTRACTED_FIELDS}


def save_first_resume(resume_text, extracted):
    """No profile yet: save the extracted values directly."""
    now = now_utc()

    values = {field: extracted.get(field) for field in EXTRACTED_FIELDS}
    values["resume_text"] = resume_text
    values["field_sources"] = {
        field: SOURCE_RESUME
        for field in EXTRACTED_FIELDS
        if not _is_missing(extracted.get(field))
    }
    values["skill_sources"] = {
        skill: SOURCE_RESUME for skill in extracted.get("skills") or []
    }
    values["updated_at"] = now
    values["ai_profile_updated_at"] = now

    upsert_resume_profile(values)


def import_changes(extracted):
    """
    Differences between the current profile and a newly extracted
    resume. Nothing is changed here.

    - fields: [{field, label, current, proposed, current_source,
      recommended}]. A value the user entered or cleared ("manual") is
      never pre-selected.
    - skills: [{skill, action ("add"/"remove"), recommended, reason}].
      Skills the user added by hand are never proposed for removal.
    - kept: fields the new resume does not contain (saved value stays).
    """
    profile, sources, skill_sources, _ = _stored_state()

    fields = []
    kept = []

    for field in EXTRACTED_FIELDS:
        if field == "skills":
            continue

        current = profile.get(field)
        proposed = extracted.get(field)

        if _is_missing(proposed):
            if not _is_missing(current):
                kept.append(field)
            continue

        if _same(field, current, proposed):
            continue

        fields.append({
            "field": field,
            "label": FIELD_LABELS[field],
            "current": current,
            "proposed": proposed,
            "current_source": sources.get(field),
            "recommended": sources.get(field) != SOURCE_MANUAL,
        })

    stored = _skill_sources_by_key(skill_sources)
    current_keys = {skill_key(s) for s in profile["skills"]}
    new_skills = extracted.get("skills") or []
    new_keys = {skill_key(s) for s in new_skills}

    skills = []

    for skill in new_skills:
        if skill_key(skill) in current_keys:
            continue

        dismissed = stored.get(skill_key(skill)) == SKILL_DISMISSED

        skills.append({
            "skill": skill,
            "action": "add",
            "recommended": not dismissed,
            "reason": (
                "You removed this skill earlier."
                if dismissed else "Found in the new resume."
            ),
        })

    for skill in profile["skills"]:
        key = skill_key(skill)

        if key in new_keys or stored.get(key) == SOURCE_MANUAL:
            continue  # still supported, or added by hand: never removed

        skills.append({
            "skill": skill,
            "action": "remove",
            "recommended": True,
            "reason": "Not found in the new resume.",
        })

    return {"fields": fields, "skills": skills, "kept": kept}


def has_changes(changes):
    return bool(changes["fields"] or changes["skills"])


def apply_import(
    resume_text, extracted, accept_fields, accept_skills, expected_version=None,
):
    """
    Use the new resume text plus only the accepted changes. Changes are
    recomputed against the current profile, so anything edited since
    the upload is compared again (and a stale choice is ignored).
    Returns the names of the fields that changed.
    """
    changes = import_changes(extracted)
    profile, sources, skill_sources, _ = _stored_state()

    accept_fields = set(accept_fields or [])
    accepted = {
        (skill_key(item.get("skill")), item.get("action"))
        for item in accept_skills or []
    }

    update = {"resume_text": resume_text}
    applied = []

    for change in changes["fields"]:
        if change["field"] in accept_fields:
            update[change["field"]] = change["proposed"]
            sources[change["field"]] = SOURCE_RESUME
            applied.append(change["field"])

    skills = list(profile["skills"])
    new_skill_sources = dict(skill_sources)

    for change in changes["skills"]:
        key = skill_key(change["skill"])

        if (key, change["action"]) not in accepted:
            continue

        new_skill_sources = {
            name: source for name, source in new_skill_sources.items()
            if skill_key(name) != key
        }

        if change["action"] == "add":
            skills.append(change["skill"])
            new_skill_sources[change["skill"]] = SOURCE_RESUME
        else:
            skills = [s for s in skills if skill_key(s) != key]

        if "skills" not in applied:
            applied.append("skills")

    if "skills" in applied:
        update["skills"] = dedupe_skills(skills)
        update["skill_sources"] = new_skill_sources

        if sources.get("skills") is None and update["skills"]:
            sources["skills"] = SOURCE_RESUME

    now = now_utc()
    update["field_sources"] = {f: s for f, s in sources.items() if s}
    update["updated_at"] = now

    if any(field in AI_RELEVANT_FIELDS for field in applied):
        update["ai_profile_updated_at"] = now

    upsert_resume_profile(update, expected_version=expected_version)

    return applied
