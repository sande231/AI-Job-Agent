"""
Structured profile records (Phase 2F) and how they stay compatible.

Older profiles keep education as one line of text plus an expected
graduation month, and experience, projects and certifications as lists
of lines. Every other feature (AI matching, cover letters, interview
preparation, application forms) still reads those fields. So:

- The structured records are the source of truth once the user saves a
  record section. Until then (column NULL) the records are *shown* as
  entries built from the old lines (`legacy_text`), and nothing is
  written by reading.
- On every save the old fields are derived from the records in the same
  write, so every feature keeps working and sees the new details. An
  entry that still only has its `legacy_text` derives exactly that text,
  so saving without edits changes nothing the AI sees.
- Links, credential ids and locations of records are never put in the
  derived text (it may be sent to the AI without contact details).

Also here: the location parts (city, region, country), the default
skill categories and the transparent profile completeness.
"""

import re
from datetime import date

from services.skill_catalog import skill_key


# ---------------------------------------------------------------- labels

EDUCATION_STATUS_LABELS = {
    "in_progress": "in progress",
    "completed": "completed",
    "not_completed": "not completed",
}

EXPERIENCE_TYPE_LABELS = {
    "full_time": "Full-time",
    "part_time": "Part-time",
    "internship": "Internship",
    "research": "Research",
    "teaching_assistant": "Teaching assistant",
    "volunteer": "Volunteer",
    "freelance": "Freelance",
    "other": "Other",
}

PROJECT_CATEGORY_LABELS = {
    "academic": "Academic",
    "personal": "Personal",
    "hackathon": "Hackathon",
    "research": "Research",
    "open_source": "Open source",
    "work": "Work",
    "volunteer": "Volunteer",
    "other": "Other",
}

# Default categories for the skills the app knows. Anything else is
# "other" until the user chooses.
_DEFAULT_CATEGORIES = {
    "programming_languages": (
        "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust",
        "Kotlin", "Swift", "Ruby", "PHP", "R", "MATLAB", "Scala", "SQL", "Bash", "HTML", "CSS",
    ),
    "frameworks": (
        "React", "Next.js", "Vue.js", "Angular", "Vite", "Tailwind CSS", "Redux", "Node.js",
        "Express.js", "FastAPI", "Flask", "Django", "Spring Boot", "REST API", "GraphQL",
        "TensorFlow", "PyTorch", "Keras", "Scikit-learn", "Pandas", "NumPy", "Matplotlib",
        "LangChain",
    ),
    "databases": ("MySQL", "PostgreSQL", "SQLite", "MongoDB", "Redis", "Firebase"),
    "cloud_devops": (
        "AWS", "Google Cloud", "Azure", "Docker", "Kubernetes", "Terraform", "CI/CD",
        "GitHub Actions", "Linux", "Vertex AI",
    ),
    "data_ml": (
        "Machine Learning", "Deep Learning", "Generative AI", "AI Agents", "LLMs", "RAG",
        "Prompt Engineering", "NLP", "Computer Vision", "OpenAI API", "Hugging Face", "Gemini",
        "Google ADK", "Data Analysis", "Spark",
    ),
    "tools": (
        "Git", "GitHub", "Jira", "Figma", "Postman", "Unit Testing", "Pytest", "Jest",
        "Jupyter", "Tableau", "Power BI", "Excel",
    ),
    "soft_skills": ("Agile",),
}
_CATEGORY_BY_KEY = {
    skill_key(name): category
    for category, names in _DEFAULT_CATEGORIES.items()
    for name in names
}


def default_skill_category(name):
    return _CATEGORY_BY_KEY.get(skill_key(name), "other")


def skill_categories(skills, meta):
    """[{name, category, note, chosen}] - chosen: the user picked it."""
    stored = {skill_key(name): value for name, value in ((meta or {}).get("skills") or {}).items()}
    result = []

    for name in skills or []:
        saved = stored.get(skill_key(name)) or {}
        result.append({
            "name": name,
            "category": saved.get("category") or default_skill_category(name),
            "note": saved.get("note"),
            "chosen": bool(saved.get("category")),
        })

    return result


# ---------------------------------------------------------------- months

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def month_text(value):
    match = re.match(r"^(\d{4})-(\d{2})$", value or "")
    if not match:
        return ""
    return f"{_MONTHS[int(match.group(2)) - 1]} {match.group(1)}"


def _period(start, end, current=False, open_word="present"):
    first = month_text(start)
    last = open_word if current else month_text(end)
    if first and last:
        return f"{first} - {last}"
    return first or last


def _join(parts, separator=", "):
    parts = [part for part in parts if part]
    if separator.strip() == ".":
        # Sentences: no doubled full stops ("projects.. Skills").
        parts = [part.rstrip().rstrip(".") if index < len(parts) - 1 else part for index, part in enumerate(parts)]
    return separator.join(part for part in parts if part)


# ---------------------------------------------------------------- legacy

def legacy_education_entries(education, expected_graduation):
    if not education:
        return []
    entry = {
        "id": "legacy-edu-0",
        "legacy_text": education,
        "end": expected_graduation,
        # "Expected graduation" means the studies are still going on.
        "status": "in_progress" if expected_graduation else None,
    }
    return [_blank_education(entry)]


def legacy_list_entries(kind, lines):
    blank = {"experience": _blank_experience, "projects": _blank_project, "certifications": _blank_certification}[kind]
    prefix = {"experience": "exp", "projects": "prj", "certifications": "cert"}[kind]
    entries = []
    for index, line in enumerate(lines or []):
        if kind == "certifications":
            entries.append(blank({"id": f"legacy-{prefix}-{index}", "name": line}))
        else:
            entries.append(blank({"id": f"legacy-{prefix}-{index}", "legacy_text": line}))
    return entries


def _blank_education(entry):
    return {
        "id": None, "legacy_text": None, "school": None, "degree": None, "field_of_study": None,
        "minor": None, "location": None, "start": None, "end": None, "status": None, "grade": None,
        "grade_scale": None, "coursework": [], "honors": [], "description": None, **entry,
    }


def _blank_experience(entry):
    return {
        "id": None, "legacy_text": None, "organization": None, "title": None, "employment_type": None,
        "location": None, "work_setting": None, "start": None, "end": None, "current": False,
        "summary": None, "achievements": [], "skills": [], **entry,
    }


def _blank_project(entry):
    return {
        "id": None, "legacy_text": None, "name": None, "description": None, "category": None,
        "team": None, "role": None, "technologies": [], "start": None, "end": None, "repo_url": None,
        "demo_url": None, "achievements": [], "featured": False, **entry,
    }


def _blank_certification(entry):
    return {
        "id": None, "legacy_text": None, "kind": "certification", "name": None, "issuer": None,
        "issued": None, "expires": None, "credential_url": None, "credential_id": None, **entry,
    }


BLANKS = {
    "education": _blank_education,
    "experience": _blank_experience,
    "projects": _blank_project,
    "certifications": _blank_certification,
}


def clean_entries(kind, stored):
    """Stored JSON entries with every key present (damaged items dropped)."""
    blank = BLANKS[kind]
    return [blank(item) for item in stored or [] if isinstance(item, dict)]


def entries_for(profile, kind):
    """
    (entries, structured): the saved records, or - for a profile saved
    before records existed - entries built from its old lines.
    """
    stored = profile.get(f"{ENTRY_COLUMNS[kind]}")

    if stored is not None:
        return clean_entries(kind, stored), True

    if kind == "education":
        return legacy_education_entries(profile.get("education"), profile.get("expected_graduation")), False

    return legacy_list_entries(kind, profile.get(kind)), False


ENTRY_COLUMNS = {
    "education": "education_entries",
    "experience": "experience_entries",
    "projects": "project_entries",
    "certifications": "certification_entries",
}


# ---------------------------------------------------------------- derived text

def education_text(entry):
    """One line about a qualification - never says completed unless it is."""
    if entry.get("legacy_text") and not (entry.get("school") or entry.get("degree") or entry.get("field_of_study")):
        return entry["legacy_text"]

    subject = _join([entry.get("degree"), entry.get("field_of_study") and f"in {entry['field_of_study']}"], " ")
    if entry.get("minor"):
        subject = _join([subject, f"minor in {entry['minor']}"])
    status = entry.get("status")
    when = ""
    if status == "in_progress":
        when = f"in progress, expected {month_text(entry.get('end'))}" if entry.get("end") else "in progress"
    elif status == "completed":
        when = f"completed {month_text(entry.get('end'))}" if entry.get("end") else "completed"
    elif status == "not_completed":
        when = "not completed"
    grade = ""
    if entry.get("grade"):
        grade = f"grade {entry['grade']}" + (f" of {entry['grade_scale']}" if entry.get("grade_scale") else "")
    head = _join([subject, entry.get("school")], " - " if subject and entry.get("school") else "")
    details = _join([when, grade])
    text = f"{head} ({details})" if details else head
    extras = []
    if entry.get("coursework"):
        extras.append("Coursework: " + ", ".join(entry["coursework"]))
    if entry.get("honors"):
        extras.append("Honors: " + ", ".join(entry["honors"]))
    if entry.get("description"):
        extras.append(entry["description"])
    return _join([text, *extras], ". ")


def experience_text(entry):
    if entry.get("legacy_text") and not (entry.get("title") or entry.get("organization")):
        return entry["legacy_text"]
    head = _join([entry.get("title"), entry.get("organization")], " at " if entry.get("title") and entry.get("organization") else "")
    kind = EXPERIENCE_TYPE_LABELS.get(entry.get("employment_type"), "")
    period = _period(entry.get("start"), entry.get("end"), entry.get("current"))
    details = _join([kind, period])
    text = f"{head} ({details})" if details else head
    extras = []
    if entry.get("summary"):
        extras.append(entry["summary"])
    if entry.get("achievements"):
        extras.append("Achievements: " + "; ".join(entry["achievements"]))
    if entry.get("skills"):
        extras.append("Skills used: " + ", ".join(entry["skills"]))
    if entry.get("legacy_text"):
        extras.append(entry["legacy_text"])
    return _join([text, *extras], ". ")


def project_text(entry):
    if entry.get("legacy_text") and not entry.get("name"):
        return entry["legacy_text"]
    team = {"individual": "individual project", "team": "team project"}.get(entry.get("team"), "")
    category = PROJECT_CATEGORY_LABELS.get(entry.get("category"), "")
    details = _join([category and f"{category.lower()} project" if not team else category, team, _period(entry.get("start"), entry.get("end"))])
    text = f"{entry.get('name') or ''} ({details})" if details else (entry.get("name") or "")
    extras = []
    if entry.get("description"):
        extras.append(entry["description"])
    if entry.get("role"):
        extras.append("My part: " + entry["role"])
    if entry.get("technologies"):
        extras.append("Technologies: " + ", ".join(entry["technologies"]))
    if entry.get("achievements"):
        extras.append("Results: " + "; ".join(entry["achievements"]))
    if entry.get("legacy_text"):
        extras.append(entry["legacy_text"])
    # Repository and demo links are left out on purpose.
    return _join([text, *extras], ". ")


def certification_text(entry):
    name = entry.get("name") or entry.get("legacy_text") or ""
    if not (entry.get("issuer") or entry.get("issued") or entry.get("kind") == "award"):
        return name
    prefix = "Award: " if entry.get("kind") == "award" else ""
    details = _join([entry.get("issuer"), month_text(entry.get("issued"))])
    # The credential id and link are left out on purpose.
    return f"{prefix}{name}" + (f" ({details})" if details else "")


def derived_fields(kind, entries):
    """The old fields, computed from the records."""
    if kind == "education":
        lines = [education_text(entry) for entry in entries]
        expected = next((entry.get("end") for entry in entries if entry.get("status") == "in_progress" and entry.get("end")), None)
        if expected is None and len(entries) == 1 and entries[0].get("legacy_text") and entries[0].get("end"):
            expected = entries[0]["end"]
        return {"education": "; ".join(line for line in lines if line) or None, "expected_graduation": expected}
    if kind == "experience":
        return {"experience": [line for line in map(experience_text, entries) if line]}
    if kind == "projects":
        return {"projects": [line for line in map(project_text, entries) if line]}
    return {"certifications": [line for line in map(certification_text, entries) if line]}


# ---------------------------------------------------------------- location

def split_location(location):
    """
    "Baltimore, MD" -> city, region. Used only to show an older single
    location line in the separate boxes; the stored line is kept exactly
    unless the user changes the parts.
    """
    if not location:
        return {"city": None, "region": None, "country": None}
    parts = [part.strip() for part in location.split(",") if part.strip()]
    if len(parts) == 2:
        return {"city": parts[0], "region": parts[1], "country": None}
    if len(parts) == 3:
        return {"city": parts[0], "region": parts[1], "country": parts[2]}
    return {"city": location.strip(), "region": None, "country": None}


def compose_location(city, region, country):
    return _join([city, region, country]) or None


# ---------------------------------------------------------------- completeness

# Every item counts the same. Optional items are shown but never counted,
# so nobody is marked down for not having them (a student without paid
# work, a profile without a LinkedIn page). This is about how complete
# the profile is - not a match score, ATS score or hiring prediction.
COMPLETENESS_ITEMS = (
    ("name", "Full name", "personal", "Used on applications."),
    ("email", "Email", "personal", "Used on applications."),
    ("phone", "Phone", "personal", "Most application forms ask for it."),
    ("location", "Location", "personal", "City, state or country - used on applications."),
    ("headline", "Professional headline", "personal", "A one-line description of you."),
    ("career_goal", "Professional summary", "summary", "A few sentences used for matching and drafts."),
    ("education", "Education", "education", "At least one school or qualification (in progress counts)."),
    ("skills", "At least 3 skills", "skills", "Used for job matching."),
    ("experience_or_projects", "Experience or projects", "experience", "Either counts - projects are enough for students."),
    ("preferred_job_titles", "Target job titles", "preferences", "Used to search for jobs."),
    ("resume", "An uploaded resume", "resume", "Its text is used for matching and drafts."),
)

OPTIONAL_ITEMS = (
    ("linkedin_url", "LinkedIn", "personal"),
    ("github_url", "GitHub", "personal"),
    ("portfolio_url", "Portfolio or website", "personal"),
    ("certifications", "Certifications and achievements", "certifications"),
    ("languages", "Spoken languages", "skills"),
    ("employment_types", "Internship or full-time", "preferences"),
    ("work_arrangements", "Remote, hybrid or on-site", "preferences"),
)


def _filled(value):
    if isinstance(value, str):
        return bool(value.strip())
    return bool(value)


def completeness(profile):
    def done(key):
        if key == "skills":
            return len(profile.get("skills") or []) >= 3
        if key == "experience_or_projects":
            return bool(profile.get("experience") or profile.get("projects"))
        if key == "resume":
            return bool((profile.get("resume_text") or "").strip())
        if key == "portfolio_url":
            return _filled(profile.get("portfolio_url")) or _filled(profile.get("website_url"))
        return _filled(profile.get(key))

    items = [
        {"key": key, "label": label, "section": section, "why": why, "done": done(key), "optional": False}
        for key, label, section, why in COMPLETENESS_ITEMS
    ]
    optional = [
        {"key": key, "label": label, "section": section, "done": done(key), "optional": True}
        for key, label, section in OPTIONAL_ITEMS
    ]
    completed = sum(1 for item in items if item["done"])
    total = len(items)

    return {
        "percent": round(100 * completed / total),
        "completed": completed,
        "total": total,
        "missing": [item["label"] for item in items if not item["done"]],
        "items": items,
        "optional": optional,
        "explanation": (
            "Every item counts the same; optional items are not counted. "
            "This shows how complete your profile is. It is not a match score, "
            "an ATS score or a prediction of being hired."
        ),
    }


# ---------------------------------------------------------------- import

def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def similar(a, b):
    """Same record written slightly differently (case, punctuation, word order)."""
    left, right = set(_norm(a).split()), set(_norm(b).split())
    if not left or not right:
        return False
    if _norm(a) == _norm(b):
        return True
    overlap = len(left & right) / min(len(left), len(right))
    return overlap >= 0.8


_HEADING = re.compile(r"^(education|work experience|experience|projects?)\s*:\s*", re.IGNORECASE)


# Small words that say nothing about which record it is.
_STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "for", "in", "on", "at", "to", "with", "by", "from",
    "using", "my", "our", "as", "into", "via", "based", "that", "this", "it", "its",
}


def _tokens(text):
    """Meaningful words, singular ("summaries" -> "summary")."""
    words = set()
    for word in _norm(text).split():
        if word in _STOP_WORDS or len(word) < 2:
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.add(word)
    return words


_ENTRY_TEXT = {
    "education": lambda entry: education_text(entry),
    "experience": lambda entry: experience_text(entry),
    "projects": lambda entry: project_text(entry),
    "certifications": lambda entry: certification_text(entry),
}


def record_title(kind, entry):
    """What a record is called: project name, job title and employer..."""
    if entry.get("legacy_text"):
        return _HEADING.sub("", entry["legacy_text"]).strip()
    parts = {
        "projects": ("name",),
        "experience": ("title", "organization"),
        "education": ("degree", "field_of_study", "school"),
        "certifications": ("name", "issuer"),
    }[kind]
    return " ".join(str(entry.get(part) or "") for part in parts).strip()


def match_record(kind, line, entry):
    """
    "exact" - the same record (same words after case, punctuation and
    spacing), "possible" - probably the same record written differently
    (conservative: the record's whole title appears in the line, or most
    words are shared), or None.
    """
    # Older saved lines may still start with "Experience:" / "Projects:".
    full = _HEADING.sub("", _ENTRY_TEXT[kind](entry) or "")
    title = record_title(kind, entry)
    line_norm = _norm(line)
    if line_norm and line_norm in {_norm(full), _norm(title)}:
        return "exact"

    line_words, title_words, full_words = _tokens(line), _tokens(title), _tokens(full)
    if not line_words:
        return None
    # "Survey Reporting Tool" vs "Reporting tool in Python for weekly
    # survey summaries": every word of the title is in the line.
    if len(title_words) >= 2 and title_words <= line_words:
        return "possible"
    if similar(full, line) or similar(title, line):
        return "possible"
    if full_words and len(full_words & line_words) / len(full_words | line_words) >= 0.5:
        return "possible"
    return None


def import_items(kind, extracted_lines, entries):
    """
    Records found in a new resume, compared with the current ones. Each
    item: {key, text, match ("exact" / "possible" / None), duplicate_of
    (the matching record's text), existing ({id, title, text} of that
    record, for a side-by-side view), recommended}. Only records with no
    match are pre-selected; nothing is ever removed or merged.
    """
    items = []
    seen = set()
    for index, raw in enumerate(extracted_lines or []):
        # The resume reader keeps the heading it found ("Projects: ...").
        line = _HEADING.sub("", raw or "").strip()
        if not line or _norm(line) in seen:
            continue
        seen.add(_norm(line))
        found, level = None, None
        for entry in entries:
            result = match_record(kind, line, entry)
            if result == "exact":
                found, level = entry, result
                break
            if result == "possible" and found is None:
                found, level = entry, result
        existing = None
        if found is not None:
            existing = {"id": found.get("id"), "title": record_title(kind, found), "text": _HEADING.sub("", _ENTRY_TEXT[kind](found) or "").strip()}
        items.append({
            "key": f"{kind}-{index}",
            "text": line,
            "match": level,
            "duplicate_of": existing["text"] if existing else None,
            "existing": existing,
            "recommended": level is None,
        })
    return items


# Common short or alternative names for the same skill (conservative).
_SKILL_ALIASES = {
    "js": "javascript", "ecmascript": "javascript", "ts": "typescript", "py": "python",
    "postgres": "postgresql", "psql": "postgresql", "k8s": "kubernetes", "golang": "go",
    "reactjs": "react", "nodejs": "node", "node": "node", "vuejs": "vue", "nextjs": "next",
    "expressjs": "express", "mssql": "sql server", "ms sql": "sql server", "gcp": "google cloud",
    "amazon web services": "aws", "ml": "machine learning", "tf": "tensorflow", "sklearn": "scikit-learn",
}


def skill_alias_key(skill):
    """The same key for "React", "React.js" and "ReactJS"; "JS" and "JavaScript"."""
    text = re.sub(r"\s+", " ", str(skill or "").strip().lower())
    text = re.sub(r"\.?js$", "js", text) if text not in {"js"} else text
    compact = re.sub(r"[^a-z0-9+#]", "", text)
    for candidate in (text, compact):
        if candidate in _SKILL_ALIASES:
            return _SKILL_ALIASES[candidate]
    if compact.endswith("js") and len(compact) > 2:
        return _SKILL_ALIASES.get(compact, compact[:-2])
    return compact or text


def new_legacy_entry(kind, line):
    """A new record holding one line exactly as written (nothing guessed)."""
    from models.profile_records import new_entry_id

    prefix = {"education": "edu", "experience": "exp", "projects": "prj", "certifications": "cert"}[kind]
    if kind == "certifications":
        return _blank_certification({"id": new_entry_id(prefix), "name": line})
    return BLANKS[kind]({"id": new_entry_id(prefix), "legacy_text": line})


def entry_from_import(kind, line):
    return new_legacy_entry(kind, line)


def today_month():
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"
