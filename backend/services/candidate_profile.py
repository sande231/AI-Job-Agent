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
    upsert_resume_profile as _write_profile_row,
)
from models.resume_profile import ResumeProfile
from services.contact_extractor import extract_contact_info
from services.experience_extractor import extract_experience
from services.job_analysis import now_utc
from services.profile_extractor import extract_basic_profile
from services.project_extractor import extract_projects


def upsert_resume_profile(values, expected_version=None):
    """
    Every profile write goes through here: after it, local job matching
    forgets what it derived from the old profile (Phase 3E), so removed
    resume text or ignored evidence never stays in memory.
    """
    result = _write_profile_row(values, expected_version=expected_version)
    from services.job_matching import clear_caches

    clear_caches(candidate_only=True)
    return result
from services import profile_records as records
from services.skill_catalog import (
    canonical_skill,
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
    # Phase 2F
    "preferred_name", "city", "region", "country", "website_url",
    "experience_level",
)

LIST_FIELDS = (
    "skills", "experience", "projects", "certifications", "languages",
    "preferred_job_titles", "employment_types", "preferred_locations",
    "work_arrangements", "preferred_industries",
    # Phase 2F
    "preferred_technologies", "excluded_keywords", "career_areas",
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
    "preferred_name": "Preferred name",
    "city": "City",
    "region": "State or region",
    "country": "Country",
    "website_url": "Personal website",
    "experience_level": "Experience level",
    "preferred_technologies": "Preferred technologies",
    "excluded_keywords": "Excluded keywords",
    "career_areas": "Career areas",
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
    _carry_extras(profile, row)
    profile["resume_text"] = row.get("resume_text") or ""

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
    _carry_extras(profile, row)

    return profile


# Stored as they are (not cleaned like the text fields).
EXTRA_COLUMNS = (
    "education_entries", "experience_entries", "project_entries",
    "certification_entries", "skill_meta", "resume_filename",
    "resume_uploaded_at", "resume_file_size", "evidence_review",
    # Phase 3E: skills left out of local matching (names, no resume text).
    "matching_exclusions",
    # Phase 3F: flexible or strict use of four preferences.
    "preference_modes",
)


def _carry_extras(profile, row):
    for column in EXTRA_COLUMNS:
        profile[column] = row.get(column)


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


def completeness(profile):
    """Transparent and deterministic: see services/profile_records.py."""
    return records.completeness(profile)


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

    # Phase 2F: structured records (or the old lines shown as entries),
    # location parts, skill categories and resume details.
    result["records_saved"] = {}
    for kind, column in records.ENTRY_COLUMNS.items():
        entries, structured = records.entries_for(profile, kind)
        result[column] = entries
        result["records_saved"][kind] = structured
    result["location_parts"] = location_parts(profile)
    result["skill_categories"] = records.skill_categories(profile.get("skills"), profile.get("skill_meta"))
    result["language_details"] = ((profile.get("skill_meta") or {}).get("languages") or {})
    result["resume"] = resume_details(profile)
    # Phase 3E: skills the user left out of local job matching (kept in
    # the profile; can be brought back at any time).
    result["matching_exclusions"] = matching_exclusions(profile)
    # Phase 3F: flexible ("prefer") or strict ("only") preferences, with
    # the defaults filled in (an existing profile is never made strict).
    from services.job_matching import preference_modes
    result["preference_modes"] = preference_modes(profile)

    return result


def location_parts(profile):
    """City, region and country: saved parts, or the old line split up."""
    if any(profile.get(part) for part in ("city", "region", "country")):
        return {part: profile.get(part) for part in ("city", "region", "country")}
    return records.split_location(profile.get("location"))


def resume_details(profile):
    """What is known about the resume on file. The original file is never kept."""
    text = profile.get("resume_text") or ""
    return {
        "has_text": bool(text.strip()),
        "filename": profile.get("resume_filename"),
        "uploaded_at": profile.get("resume_uploaded_at"),
        "file_size": profile.get("resume_file_size"),
        "characters": len(text.strip()),
        "words": len(text.split()),
        "original_file_stored": False,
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


# ---------------------------------------------------------
# Editing
# ---------------------------------------------------------

_URL_FIELDS = {"linkedin_url", "github_url", "portfolio_url", "website_url"}


def _comparable(field, value):
    """
    A value as compared for "has it changed": case, spacing, a trailing
    slash or "https://www." and phone punctuation are not changes.
    """
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip().casefold()
    if field in _URL_FIELDS:
        text = re.sub(r"^(?:https?://)?(?:www\.)?", "", text).rstrip("/")
    elif field == "phone":
        text = ("+" if text.startswith("+") else "") + re.sub(r"\D", "", text)
    return text


def _same(field, old, new):
    if field == "skills":
        return [skill_key(s) for s in old or []] == [skill_key(s) for s in new or []]

    if field in LIST_FIELDS:
        return (old or []) == (new or [])

    return (old or None) == (new or None)


def _same_content(field, old, new):
    """
    For resume imports only: is the new resume's value the same content
    as the saved one? Case, spacing, URL and phone formatting and a
    "Projects:" heading are not differences. (Saving an edit still uses
    the exact comparison in _same.)
    """
    if field == "skills":
        return _same(field, old, new)

    if field in LIST_FIELDS:
        def items(values):
            values = values if isinstance(values, list) else [values] if values else []
            return [_comparable(field, records._HEADING.sub("", str(v))) for v in values if str(v or "").strip()]
        return items(old) == items(new)

    return _comparable(field, old) == _comparable(field, new)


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

    # The older sections write the old fields directly. Saved records are
    # kept where they still match a line, so nothing structured is lost.
    update.update(_records_after_legacy_edit(profile, changed, values))

    if "location" in changed:
        update.update({"city": None, "region": None, "country": None})

    now = now_utc()
    update["field_sources"] = {f: s for f, s in sources.items() if s}
    update["updated_at"] = now

    if any(field in AI_RELEVANT_FIELDS for field in changed):
        update["ai_profile_updated_at"] = now

    upsert_resume_profile(update, expected_version=expected_version)

    return changed


def _records_after_legacy_edit(profile, changed, values):
    update = {}

    for kind, column in records.ENTRY_COLUMNS.items():
        if profile.get(column) is None:
            continue  # never saved as records: shown from the old fields

        fields = ("education", "expected_graduation") if kind == "education" else (kind,)

        if not any(field in changed for field in fields):
            continue

        entries = records.clean_entries(kind, profile.get(column))

        if kind == "education":
            same = records.derived_fields("education", entries)["education"] == values.get("education")
            update[column] = entries if same and "expected_graduation" not in changed else None
            continue

        texts = {"experience": records.experience_text, "projects": records.project_text, "certifications": records.certification_text}[kind]
        kept = []

        for index, line in enumerate(values.get(kind) or []):
            match = next((entry for entry in entries if texts(entry) == line and entry not in kept), None)
            kept.append(match or records.new_legacy_entry(kind, line))

        update[column] = kept

    return update


# ---------------------------------------------------------
# Phase 2F sections
# ---------------------------------------------------------

V2_PLAIN_FIELDS = {
    "identity": ("name", "preferred_name", "headline", "email", "phone",
                 "linkedin_url", "github_url", "portfolio_url", "website_url"),
    "summary": ("career_goal",),
    "job_preferences": ("preferred_job_titles", "employment_types", "experience_level",
                        "preferred_locations", "work_arrangements", "preferred_industries",
                        "preferred_technologies", "excluded_keywords", "career_areas"),
}


def save_v2_section(section, body, expected_version=None):
    """
    Save one Phase 2F section (already validated: `body` is the model).
    Only values that really changed are written and marked "manual".
    Records sections also write the old fields derived from the records,
    in the same write. Returns the changed field names.
    """
    profile, sources, skill_sources, resume_text = _stored_state()
    update = {}
    changed = []

    def put(field, value):
        if not _same(field, profile.get(field), value):
            update[field] = value
            changed.append(field)
            if field in PROFILE_FIELDS:
                sources[field] = SOURCE_MANUAL

    if section in V2_PLAIN_FIELDS:
        values = body.model_dump()
        for field in V2_PLAIN_FIELDS[section]:
            put(field, values.get(field))

    # Phase 3F: only changed when the request names the modes (an older
    # page that does not send them changes nothing).
    if section == "job_preferences" and getattr(body, "preference_modes", None) is not None:
        from services.job_matching import preference_modes
        modes = body.preference_modes.model_dump()
        if preference_modes(profile) != modes:
            update["preference_modes"] = modes
            changed.append("preference_modes")

    if section == "identity":
        values = body.model_dump()
        before = location_parts(profile)
        after = {part: values.get(part) for part in ("city", "region", "country")}
        if before != after:
            # The single location line other features use follows the parts.
            for part, value in after.items():
                update[part] = value
                sources[part] = SOURCE_MANUAL
            put("location", records.compose_location(after["city"], after["region"], after["country"]))
            changed.extend(part for part in after if part not in changed)

    if section in records.ENTRY_COLUMNS:
        column = records.ENTRY_COLUMNS[section]
        entries = body.records()
        current, structured = records.entries_for(profile, section)
        if not structured or entries != current:
            update[column] = entries
            changed.append(column)
            for field, value in records.derived_fields(section, entries).items():
                put(field, value)

    if section == "skillset":
        put("skills", body.skills)
        put("languages", body.languages)
        meta = body.meta()
        if meta != (profile.get("skill_meta") or {"skills": {}, "languages": {}}):
            update["skill_meta"] = meta
            changed.append("skill_meta")
        if "skills" in update:
            update["skill_sources"] = _skill_sources_after_edit(
                profile["skills"], body.skills, skill_sources, resume_text,
            )

    if not update:
        return []

    now = now_utc()
    update["field_sources"] = {f: s for f, s in sources.items() if s}
    update["updated_at"] = now

    if any(field in AI_RELEVANT_FIELDS for field in changed):
        update["ai_profile_updated_at"] = now

    upsert_resume_profile(update, expected_version=expected_version)

    return changed


def remove_resume(expected_version):
    """
    Remove the saved resume text (and its file details). The profile
    fields stay exactly as they are. Saved analyses are flagged as
    possibly outdated, because the AI is given the resume text.
    """
    from database.database import clear_resolved_import_texts

    now = now_utc()
    upsert_resume_profile({
        "resume_text": "",
        "resume_filename": None,
        "resume_uploaded_at": None,
        "resume_file_size": None,
        # Review choices belong to the removed text (Phase 3D).
        "evidence_review": {},
        "updated_at": now,
        "ai_profile_updated_at": now,
    }, expected_version=expected_version)
    clear_resolved_import_texts()


# ---------------------------------------------------------
# Resume upload and re-upload review
# ---------------------------------------------------------

def extract_profile_from_resume(resume_text):
    """
    Only the fields a resume can provide, cleaned. Nothing guessed.

    Phase 3D: records come from the resume reading (one line per record,
    in the resume's own words) plus "records", the same records in the
    profile's structured form for the import review. Skills mentioned only
    as an interest, a plan, something being learned, a negation or a
    team's tool are not proposed. The old keyword-line readers are used
    only when the reading finds no records at all.
    """
    from services.candidate_evidence import profile_skills_from_resume, resume_records
    from services.resume_understanding import understand_resume

    basic = extract_basic_profile(resume_text)
    understanding = understand_resume(resume_text)
    structured = resume_records(understanding)

    education = structured["education"][0]["line"] if structured["education"] else basic["education"]
    experience = [item["line"] for item in structured["experience"]] or extract_experience(resume_text)
    projects = [item["line"] for item in structured["projects"]] or extract_projects(resume_text)

    extracted = normalize_profile({
        "name": basic["name"],
        "education": education,
        "skills": profile_skills_from_resume(resume_text, understanding) if resume_text.strip() else detect_skills(resume_text),
        "experience": experience,
        "projects": projects,
        **extract_contact_info(resume_text),
    })

    result = {field: extracted[field] for field in EXTRACTED_FIELDS}
    result["records"] = {
        kind: [{"line": item["line"], "entry": item["entry"], "details": item["details"]} for item in items]
        for kind, items in structured.items()
    }
    return result


def _file_details(file_info, now):
    file_info = file_info or {}
    return {
        "resume_filename": file_info.get("filename"),
        "resume_file_size": file_info.get("size"),
        "resume_uploaded_at": now,
    }


_SAME_RECORD_FIELDS = {
    "experience": ("title", "organization", "start", "end", "current"),
    "projects": ("name",),
    "education": ("degree", "field_of_study", "school", "end"),
    "certifications": ("name",),
}


def same_record(kind, new, entry):
    """
    True when two structured records name the same thing on every key
    field (title, organization and dates; project or certification name;
    degree, field, school and end): the line was already added.
    """
    if new.get("legacy_text") or entry.get("legacy_text"):
        return False
    fields = _SAME_RECORD_FIELDS[kind]
    def norm(value):
        return re.sub(r"\W+", " ", str(value or "")).strip().lower()
    if not norm(new.get(fields[0])):
        return False
    return all(norm(new.get(field)) == norm(entry.get(field)) for field in fields)


def save_first_resume(resume_text, extracted, file_info=None):
    """No profile yet: save the extracted values directly."""
    now = now_utc()

    values = {field: extracted.get(field) for field in EXTRACTED_FIELDS}
    values["resume_text"] = resume_text
    values.update(_file_details(file_info, now))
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

    # Phase 3D: every degree and every earned certification the resume
    # names is kept as its own record (the old single education line kept
    # only the first). Experience and projects stay as the resume's lines.
    structured = extracted.get("records") or {}
    for kind in ("education", "certifications"):
        found = structured.get(kind) or []
        if kind == "education" and len(found) < 2:
            continue
        if found:
            entries = [_import_entry(kind, item["line"], extracted) for item in found]
            values[records.ENTRY_COLUMNS[kind]] = entries
            values.update(records.derived_fields(kind, entries))
            values["field_sources"][kind] = SOURCE_RESUME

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
    unchanged = []

    for field in EXTRACTED_FIELDS:
        if field == "skills":
            continue

        current = profile.get(field)
        proposed = extracted.get(field)

        if _is_missing(proposed):
            if not _is_missing(current):
                kept.append(field)
            continue

        if _same_content(field, current, proposed):
            # Same content: not a change, even if the saved value was
            # typed by hand (that is only where it came from).
            unchanged.append(field)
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
    current_aliases = {records.skill_alias_key(s): s for s in profile["skills"]}
    new_skills = extracted.get("skills") or []
    new_keys = {skill_key(s) for s in new_skills}
    new_aliases = {records.skill_alias_key(s) for s in new_skills}

    skills = []

    for skill in new_skills:
        if skill_key(skill) in current_keys:
            continue

        dismissed = stored.get(skill_key(skill)) == SKILL_DISMISSED
        # "React.js" when "React" is saved: probably the same skill, so it
        # is shown but not pre-selected.
        similar_to = current_aliases.get(records.skill_alias_key(skill))

        skills.append({
            "skill": skill,
            "action": "add",
            "recommended": not dismissed and similar_to is None,
            "duplicate_of": similar_to,
            "reason": (
                "You removed this skill earlier."
                if dismissed
                else f"Looks like {similar_to}, which is already in your profile."
                if similar_to
                else "Found in the new resume."
            ),
        })

    for skill in profile["skills"]:
        key = skill_key(skill)

        if key in new_keys or records.skill_alias_key(skill) in new_aliases or stored.get(key) == SOURCE_MANUAL:
            continue  # still supported (also as "React.js"), or added by hand: never removed

        skills.append({
            "skill": skill,
            "action": "remove",
            "recommended": True,
            "reason": "Not found in the new resume.",
        })

    # Records (education, experience, projects): new ones can be added one
    # by one; current records are never removed or changed by an import.
    # Phase 3D: when the upload carries structured records, every record
    # is offered (not only the first education line), with its details.
    items = {}
    structured = extracted.get("records") or {}
    for kind in ("education", "experience", "projects", "certifications"):
        found = structured.get(kind)
        if found is not None:
            lines = [item["line"] for item in found]
        elif kind == "certifications":
            continue
        else:
            lines = extracted.get(kind)
            if isinstance(lines, str):
                lines = [lines]
        entries, _ = records.entries_for(profile, kind)
        items[kind] = records.import_items(kind, lines or [], entries)
        if found is not None:
            by_line = {}
            for item in found:
                by_line.setdefault(item["line"], item)
            for item in items[kind]:
                source = by_line.get(item["text"])
                if source:
                    item["details"] = source["details"]
                    # The same record saved earlier as a structured entry
                    # (from this resume line, e.g. "Add to profile") is not new.
                    if item["match"] != "exact":
                        same = next((e for e in entries if same_record(kind, source["entry"], e)), None)
                        if same is not None:
                            item["match"] = "exact"
                            item["recommended"] = False
                            item["existing"] = {"id": same.get("id"), "title": records.record_title(kind, same),
                                                "text": item["existing"]["text"] if item.get("existing") else item["text"]}
                            item["duplicate_of"] = item["existing"]["text"]

    return {"fields": fields, "skills": skills, "kept": kept, "unchanged": unchanged, "items": items}


def content_change_count(changes):
    """
    How many real content differences need a decision. Records already in
    the profile ("exact") and fields with the same content do not count;
    whole-list record fields are reviewed record by record instead.
    """
    items = changes.get("items") or {}
    field_changes = [change for change in changes["fields"] if change["field"] not in items]
    records_to_review = [
        item for group in items.values() for item in group if item.get("match") != "exact"
    ]
    return len(field_changes) + len(changes["skills"]) + len(records_to_review)


def has_changes(changes):
    return content_change_count(changes) > 0


def apply_import(
    resume_text, extracted, accept_fields, accept_skills, expected_version=None,
    accept_items=None, edited_fields=None, file_info=None,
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

    now = now_utc()
    update = {"resume_text": resume_text, **_file_details(file_info, now)}
    applied = []
    edits = {item["field"]: item["value"] for item in edited_fields or []}

    for change in changes["fields"]:
        field = change["field"]

        if field in edits:
            # "Edit manually": the user's own value (already validated).
            update[field] = edits[field]
            sources[field] = SOURCE_MANUAL
            applied.append(field)
        elif field in accept_fields:
            if field in records.ENTRY_COLUMNS and profile.get(records.ENTRY_COLUMNS[field]) is not None:
                # Saved records: replace only those that are still the
                # resume's own lines; records the user wrote are kept.
                entries = records.clean_entries(field, profile[records.ENTRY_COLUMNS[field]])
                own = [entry for entry in entries if not entry.get("legacy_text") or _entry_has_details(field, entry)]
                lines = change["proposed"] if isinstance(change["proposed"], list) else [change["proposed"]]
                new_entries = own + [records.new_legacy_entry(field, line) for line in lines if line]
                update[records.ENTRY_COLUMNS[field]] = new_entries
                update.update(records.derived_fields(field, new_entries))
            else:
                update[field] = change["proposed"]
            sources[field] = SOURCE_RESUME
            applied.append(field)

    # Records chosen one by one are added after the current ones.
    chosen = {(item["field"], item["key"]) for item in accept_items or []}
    for kind, items in (changes.get("items") or {}).items():
        # A record already in the profile word for word is never added
        # twice; a possible duplicate is added only when the user chose it.
        picked = [item for item in items if (kind, item["key"]) in chosen and item.get("match") != "exact"]
        if not picked:
            continue
        column = records.ENTRY_COLUMNS[kind]
        if column in update:
            entries = update[column]
        else:
            entries, _ = records.entries_for(profile, kind)
        entries = list(entries) + [_import_entry(kind, item["text"], extracted) for item in picked]
        update[column] = entries
        update.update(records.derived_fields(kind, entries))
        sources[kind] = sources.get(kind) or SOURCE_RESUME
        if kind not in applied:
            applied.append(kind)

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

    update["field_sources"] = {f: s for f, s in sources.items() if s}
    update["updated_at"] = now

    if any(field in AI_RELEVANT_FIELDS for field in applied):
        update["ai_profile_updated_at"] = now

    upsert_resume_profile(update, expected_version=expected_version)

    return applied


def _import_entry(kind, line, extracted):
    """The structured record for an accepted line when the upload has one, else the line as written."""
    for item in (extracted.get("records") or {}).get(kind) or []:
        if item["line"] == line:
            from models.profile_records import new_entry_id

            prefix = {"education": "edu", "experience": "exp", "projects": "prj", "certifications": "cert"}[kind]
            return {**item["entry"], "id": new_entry_id(prefix)}
    return records.new_legacy_entry(kind, line)


def _entry_has_details(kind, entry):
    keys = {
        "education": ("school", "degree", "field_of_study"),
        "experience": ("title", "organization"),
        "projects": ("name",),
    }[kind]
    return any(entry.get(key) for key in keys)


# ---------------------------------------------------------
# Resume understanding (Phase 3D): review choices and "Add to profile"
# ---------------------------------------------------------

def is_plain_resume_line(kind, entry):
    """A record that is only a line kept from a resume (no details entered)."""
    return bool(entry.get("legacy_text")) and not _entry_has_details(kind, entry)


class EvidenceItemNotFound(Exception):
    """The item is not in the current resume reading."""


class EvidenceRecordAlreadyInProfile(Exception):
    """The record is already in the profile word for word."""


def review_evidence_item(item_id, decision, expected_version):
    """Store one confirm/ignore choice (an item id, never resume text)."""
    from services.candidate_evidence import review_after

    row = get_resume_profile_from_db()
    review = review_after((row or {}).get("evidence_review") or {}, item_id, decision, now_utc())
    upsert_resume_profile({"evidence_review": review, "updated_at": now_utc()}, expected_version=expected_version)


def add_evidence_record(item_id, expected_version):
    """
    Add one record found in the saved resume to the profile, as its own
    structured record. Existing records are never changed or merged; a
    record already in the profile word for word is refused. Returns the
    kind ("education", "experience", "projects", "certifications").
    """
    from services.candidate_evidence import resume_records
    from services.resume_understanding import understand_resume

    profile, sources, _, resume_text = _stored_state()
    found = None
    for kind, items in resume_records(understand_resume(resume_text)).items():
        for item in items:
            if item["source_id"] == item_id:
                found = (kind, item)
    if found is None:
        raise EvidenceItemNotFound(item_id)
    kind, item = found
    if ((get_resume_profile_from_db() or {}).get("evidence_review") or {}).get(item_id, {}).get("added"):
        raise EvidenceRecordAlreadyInProfile(item_id)  # added before (undo the choice to add it again)

    entries, _ = records.entries_for(profile, kind)
    entries = list(entries)
    new_entry = _import_entry(kind, item["line"], {"records": {kind: [item]}})
    exact = [i for i, entry in enumerate(entries) if records.match_record(kind, item["line"], entry) == "exact"]
    if exact:
        current = entries[exact[0]]
        # The same line saved from the resume with no details yet: its
        # details are filled in, in the same place. A record the user
        # wrote or edited is never replaced.
        if not is_plain_resume_line(kind, current) or sources.get(kind) == SOURCE_MANUAL:
            raise EvidenceRecordAlreadyInProfile(item_id)
        entries[exact[0]] = {**new_entry, "id": current.get("id") or new_entry["id"]}
    else:
        from models.profile_records import LIMITS

        if len(entries) >= LIMITS[kind]:
            raise EvidenceRecordAlreadyInProfile(item_id)
        entries.append(new_entry)
    row = get_resume_profile_from_db() or {}
    review = dict(row.get("evidence_review") or {})
    review[item_id] = {"decision": "confirmed", "at": now_utc(), "added": True}
    sources[kind] = sources.get(kind) or SOURCE_RESUME
    now = now_utc()
    update = {
        records.ENTRY_COLUMNS[kind]: entries,
        **records.derived_fields(kind, entries),
        "field_sources": {f: v for f, v in sources.items() if v},
        "evidence_review": review,
        "updated_at": now,
        "ai_profile_updated_at": now,
    }
    upsert_resume_profile(update, expected_version=expected_version)
    return kind


# ---------------------------------------------------------
# Skills left out of local job matching (Phase 3E)
# ---------------------------------------------------------

MAX_MATCHING_EXCLUSIONS = 200


class TooManyMatchingExclusions(Exception):
    """The list of excluded skills is full."""


def matching_exclusions(profile):
    return [s for s in ((profile or {}).get("matching_exclusions") or []) if isinstance(s, str) and s.strip()]


def set_matching_exclusion(skill, action, expected_version):
    """
    Leave one skill out of local job matching ("exclude"), or bring it
    back ("restore"). The skill itself, its evidence and the resume are
    never changed: only this list is. Returns the new list.
    """
    name = canonical_skill(skill)
    key = skill_key(name)
    current = matching_exclusions(get_resume_profile_from_db())
    kept = [s for s in current if skill_key(canonical_skill(s)) != key]
    if action == "exclude":
        if len(kept) >= MAX_MATCHING_EXCLUSIONS:
            raise TooManyMatchingExclusions(name)
        kept.append(name)
    upsert_resume_profile({"matching_exclusions": kept, "updated_at": now_utc()}, expected_version=expected_version)
    return kept
