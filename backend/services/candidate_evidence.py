"""
Candidate evidence (Phase 3D): what the profile and the saved resume
show about the candidate, for the "Resume understanding" part of Profile
& Resume and for later matching work.

Everything here is derived when asked for, from two local sources:
- the saved resume text, read by services/resume_understanding.py;
- the profile's own records and skills, which win: a record the user
  entered or corrected is authoritative, and nothing here changes it.

Nothing is sent to an AI provider and no new copy of the resume text is
stored. The only thing kept is the user's review choices (confirm /
ignore), as item ids without text, in resume_profiles.evidence_review;
they are cleared when the resume text is removed.

The wording is neutral: "Listed in your resume", "Used in a project",
"Supported by work experience", "No additional evidence found", "Needs
your review". No percentages, ratings, proficiency levels or confidence
scores.
"""

import re

from services import profile_records as records
from services import resume_dates
from services.resume_understanding import (
    CERTIFICATION_STATUS_LABELS,
    DEMONSTRATED,
    EDUCATION_LEVEL_LABELS,
    EVIDENCE_KIND_LABELS,
    REASON_LABELS,
    RULES_VERSION,
    understand_resume,
)
from services.skill_catalog import canonical_skill, skill_key, skill_mentions

# Fewer words than this and the text is treated as too little to read.
LITTLE_TEXT_WORDS = 40

REVIEW_DECISIONS = ("confirmed", "ignored")

FLAG_LABELS = {
    "overlap": "Overlaps with another role",
    "missing_dates": "No dates found",
    "invalid_range": "The end date is before the start date",
    "future_completed": "Ends after today but is not marked as current",
}

TOTAL_LABELS = {
    "professional": "Professional work (jobs, contract and freelance)",
    "internship": "Internships",
    "research": "Research",
    "teaching": "Teaching",
    "total_work": "All of these together",
}

TOTALS_EXPLANATION = (
    "Months are counted from the dates as written, first and last month included. "
    "Months shared by overlapping roles are counted once. Roles with only years or "
    "seasons, or with missing or unclear dates, are not added to any total; they are "
    "listed as uncertain instead. Part-time work is counted as written, not converted. "
    "Volunteer work, projects and training are not included."
)

_TYPE_FROM_KIND = {
    "internship": "internship", "research": "research", "volunteer": "volunteer", "freelance": "freelance",
}
_CATEGORY_FROM_PROJECT = {
    "academic": "academic", "personal": "personal", "hackathon": "hackathon", "research": "research",
    "open_source": "open_source",
}
_STATUS_FROM_EDUCATION = {"completed": "completed", "in_progress": "in_progress", "incomplete": "not_completed"}


def _month(value):
    return value if value and re.fullmatch(r"\d{4}-\d{2}", value) else None


# ---------------------------------------------------------------------------
# Resume records as profile records (for the import review and "Add")
# ---------------------------------------------------------------------------

def experience_entry(record):
    """A profile experience record from a resume record. Nothing guessed."""
    from models.profile_records import new_entry_id

    kind = record["kind"]
    employment_type = _TYPE_FROM_KIND.get(kind)
    if kind == "teaching" and re.search(r"\bassistant\b", record["title"] or "", re.IGNORECASE):
        employment_type = "teaching_assistant"
    if employment_type is None and record["part_time"]:
        employment_type = "part_time"
    exact = record["start_precision"] == "month" and record["end_precision"] in ("month", "ongoing")
    usable = exact and not ({"invalid_range", "future_completed"} & set(record["flags"]))
    summary = " ".join(record.get("details") or [])
    if record["dates_text"] and not usable:
        summary = f"Dates on the resume: {record['dates_text']}. {summary}".strip()
    return {
        "id": new_entry_id("exp"), "legacy_text": None,
        "organization": record["organization"], "title": record["title"], "employment_type": employment_type,
        "location": None, "work_setting": None,
        "start": _month(record["start"]) if usable else None,
        "end": _month(record["end"]) if usable and record["end"] != "present" else None,
        "current": bool(usable and record["end"] == "present"),
        "summary": summary[:3000] or None, "achievements": [], "skills": record["skills"][:50],
    }


def project_entry(project):
    from models.profile_records import new_entry_id

    if not project["title"] or project.get("title_source") != "separator":
        # No name set off on its own line ("Name — ..."): the line is kept
        # exactly as written rather than cut into a guessed name.
        return records.new_legacy_entry("projects", project["quote"])

    description = " ".join(part for part in [project["description"], *project["details"]] if part).strip()
    return {
        "id": new_entry_id("prj"), "legacy_text": None, "name": project["title"],
        "description": description[:2000] or None,
        "category": _CATEGORY_FROM_PROJECT.get(project["category"]),
        "team": project["team"] if project["team"] in ("individual", "team") else None,
        "role": " ".join(project["individual_contribution"])[:1000] or None,
        "technologies": project["technologies"][:50], "start": None, "end": None,
        "repo_url": None, "demo_url": None, "achievements": [], "featured": False,
    }


def education_entry(item):
    from models.profile_records import new_entry_id

    notes = []
    if item["dates_text"] and not _month(item["end"]):
        notes.append(f"Dates on the resume: {item['dates_text']}.")
    return {
        "id": new_entry_id("edu"), "legacy_text": None, "school": item["institution"],
        "degree": item.get("degree_text"), "field_of_study": item["major"], "minor": item["minor"],
        "location": None, "start": None, "end": _month(item["end"]),
        "status": _STATUS_FROM_EDUCATION.get(item["status"]),
        "grade": str(item["gpa"]) if item["gpa"] is not None else None, "grade_scale": None,
        "coursework": [c for c in item["coursework"] if c][:30], "honors": [],
        "description": " ".join(notes) or None,
    }


def certification_entry(item):
    from models.profile_records import new_entry_id

    return {"id": new_entry_id("cert"), "legacy_text": None, "kind": "certification", "name": item["name"],
            "issuer": None, "issued": None, "expires": None, "credential_url": None, "credential_id": None}


def _line(kind, item):
    """The line a record is compared with (duplicate check) and shown as."""
    if kind == "experience":
        text = item["quote"]
        if item["dates_text"] and item["dates_text"] not in text:
            text = f"{text} ({item['dates_text']})"
        return text
    if kind == "projects":
        return item["quote"]
    if kind == "education":
        return item["quote"]
    return item["name"]


def _validated(kind, entry):
    """The entry if the profile's own rules accept it (dates dropped if needed), else None."""
    from pydantic import ValidationError

    from models.profile_records import CertificationEntry, EducationEntry, ExperienceEntry, ProjectEntry

    model = {"education": EducationEntry, "experience": ExperienceEntry, "projects": ProjectEntry,
             "certifications": CertificationEntry}[kind]
    for attempt in (entry, {**entry, "start": None, "end": None, "current": False} if kind != "certifications" else entry):
        try:
            return model.model_validate(attempt).model_dump()
        except ValidationError:
            continue
    return None


def resume_records(understanding):
    """{kind: [{"line", "entry", "source_id", "details"}]} for the import review."""
    out = {"education": [], "experience": [], "projects": [], "certifications": []}
    for item in understanding["education"]:
        out["education"].append((item, education_entry(item)))
    for item in understanding["experience"]:
        if item["kind"] == "training":
            continue  # a bootcamp listed as a job is shown, but not proposed as work
        out["experience"].append((item, experience_entry(item)))
    for item in understanding["projects"]:
        out["projects"].append((item, project_entry(item)))
    for item in understanding["certifications"]:
        if item["status"] == "earned":
            out["certifications"].append((item, certification_entry(item)))
    result = {}
    for kind, pairs in out.items():
        result[kind] = []
        for item, entry in pairs:
            entry = _validated(kind, entry)
            if entry is None:
                continue
            result[kind].append({"line": _line(kind, item), "entry": entry, "source_id": item["id"],
                                 "details": _item_details(kind, item)})
    return result


def _item_details(kind, item):
    if kind == "experience":
        return {"kind_label": item["kind_label"], "dates_text": item["dates_text"],
                "duration_text": item["duration_text"], "part_time": item["part_time"]}
    if kind == "education":
        return {"level_label": item["level_label"], "status_label": item["status_label"]}
    if kind == "projects":
        return {"category_label": item["category_label"], "technologies": item["technologies"]}
    return {"status_label": item["status_label"]}


def profile_skills_from_resume(resume_text, understanding):
    """
    The skills an upload proposes: every catalog skill in the text, minus
    those the resume only mentions in ways that are not use (an interest,
    "currently learning", a negation, a plan, a team's tool, an expired
    certification). A keyword list is still the candidate's own list, so
    it is kept (the evidence view shows it separately).
    """
    counts = {}
    order = []
    for mention in skill_mentions(resume_text):
        if mention["skill"] not in counts:
            order.append(mention["skill"])
        counts[mention["skill"]] = counts.get(mention["skill"], 0) + 1
    keep = []
    for name in order:
        entry = understanding["skills"].get(name)
        if entry and not entry["kinds"] and entry["not_credited"] and len(entry["not_credited"]) >= counts[name]:
            continue
        keep.append(name)
    return keep


# ---------------------------------------------------------------------------
# The evidence view
# ---------------------------------------------------------------------------

def evidence_item_id(skill_name, kind, quote):
    """
    Phase 3E: the id of one piece of evidence for one skill. The same
    words give the same id after a re-upload or a spacing change, so an
    "Ignore" choice stays with the words it was made for.
    """
    import hashlib

    words = " ".join((quote or "").lower().split())
    digest = hashlib.sha1(words.encode("utf-8")).hexdigest()[:10]
    return f"ev:{skill_key(canonical_skill(skill_name))}:{kind}:{digest}"


def _skill_lines(entry):
    """'Used in 2 projects', 'Listed in your skills' ... (counts, no scores)."""
    lines = []
    by_kind = {}
    for item in entry["evidence"]:
        if item.get("credited"):
            by_kind.setdefault(item["kind"], set()).add(item["record"] or item["quote"])
    plural = {"project": ("Used in {n} project", "Used in {n} projects"),
              "employment": ("Supported by work experience in {n} role", "Supported by work experience in {n} roles"),
              "internship": ("Used in {n} internship", "Used in {n} internships"),
              "research": ("Used in research ({n} role)", "Used in research ({n} roles)"),
              "teaching": ("Used in teaching ({n} role)", "Used in teaching ({n} roles)"),
              "volunteer": ("Used in volunteer work ({n} role)", "Used in volunteer work ({n} roles)"),
              "coursework": ("Mentioned in {n} course", "Mentioned in {n} courses")}
    for kind in ("employment", "internship", "research", "teaching", "volunteer", "project", "coursework"):
        if kind in by_kind:
            n = len(by_kind[kind])
            lines.append(plural[kind][0 if n == 1 else 1].format(n=n))
    if "certification" in by_kind:
        lines.append("Named in an earned certification")
    if "listed" in by_kind:
        lines.append("Listed in your resume")
    if "keyword_list" in by_kind:
        lines.append("Only in a keyword list")
    if "summary" in by_kind:
        lines.append("Mentioned in your summary")
    return lines


def _support(kinds):
    if set(kinds) & set(DEMONSTRATED):
        return "demonstrated"
    if "coursework" in kinds or "certification" in kinds:
        return "studied"
    if "listed" in kinds or "summary" in kinds:
        return "listed_only"
    if "keyword_list" in kinds:
        return "keyword_only"
    return "none"


SUPPORT_LABELS = {
    "demonstrated": "Supported by projects or work",
    "studied": "Supported by courses or certifications",
    "listed_only": "Listed in your resume",
    "keyword_only": "Only in a keyword list",
    "none": "No additional evidence found",
}


def _duration_view(duration):
    if not duration or duration.get("basis") == "unknown":
        return {"basis": "unknown", "text": "Not stated"}
    if duration["basis"] == "stated":
        return {"basis": "stated", "text": f"{duration['text']} (your own figure, as written)"}
    if duration.get("months"):
        roles = duration["roles"]
        text = f"Mentioned in roles covering {resume_dates.months_words(duration['months'])}"
        if roles > 1:
            text += f" ({roles} roles)"
        return {"basis": "role", "months": duration["months"],
                "text": text + ". This is how long those roles lasted, not proof of continuous use."}
    return {"basis": "role", "months": None, "text": "Mentioned in roles with unclear dates"}


def _added(review, item_id):
    return bool((review.get(item_id) or {}).get("added"))


def _decision(review, item_id):
    return (review.get(item_id) or {}).get("decision")


def candidate_evidence(profile, reference_date=None, details=False):
    """The evidence view for one profile (see the module docstring).

    Phase 4D.2.4: with details=True (matching only; the API view is unchanged), each timeline row also carries the
    role's own responsibility lines ("details"), which comparable-experience rule M7 (c) reads.
    """
    resume_text = profile.get("resume_text") or ""
    review = profile.get("evidence_review") or {}
    understanding = understand_resume(resume_text, reference_date=reference_date)
    has_resume = bool(resume_text.strip())
    status = "no_resume" if not has_resume else ("little_text" if understanding["word_count"] < LITTLE_TEXT_WORDS else "ok")

    # Skills ------------------------------------------------------------
    profile_skills = list(profile.get("skills") or [])
    profile_keys = {skill_key(s): s for s in profile_skills}
    skill_sources = {skill_key(k): v for k, v in (profile.get("skill_sources") or {}).items()}
    skills = []
    seen_keys = set()
    for name, entry in understanding["skills"].items():
        key = skill_key(name)
        seen_keys.add(key)
        support = _support(entry["kinds"])
        repeated = understanding["stuffing"]["repeated_skills"].get(name)
        evidence = []
        for item in entry["evidence"]:
            if not item["credited"]:
                continue
            item_id = evidence_item_id(name, item["kind"], item["quote"])
            evidence.append({"id": item_id, "kind": item["kind"], "label": EVIDENCE_KIND_LABELS[item["kind"]],
                             "section": item["section"], "record": item["record"], "quote": item["quote"],
                             "start": item["start"], "end": item["end"],
                             # Phase 3E: "ignored" leaves only this item out of job matching.
                             "decision": _decision(review, item_id)})
        not_credited = [
            {"reason": item["reason"], "label": REASON_LABELS.get(item["reason"], "Not counted"),
             "section": item["section"], "quote": item["quote"], "start": item["start"], "end": item["end"]}
            for item in entry["not_credited"]
        ]
        skills.append({
            "id": f"skill:{key}", "name": name, "category": entry["category"],
            "kinds": entry["kinds"], "support": support if evidence or not not_credited else "none",
            "support_label": SUPPORT_LABELS[support if evidence or not not_credited else "none"],
            "summary": _skill_lines(entry) or ["No additional evidence found"],
            "evidence": evidence, "not_credited": not_credited,
            "repeated": repeated if repeated and repeated > 1 else None,
            "duration": _duration_view(entry["duration"]),
            "in_profile": key in profile_keys,
            "profile_source": skill_sources.get(key),
            "decision": _decision(review, f"skill:{key}"),
        })
    for key, name in profile_keys.items():
        if key in seen_keys:
            continue
        skills.append({
            "id": f"skill:{key}", "name": name, "category": None, "kinds": [], "support": "none",
            "support_label": SUPPORT_LABELS["none"], "summary": ["No additional evidence found"],
            "evidence": [], "not_credited": [], "repeated": None, "duration": {"basis": "unknown", "text": "Not stated"},
            "in_profile": True, "profile_source": skill_sources.get(key), "decision": _decision(review, f"skill:{key}"),
        })
    order = {"demonstrated": 0, "studied": 1, "listed_only": 2, "keyword_only": 3, "none": 4}
    skills.sort(key=lambda s: (order[s["support"]], s["name"].lower()))

    # Timeline: the profile's own records win over the resume's ------------------
    experience_entries, structured = records.entries_for(profile, "experience")
    timeline = []
    used_profile = set()
    for item in understanding["experience"]:
        line = _line("experience", item)
        match, matched = None, None
        for entry in experience_entries:
            result = records.match_record("experience", line, entry)
            if result == "exact" or (result == "possible" and match is None):
                match, matched = result, entry
                if result == "exact":
                    break
        row = _timeline_row(item, reference_date)
        if _added(review, item["id"]):
            match = "exact"  # added from this resume line with "Add to profile"
        row["in_profile"] = match
        row["can_add"] = (_can_add("experience", match, matched, profile) and item["kind"] != "training"
                          and not _added(review, item["id"]))
        row["decision"] = _decision(review, item["id"])
        if matched is not None and structured and matched.get("start"):
            used_profile.add(matched.get("id"))
            resume_dates_text = row["dates_text"]
            row.update(_profile_dates(matched, reference_date))
            # "Corrected" only when the profile's dates differ from the resume's.
            row["corrected"] = (row["start"], row["end"]) != (item["start"], item["end"])
            if row["corrected"]:
                row["resume_dates_text"] = resume_dates_text
            else:
                row["dates_text"] = resume_dates_text  # the same dates: keep the resume's own words
        timeline.append(row)
    if structured:
        for entry in experience_entries:
            if entry.get("id") in used_profile or not (entry.get("title") or entry.get("organization")):
                continue
            if any(records.match_record("experience", row["quote"], entry) for row in timeline if row["source"] == "resume"):
                continue
            timeline.append(_profile_row(entry, reference_date))

    if details:
        lines = {item["id"]: list(item.get("details") or []) for item in understanding["experience"]}
        entries = {f"profile:{e.get('id')}": e for e in experience_entries}
        for row in timeline:
            if row["source"] == "resume":
                row["details"] = lines.get(row["id"], [])
            else:
                entry = entries.get(row["id"]) or {}
                row["details"] = [line for line in str(entry.get("description") or "").splitlines() if line.strip()]
    _mark_overlaps(timeline, reference_date)
    totals = _totals(timeline, reference_date)
    timeline.sort(key=_timeline_order, reverse=True)

    # Records --------------------------------------------------------------
    def with_profile(kind, items, line_of):
        entries, _ = records.entries_for(profile, kind)
        out = []
        for item in items:
            line = line_of(item)
            match = None
            for entry in entries:
                result = records.match_record(kind, line, entry)
                if result == "exact":
                    match = "exact"
                    break
                if result == "possible":
                    match = match or "possible"
            matched = next((e for e in entries if records.match_record(kind, line, e) == "exact"), None)
            addable = kind != "certifications" or item.get("status") == "earned"
            out.append({**item, "in_profile": match, "decision": _decision(review, item["id"]),
                        "can_add": addable and _can_add(kind, match, matched, profile) and not _added(review, item["id"])})
        return out

    education = with_profile("education", understanding["education"], lambda i: i["quote"])
    projects = with_profile("projects", understanding["projects"], lambda i: i["quote"])
    certifications = with_profile("certifications", understanding["certifications"], lambda i: i["name"])

    # Needs review -----------------------------------------------------------------
    needs = []

    def need(item_id, kind, text, detail=None):
        decision = _decision(review, item_id)
        needs.append({"id": item_id, "kind": kind, "text": text, "detail": detail, "decision": decision})

    if understanding["reading_order"] == "uncertain":
        need("reading-order", "reading_order", "Some lines may be out of order",
             "The PDF may use columns or a layout that was read across. Check the text in the Resume section.")
    if "no_headings" in understanding["notes"]:
        need("no-headings", "no_headings", "No section headings were found",
             "Records were read from how each line looks. Check them before adding them.")
    for row in timeline:
        # Overlapping roles are common (a part-time job while studying):
        # shown on the timeline, not asked about.
        problems = [f for f in row["flags"] if f != "overlap"]
        if row["source"] == "resume" and problems:
            need(f"dates:{row['id']}", "dates", _record_title(row), "; ".join(FLAG_LABELS[f] for f in problems))
        elif row["source"] == "resume" and row["dates_text"] and (row["duration"] is None or "range" in row["duration"]):
            need(f"dates:{row['id']}", "dates", _record_title(row), f"Dates are only approximate: {row['dates_text']}")
    for skill in skills:
        if skill["support"] == "keyword_only":
            need(skill["id"], "keyword_only", skill["name"], "Only in a keyword list; no other mention in the resume")
        elif skill["in_profile"] and not skill["kinds"] and skill["not_credited"]:
            need(skill["id"], "not_credited", skill["name"], skill["not_credited"][0]["label"])
    for name in understanding["unrecognized_listed"]:
        need(f"unrecognized:{skill_key(name)}", "unrecognized", name, "Listed in your resume but not in the skill list this app knows")
    for section in understanding["unknown_sections"]:
        need(f"section:{skill_key(section['heading'])}", "unknown_section", section["heading"] or "Untitled section",
             f"{len(section['lines'])} line(s) not read into any record")
    open_items = [n for n in needs if n["decision"] is None]
    ignored = [n for n in needs if n["decision"] == "ignored"]
    confirmed = [n for n in needs if n["decision"] == "confirmed"]

    work_rows = [r for r in timeline if r["kind"] not in ("volunteer", "training")]
    overview = {
        "skills_recognized": sum(1 for s in skills if s["kinds"]),
        "supported_by_projects": sum(1 for s in skills if "project" in s["kinds"]),
        "supported_by_work": sum(1 for s in skills if set(s["kinds"]) & {"employment", "internship", "research", "teaching", "volunteer"}),
        "listed_only": sum(1 for s in skills if s["support"] == "listed_only"),
        "keyword_only": sum(1 for s in skills if s["support"] == "keyword_only"),
        "education": len(education),
        "projects": len(projects),
        "work_records": len(work_rows),
        "certifications": len(certifications),
        "needs_review": len(open_items),
    }
    stuffing = understanding["stuffing"]
    return {
        "rules_version": RULES_VERSION,
        "reference_month": understanding["reference_month"],
        "has_resume": has_resume,
        "status": status,
        "word_count": understanding["word_count"],
        "reading_order": understanding["reading_order"],
        "sections": understanding["sections"],
        "overview": overview,
        "skills": skills,
        "timeline": timeline,
        "totals": totals,
        "education": education,
        "projects": projects,
        "certifications": certifications,
        "languages": understanding["languages"],
        "unrecognized_listed": understanding["unrecognized_listed"],
        "unknown_sections": understanding["unknown_sections"],
        "unlabelled": understanding["unlabelled"],
        "notes": {
            "repeated_skills": stuffing["repeated_skills"],
            "repeated_lines": len(stuffing["repeated_lines"]),
            "keyword_section": stuffing["keyword_section"],
            "copied_requirements": stuffing["copied_requirements"],
            "duplicate_sections": stuffing["duplicate_sections"],
        },
        "needs_review": open_items,
        "ignored": ignored,
        "confirmed": confirmed,
        "local_only": True,
    }


def _can_add(kind, match, matched, profile):
    """'Add' is offered for a new record, or to fill in a plain line saved from the resume."""
    from services.candidate_profile import SOURCE_MANUAL, is_plain_resume_line

    if match != "exact":
        return True
    return bool(matched) and is_plain_resume_line(kind, matched) and (profile.get("sources") or {}).get(kind) != SOURCE_MANUAL


def _record_title(row):
    return ", ".join(part for part in (row["title"], row["organization"]) if part) or "A role"


def _timeline_row(item, reference_date):
    return {
        "id": item["id"], "source": "resume", "title": item["title"], "organization": item["organization"],
        "kind": item["kind"], "kind_label": item["kind_label"], "part_time": item["part_time"],
        "dates_text": item["dates_text"], "start": item["start"], "end": item["end"],
        "duration": item["duration"], "duration_text": item["duration_text"],
        "skills": item["skills"], "flags": sorted(set(item["flags"])),
        "flag_labels": [FLAG_LABELS[f] for f in sorted(set(item["flags"]))], "quote": item["quote"],
        "corrected": False, "resume_dates_text": None,
    }


_MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _month_words(value):
    """'2019-08' -> 'Aug 2019' (the profile stores months only)."""
    year, month = value.split("-")
    return f"{_MONTH_NAMES[int(month) - 1]} {year}"


def _profile_dates(entry, reference_date):
    end = "present" if entry.get("current") else entry.get("end")
    start_text = _month_words(entry["start"])
    if end:
        text = f"{start_text} – {'Present' if end == 'present' else _month_words(end)}"
    else:
        text = start_text
    found = resume_dates.find_date_range(text, reference_date)
    duration = resume_dates.record_duration(found, reference_date) if found else None
    return {"start": entry["start"], "end": end, "dates_text": text, "duration": duration,
            "duration_text": resume_dates.duration_text(duration), "corrected": True, "source": "profile",
            "flags": [], "flag_labels": [], "resume_dates_text": None}


def _profile_row(entry, reference_date):
    kind = {"internship": "internship", "research": "research", "teaching_assistant": "teaching",
            "volunteer": "volunteer", "freelance": "freelance"}.get(entry.get("employment_type"), "employment")
    from services.resume_understanding import EXPERIENCE_KIND_LABELS

    row = {
        "id": f"profile:{entry.get('id')}", "source": "profile", "title": entry.get("title"),
        "organization": entry.get("organization"), "kind": kind, "kind_label": EXPERIENCE_KIND_LABELS[kind],
        "part_time": entry.get("employment_type") == "part_time", "dates_text": None, "start": None, "end": None,
        "duration": None, "duration_text": "No dates", "skills": list(entry.get("skills") or []), "flags": [],
        "flag_labels": [], "quote": None, "corrected": False, "in_profile": "exact", "decision": None,
        "can_add": False,
    }
    if entry.get("start"):
        row.update(_profile_dates(entry, reference_date))
        row["corrected"] = False
    return row


def _mark_overlaps(timeline, reference_date):
    """Overlaps on the final dates (a corrected date can add or remove one)."""
    reference = resume_dates.reference_month(reference_date)
    work = [r for r in timeline if r["kind"] not in ("volunteer", "training")]
    found = [resume_dates.find_date_range(r["dates_text"], reference) if r["dates_text"] else None for r in work]
    for row in timeline:
        row["flags"] = [f for f in row["flags"] if f != "overlap"]
        row["overlaps_with"] = []
    for i, a in enumerate(work):
        for j in range(i + 1, len(work)):
            if resume_dates.definitely_overlap(found[i], found[j], reference):
                for row, other in ((a, work[j]), (work[j], a)):
                    row["overlaps_with"].append(_record_title(other))
    for row in timeline:
        if row["overlaps_with"]:
            row["flags"] = sorted(set(row["flags"]) | {"overlap"})
        row["flag_labels"] = [FLAG_LABELS[f] for f in row["flags"]]


def _totals(timeline, reference_date):
    reference = resume_dates.reference_month(reference_date)
    groups = {"professional": ("employment", "contract", "freelance"), "internship": ("internship",),
              "research": ("research",), "teaching": ("teaching",),
              "total_work": ("employment", "contract", "freelance", "internship", "research", "teaching", "unknown")}
    out = {}
    for group, kinds in groups.items():
        rows = [r for r in timeline if r["kind"] in kinds]
        exact = [r for r in rows if r["duration"] and "months" in r["duration"]]
        found = [resume_dates.find_date_range(r["dates_text"], reference) for r in exact]
        combined = resume_dates.combined_months(found, reference)
        out[group] = {
            "label": TOTAL_LABELS[group], "months": combined["union_months"],
            "text": resume_dates.months_words(combined["union_months"]) if combined["union_months"] else "None with exact dates",
            "records": len(rows), "uncertain_records": len(rows) - len(exact),
            "sum_months": combined["sum_months"],
        }
    out["explanation"] = TOTALS_EXPLANATION
    return out


def _timeline_order(row):
    start = row["start"] or ""
    return (start != "", start)


# ---------------------------------------------------------------------------
# Review decisions
# ---------------------------------------------------------------------------

_ITEM_ID = re.compile(r"^[a-z_-]{1,20}(?::[A-Za-z0-9 _.+#/-]{1,80})+$|^(?:reading-order|no-headings)$")


def valid_item_id(item_id):
    return isinstance(item_id, str) and bool(_ITEM_ID.match(item_id))


def review_after(review, item_id, decision, now):
    """The review dict after one decision ('confirmed', 'ignored' or 'undo')."""
    review = dict(review or {})
    if decision == "undo":
        review.pop(item_id, None)
    else:
        review[item_id] = {"decision": decision, "at": now}
    return review


# ---------------------------------------------------------------------------
# For later matching work (Phase 3E): a compact, local view
# ---------------------------------------------------------------------------

def matching_view(evidence):
    """
    The facts a later matching step can use, without weights or scores:
    skills by kind of evidence, months by kind of work (exact only, with
    the number of uncertain roles), the education records and graduation
    dates. Nothing here changes the current match calculation.
    """
    skills = {s["name"]: sorted(s["kinds"]) for s in evidence["skills"] if s["kinds"]}
    return {
        "rules_version": evidence["rules_version"],
        "skills_demonstrated": sorted(n for n, k in skills.items() if set(k) & set(DEMONSTRATED)),
        "skills_project": sorted(n for n, k in skills.items() if "project" in k),
        "skills_professional": sorted(n for n, k in skills.items() if "employment" in k),
        "skills_internship": sorted(n for n, k in skills.items() if "internship" in k),
        "skills_studied": sorted(n for n, k in skills.items() if {"coursework", "certification"} & set(k)),
        "skills_listed_only": sorted(n for n, k in skills.items() if set(k) <= {"listed", "summary"}),
        "skills_keyword_only": sorted(n for n, k in skills.items() if k == ["keyword_list"]),
        "skill_kinds": skills,
        "months": {group: {"exact": value["months"], "uncertain_records": value["uncertain_records"]}
                   for group, value in evidence["totals"].items() if isinstance(value, dict)},
        "education": [{"level": e["level"], "level_label": EDUCATION_LEVEL_LABELS.get(e["level"]),
                       "major": e["major"], "status": e["status"], "end": e["end"]} for e in evidence["education"]],
        "certifications_earned": [c["name"] for c in evidence["certifications"] if c["status"] == "earned"],
        "certification_statuses": {c["name"]: CERTIFICATION_STATUS_LABELS[c["status"]] for c in evidence["certifications"]},
    }
