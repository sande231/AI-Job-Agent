"""
Local job matching (Phase 3E): how one saved job compares with the
candidate's profile, by fixed and documented rules. No AI, no network,
no stored copy of anything: results are derived when asked for.

Inputs
- The candidate: the profile (skills, records, preferences, matching
  exclusions) and the saved resume as read by Phase 3D
  (services/candidate_evidence.py), with the user's review choices.
- The job: title, location and description as read by Phase 3C.1
  (services/job_requirements.py).

What a result says (docs/PHASE3E_MATCHING_ENGINE.md has every rule)
- requirement by requirement: Verified match / Listed skill / Related
  skill / Partly supported / Needs review / No evidence found / Excluded
  from matching. A group ("Python or Java", "two of ...") is ONE
  requirement; repeating a skill or using an alias never counts twice.
- experience, job level, education, graduation window, career area;
- all nine saved preferences: Aligned / Partially aligned / Conflict /
  Unknown / Not configured;
- what the posting says about eligibility, quoted and never assessed;
- a label (Strong alignment ... Preference conflict) with its exact
  reasons, and the keys used to order jobs (services/job_ranking.py).

Never: a percentage, a probability, a proficiency level, years of skill
use worked out from how long a job lasted, a degree treated as completed
because it is expected, a guess about anyone's location, citizenship,
visa or eligibility.
"""

import functools
import hashlib
import json
import re
import threading
from collections import OrderedDict
from datetime import date

from services import career_areas, experience_reader, locations, resume_dates
from services import profile_records as records
from services.candidate_evidence import candidate_evidence, evidence_item_id
from services.job_requirements import extract_requirements
from services.resume_understanding import DEMONSTRATED, RULES_VERSION as RESUME_RULES_VERSION, education_level
from services.skill_catalog import RELATED, SKILLS, SUPPORTS, canonical_skill, skill_key, skill_relation

# 4d2.1 (Phase 4D.2): the weights, formulas, preference rules and ranking
# policy are unchanged; the facts they read changed (whose level, whose years:
# services/experience_reader.py), so saved results and AI insights made with
# 3g.3 are recomputed or shown as outdated.
# 4d21.1 (Phase 4D.2.1): a degree-or-experience alternative is one
# requirement met through either path (docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md);
# the weights, formulas and ranking policy are unchanged.
# 4d21.2 (Phase 4D.2.2): one explanation for a degree-or-experience requirement,
# the completed-degree rule (M1), unresolved statements need confirmation
# (docs/PHASE4D22_QUALIFICATION_GENERALIZATION.md); weights and formulas unchanged.
# 4d21.5 (Phase 4D FINAL): qualification safety containment, safeguards A-E
# (docs/PHASE4D_FINAL_CONTAINMENT.md); weights and formulas unchanged.
# 4d21.6 (Phase 4D release preparation, F1): a role's duty lines alone never
# verify years or an experience path; such a role is related experience that
# needs confirmation (docs/PHASE4D_RELEASE_PREPARATION.md); weights unchanged.
MATCHING_RULES_VERSION = "4d21.6"

# The skill catalog's own content decides its version: any change to a
# skill, alias, support arrow or family gives a new value.
CATALOG_VERSION = hashlib.sha256(
    json.dumps([sorted((k, sorted(v[0]), v[1]) for k, v in SKILLS.items()),
                sorted((k, sorted(v)) for k, v in SUPPORTS.items()),
                [sorted(f) for f in RELATED]], default=str).encode()
).hexdigest()[:12]

# ---------------------------------------------------------------------------
# Words shown to the user
# ---------------------------------------------------------------------------

OUTCOMES = ("supported", "self_reported", "related", "partially", "unknown", "none", "excluded")
OUTCOME_LABELS = {
    "supported": "Verified match",
    "self_reported": "Listed skill",
    "related": "Related skill",
    "partially": "Partly supported",
    "unknown": "Needs review",
    "none": "No evidence found",
    "excluded": "Excluded from matching",
}
_OUTCOME_ORDER = {name: index for index, name in enumerate(OUTCOMES)}
COVERED = ("supported", "self_reported")

LABELS = {
    "strong": "Strong alignment",
    "good": "Good alignment",
    "review": "Worth reviewing",
    "preference_conflict": "Preference conflict",
    "limited": "Limited alignment",
    "insufficient": "Not enough information",
}
LABEL_ORDER = {"strong": 0, "good": 1, "review": 2, "preference_conflict": 3, "limited": 4, "insufficient": 5}

PREFERENCE_STATUSES = ("aligned", "partial", "conflict", "unknown", "not_set")
PREFERENCE_STATUS_LABELS = {
    "aligned": "Aligned", "partial": "Partially aligned", "conflict": "Conflict",
    "unknown": "Unknown", "not_set": "Not configured",
}
PREFERENCE_FIELDS = (
    "preferred_job_titles", "career_areas", "experience_level", "preferred_technologies",
    "employment_types", "preferred_locations", "work_arrangements", "preferred_industries", "excluded_keywords",
)
PREFERENCE_NAMES = {
    "preferred_job_titles": "Job titles", "career_areas": "Career areas", "experience_level": "Experience level",
    "preferred_technologies": "Technologies", "employment_types": "Employment type",
    "preferred_locations": "Location", "work_arrangements": "Work arrangement",
    "preferred_industries": "Industries", "excluded_keywords": "Excluded keywords",
}
# A clear conflict in one of these describes the job itself (where, how,
# what kind, what level): the job ranks one label step lower per conflict
# (Phase 3F), or is filtered out when the user made the preference strict.
# Titles, areas, technologies and industries only change the order among
# similar jobs.
HARD_PREFERENCES = ("work_arrangements", "preferred_locations", "employment_types", "experience_level")

# Phase 3F (Decision 2): how a clear conflict with each of these is used.
#   "prefer" (flexible, the default): the job keeps its label and is
#            ranked lower; it stays in the main list, marked.
#   "only"   (strict, chosen explicitly by the user): the job leaves the
#            main list for "Filtered out" - kept, never deleted. A job that
#            does not say (no place, arrangement or type) is never
#            filtered: unknown is not a conflict.
# Excluded keywords: "exclude" (the Phase 3E behaviour, kept as the
# default) leaves the job out of the main list; "warn" keeps it there,
# marked and ranked lower. Experience level is always flexible.
STRICT_CAPABLE = ("work_arrangements", "employment_types", "preferred_locations")
DEFAULT_PREFERENCE_MODES = {"work_arrangements": "prefer", "employment_types": "prefer",
                            "preferred_locations": "prefer", "excluded_keywords": "exclude"}
PREFERENCE_MODE_VALUES = {"work_arrangements": ("prefer", "only"), "employment_types": ("prefer", "only"),
                          "preferred_locations": ("prefer", "only"), "excluded_keywords": ("exclude", "warn")}


def preference_modes(profile):
    """The four modes, with the defaults for anything missing or unknown."""
    stored = (profile or {}).get("preference_modes")
    stored = stored if isinstance(stored, dict) else {}
    return {field: stored.get(field) if stored.get(field) in PREFERENCE_MODE_VALUES[field] else default
            for field, default in DEFAULT_PREFERENCE_MODES.items()}

EVIDENCE_KIND_TEXT = {
    "project": "Project", "employment": "Work experience", "internship": "Internship", "research": "Research",
    "teaching": "Teaching", "volunteer": "Volunteer work", "coursework": "Course", "certification": "Certification",
    "listed": "Skills list", "summary": "Summary", "keyword_list": "Keyword list", "profile": "Profile skills",
}

# ---------------------------------------------------------------------------
# Candidate side
# ---------------------------------------------------------------------------

_STUDIED = ("coursework", "certification")
_LISTED = ("listed", "summary")


def _strength(kinds):
    kinds = set(kinds)
    if kinds & set(DEMONSTRATED):
        return "demonstrated"
    if kinds & set(_STUDIED):
        return "studied"
    if kinds & set(_LISTED):
        return "listed"
    if "keyword_list" in kinds:
        return "keyword"
    return None


_STATED_YEARS = re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE)
_LEVEL_RANK = {"certificate": 0, "diploma": 0, "high_school": 0, "associate": 1, "bachelor": 2, "master": 3,
               "doctorate": 4, "phd": 4}
_EXPERIENCE_LEVELS = {"student": 0, "entry": 1, "early_career": 1.5, "mid": 2, "senior": 3}
LEVEL_WORDS = {0: "Internship or student", 1: "Entry level", 1.5: "Early career", 2: "Mid level", 3: "Senior",
               4: "Lead or staff", 5: "Manager or director"}


def _month_value(text):
    match = re.match(r"^(\d{4})(?:-(\d{2}))?", str(text or ""))
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)) if match.group(2) else None)


def _education_records(profile, evidence):
    """Resume education plus the profile's own education records (status and end as saved)."""
    out = []
    for item in evidence["education"]:
        out.append({"level": item.get("level"), "major": item.get("major"), "status": item.get("status"),
                    "end": item.get("end"), "source": "resume", "text": item.get("quote")})
    entries, structured = records.entries_for(profile, "education")
    for entry in entries:
        text = " ".join(str(entry.get(k) or "") for k in ("degree", "field_of_study", "legacy_text")).strip()
        if not text:
            continue
        status = entry.get("status")
        if status == "not_completed":
            status = "incomplete"
        level = education_level(text)[0]
        major = (entry.get("field_of_study") or "").strip().lower()
        if status is None and any(r["source"] == "resume" and r["level"] == level
                                  and (not major or not (r.get("major") or "").strip()
                                       or (r.get("major") or "").strip().lower() == major) for r in out):
            # The same degree the resume shows, saved without a status: the
            # resume's status (e.g. "Expected May 2028") is the one to use,
            # never "completed" by default.
            continue
        out.append({"level": level, "major": entry.get("field_of_study"),
                    "status": status, "end": entry.get("end"), "source": "profile", "text": text})
    return out


def _role_months(rows, reference):
    found = [resume_dates.find_date_range(r["dates_text"], reference) for r in rows
             if r.get("duration") and "months" in r["duration"] and r.get("dates_text")]
    found = [f for f in found if f]
    if not found:
        return 0
    return resume_dates.combined_months(found, reference)["union_months"] or 0


def candidate_fingerprint(profile, reference_month):
    """What the match depends on, and nothing else (names, contact details and file names are not part of it)."""
    profile = profile or {}
    keys = ("skills", "skill_sources", "education", "expected_graduation", "experience", "projects",
            "certifications", "headline", "career_goal", "education_entries", "experience_entries",
            "project_entries", "certification_entries", "evidence_review", "matching_exclusions") + PREFERENCE_FIELDS
    data = {key: profile.get(key) for key in keys}
    data["preference_modes"] = preference_modes(profile)
    data["resume"] = hashlib.sha256((profile.get("resume_text") or "").encode("utf-8")).hexdigest()
    data["versions"] = [MATCHING_RULES_VERSION, CATALOG_VERSION, RESUME_RULES_VERSION, career_areas.RULES_VERSION]
    data["month"] = reference_month
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _quote_words(quote):
    return " ".join((quote or "").lower().split())


def _through(have, blocked):
    """
    (strength, items) of a supporting skill, without the sentences the
    person ignored as evidence for the skill being checked: ignoring
    "Python" in a project sentence must not bring that same sentence back
    through Flask. None when nothing is left.
    """
    if not blocked:
        return have["strength"], have["items"]
    kept = [item for item in have["items"] if _quote_words(item["quote"]) not in blocked]
    if len(kept) == len(have["items"]):
        return have["strength"], have["items"]
    strength = _strength([item["kind"] for item in kept])
    return (strength, kept) if strength in ("demonstrated", "studied", "listed") else (None, [])


THIN_MAX_SKILLS = 2


def build_candidate(profile, reference_date=None):
    """Everything matching needs about the candidate, worked out once for many jobs."""
    profile = profile or {}
    reference_date = reference_date or date.today().isoformat()
    evidence = candidate_evidence(profile, reference_date=reference_date, details=True)  # Phase 4D.2.4 (M7 c)
    review = profile.get("evidence_review") or {}
    exclusions = {skill_key(canonical_skill(s)) for s in (profile.get("matching_exclusions") or []) if isinstance(s, str)}
    sources = {skill_key(k): v for k, v in (profile.get("skill_sources") or {}).items()}

    skills = {}
    for entry in evidence["skills"]:
        name = canonical_skill(entry["name"])
        key = skill_key(name)
        items, ignored, ignored_quotes = [], 0, set()
        for item in entry["evidence"]:
            item_id = item.get("id") or evidence_item_id(name, item["kind"], item["quote"])
            if (review.get(item_id) or {}).get("decision") == "ignored":
                ignored += 1
                ignored_quotes.add(_quote_words(item["quote"]))
                continue
            items.append({"id": item_id, "kind": item["kind"], "kind_label": EVIDENCE_KIND_TEXT.get(item["kind"], item["kind"]),
                          "section": item["section"], "record": item["record"], "quote": item["quote"]})
        kinds = [i["kind"] for i in items]
        strength = _strength(kinds)
        decision = (review.get(f"skill:{key}") or {}).get("decision")
        if strength == "keyword":
            # Only in a keyword list: needs the person's review. Confirming
            # it makes it a listed skill; ignoring it removes it.
            if decision == "confirmed":
                strength = "listed"
            elif decision == "ignored":
                strength = None
        if strength is None and entry["in_profile"] and not ignored and decision != "ignored":
            # In the profile with nothing more in the resume: the person listed it.
            if not entry["evidence"] or sources.get(key) == "manual":
                strength = "listed"
        if strength is None and entry["in_profile"] and sources.get(key) == "manual":
            strength = "listed"
        stated = (entry.get("duration") or {})
        years = None
        if stated.get("basis") == "stated":
            match = _STATED_YEARS.search(stated.get("text") or "")
            years = float(match.group(1)) if match else None
        skills[key] = {"name": name, "strength": strength, "items": items, "ignored_items": ignored,
                       "ignored_quotes": ignored_quotes, "excluded": key in exclusions, "stated_years": years, "in_profile": entry["in_profile"]}
    for key in exclusions:
        if key not in skills:
            skills[key] = {"name": canonical_skill(key), "strength": None, "items": [], "ignored_items": 0,
                           "ignored_quotes": set(), "excluded": True, "stated_years": None, "in_profile": False}

    reference = resume_dates.reference_month(reference_date)
    timeline = [r for r in evidence["timeline"] if r["kind"] not in ("training",)]
    education = _education_records(profile, evidence)
    expected = _month_value(profile.get("expected_graduation"))
    in_progress = [e for e in education if e["status"] == "in_progress"]
    if expected is None:
        for item in in_progress:
            value = _month_value(item.get("end"))
            if value:
                expected = value
                break
    # (Before Phase 3G.1 this compared with reference[0] although the
    # reference is a month index: a saved expected graduation without an
    # in-progress education record raised TypeError.)
    enrolled = bool(in_progress) or (expected is not None and expected[0] * 12 + (expected[1] or 12) - 1 >= reference)
    # Phase 3G.1: dates, kinds and fields of study, so an old role or a
    # student's campus job does not decide the direction.
    fields = [str(e.get("major") or "") for e in education if e.get("major")] + [str(e.get("text") or "") for e in education]
    areas = career_areas.candidate_areas(profile, timeline, reference=reference, fields=fields, enrolled=enrolled)

    totals = evidence["totals"]
    work_months = totals["total_work"]["months"] or 0
    professional = totals["professional"]["months"] or 0
    uncertain = totals["total_work"]["uncertain_records"]
    saved_level = profile.get("experience_level")
    if saved_level in _EXPERIENCE_LEVELS:
        level, level_source = _EXPERIENCE_LEVELS[saved_level], "saved"
    elif in_progress and professional < 24:
        level, level_source = 0, "resume"
    elif timeline or education:
        level = 1 if professional < 12 else 1.5 if professional < 36 else 2 if professional < 84 else 3
        level_source = "resume"
    else:
        level, level_source = None, None

    has_any = bool(skills) or evidence["has_resume"] or bool(areas["targets"]) or bool(areas["unrecognized"])
    candidate = {
        "evidence_rules": evidence["rules_version"],
        "reference": reference,
        "skills": skills,
        "areas": areas,
        "timeline": timeline,
        "work_months": work_months,
        "professional_months": professional,
        "uncertain_records": uncertain,
        "internships": sum(1 for r in timeline if r["kind"] == "internship"),
        "education": education,
        "expected_graduation": expected,
        "enrolled": enrolled,
        "level": level,
        "level_source": level_source,
        "certifications": evidence["certifications"],
        "preferences": {key: profile.get(key) for key in PREFERENCE_FIELDS},
        "preference_modes": preference_modes(profile),
        "empty": not has_any,
        # Phase 3F: what the explanation, project suggestions and AI
        # insights may name (titles and kinds only, no contact details).
        "projects": [{"title": p.get("title"), "category": p.get("category_label") or "Project",
                      "description": p.get("description") or ""} for p in evidence.get("projects") or [] if p.get("title")],
        "roles": [{"title": r.get("title"), "organization": r.get("organization"), "kind": r.get("kind"),
                   "kind_label": r.get("kind_label"), "duration_text": r.get("duration_text")}
                  for r in timeline if r.get("title")],
        "coursework": [c for e in evidence.get("education") or [] for c in (e.get("coursework") or []) if c],
        "_memo": {},
    }
    candidate["_have"] = [(k, v) for k, v in skills.items() if v["strength"] in ("demonstrated", "studied", "listed")
                          and not v["excluded"]]
    # Phase 3G.2: a profile with too little to compare - no roles, no
    # projects and at most two usable skills. A skill it does not show is
    # unknown, not missing: it never lowers the label or the order, and a
    # Strong label needs more than this to go on.
    candidate["thin"] = not timeline and not candidate["projects"] and len(candidate["_have"]) <= THIN_MAX_SKILLS \
        and not candidate["empty"]
    # Phase 4D.2.4 (M2 kept): a resume Experience section with dated lines this app could not read as roles, or with
    # dated roles it read as training ("Engineer Trainee"). With no work roles read, the years these may hold need
    # confirmation; they are never shown as missing.
    candidate["unread_experience"] = not timeline and any(s.get("kind") == "experience" and s.get("lines")
                                                          for s in evidence.get("sections") or []) and (
        any(resume_dates.find_date_range(line, None) for line in evidence.get("unlabelled") or []) or
        any(r["kind"] == "training" and r.get("start") for r in evidence["timeline"]))
    return candidate


def skill_outcome(candidate, name):
    """
    {"outcome", "label", "via", "evidence"}: how the candidate's evidence
    meets one skill the posting names. Worked out once per skill.
    """
    canonical = canonical_skill(name)
    key = skill_key(canonical)
    memo = candidate["_memo"]
    if key in memo:
        return memo[key]
    entry = candidate["skills"].get(key)
    result = None
    if entry and entry["excluded"]:
        result = {"outcome": "excluded", "via": None, "evidence": []}
    elif entry and entry["strength"] in ("demonstrated", "studied"):
        result = {"outcome": "supported", "via": None, "evidence": entry["items"], "basis": entry["strength"]}
    elif entry and entry["strength"] == "listed":
        result = {"outcome": "self_reported", "via": None, "evidence": entry["items"]}
    # Evidence for a skill that supports this one (PostgreSQL -> SQL).
    best = None
    blocked = entry["ignored_quotes"] if entry else None
    for have_key, have in candidate["_have"]:
        if have_key == key:
            continue
        relation = skill_relation(have["name"], canonical)
        if relation not in ("supports", "related"):
            continue
        strength, items = _through(have, blocked)
        if strength is None:
            continue
        if relation == "supports":
            outcome = "supported" if strength in ("demonstrated", "studied") else "self_reported"
            option = {"outcome": outcome, "via": have["name"], "evidence": items}
        else:
            option = {"outcome": "related", "via": have["name"], "evidence": items}
        if best is None or _OUTCOME_ORDER[option["outcome"]] < _OUTCOME_ORDER[best["outcome"]]:
            best = option
    if result is None or (best and result["outcome"] != "excluded"
                          and _OUTCOME_ORDER[best["outcome"]] < _OUTCOME_ORDER[result["outcome"]]):
        result = best if best else result
    if result is None:
        if entry and entry["strength"] == "keyword":
            result = {"outcome": "unknown", "via": None, "evidence": entry["items"],
                      "note": "Only in a keyword list in your resume - confirm it in Resume understanding to count it."}
        else:
            result = {"outcome": "none", "via": None, "evidence": []}
    result["label"] = OUTCOME_LABELS[result["outcome"]]
    result["skill"] = canonical
    memo[key] = result
    return result


# ---------------------------------------------------------------------------
# Job side
# ---------------------------------------------------------------------------

# Phase 4D.2: the job title's level and the posting's level come from
# services/experience_reader.py, which the posting reader uses too, so the
# level shown and the level matched agree. The scale (LEVEL_WORDS) is
# unchanged. Changes from the Phase 3E-4D.1 title patterns:
# - added: student positions and graduate assistantships (0), graduate
#   programmes (1); a manager of a department ("Office Manager") is shown as
#   a manager but has no place on this scale (see experience_reader.py);
# - no longer levels: "Senior Care/Living", "Lead Generation", "Staff
#   Auditor/Nurse/Writer";
# - a range ("Junior to Senior") is no level.
# The posting's own level is now read only from statements about the opening,
# never from other people ("Our senior engineers earn ...").
_POSTING_LEVELS = experience_reader.LEVEL_NUMBER


def _job_level(title, reading):
    name, value = experience_reader.title_level(title)
    if value is not None:
        return value, "title"
    # A level read from the posting's own words. (One read from the title without a place on the scale,
    # such as "Office Manager", is not used: the rest of the title or the years decide, as before.)
    level = reading["experience"].get("level")
    if level in _POSTING_LEVELS and reading["experience"].get("level_source") == "posting":
        return _POSTING_LEVELS[level], "posting"
    if any(e["value"] in ("Internship", "Co-op") for e in reading["employment_types"]):
        return 0, "posting"
    years = reading["experience"].get("min_years")
    if isinstance(years, (int, float)):
        value = 1 if years < 2 else 2 if years < 5 else 3 if years < 8 else 4
        return value, "years"
    return None, None


def _group_names(group):
    names = []
    for item in group.get("items", []):
        if isinstance(item, dict):
            names.extend(_group_names(item))
        else:
            names.append(item)
    return names


def job_fingerprint(job):
    # Phase 4A: the provider record (which provider, when retrieved) is not
    # part of the posting, so the same posting from two providers has the
    # same fingerprint and the same match.
    details = {key: value for key, value in (job.get("search_details") or {}).items() if key != "source_record"}
    data = [job.get("title"), job.get("location"), job.get("description"), details,
            MATCHING_RULES_VERSION, CATALOG_VERSION]
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


_WORDS = re.compile(r"[A-Za-z][A-Za-z+#.'-]*")
MIN_DESCRIPTION_WORDS = 12


_YEARS_TOKEN = re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*\+?\s*(?:(?:-|to|–)\s*\d+\s*)?"
                          r"(?:years?|yrs?)\b\+?", re.IGNORECASE)
_GENERAL_YEARS = re.compile(
    r"^\s*(?:of\s+)?(?:(?:prior|previous)\s+)?(?:(?:professional|paid|full[- ]time|overall|total|work|working)\s+)+"
    r"(?:work\s+)?experience\b\s*(?:required|is required|needed|minimum)?\s*[.;,)]?\s*$", re.IGNORECASE)


def _years_scope(reading):
    """
    Phase 3G.2: what the years the posting asks for are years OF, from the
    posting's own words after the number: "general" ("2+ years of
    professional experience": any work counts), "area" ("3+ years in
    information security": work in that career area), or None (no clear
    scope: the job's own areas decide, as before).
    """
    low = (reading.get("experience") or {}).get("min_years")
    if low is None:
        return None
    for item in (reading.get("experience") or {}).get("evidence") or []:
        if item.get("rule") != "years_of_experience":
            continue
        quote = item.get("quote") or ""
        match = _YEARS_TOKEN.search(quote)
        if not match:
            continue
        tail = re.split(r"[,;]|\.(?!\w)|\band\b(?=\s+(?:a|an|the|strong|excellent|proven)\b)", quote[match.end():])[0]
        if _GENERAL_YEARS.match(tail):
            return {"kind": "general", "areas": [], "text": tail.strip()}
        areas = sorted(career_areas.areas_in_title(tail))
        if areas:
            return {"kind": "area", "areas": areas, "text": tail.strip()}
        return None
    return None


def build_job(job):
    """What matching needs about one posting, read once per distinct text."""
    title = job.get("title") or ""
    description = job.get("description") or ""
    reading = extract_requirements(title, description, job.get("search_details"), job.get("location"))
    classes = reading["skill_classes"]
    units, grouped = [], set()
    for group in reading["groups"]:
        if group["type"] == "alternative":
            continue
        names = _group_names(group)
        grouped |= {skill_key(canonical_skill(n)) for n in names}
        units.append({"type": group["type"], "group": group, "class": group.get("class") or "required",
                      "names": [canonical_skill(n) for n in names],
                      "quote": (group.get("evidence") or {}).get("quote")})
    seen = set()
    for cls in ("required", "preferred"):
        for item in classes[cls]:
            key = skill_key(canonical_skill(item["skill"]))
            if key in grouped or key in seen:
                continue
            seen.add(key)
            units.append({"type": "skill", "class": cls, "names": [canonical_skill(item["skill"])],
                          "quote": item["evidence"]["quote"]})
    mentioned = []
    for cls in ("responsibility", "informational"):
        for item in classes[cls]:
            key = skill_key(canonical_skill(item["skill"]))
            if key in grouped or key in seen:
                continue
            seen.add(key)
            mentioned.append({"type": "skill", "class": "mentioned", "names": [canonical_skill(item["skill"])],
                              "quote": item["evidence"]["quote"]})
    words = len(_WORDS.findall(description))
    areas = career_areas.job_areas(title, description)
    years_scope = _years_scope(reading)
    level, level_source = _job_level(title, reading)
    place = locations.parse_place(job.get("location"))
    return {
        "title": title,
        "text_lower": f"{title}\n{description}".lower(),
        "words": words,
        "reading": reading,
        "units": units,
        "mentioned": mentioned,
        "areas": areas,
        "level": level,
        "level_source": level_source,
        "years_scope": years_scope,
        "alternatives": [g for g in reading["groups"] if g["type"] == "alternative"],
        "place": place,
        "location_text": job.get("location") or "",
        "company": job.get("company") or "",
        "search_details": job.get("search_details") or {},
    }


# ---------------------------------------------------------------------------
# Requirements
# ---------------------------------------------------------------------------

def _join_names(names, word):
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + f" {word} " + names[-1]


def _unit_text(unit):
    names = unit["names"]
    if unit["type"] == "skill":
        return names[0]
    if unit["type"] == "any":
        return _join_names(names, "or")
    if unit["type"] == "at_least":
        return f"At least {unit['group'].get('min')} of {_join_names(names, 'and')}"
    return _join_names(names, "and")


def unit_outcome(candidate, unit):
    """The outcome of one requirement unit (a skill or a group) for this candidate."""
    return _evaluate_unit(candidate, unit, False)["outcome"]


def _evaluate_unit(candidate, unit, detail):
    items = [skill_outcome(candidate, name) for name in unit["names"]]
    kind = unit["type"]
    order = sorted(items, key=lambda r: _OUTCOME_ORDER[r["outcome"]])
    covered = [r for r in items if r["outcome"] in COVERED]
    satisfied_by = []
    note = None
    if kind == "skill" or kind == "any":
        best = order[0]
        outcome = best["outcome"]
        if kind == "any" and outcome in COVERED + ("related",):
            satisfied_by = [best["skill"]]
    elif kind == "at_least":
        need = int(unit["group"].get("min") or 1)
        if len(covered) >= need:
            top = sorted(covered, key=lambda r: _OUTCOME_ORDER[r["outcome"]])[:need]
            outcome = max((r["outcome"] for r in top), key=_OUTCOME_ORDER.get)
            satisfied_by = [r["skill"] for r in top]
        elif covered:
            outcome = "partially"
            satisfied_by = [r["skill"] for r in covered]
            note = f"{len(covered)} of the {need} needed."
        else:
            outcome = order[0]["outcome"] if order[0]["outcome"] != "excluded" else "none"
    else:  # all / ambiguous
        if len(covered) == len(items):
            outcome = max((r["outcome"] for r in items), key=_OUTCOME_ORDER.get)
        elif covered:
            outcome = "partially"
            satisfied_by = [r["skill"] for r in covered]
        else:
            outcome = order[0]["outcome"]
        if kind == "ambiguous":
            note = "The posting's wording is unclear about whether all of these are needed."
    if outcome == "excluded" and kind != "skill":
        outcome = "none"
    result = {"text": _unit_text(unit), "type": kind, "class": unit["class"], "outcome": outcome,
              "label": OUTCOME_LABELS[outcome]}
    if satisfied_by:
        result["satisfied_by"] = satisfied_by
    # Phase 3G: the candidate's own skills that meet this requirement (an
    # "or" group lists only the option the candidate has - Python and Flask
    # for "Python or Java" and "Django or Flask", never Java or Django).
    result["matched"] = [r["skill"] for r in items if r["outcome"] in COVERED and
                         (kind != "any" or r["skill"] in (satisfied_by or [])) and
                         (kind != "at_least" or r["skill"] in (satisfied_by or []))]
    if detail:
        result["job_quote"] = unit.get("quote")
        result["note"] = note or next((r.get("note") for r in items if r.get("note")), None)
        result["options"] = [{"skill": r["skill"], "outcome": r["outcome"], "label": r["label"], "via": r.get("via")}
                             for r in items] if kind != "skill" else None
        via = next((r["via"] for r in items if r.get("via") and r["outcome"] == outcome), None)
        result["via"] = via
        evidence, shown = [], set()
        for r in (order if kind != "skill" else items):
            for item in r["evidence"][:3]:
                if item["id"] in shown:  # the same item through another option (Django via Flask)
                    continue
                shown.add(item["id"])
                evidence.append({"id": item["id"], "skill": r["skill"] if not r.get("via") else r["via"],
                                 "kind": item["kind_label"], "record": item["record"], "quote": item["quote"]})
            if len(evidence) >= 4:
                break
        result["your_evidence"] = evidence[:4]
    return result


def _count(results):
    counts = {name: 0 for name in OUTCOMES}
    for r in results:
        counts[r["outcome"]] += 1
    total = len(results)
    return {
        "total": total, "covered": counts["supported"] + counts["self_reported"], "verified": counts["supported"],
        "listed": counts["self_reported"], "related": counts["related"], "partial": counts["partially"],
        "review": counts["unknown"], "missing": counts["none"], "excluded": counts["excluded"],
    }


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


# ---------------------------------------------------------------------------
# Experience, level, education
# ---------------------------------------------------------------------------

def _months_words(months):
    return resume_dates.months_words(months) if months else "no time"


def _carries_over(row, job):
    """Phase 3G.1: is the role's area one whose work carries over to the job's area?"""
    row_areas = career_areas.areas_in_title(row.get("title") or "")
    job_areas = set(job["areas"]["areas"])
    return any(career_areas.experience_carries_over(a, b) for a in row_areas for b in job_areas)


def _transferable(candidate, job, rows):
    """
    [(role row, [required skills the role itself shows])] for roles outside
    the job's area. Phase 3G.1: one common skill does not make a whole
    unrelated role count - the role needs two of the required skills, or
    one when its area carries over to the job's area (accounting work with
    Excel for a data job; not a barista's customer service).
    """
    required = {skill_key(canonical_skill(n)) for u in job["units"] if u["class"] == "required" for n in u["names"]}
    out = []
    for row in rows:
        if row.get("kind") == "volunteer" or not (row.get("duration") or {}).get("months"):
            continue
        record = ", ".join(x for x in (row.get("title"), row.get("organization")) if x)
        shown = []
        for key in required:
            entry = candidate["skills"].get(key)
            if not entry or entry.get("excluded"):
                continue
            # Evidence from this role itself (ignored items are already left out).
            if any(item.get("record") == record and item.get("kind") not in ("listed", "project", "education",
                                                                              "course", "certification")
                   for item in entry.get("items") or []):
                shown.append(entry["name"])
        if len(shown) >= 2 or (shown and _carries_over(row, job)):
            out.append((row, sorted(shown)))
    return out


# Phase 4D.2.3 (rules 4d21.3, M7): a role whose kind of work is otherwise unclear counts as the same work when its
# title names the job's occupation (level words ignored) or the kind of work the years name ("Technical Writer" for
# "technical writing experience"). Never for a role in another recognised area.
_OCCUPATION_SKIP = {"senior", "sr", "junior", "jr", "lead", "principal", "i", "ii", "iii", "iv", "v", "1", "2", "3", "entry",
                    "level", "trainee", "graduate", "of", "and", "the", "for", "to", "in", "at", "a", "an"}
_KIND_SKIP = _OCCUPATION_SKIP | {"experience", "work", "working", "relevant", "related", "professional", "comparable", "similar",
                                 "hands", "on", "industry", "field", "years", "year", "full", "time", "prior", "previous",
                                 "direct", "directly", "practical", "progressive", "responsible", "total", "overall", "with",
                                 "as", "spent", "equivalent", "general", "paid", "role", "roles", "position", "setting", "plus",
                                 # the activity, not the field of the work ("network engineering": network)
                                 "engineering", "management", "design", "support", "administration", "operations",
                                 "coordination", "services", "service", "development", "analysis", "planning", "additional",
                                 "instead", "of", "or", "failing", "that", "this", "otherwise", "alternatively"}
_SUFFIXES = ("ings", "ing", "ers", "er", "ors", "or", "ists", "ist", "ians", "ian", "ions", "ion", "ments", "ment", "ies", "s")
_KIND_PHRASE = re.compile(
    r"\b(?:years?|yrs?)'?\s+(?:of\s+|in\s+(?:the\s+)?|as\s+(?:an?\s+)?|spent\s+(?:working\s+)?(?:in|on|as)\s+|working\s+(?:in|as|on)\s+)?"
    r"(?P<kind>[a-z][\w/&' -]{1,60}?)(?=\s+(?:experience|work|roles?|positions?)\b|[.,;:()]|$)", re.IGNORECASE)


def _stem(word):
    for _ in range(2):  # "engineering" -> "engineer" -> "engine", as "engineer" -> "engine"
        for suffix in _SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                word = word[:-len(suffix)]
                break
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def _stems(text, skip):
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if w not in skip}


def _same_occupation(role_title, job_title, years_text):
    role = _stems(role_title, _OCCUPATION_SKIP)
    if not role:
        return False
    job = _stems(job_title, _OCCUPATION_SKIP)
    if job and (role == job or (len(job) >= 2 and job <= role) or (len(role) >= 2 and role <= job and len(job) <= len(role) + 1)):
        return True
    match = _KIND_PHRASE.search(str(years_text or ""))
    kind = _stems(match["kind"], _KIND_SKIP) if match else set()
    return bool(kind) and kind <= role


# Phase 4D.2.4 (M7 c): a role's own responsibility lines describe the kind of work the years name ("Handled clinical
# medical assisting for a family practice" for "two years of clinical medical assisting experience").
_PAST = re.compile(r"(?<=[a-z]{3})(?:ied|ed|d)$")


@functools.lru_cache(maxsize=4096)
def _duty_stems_of(lines):
    return frozenset(_duty_stems(lines))


def _duty_stems(lines):
    out = set()
    for word in re.findall(r"[a-z0-9]+", " ".join(lines or ()).lower()):
        if word in _KIND_SKIP:
            continue
        out.add(_stem(word))
        if word.endswith("ied") and len(word) > 5:
            out.add(_stem(word[:-3] + "y"))
        elif _PAST.search(word):
            out.add(_stem(_PAST.sub("", word)))
            out.add(_stem(word[:-1]))  # "managed" -> "manage"
    return out


def _duties_evidence(row, years_text):
    """
    "activity" when the role's own duty lines describe the kind of work the years name, "object" when they name only
    what that work is about (Phase 4D FINAL, C: "Booked private events" names events, not event planning), else None.
    """
    match = _KIND_PHRASE.search(str(years_text or ""))
    kind = _stems(match["kind"], _KIND_SKIP) if match else set()
    if not kind or not kind <= _duty_stems_of(tuple(row.get("details") or ())):
        return None
    # An activity ("coding", "estimating", "planning") is described by the activity itself ("estimating for commercial
    # bids", "coded inpatient charts", "planned conferences"), not by the thing it works on ("checked the codes on
    # bills", "booked private events"). Phase 4D FINAL (C): also for activity words otherwise skipped ("planning",
    # "engineering"). Words such as "service" or "support" name the work itself ("customer service") and are not asked.
    words = set(re.findall(r"[a-z0-9]+", " ".join(row.get("details") or ()).lower()))
    kind_words = re.findall(r"[a-z]+", match["kind"].lower())
    missing = [w for w in kind_words if w.endswith("ing") and len(w) >= 6 and w not in words and w[:-3] + "ed" not in words]
    if not missing:
        return "activity"
    # Only a kind of work that also names what it is about ("event planning": events) can be named by its object; a
    # one-word kind ("accounting") matched only through a shared word stem ("user accounts") is not evidence at all.
    objects = [w for w in kind_words if w not in _KIND_SKIP and not (w.endswith("ing") and len(w) >= 6)]
    return "object" if objects else None


def _duties_match(row, years_text):
    return _duties_evidence(row, years_text) == "activity"


RELATED_EXPERIENCE = "Related experience — needs confirmation."


def _years_alternative(job):
    """"alternative" when a required degree-or-experience alternative has a years path, "unclear" for an unclear
    or unresolved statement, else None (Phase 4D.2.2)."""
    for group in job.get("alternatives") or ():
        if group.get("unclear"):
            return "unclear"
        if any("years" in option or "experience" in option for option in group.get("options") or ()):
            return "alternative"
    return None


def _experience(candidate, job):
    exp = job["reading"]["experience"]
    low, high = exp.get("min_years"), exp.get("max_years")
    specific = exp.get("specific") or {}
    result = {"min_years": low, "max_years": high, "items": []}
    if exp.get("optional"):
        # Phase 4D.2: the text says which kind of optional it is (the status is unchanged).
        text = "The posting says experience is optional."
        preferred = exp.get("preferred_min_years")
        if isinstance(preferred, (int, float)):
            top = exp.get("preferred_max_years")
            span = f"{preferred:g}-{top:g} years" if isinstance(top, (int, float)) and top > preferred else \
                f"{preferred:g} {'year' if preferred == 1 else 'years'}"
            text = f"{span} of experience preferred, not required."
        elif exp.get("no_experience_required"):
            text = "The posting says no experience is required."
        result.update(status="not_required", text=text, preferred_min_years=preferred)
        return result
    if specific:
        for skill, years in specific.items():
            entry = candidate["skills"].get(skill_key(canonical_skill(skill)))
            stated = entry and entry["stated_years"]
            if stated:
                status = "meets" if stated >= years else "below"
                text = f"{skill}: the posting asks for {years}+ years; your resume states {stated:g} years."
            elif not candidate["timeline"] and candidate["education"] and not candidate.get("thin") \
                    and not candidate["uncertain_records"] and not candidate.get("unread_experience"):
                # Phase 4D.2.3: as for general years (3G.2), a profile with education and no work history at all
                # shows none of these years.
                status = "below"
                text = f"{skill}: the posting asks for {years}+ years; your profile shows no work history."
            else:
                status = "unknown"
                text = (f"{skill}: the posting asks for {years}+ years. Your resume does not state years for it, and "
                        "this app does not work out years of a skill from how long a job lasted.")
            result["items"].append({"skill": skill, "years": years, "status": status, "text": text})
    if low is None:
        alternative = _years_alternative(job)
        unconfirmed = exp.get("unconfirmed_min_years")
        if not result["items"] and not alternative and isinstance(unconfirmed, (int, float)):
            # Phase 4D.2.3 (R1): years stated without requirement or preference wording: the posting's words, needing
            # confirmation; never a requirement and never a gap.
            words = f"{unconfirmed:g} {'year' if unconfirmed == 1 else 'years'}"
            result.update(status="not_stated", unconfirmed=True, unconfirmed_years=unconfirmed,
                          text=(f"The posting mentions {words} of experience without saying they are required; this needs "
                                "confirmation from the employer."))
            return result
        if not result["items"] and alternative:
            # Phase 4D.2.2: the years are part of the degree-or-experience requirement, shown once under
            # "Education or experience"; there is no separate mandatory experience requirement.
            text = ("Experience is an alternative to the degree. There is no separate mandatory experience requirement."
                    if alternative == "alternative" else
                    "Years of experience are part of a qualification statement that needs confirmation (see Education or experience).")
            result.update(status="not_stated", text=text, covered_by_alternative=True)
        elif not result["items"]:
            result.update(status="not_stated", text="The posting does not ask for a number of years.")
        else:
            statuses = {i["status"] for i in result["items"]}
            result.update(status="below" if "below" in statuses else "unknown" if "unknown" in statuses else "meets",
                          text=result["items"][0]["text"])
        return result
    # Overall years. Phase 3G.2: four kinds of role, kept apart.
    # - Same area as the years asked for (the posting's own words, "3+
    #   years in information security", or else the job's areas): verified.
    # - No clear area in the title: counted, but not verified (as before).
    # - A neighbouring area (IT support for a security job): related
    #   experience - never verified years of the other area, so the result
    #   needs the employer's confirmation.
    # - Another area: counted only as transferable experience when the
    #   role itself shows the skills the posting asks for (Phase 3G).
    # "2+ years of professional experience" is general: every role counts.
    scope = job.get("years_scope") or {}
    general = scope.get("kind") == "general"
    job_areas = set(scope.get("areas") or ()) or set(job["areas"]["areas"])
    years_text = next((e.get("quote") for e in exp.get("evidence") or [] if e.get("rule") == "years_of_experience"), "")
    same_rows, unclear_rows, related_rows, other_rows, occupation_rows = [], [], [], [], []
    related_why = {}
    for row in candidate["timeline"]:
        volunteer = row["kind"] == "volunteer"
        if volunteer and general:
            continue
        row_areas = career_areas.areas_in_title(row.get("title") or "")
        if general:
            same_rows.append(row)
            continue
        # Phase 4D.2.4 (rules 4d21.4, M7, approved by the owner): the same broad area is not enough. A role counts as
        # verified only with evidence about the occupation or the work: (b) its title names the job's occupation or
        # the kind of work the years name, (c) its own duties describe that kind of work, or (d) it is the same
        # occupation of the shared area. Otherwise it is related experience, needing confirmation; a volunteer role
        # in the same work is related experience too (never verified, never ignored).
        # Phase 4D release preparation (F1, approved by the owner): only (b) the title or (d) the same occupation
        # verifies. A role whose own duty lines describe the work (c) is related experience that needs confirmation:
        # duty lines alone never verify years ("Welcomed volunteers at the door" is not volunteer coordination).
        def title_evidence(row=row):
            return _same_occupation(row.get("title"), job["title"], years_text)

        # Phase 4D FINAL (C): duties that name only what the work is about are related experience (needs confirmation),
        # never verified and never ignored.
        def object_only(row=row):
            return _duties_evidence(row, years_text) == "object"
        shared = {b for a in row_areas for b in job_areas
                  if a == b or career_areas._covers(a, b) or career_areas._covers(b, a)}
        if not job_areas or not row_areas:
            # Phase 4D.2.4 (M7): a role recognised as another kind of work (a security guard for a cybersecurity job, a
            # barista for a nursing job) is not comparable unless its title or duties name the job's own kind of work.
            kind = career_areas.other_occupation(row.get("title") or "")
            other_kind = bool(kind) and not row_areas and kind != career_areas.other_occupation(
                f"{job['title']} {years_text or ''}") and (job_areas or career_areas.other_occupation(job["title"]))
            titled = not other_kind and title_evidence()
            duties = not other_kind and not titled and _duties_match(row, years_text)
            if (titled or duties) and volunteer:
                related_rows.append(row)
                related_why[id(row)] = "volunteer"
            elif titled:
                same_rows.append(row)  # Phase 4D.2.3 (M7)
                occupation_rows.append(row)
            elif duties:
                related_rows.append(row)  # F1
                related_why[id(row)] = "duty_activity"
            elif not volunteer and object_only():
                related_rows.append(row)
                related_why[id(row)] = "duties"
            elif other_kind:
                if not volunteer:
                    other_rows.append(row)
            else:
                # Phase 4D.2.4 (G11): a volunteer role whose kind of work is unclear is not ignored either: its time
                # needs confirmation (never verified, never a gap by itself).
                unclear_rows.append(row)
        elif shared:
            if volunteer:
                related_rows.append(row)
                related_why[id(row)] = "volunteer"
            elif career_areas.same_occupation(shared, row.get("title") or "", job["title"], years_text or "") or title_evidence():
                same_rows.append(row)
            elif _duties_match(row, years_text):
                related_rows.append(row)  # F1
                related_why[id(row)] = "duty_activity"
            else:
                related_rows.append(row)
                related_why[id(row)] = "duties" if object_only() else "occupation"
        elif volunteer:
            continue
        elif any(a in career_areas.RELATED.get(b, set()) for a in row_areas for b in job_areas):
            related_rows.append(row)
        elif object_only():
            related_rows.append(row)
            related_why[id(row)] = "duties"
        else:
            other_rows.append(row)
    relevant_rows = same_rows + unclear_rows
    verified = _role_months(same_rows, candidate["reference"])
    relevant = _role_months(relevant_rows, candidate["reference"])
    with_related = _role_months(relevant_rows + related_rows, candidate["reference"]) if related_rows else relevant
    total = candidate["work_months"]
    need = int(low * 12)
    range_text = f"{low}-{high} years" if high else f"{low}+ years"
    # Phase 3G.2: years of a kind of work that is also a skill name ("2+
    # years of teaching experience", "of help desk or IT support
    # experience") are met by roles in that area when they add up; years
    # of a skill are never worked out from how long a job lasted, so
    # otherwise the named skill's own years decide, as before.
    if specific and scope.get("kind") == "area" and verified >= need:
        specific, result["items"] = {}, []
    if specific and set(specific) and all(i["status"] == "unknown" for i in result["items"]) and len(specific) == 1:
        text = result["items"][0]["text"]
        if with_related >= need and any(related_why.get(id(row)) == "duty_activity" for row in related_rows):
            # Phase 4D release preparation (F1): a role whose duties describe this work is named as related experience
            # (the status stays unknown: never met, never a gap, never Strong).
            text = f"{RELATED_EXPERIENCE} {text}"
            result["needs_confirmation"] = True
        result.update(status="unknown", text=text)
        return result
    # Phase 3F: plain wording ("No relevant employment duration was
    # verified" instead of "your roles cover no time").
    # Phase 3G.2: time in roles whose kind of work is unclear is named as
    # such, never called time "in this area".
    unclear = max(relevant - verified, 0)

    def in_area():
        if not job_areas and occupation_rows:
            return f"your roles in the same kind of work add up to {_months_words(verified)}" + (
                f", plus {_months_words(unclear)} in roles whose kind of work is unclear" if unclear else "")
        if not job_areas:
            return f"your roles add up to {_months_words(relevant)}" if relevant else \
                "no relevant employment duration was verified"
        if verified and unclear:
            return (f"your roles in this area add up to {_months_words(verified)}, plus {_months_words(unclear)} "
                    "in roles whose kind of work is unclear")
        if verified:
            return f"your roles in this area add up to {_months_words(verified)}"
        if unclear:
            return (f"no role in this area was verified; roles whose kind of work is unclear add up to "
                    f"{_months_words(unclear)}")
        return "no relevant employment duration was verified"
    area_words = _join_names([career_areas.label(a) for a in sorted(job_areas)], "or")
    # Phase 3G: transferable experience. A role in another area counts
    # toward a GENERAL number of years (not years of a named skill) when
    # the role itself shows a skill the posting requires - an accountant's
    # Excel work for a data job. It is never turned into years of that
    # skill, and the text says whether it counts is the employer's call.
    transfer = _transferable(candidate, job, other_rows) if not specific else []
    with_transfer = _role_months(relevant_rows + related_rows + [row for row, _ in transfer],
                                 candidate["reference"]) if transfer else 0
    if relevant >= need:
        status = "meets"
        if general:
            text = f"The posting asks for {range_text} of work experience; your roles add up to {_months_words(relevant)}."
        else:
            text = f"The posting asks for {range_text}; {in_area()}." if relevant else f"The posting asks for {range_text}."
    elif related_rows and with_related >= need:
        status = "transferable"
        roles = _join_names([f"{row['title']} role ({row.get('duration_text') or 'dates given'})" for row in related_rows], "and")
        one = len(related_rows) == 1
        whys = {related_why.get(id(row), "area") for row in related_rows}
        where = {"area": "in a related area", "occupation": "a different occupation in the same field",
                 "volunteer": "volunteer work",
                 # Phase 4D FINAL (C)
                 "duties": "work whose duties mention what this work is about, not the work itself",
                 # Phase 4D release preparation (F1)
                 "duty_activity": "work whose duties describe this kind of work; duties alone are not verified "
                                  "experience"}[whys.pop()] \
            if len(whys) == 1 else "related work"
        work_words = f"{area_words} work" if job_areas else "this kind of work"
        verified_words = f"verified {area_words} experience" if job_areas else "verified experience"
        # Phase 4D.2.4 (M7, D1): "Related experience — needs confirmation." first.
        text = (f"{RELATED_EXPERIENCE} The posting asks for {range_text} of {work_words}; {in_area()}. Your {roles} "
                f"{'is' if one else 'are'} {where}. This app does not count {'it' if one else 'them'} "
                f"as {verified_words} - whether {'it counts' if one else 'they count'} is the employer's call.")
        result["transferable"] = [{"title": row["title"], "months": _role_months([row], candidate["reference"]),
                                   "skills": [], "related_area": True} for row in related_rows]
    elif transfer and with_transfer >= need:
        status = "transferable"
        roles = _join_names([f"{row['title']} role ({row.get('duration_text') or 'dates given'})" for row, _ in transfer], "and")
        skills = _join_names(sorted({name for _, names in transfer for name in names}), "and")
        text = (f"{RELATED_EXPERIENCE} The posting asks for {range_text}; {in_area()}. Your {roles} "
                f"{'is' if len(transfer) == 1 else 'are'} in another area but used {skills}, which the posting asks for. This app counts that as related "
                f"experience - not as years of {skills} - and whether it counts is the employer's call.")
        result["transferable"] = ([{"title": row["title"], "months": _role_months([row], candidate["reference"]),
                                    "skills": [], "related_area": True} for row in related_rows] +
                                  [{"title": row["title"], "months": _role_months([row], candidate["reference"]),
                                    "skills": names} for row, names in transfer])
    elif total >= need and (other_rows or related_rows):
        status = "uncertain"
        text = (f"The posting asks for {range_text}; {in_area()}. Your other work adds up to more "
                f"({_months_words(total)}); whether that counts is the employer's call.")
    elif candidate["uncertain_records"]:
        status = "uncertain"
        text = (f"The posting asks for {range_text}; roles with exact dates add up to {_months_words(relevant)}, and "
                f"{_plural(candidate['uncertain_records'], 'role has', 'roles have')} unclear dates.")
    elif not candidate["timeline"]:
        # Phase 3G.2: a thin profile has not said enough to show a gap.
        status = "unknown" if not candidate["education"] or candidate.get("thin") or candidate.get("unread_experience") \
            else "below"
        text = (f"The posting asks for {range_text}; your profile shows no work history." if status == "below"
                else f"The posting asks for {range_text}; your resume's work history could not be read - add your roles "
                     "to your profile to compare." if candidate.get("unread_experience")
                else f"The posting asks for {range_text}; add your work history to compare.")
    else:
        status = "below"
        if other_rows or related_rows:
            text = (f"The posting asks for {range_text}; {in_area()} (other work: {_months_words(total)}, "
                    "not in this area).")
        else:
            text = f"The posting asks for {range_text}; {in_area()}."
    if status == "meets" and high and relevant > (high + 2) * 12:
        status = "above_range"
        text = f"The posting asks for {range_text}; you have more ({_months_words(relevant)}). Never a reason to hide it."
    # Phase 3G.1: the three kinds of duration, shown apart: verified (roles
    # in this area with exact dates), transferable (other roles counted as
    # related experience) and roles whose dates are unclear. Phase 3G.2: a
    # role in a neighbouring area is related experience, never verified.
    if not general and not job_areas:
        verified = _role_months(occupation_rows, candidate["reference"]) if occupation_rows else 0
    result["durations"] = {
        "verified_months": verified,
        "unclear_area_months": max(relevant - verified, 0),
        "transferable_months": sum(t["months"] for t in result.get("transferable") or []),
        "unclear_records": candidate["uncertain_records"],
    }
    result["needs_confirmation"] = status in ("transferable", "uncertain") or (
        status in ("meets", "above_range") and verified < need)
    if exp.get("internship_experience") and candidate["internships"] == 0:
        result["items"].append({"skill": None, "years": None, "status": "unknown",
                                "text": "The posting mentions prior internships; your profile shows none."})
    result.update(status=status, text=text, months=relevant)
    return result


# Phase 4D.2: where the job's level comes from, said with it (the status and
# the comparison are unchanged).
_LEVEL_SOURCE_TEXT = {
    "title": "Stated in the job title.",
    "posting": "Stated in the posting.",
    "years": "Judged from the years of experience asked for.",
}


def _level(candidate, job):
    job_level, source = job["level"], job["level_source"]
    cand = candidate["level"]
    if job_level is None:
        unclear = "Experience level not clearly stated."
        if (job["reading"]["experience"].get("level_status")) == "ambiguous":
            unclear = "Experience level not clearly stated: the job title gives a range."
        return {"status": "unknown", "job": None, "text": unclear}
    words = LEVEL_WORDS.get(job_level, "")
    where = _LEVEL_SOURCE_TEXT.get(source, "")
    # A conflict the posting reader recorded (the title and a statement, or the level and the years) is
    # said as the posting says it, never resolved here.
    conflict = next((item.get("detail") for item in job["reading"].get("conflicts") or []
                     if item.get("kind") == "experience_level" and item.get("detail")), "")
    if conflict:
        where = f"{where} {conflict}".strip()
    if cand is None:
        return {"status": "unknown", "job": words, "source": source,
                "text": f"{words}. {where} Add your experience level to compare.".replace("  ", " ")}
    diff = job_level - cand
    if abs(diff) <= 0.5:
        status, text = "aligned", f"{words} - matches your level."
    elif 0.5 < diff <= 1:
        status, text = "stretch", f"{words} - one step above your level."
    elif diff > 1:
        status, text = "above", f"{words} - well above your level."
    elif -1 <= diff < -0.5:
        status, text = "below", f"{words} - one step below your level."
    else:
        status, text = "well_below", f"{words} - well below your level."
    return {"status": status, "job": words, "source": source, "candidate_source": candidate["level_source"],
            "text": f"{text} {where}".strip()}


_MAJOR_FAMILIES = [
    {"computer science", "computer engineering", "software engineering", "information technology", "information systems",
     "computer information systems", "data science", "cybersecurity", "computing"},
    {"data science", "statistics", "mathematics", "applied mathematics", "computer science", "economics", "analytics"},
    {"business administration", "business", "finance", "accounting", "economics", "marketing", "management"},
    {"nursing", "health sciences", "public health"},
    {"biology", "bioinformatics", "computational biology", "chemistry"},
    {"electrical engineering", "computer engineering"},
]
_KNOWN_MAJORS = set().union(*_MAJOR_FAMILIES)


def _major_fit(job_majors, candidate_majors):
    wanted = [m for m in job_majors if m in _KNOWN_MAJORS]
    mine = [str(m or "").lower().strip() for m in candidate_majors if m]
    if not wanted:
        return None
    # Phase 4D FINAL (display): fields in capitals where a field is named ("The posting names Accounting", "IT").
    named = ", ".join(_field_name(w) for w in wanted)
    if not mine:
        return {"status": "unknown", "text": f"The posting names {named}; your profile does not show a field of study."}
    for m in mine:
        if any(w in m or m in w for w in wanted):
            return {"status": "meets", "text": f"Your field ({_field_name(m)}) is one the posting names."}
    for m in mine:
        if any(m in fam and w in fam for fam in _MAJOR_FAMILIES for w in wanted):
            return {"status": "related", "text": f"Your field ({_field_name(m)}) is related to {named}."}
    return {"status": "different", "text": f"The posting names {named}; your field is {_field_name(mine[0])}."}


def _month_text(value):
    if not value:
        return "not stated"
    year, month = value
    if month is None:
        return str(year)
    return f"{('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')[month - 1]} {year}"


# ---- Phase 4D.2.1: degree-or-experience alternatives (the written rule is in
# docs/PHASE4D21_ALTERNATIVE_QUALIFICATIONS.md, section 5). Each path is met,
# not met (the evidence is complete and shows it is not) or unknown.
_DEGREE_WORDS = {"associate": "associate degree", "bachelor": "bachelor's degree", "master": "master's degree",
                 "phd": "PhD", "any": "degree"}
_FIELD_ABBREVIATIONS = {"it": "information technology", "cs": "computer science", "is": "information systems"}
# Phase 4D.2.4 (D2): common abbreviations in capitals, every other word in title case ("Degree in IT", "HVAC Technology").
_FIELD_DISPLAY = {"it": "IT", "cs": "CS", "hr": "HR", "hvac": "HVAC", "gis": "GIS", "ux": "UX", "ui": "UI", "mis": "MIS",
                  "cis": "CIS", "ai": "AI", "ml": "ML", "ems": "EMS", "esl": "ESL", "stem": "STEM", "cnc": "CNC", "cad": "CAD",
                  "erp": "ERP", "seo": "SEO", "ehs": "EHS", "bsn": "BSN"}
_SMALL_WORDS = {"and", "of", "in", "or", "the", "for"}


def _field_name(field):
    if field in _FIELD_DISPLAY or field == "is":
        return _FIELD_DISPLAY.get(field, "IS")
    return " ".join(_FIELD_DISPLAY.get(w) or (w if w in _SMALL_WORDS else w[:1].upper() + w[1:]) for w in field.split())


def _same_field(mine, wanted):
    mine = _FIELD_ABBREVIATIONS.get(mine, mine)
    wanted = _FIELD_ABBREVIATIONS.get(wanted, wanted)
    if mine == wanted or re.search(r"\b" + re.escape(wanted) + r"\b", mine) or re.search(r"\b" + re.escape(mine) + r"\b", wanted):
        return True
    return any(mine in family and wanted in family for family in _MAJOR_FAMILIES)


# Phase 4D.2.3 (rules 4d21.3, M6): the field a posting names. The same field meets it; a related field (same family,
# or the same distinctive word) meets it only when the posting accepts related fields; another field never does.
_GENERIC_FIELD_WORDS = {"of", "and", "in", "the", "science", "sciences", "studies", "technology", "management",
                        "administration", "arts", "applied", "engineering", "general", "&"}
_RELATED_OK = re.compile(r"\b(?:closely\s+)?(?:related|similar|relevant|equivalent|allied|associated|other)\s+(?:technical\s+|"
                         r"quantitative\s+|scientific\s+)?(?:fields?|disciplines?|areas?|majors?|subjects?|programs?|areas of study)\b",
                         re.IGNORECASE)


# Phase 4D.2.3 (M6): the fields of study the field rule can judge, in families of related fields (a general list of
# common degree fields; used only to decide whether a degree's field meets a field the posting names). Two fields this
# list knows that share no family are different; a field it does not know is never judged (needs confirmation).
_FIELD_FAMILIES = _MAJOR_FAMILIES + [
    {"music", "music education", "music performance", "fine arts", "art", "studio art", "art history", "theater", "theatre",
     "film", "dance", "graphic design", "photography", "visual arts", "performing arts", "painting", "sculpture", "drawing",
     "ceramics", "illustration", "animation"},
    {"english", "history", "philosophy", "literature", "linguistics", "religious studies", "classics", "art history",
     "foreign languages", "spanish", "french", "humanities", "liberal arts", "museum studies", "archival studies"},
    {"communications", "communication", "journalism", "public relations", "media studies", "marketing", "english"},
    {"psychology", "sociology", "political science", "anthropology", "social work", "criminal justice", "criminology",
     "international relations", "economics", "public policy", "human services", "social sciences"},
    {"education", "early childhood education", "elementary education", "secondary education", "special education",
     "music education"},
    {"engineering", "mechanical engineering", "civil engineering", "chemical engineering", "industrial engineering",
     "aerospace engineering", "electrical engineering", "biomedical engineering", "environmental engineering",
     "computer engineering", "materials science"},
    {"physics", "chemistry", "geology", "environmental science", "astronomy", "earth science", "mathematics",
     "biochemistry"},
    {"biology", "biochemistry", "microbiology", "neuroscience", "kinesiology", "exercise science", "nutrition", "nursing",
     "health sciences", "public health", "pharmacy", "biomedical engineering"},
    {"architecture", "interior design", "urban planning", "landscape architecture", "civil engineering"},
    {"hospitality management", "hospitality", "culinary arts", "tourism", "business administration"},
    {"agriculture", "agricultural science", "forestry", "environmental science", "animal science"},
    {"supply chain management", "logistics", "operations management", "business administration", "industrial engineering"},
    {"human resources", "business administration", "management", "psychology"},
    # Phase 4D.2.4 (M8): more fields this app knows, so a degree in a clearly different field is a gap and a degree in
    # a neighbouring field needs confirmation.
    {"medical assisting", "respiratory therapy", "radiologic technology", "radiography", "sonography",
     "diagnostic medical sonography", "dental hygiene", "dental assisting", "physical therapy", "occupational therapy",
     "medical laboratory science", "clinical laboratory science", "medical laboratory technology", "surgical technology",
     "emergency medical services", "paramedicine", "pharmacy technology", "health information management",
     "health information technology", "nursing", "health sciences", "kinesiology", "exercise science", "athletic training",
     "nutrition", "dietetics", "speech-language pathology", "audiology", "public health", "pharmacy"},
    {"library science", "library and information science", "information science", "archival studies", "museum studies"},
    {"hvac", "hvac technology", "automotive technology", "welding", "welding technology", "electrical technology",
     "construction management", "construction technology", "industrial maintenance", "machining", "machine tool technology",
     "manufacturing technology", "engineering technology"},
    {"paralegal studies", "legal studies", "law", "criminal justice", "pre-law"},
    {"social work", "human services", "counseling", "psychology", "child development", "family studies",
     "early childhood education"},
    {"aviation", "aeronautics", "aviation maintenance", "aerospace engineering"},
    {"fire science", "emergency management", "public safety", "criminal justice"},
    {"accounting", "finance", "economics", "business administration"},
]
_KNOWN_FIELDS = set().union(*_FIELD_FAMILIES)
# A kind of field, not a field ("a quantitative field", "a technical discipline"): never judged by the field rule.
_FIELD_CATEGORIES = re.compile(r"^(?:a\s+)?(?:quantitative|technical|scientific|stem|relevant|analytical|appropriate|applicable|"
                               r"similar|comparable|science|sciences|technology|engineering or science|numerate|"
                               r"[\w-]+[- ]related)$", re.IGNORECASE)


def _named_fields(fields):
    return [str(f).lower() for f in fields or [] if f and not _FIELD_CATEGORIES.match(str(f).strip())]


def _field_stems(field):
    return {w[:6] for w in re.findall(r"[a-z]+", field.lower()) if w not in _GENERIC_FIELD_WORDS}


def _exact_field(mine, wanted):
    mine = _FIELD_ABBREVIATIONS.get(mine, mine)
    wanted = _FIELD_ABBREVIATIONS.get(wanted, wanted)
    return mine == wanted or bool(re.search(r"\b" + re.escape(wanted) + r"\b", mine)) or \
        bool(re.search(r"\b" + re.escape(mine) + r"\b", wanted))


def _related_field(mine, wanted):
    mine = _FIELD_ABBREVIATIONS.get(mine, mine)
    wanted = _FIELD_ABBREVIATIONS.get(wanted, wanted)
    return any(mine in family and wanted in family for family in _FIELD_FAMILIES) or \
        bool(_field_stems(mine) & _field_stems(wanted))


def _record_major(record):
    """The field of a degree record: its major, or a field this app knows written in its own text ("B.S. Computer
    Science, Example University" typed on the profile)."""
    major = str(record.get("major") or "").strip()
    if major:
        return major
    text = str(record.get("text") or "").lower()
    found = [m for m in _KNOWN_FIELDS if re.search(rf"\b{re.escape(m)}\b", text)]
    return max(found, key=len) if found else ""


def _field_outcome(major, fields, related_ok):
    """met / not_met / unknown for a degree whose field the posting names (M6)."""
    major = str(major or "").lower().strip()
    if not major:
        return "unknown"
    if any(_exact_field(major, f) for f in fields):
        return "met"
    if any(_related_field(major, f) for f in fields):
        return "met" if related_ok else "unknown"
    # Another field: not met only when this app knows both fields and they are in different families; when it cannot
    # judge the relation, the employer must confirm (never a gap the evidence does not support).
    known = _FIELD_ABBREVIATIONS.get(major, major) in _KNOWN_FIELDS and all(
        _FIELD_ABBREVIATIONS.get(f, f) in _KNOWN_FIELDS for f in fields)
    return "not_met" if known else "unknown"


def _option_words(option, detail, completed=False):
    if "degree" in option:
        words = _DEGREE_WORDS.get(option["degree"], "degree")
        if completed:
            words = "completed " + words  # Phase 4D.2.3: the posting asks for a completed degree
        fields = [f for f in (detail or {}).get("fields") or []]
        if fields:
            words += " in " + " or ".join(_field_name(f) if not _FIELD_CATEGORIES.match(str(f).strip()) else f"a {f} field"
                                          for f in fields)
        if "years" in option:
            words += " with " + _years_words(option["years"], (detail or {}).get("kind"))
        return words
    if option.get("education") == "equivalent":
        return "equivalent education"
    if "years" in option:
        return _years_words(option["years"], (detail or {}).get("kind"))
    if option.get("experience") == "combination":
        return "an equivalent combination of education and experience"
    return "equivalent experience"


def _years_words(years, kind):
    number = f"{years:g} {'year' if years == 1 else 'years'}"
    return f"{number} of {kind + ' ' if kind else ''}experience"


def _alternative_words(group, completed=False):
    details = group.get("option_details") or [{} for _ in group["options"]]
    paths = [_option_words(option, detail, completed) for option, detail in zip(group["options"], details)]
    text = " or ".join(paths)
    return text[:1].upper() + text[1:] + "."


_COMPLETED_WORDS = re.compile(r"\b(?:completed|hold|holds|holding|earned|conferred|graduated|finished)\b", re.IGNORECASE)
_ENROLLED_WORDS = re.compile(
    r"\b(?:currently enrolled|enrolled students?|students? (?:currently )?enrolled|in progress|pursuing|working toward|"
    r"students? graduating|expected graduation|current students?)\b", re.IGNORECASE)


def _degree_path(level, fields, candidate, job, enrollment_ok=False, completed_required=False, related_ok=False):
    """
    met / not_met / unknown for an education option, from the profile's own records.
    Phase 4D.2.2 (M1): a degree in progress meets the option only when the posting accepts
    enrolment in its own words, or the job is an internship and the posting does not ask for a
    completed degree. An internship alone never turns an unfinished degree into a completed one.
    """
    need = 1 if level == "any" else _LEVEL_RANK.get(level, 2)
    records_ = [r for r in candidate["education"] if r["level"] in _LEVEL_RANK]
    if not records_:
        return "unknown"
    outcomes = []
    for record in records_:
        if _LEVEL_RANK[record["level"]] < need:
            outcomes.append("not_met")
        elif record["status"] == "in_progress" and not (enrollment_ok or (job["level"] == 0 and not completed_required)):
            outcomes.append("not_met")  # an expected degree is not a completed one
        elif record["status"] not in ("completed", None, "in_progress"):
            outcomes.append("not_met")
        elif fields:
            major = _record_major(record).lower()
            if not major:
                outcomes.append("unknown")
            else:
                outcomes.append(_field_outcome(major, fields, related_ok))
        else:
            outcomes.append("met")
    return "met" if "met" in outcomes else "unknown" if "unknown" in outcomes else "not_met"


def _years_path(years, detail, candidate, job):
    """met / not_met / unknown for a years option: the Phase 3G.2 comparison of the years alone."""
    text = (detail or {}).get("text") or ""
    reading = dict(job["reading"])
    reading["experience"] = {"min_years": years, "max_years": None, "specific": {},
                             "evidence": [{"rule": "years_of_experience", "quote": text}]}
    scope = _years_scope(reading)
    if scope is None and (detail or {}).get("kind") == "professional":
        scope = {"kind": "general", "areas": [], "text": text}
    result = _experience(candidate, dict(job, reading=reading, years_scope=scope))
    if result.get("status") in ("meets", "above_range") and not result.get("needs_confirmation"):
        return "met"
    if result.get("status") == "transferable":
        return "related"  # Phase 4D.2.4 (M7): related experience reaches the years; it needs confirmation
    return "not_met" if result.get("status") == "below" else "unknown"


def _unplaced_item(candidate, job, group, quote):
    """
    Phase 4D FINAL (D): a degree and years named in one statement whose relation is not read. Decided only when every
    reading agrees: the degree and the years both met (met whether both are required or either is), or neither met
    (not met either way); otherwise it needs confirmation. None when it stays undecided.
    """
    named = group.get("named") or []
    if len(named) != 2:
        return None
    degree_option, years_option = named
    degree_detail, years_detail = (group.get("named_details") or [{}, {}])[:2]
    edu_reading = job["reading"].get("education") or {}
    completed = edu_reading.get("status") == "completed" or bool(_COMPLETED_WORDS.search(quote))
    enrollment_ok = edu_reading.get("status") == "pursuing" or bool(_ENROLLED_WORDS.search(quote))
    fields = _named_fields((degree_detail or {}).get("fields"))
    degree = _degree_path(degree_option["degree"], fields, candidate, job, enrollment_ok, completed, bool(_RELATED_OK.search(quote)))
    years = _years_path(years_option["years"], years_detail, candidate, job) if "years" in years_option else "unknown"
    soft = group.get("class") == "preferred"
    if degree == "met" and years == "met":
        outcome, status, path = ("Met: your profile shows both the degree and the years named here, so it is met however the "
                                 "posting relates them."), "meets", "degree"
    elif degree == "not_met" and years == "not_met":
        outcome, status, path = ("Your profile shows neither the degree nor the years named here, so it is not met however "
                                 "the posting relates them."), "preferred_only" if soft else "gap", None
        if soft:
            outcome += " The posting lists it as preferred, not required."
    else:
        return None
    return {"topic": "degree", "status": status, "kind": "alternative", "requirement": quote, "outcome_text": outcome,
            "text": f"The posting says: “{quote}” {outcome}", "path": path, "paths": [], "unresolved": True,
            "completed_required": completed}


def _alternative_item(candidate, job, group):
    soft = group.get("class") == "preferred"
    if group.get("unclear") and group.get("named"):
        decided = _unplaced_item(candidate, job, group, (group.get("evidence") or {}).get("quote") or "")
        if decided is not None:
            return decided
    if group.get("unclear"):
        quote = (group.get("evidence") or {}).get("quote") or ""
        if group.get("unresolved"):
            # Phase 4D.2.2 (G12): the conservative fallback.
            outcome = ("This app could not interpret this requirement reliably; it needs confirmation from the employer. "
                       "It is neither counted as met nor as a gap.")
        else:
            outcome = "The wording is unclear; this requirement needs confirmation from the employer."
        return {"topic": "degree", "status": "alternative", "kind": "unclear", "requirement": quote, "outcome_text": outcome,
                "text": f"The posting says: “{quote}” {outcome}", "path": None, "paths": [],
                "unresolved": bool(group.get("unresolved"))}
    quote = (group.get("evidence") or {}).get("quote") or ""
    edu_reading = job["reading"].get("education") or {}
    enrollment_ok = edu_reading.get("status") == "pursuing" or bool(_ENROLLED_WORDS.search(quote)) \
        or bool((job["reading"].get("eligibility") or {}).get("enrollment_required"))
    completed_required = bool(group.get("completed_required")) or edu_reading.get("status") == "completed" \
        or bool(_COMPLETED_WORDS.search(quote))
    related_ok = bool(_RELATED_OK.search(quote))
    details = group.get("option_details") or [{} for _ in group["options"]]
    fields = sorted(set(_named_fields([f for d in details for f in (d or {}).get("fields") or []])))
    stated_majors = _named_fields(edu_reading.get("majors"))
    stated_degree = (edu_reading.get("level") or "any", stated_majors) if edu_reading.get("required") != "preferred" and (
        edu_reading.get("level") not in (None, "any") or stated_majors) else None
    paths = []
    for option, detail in zip(group["options"], details):
        parts = []
        if "degree" in option:
            named = _named_fields((detail or {}).get("fields")) or fields
            degree = _degree_path(option["degree"], named, candidate, job, enrollment_ok, completed_required, related_ok)
            if degree == "met" and not named and (detail or {}).get("field_unread"):
                degree = "unknown"  # Phase 4D.2.4 (M8): a discipline named but not read needs confirmation
            if degree == "met" and not named and option["degree"] == "any" and stated_degree is not None:
                # Phase 4D FINAL (A): a degree path with no level or field of its own, while the posting names a more
                # specific required degree: met only when that degree is met too, otherwise it needs confirmation
                # (the posting's degree is never borrowed to decide the path, and never ignored).
                if _degree_path(stated_degree[0], stated_degree[1], candidate, job, enrollment_ok, completed_required,
                                related_ok) != "met":
                    degree = "unknown"
            parts.append(degree)
        if option.get("education") == "equivalent" or option.get("experience") in ("equivalent", "combination"):
            parts.append("unknown")  # this app does not decide what counts as equivalent
        if "years" in option:
            parts.append(_years_path(option["years"], detail, candidate, job))
        outcome = "not_met" if "not_met" in parts else "met" if parts and all(p == "met" for p in parts) else \
            "related" if "related" in parts and all(p in ("met", "related") for p in parts) else "unknown"
        education_side = "degree" in option or "education" in option
        experience_side = "years" in option or "experience" in option
        kind = "combined" if education_side and experience_side else "degree" if education_side else "experience"
        paths.append({"text": _option_words(option, detail, completed_required), "kind": kind, "status": outcome})
    requirement = _alternative_words(group, completed_required)
    met = [p for p in paths if p["status"] == "met"]
    if met:
        path = next(k for k in ("degree", "experience", "combined") if any(p["kind"] == k for p in met))
        status = "meets"
        outcome_text = {"degree": "Met through your qualifying degree.",
                        "experience": "Met through your comparable experience.",
                        "combined": "Met through your degree and experience together."}[path]
    elif paths and all(p["status"] == "not_met" for p in paths):
        path, status = None, "gap"
        outcome_text = "Your profile does not show either qualification path."
        if soft:
            status = "preferred_only"
            outcome_text += " The posting lists it as preferred, not required."
    else:
        path, status = None, "alternative"
        outcome_text = "More information is needed to verify either qualification path."
        if all(p["status"] in ("related", "not_met") for p in paths):
            # Phase 4D.2.4 (M7, D1): only related experience could meet it.
            outcome_text = RELATED_EXPERIENCE
    return {"topic": "degree", "status": status, "kind": "alternative", "requirement": requirement,
            "outcome_text": outcome_text, "text": f"{requirement} {outcome_text}", "path": path, "paths": paths,
            "completed_required": completed_required}


def _education(candidate, job):
    reading = job["reading"]
    alternative = next((g for g in job.get("alternatives") or () if g.get("class") == "required"), None) \
        or next(iter(job.get("alternatives") or ()), None)
    edu_reading = reading.get("education") or {}
    # Phase 4D.2.2: an alternative is read even when the posting accepts current students (M1 decides).
    if alternative:
        items = [_alternative_item(candidate, job, alternative)]
        # Phase 4D.2.3 (M6): when the alternative's degree path names a field, the path has judged it; no second,
        # possibly contradicting field line.
        judged = any((d or {}).get("fields") for d in alternative.get("option_details") or [])
        majors = _major_fit(edu_reading.get("majors") or [], [r.get("major") for r in candidate["education"]]) \
            if edu_reading.get("level") and not judged else None
        if majors:
            items.append({"topic": "field", **majors})
        # The rest (GPA, graduation dates) as before.
        # Phase 4D FINAL (B): a separately established alternative decides the degree requirement; a degree statement
        # this app could not read is not repeated under it.
        rest = dict(edu_reading, level=None, required=None if edu_reading.get("required") == "unresolved" else edu_reading.get("required"))
        return items + _education(candidate, dict(job, alternatives=(), reading=dict(reading, education=rest)))
    edu = reading.get("education") or {}
    items = []
    records_ = candidate["education"]
    level = edu.get("level")
    required = edu.get("required")
    status = edu.get("status")
    known = [r for r in records_ if r["level"] in _LEVEL_RANK]
    if level:
        need = 1 if level == "any" else _LEVEL_RANK.get(level, 2)
        level_words = {"associate": "an associate degree", "bachelor": "a bachelor's degree", "master": "a master's degree",
                       "phd": "a doctorate"}.get(level, "a degree")
        if status == "completed":
            # Phase 4D.2.3: "a completed bachelor's degree" when the posting asks for completion.
            level_words = "a completed " + level_words.split(" ", 1)[1]
        soft = required == "preferred"
        if status == "pursuing":
            current = [r for r in known if r["status"] == "in_progress"]
            if any(_LEVEL_RANK[r["level"]] >= need for r in current):
                outcome, text = "meets", f"The posting asks for students working toward {level_words}; your profile shows one in progress."
            elif current:
                outcome, text = "gap", f"The posting asks for students working toward {level_words}; yours in progress is a different level."
            elif candidate["enrolled"]:
                outcome, text = "meets", "The posting asks for current students; your expected graduation date is in the future."
            elif known:
                outcome, text = "gap", "The posting asks for current students; your profile shows no studies in progress."
            else:
                outcome, text = "unknown", "The posting asks for current students; your profile does not show your studies."
        else:
            done = [r for r in known if r["status"] in ("completed", None)]
            going = [r for r in known if r["status"] == "in_progress" and _LEVEL_RANK[r["level"]] >= need]
            if any(_LEVEL_RANK[r["level"]] >= need for r in done):
                outcome, text = "meets", f"The posting asks for {level_words}; your profile shows one."
            elif going:
                outcome = "in_progress"
                text = (f"The posting asks for {level_words}; yours is expected "
                        f"{_month_text(_month_value(going[0].get('end')))} (an expected degree is not a completed one).")
            elif required in ("or_equivalent_experience", "alternative"):
                outcome, text = "alternative", (f"The posting asks for {level_words} or equivalent experience. This app does not "
                                                "decide what counts as equivalent.")
            elif known:
                outcome, text = "gap", f"The posting asks for {level_words}; your profile shows a different level."
            else:
                outcome, text = "unknown", (f"The posting asks for {level_words}; your profile does not show your education "
                                            "in a form this app can read (degrees from other countries are not converted).")
            if outcome == "in_progress" and job["level"] == 0 and status != "completed":
                outcome = "meets"  # Phase 4D.2.2 (M1): not when the posting asks for a completed degree
        named = _named_fields(edu.get("majors"))
        field_decided = False
        if named and outcome == "meets":
            # Phase 4D.2.3 (M6): a degree in another field never meets a field the posting names.
            related_ok = any(_RELATED_OK.search(e.get("quote") or "") for e in edu.get("evidence") or [])
            records_level = [r for r in known if _LEVEL_RANK[r["level"]] >= need]
            results = [(_field_outcome(_record_major(r), named, related_ok), r) for r in records_level]
            best = next((x for x in results if x[0] == "met"), None) or next((x for x in results if x[0] == "unknown"), None) \
                or (results[0] if results else ("unknown", {}))
            field_words = " or ".join(_field_name(f) for f in named)
            major = _record_major(best[1]) if best[1] else ""
            asked = f"The posting asks for {level_words} in {field_words}"
            if best[0] == "not_met":
                outcome, text = "gap", f"{asked}; your degree is in {_field_name(major.lower())}."
            elif best[0] == "unknown":
                outcome = "unknown"
                text = (f"{asked}; whether your field ({_field_name(major.lower())}) counts needs confirmation from the employer."
                        if major else f"{asked}; your profile does not show the field of your degree.")
            else:
                # The level sentence stays (it may say more, e.g. studies in progress); the field is added to it.
                text = f"{text.rstrip('.')}; the posting names {field_words}, and your field is {_field_name(major.lower())}."
            field_decided = True
        elif not named and outcome == "meets" and edu.get("field_unread"):
            # Phase 4D.2.4 (M8): the posting names a discipline this app could not read; never met by the level alone.
            outcome = "unknown"
            text = (f"The posting asks for {level_words} in a field of study this app could not read; whether yours "
                    "qualifies needs confirmation from the employer.")
            field_decided = True
        if soft and outcome in ("gap", "in_progress"):
            outcome = "preferred_only"
            text += " The posting lists it as preferred, not required."
        items.append({"topic": "degree", "status": outcome, "text": text})
        majors = None if field_decided else _major_fit(edu.get("majors") or [], [r.get("major") for r in records_])
        if majors:
            items.append({"topic": "field", **majors})
    elif edu.get("required") == "unresolved":
        # Phase 4D FINAL (B): the posting names a degree this app could not read: its words, needing confirmation; never
        # met and never a gap, and it blocks Strong (M9).
        quote = next((e.get("quote") for e in edu.get("evidence") or [] if e.get("rule") == "degree_unresolved"), "") or ""
        items.append({"topic": "degree", "status": "unknown", "unresolved": True, "requirement": quote,
                      "text": f"The posting says: “{quote}” This app could not read this degree requirement reliably; it "
                              "needs confirmation from the employer. It is neither counted as met nor as a gap."})
    elif (reading.get("eligibility") or {}).get("enrollment_required"):
        # Phase 3F: "Currently enrolled in a degree program" with no degree
        # level named. The same comparison as a "pursuing" degree above.
        if candidate["enrolled"] or any(r["status"] == "in_progress" for r in known):
            outcome, text = "meets", "The posting asks for current students; your profile shows studies in progress."
        elif known:
            outcome, text = "gap", "The posting asks for current students; your profile shows no studies in progress."
        else:
            outcome, text = "unknown", "The posting asks for current students; your profile does not show your studies."
        items.append({"topic": "degree", "status": outcome, "text": text})
    if edu.get("min_gpa"):
        items.append({"topic": "gpa", "status": "unknown",
                      "text": f"The posting asks for a GPA of {edu['min_gpa']}; GPA is not part of your profile."})
    window = reading.get("graduation_window")
    if window:
        start, end = _month_value(window.get("from")), _month_value(window.get("to"))
        mine = candidate["expected_graduation"]
        if mine is None:
            completed = sorted((_month_value(r.get("end")) for r in records_ if r["status"] == "completed" and r.get("end")),
                               key=lambda v: (v[0], v[1] or 0), reverse=True)
            mine = completed[0] if completed else None
        span = f"{_month_text(start)} - {_month_text(end)}"
        if mine is None:
            outcome, text = "unknown", f"The posting asks for graduation between {span}; your profile has no graduation date."
        elif mine[1] is None:
            inside = start and end and start[0] <= mine[0] <= end[0]
            outcome = "uncertain" if inside else "gap"
            text = (f"The posting asks for graduation between {span}; your profile gives only the year {mine[0]}."
                    if inside else f"The posting asks for graduation between {span}; yours is {mine[0]}.")
        else:
            value = mine[0] * 12 + mine[1]
            lo = start[0] * 12 + (start[1] or 1) if start else None
            hi = end[0] * 12 + (end[1] or 12) if end else None
            inside = (lo is None or value >= lo) and (hi is None or value <= hi)
            outcome = "meets" if inside else "gap"
            text = f"The posting asks for graduation between {span}; yours is {_month_text(mine)}."
        items.append({"topic": "graduation", "status": outcome, "text": text, "quote": window.get("quote")})
    if edu.get("returning_student"):
        items.append({"topic": "returning", "status": "unknown",
                      "text": "The posting mentions returning students; whether you return is not part of your profile."})
    return items


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

_TITLE_STOP = {"the", "and", "of", "for", "a", "an", "to", "in", "i", "ii", "iii", "intern", "internship", "junior",
               "senior", "sr", "jr", "entry", "level", "new", "grad", "graduate", "co-op", "coop", "lead", "staff", "remote"}


def _title_words(text):
    words = set()
    for word in re.findall(r"[a-z0-9+#]+", (text or "").lower()):
        if word in _TITLE_STOP or len(word) < 2:
            continue
        for suffix in ("ing", "er", "s"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                break
        words.add(word)
    return words


def _pref(status, text, **extra):
    return {"status": status, "label": PREFERENCE_STATUS_LABELS[status], "text": text, **extra}


def _clean(values):
    return [" ".join(str(v).split()) for v in (values or []) if isinstance(v, str) and v.strip()]


def _titles_pref(prefs, job, career):
    titles = _clean(prefs.get("preferred_job_titles"))
    if not titles:
        return _pref("not_set", "")
    words = _title_words(job["title"])
    if not words:
        return _pref("unknown", "The posting has no title.")
    best = None
    for title in titles:
        mine = _title_words(title)
        if mine and mine <= words:
            return _pref("aligned", f'The title matches "{title}".')
        if mine & words:
            best = best or title
    if best:
        return _pref("partial", f'The title shares words with "{best}".')
    if career["status"] in ("aligned", "related"):
        return _pref("partial", "Not one of your preferred titles, but in your career areas.")
    return _pref("conflict", "Not one of your preferred titles.")


def _areas_pref(prefs, career):
    if not _clean(prefs.get("career_areas")):
        return _pref("not_set", "")
    status = career["status"]
    mapping = {"aligned": "aligned", "related": "partial", "transferable": "partial", "background": "partial",
               "different": "conflict",
               "unknown": "unknown"}
    return _pref(mapping[status], career["text"])


def _level_pref(prefs, level):
    saved = prefs.get("experience_level")
    if saved not in _EXPERIENCE_LEVELS:
        return _pref("not_set", "")
    mapping = {"aligned": "aligned", "stretch": "partial", "below": "partial", "above": "conflict",
               "well_below": "conflict", "unknown": "unknown"}
    return _pref(mapping[level["status"]], level["text"])


def _tech_pref(prefs, units, mentioned, candidate):
    wanted = [canonical_skill(t) for t in _clean(prefs.get("preferred_technologies"))]
    if not wanted:
        return _pref("not_set", "")
    asked = {skill_key(n): n for u in units for n in u["names"]}
    named = {skill_key(n): n for u in mentioned for n in u["names"]}
    if not asked and not named:
        return _pref("unknown", "The posting names no technologies this app recognizes.")
    hit = [w for w in wanted if skill_key(w) in asked]
    if hit:
        return _pref("aligned", f"The posting asks for {', '.join(hit)}.", matched=hit)
    near = [w for w in wanted if skill_key(w) in named]
    near += [w for w in wanted if any(skill_relation(w, n) in ("related", "supports") or skill_relation(n, w) == "supports"
                                       for n in list(asked.values()) + list(named.values()))]
    if near:
        return _pref("partial", f"The posting mentions {', '.join(dict.fromkeys(near))} or something close.")
    return _pref("conflict", "The posting does not mention your preferred technologies.")


_INTERN_TYPES = {"Internship", "Co-op", "Research assistantship"}


def _employment_pref(prefs, job):
    wanted = set(_clean(prefs.get("employment_types")))
    if not wanted:
        return _pref("not_set", "")
    stated = [e["value"] for e in job["reading"]["employment_types"]]
    details = job["search_details"]
    if details.get("contract_time") == "full_time" and "Full-time" not in stated:
        stated.append("Full-time")
    if details.get("contract_time") == "part_time" and "Part-time" not in stated:
        stated.append("Part-time")
    intern = bool(set(stated) & _INTERN_TYPES) or job["level"] == 0
    if wanted & set(stated):
        return _pref("aligned", f"The posting says {', '.join(sorted(wanted & set(stated)))}.")
    if "Internship" in wanted and intern:
        kind = next((s for s in stated if s in _INTERN_TYPES), "an internship")
        if kind == "an internship" and job["reading"]["experience"].get("level_kind") == "student":
            # Phase 4D.2.1: a student position ("Student Assistant") is not called an internship.
            kind = "a student position"
        return _pref("aligned" if kind in ("Internship", "an internship") else "partial", f"The posting is {kind}.")
    if stated:
        return _pref("conflict", f"The posting says {', '.join(stated)}; you chose {', '.join(sorted(wanted))}.")
    if wanted <= {"Internship"} and not intern:
        return _pref("conflict", "Not described as an internship; you chose Internship.")
    return _pref("unknown", "The posting does not say full-time or part-time.")


def _location_pref(prefs, job):
    places = [p for p in _clean(prefs.get("preferred_locations")) if p.lower() not in ("remote", "anywhere")]
    if not places:
        return _pref("not_set", "")
    reading = job["reading"]["location"]
    arrangements = reading.get("arrangements") or []
    restrictions = reading.get("restrictions") or []
    job_place = job["place"]
    parsed = [(p, locations.parse_place(p)) for p in places]
    remote_only = arrangements == ["Remote"] or (job_place and job_place["remote"] and not arrangements)
    if remote_only:
        states = [r["value"] for r in restrictions if r.get("kind") == "state"]
        if states:
            codes = {locations._state_code(s) for s in states}
            hit = [p for p, place in parsed if place and place["state"] in codes]
            if hit:
                return _pref("aligned", f"Remote, limited to {', '.join(states)} - includes {hit[0]}.")
            return _pref("unknown", f"Remote, limited to {', '.join(states)}. Only you know where you can work from.")
        limit = next((r["value"] for r in restrictions), None)
        if limit:
            return _pref("unknown", f"Remote, limited to {limit}. Only you know where you can work from.")
        return _pref("unknown", "Remote. The posting does not say where you can work from.")
    if not job_place or not (job_place["city"] or job_place["state"]):
        return _pref("unknown", "The posting gives no location this app can read.")
    results = [(p, locations.compare(place, job_place)) for p, place in parsed]
    for p, result in results:
        if result in ("same_city", "same_state_whole"):
            return _pref("aligned", f"{locations.place_words(job_place)} matches {p}.")
    for p, result in results:
        if result == "same_state":
            return _pref("partial", f"{locations.place_words(job_place)} is in the same state as {p} (distance not checked).")
    if all(result == "different" for _, result in results):
        extra = " The posting mentions relocation." if reading.get("relocation") else ""
        return _pref("conflict", f"{locations.place_words(job_place)} is not one of your locations.{extra}")
    return _pref("unknown", f"Could not compare {job['location_text']} with your locations.")


def _location_note(job):
    """Where a remote job may be done from, when the posting limits it (shown whatever the preferences)."""
    reading = job["reading"]["location"]
    restrictions = [r["value"] for r in reading.get("restrictions") or [] if r.get("value")]
    if not restrictions:
        return None
    return f"Remote, limited to {', '.join(restrictions)} by the posting. Only you know whether that includes you."


def _arrangement_pref(prefs, job):
    wanted = _clean(prefs.get("work_arrangements"))
    if not wanted:
        return _pref("not_set", "")
    arrangements = job["reading"]["location"].get("arrangements") or []
    if not arrangements:
        return _pref("unknown", "The posting does not say remote, hybrid or onsite.")
    hit = [a for a in arrangements if a in wanted]
    if hit and len(hit) == len(arrangements):
        days = job["reading"]["location"].get("office_days")
        extra = f" ({days} days a week in the office)" if days and "Hybrid" in hit else ""
        return _pref("aligned", f"The posting says {', '.join(hit)}{extra}.")
    if hit:
        return _pref("partial", f"The posting mentions {', '.join(arrangements)}; you chose {', '.join(wanted)}.")
    return _pref("conflict", f"The posting says {', '.join(arrangements)}; you chose {', '.join(wanted)}.")


_INDUSTRY_WORDS = {
    "healthcare": r"health|hospital|clinic|medical|patient|nurs",
    "finance": r"bank|financ|capital|invest|fund|insurance|payments?",
    "education": r"school|universit|education|learning|student|teach",
    "technology": r"software|technology|cloud|platform|saas",
    "government": r"government|federal|county|city of|public sector",
    "retail": r"retail|store|shop|e-?commerce|grocer",
    "media": r"media|news|publishing|streaming|entertainment",
}


def _industry_pref(prefs, job):
    wanted = _clean(prefs.get("preferred_industries"))
    if not wanted:
        return _pref("not_set", "")
    text = f"{job['company']} {job['text_lower']}".lower()
    for industry in wanted:
        word = industry.lower()
        pattern = _INDUSTRY_WORDS.get(word, re.escape(word))
        if re.search(pattern, text):
            return _pref("aligned", f"The posting mentions {industry.lower()} words.")
    return _pref("unknown", "The posting does not say which industry it is in.")


def _excluded_pref(prefs, job, mode="exclude"):
    words = _clean(prefs.get("excluded_keywords"))
    if not words:
        return _pref("not_set", "")
    found = []
    for word in words:
        pattern = rf"(?<![a-z0-9]){re.escape(word.lower())}(?![a-z0-9])"
        if re.search(pattern, job["title"].lower()):
            found.append({"word": word, "where": "title"})
        elif re.search(pattern, job["text_lower"]):
            found.append({"word": word, "where": "description"})
    if found:
        text = "; ".join(f'"{f["word"]}" is in the {f["where"]}' for f in found)
        where = ("Left out of your main list (under Filtered out) - never deleted." if mode == "exclude"
                 else "Shown with a warning and ranked lower.")
        return _pref("conflict", f"{text}. {where}", matched=found)
    return _pref("aligned", "None of your excluded keywords appear.")


# ---------------------------------------------------------------------------
# The match
# ---------------------------------------------------------------------------

ALL_COMPONENTS = ("evidence", "career", "qualifications", "preferences")


def match(candidate, job, detail=False, components=ALL_COMPONENTS):
    """
    One job against one candidate. detail=False gives the compact
    result for lists; detail=True adds requirement-by-requirement
    explanations, quotes and evidence (single-job views only).
    components: for the offline comparison of rankings only; the app
    always uses all of them.
    """
    reading = job["reading"]
    units = job["units"]
    required = [u for u in units if u["class"] == "required"]
    preferred = [u for u in units if u["class"] == "preferred"]
    basis = "required" if required else ("named" if job["mentioned"] else "none")
    basis_units = required if required else job["mentioned"]
    if "evidence" not in components:
        candidate = _flat(candidate)
    req_results = [_evaluate_unit(candidate, u, detail) for u in basis_units]
    pref_results = [_evaluate_unit(candidate, u, detail) for u in preferred]
    other_results = ([_evaluate_unit(candidate, u, detail) for u in job["mentioned"]]
                     if detail and basis == "required" else [])
    req = _count(req_results)
    pref = _count(pref_results)

    career = career_areas.alignment(candidate["areas"], job["areas"], job["title"])
    experience = _experience(candidate, job)
    level = _level(candidate, job)
    education = _education(candidate, job)
    prefs = candidate["preferences"]
    modes = candidate.get("preference_modes") or DEFAULT_PREFERENCE_MODES
    preferences = {
        "preferred_job_titles": _titles_pref(prefs, job, career),
        "career_areas": _areas_pref(prefs, career),
        "experience_level": _level_pref(prefs, level),
        "preferred_technologies": _tech_pref(prefs, units, job["mentioned"], candidate),
        "employment_types": _employment_pref(prefs, job),
        "preferred_locations": _location_pref(prefs, job),
        "work_arrangements": _arrangement_pref(prefs, job),
        "preferred_industries": _industry_pref(prefs, job),
        "excluded_keywords": _excluded_pref(prefs, job, modes["excluded_keywords"]),
    }

    # Gaps: requirements the profile clearly does not meet (absence of
    # information is never a gap).
    gaps = []
    if "qualifications" in components:
        if experience.get("status") == "below":
            gaps.append(experience["text"])
        for item in education:
            if item["status"] in ("gap", "in_progress") and item["topic"] in ("degree", "graduation"):
                gaps.append(item["text"])
        if level["status"] == "above" and experience.get("status") != "below":
            gaps.append(f"This is a {level['job'].lower()} role; your level is lower.")
    # Phase 3G.2: what is unknown, in three kinds kept apart - what the
    # posting does not state, what this app could not verify, and stated
    # years of experience that need the employer's confirmation (shown
    # once, on the experience row, never as "not stated in the posting").
    unknowns = []
    unable, not_stated = [], []
    if req["review"]:
        unable.append(_plural(req["review"], "requirement needs review", "requirements need review"))
    if experience.get("status") in ("uncertain", "unknown") and experience.get("min_years") is not None:
        unknowns.append("Experience could not be compared exactly")
    for item in education:
        if item["status"] in ("unknown", "uncertain"):
            unknowns.append(item["text"])
            unable.append(item["text"])
    if reading.get("conflicts"):
        unknowns.append("The posting contradicts itself (for example its level and the years it asks for)")
        unable.append("The posting contradicts itself (for example its level and the years it asks for)")
    if req["review"]:
        unknowns.insert(0, unable[0])

    location_note = _location_note(job)
    if location_note:
        unknowns.append(location_note)
        not_stated.append(location_note)
    experience_confirm = bool(experience.get("min_years") is not None and (
        experience.get("needs_confirmation") or experience.get("status") == "unknown"))
    unknown_groups = [group for group in (
        {"key": "not_stated", "title": "Not stated in the posting", "items": not_stated},
        {"key": "unable_to_verify", "title": "Unable to verify", "items": unable},
        {"key": "experience", "title": "Experience needs confirmation",
         "items": [experience["text"]] if experience_confirm else [], "shown_with": "experience"},
    ) if group["items"]]
    hard_conflicts = [f for f in HARD_PREFERENCES if preferences[f]["status"] == "conflict"]
    soft_conflicts = [f for f in PREFERENCE_FIELDS if f not in HARD_PREFERENCES and f != "excluded_keywords"
                      and preferences[f]["status"] == "conflict"]
    keyword_matches = preferences["excluded_keywords"].get("matched") or []
    use_prefs = "preferences" in components
    excluded_by = keyword_matches if modes["excluded_keywords"] == "exclude" else []
    warned_by = keyword_matches if modes["excluded_keywords"] == "warn" else []
    # Strict ("only") conflicts filter the job out of the main list;
    # every other clear conflict with a hard preference is flexible.
    strict_conflicts = [f for f in hard_conflicts if f in STRICT_CAPABLE and modes.get(f) == "only"]
    flexible_conflicts = [f for f in hard_conflicts if f not in strict_conflicts]

    eligibility = [{"topic": s.get("topic"), "quote": (s.get("evidence") or {}).get("quote") or s.get("quote")}
                   for s in (reading.get("eligibility") or {}).get("statements") or []]

    insufficient_reason = None
    nothing_read = not units and not job["mentioned"] and reading["experience"].get("min_years") is None \
        and not reading.get("education")
    if nothing_read and job["words"] < MIN_DESCRIPTION_WORDS:
        insufficient_reason = "The posting has too little text to compare."
    elif nothing_read and not job["areas"]["areas"]:
        insufficient_reason = "The posting does not say what it asks for."
    elif candidate["empty"]:
        insufficient_reason = "Your profile has no skills, resume or career areas yet."

    thin = bool(candidate.get("thin"))
    technical = _technical_label(req, career["status"] if "career" in components else "unknown",
                                 gaps, insufficient_reason, components, job, experience, education, level, thin)
    # Phase 3F: the label is the match on qualifications (skills,
    # experience, education, career area and level). Preference conflicts
    # are a separate dimension (ranked lower, or filtered when strict).
    label = technical
    # The Phase 3E label (a hard conflict replaced the label), kept for the
    # offline comparison of rankings only.
    label_3e = technical
    if use_prefs and technical in ("strong", "good", "review") and hard_conflicts:
        label_3e = "preference_conflict"
    filtered_by = strict_conflicts if use_prefs else []
    flexible = (flexible_conflicts if use_prefs else []) + (["excluded_keywords"] if use_prefs and warned_by else [])

    reasons = _reasons(label, technical, req, pref, career, gaps, flexible, filtered_by, preferences,
                       insufficient_reason, basis)
    coverage = {
        "basis": basis,
        "required": req,
        "preferred": pref,
        "text": _coverage_text(req, basis),
        "preferred_text": f"{pref['covered']} of {pref['total']} preferred skills matched" if pref["total"] else "",
        "review_text": _plural(req["review"], "requirement needs review", "requirements need review") if req["review"] else "",
    }
    summary = {status: 0 for status in PREFERENCE_STATUSES}
    for value in preferences.values():
        summary[value["status"]] += 1

    profile_hints = _profile_hints(candidate, experience, req_results, thin) if "qualifications" in components else []

    result = {
        "rules_version": MATCHING_RULES_VERSION,
        "catalog_version": CATALOG_VERSION,
        "label": label,
        "label_text": LABELS[label],
        "technical_label": technical,
        "technical_label_text": LABELS[technical],
        "label_3e": label_3e,
        "excluded": bool(excluded_by),
        "excluded_by": excluded_by,
        # Phase 3F: strict preferences broken (the job is under "Filtered
        # out"), keywords that only warn, and the flexible conflicts.
        "filtered": bool(filtered_by),
        "filtered_by": filtered_by,
        "warned_by": warned_by,
        "flexible_conflicts": flexible,
        "coverage": coverage,
        "career": {"status": career["status"], "label": career["label"], "job_areas": career["job_areas"]},
        "level": {"status": level["status"], "job": level.get("job")},
        "experience_status": experience.get("status"),
        # Phase 3G.1: the years asked for are met only with related work or
        # roles whose kind or dates are unclear - shown as "Experience needs
        # confirmation", never as a gap.
        "experience_needs_confirmation": bool(experience.get("needs_confirmation")),
        # Phase 3G.2: what would make this comparison more reliable (a
        # thin profile, or years asked for with no work history to compare).
        "profile_hints": profile_hints,
        "gaps": len(gaps),
        "review": req["review"],
        "preferences": {f: {"status": v["status"], "label": v["label"]} for f, v in preferences.items()},
        "preference_summary": summary,
        "preference_conflicts": hard_conflicts,
        "soft_preference_mismatches": soft_conflicts,
        "eligibility_topics": sorted({e["topic"] for e in eligibility if e["topic"]}),
        "location_note": location_note,
        "reasons": reasons[:3],
        "insufficient": bool(insufficient_reason),
        # The skills the posting names (names only), for filtering lists.
        "job_skills": _job_skill_names(required, preferred, job),
        # Phase 3G: the candidate's skills that meet a requirement, required
        # first - what a job card shows as "Matched" (never a posting option
        # the candidate does not have).
        "matched_skills": _matched_names(req_results, pref_results),
    }
    if detail:
        result.update({
            "requirements": req_results,
            "preferred_requirements": pref_results,
            "other_mentions": other_results,
            "experience": experience,
            "level_detail": level,
            "education": education,
            "career_detail": career,
            "preference_detail": preferences,
            "eligibility": eligibility,
            "gap_list": gaps,
            "unknowns": unknowns,
            "unknown_groups": unknown_groups,
            "reasons": reasons,
            "insufficient_reason": insufficient_reason,
            "evidence_note": ("Skills only in a keyword list need your review before they count. Ignored evidence and "
                              "skills you excluded are not used."),
        })
    tier = LABEL_ORDER[technical]
    result["_order"] = {
        "excluded": bool(excluded_by),
        # Phase 3E semantics (any excluded keyword; the 3E label), for the
        # 3E policies and the reproduction of the 3E results.
        "keyword": bool(keyword_matches),
        "label": LABEL_ORDER[label_3e],
        "label_3e": LABEL_ORDER[label_3e],
        "technical": tier,
        # Phase 3F: out of the main list (strict filter or excluded keyword).
        "hidden": bool(excluded_by) or bool(filtered_by),
        # One label step lower for a job with any flexible conflict.
        "tier_flex": tier + (1 if flexible and tier <= LABEL_ORDER["review"] else 0),
        # One label step lower per flexible conflict, never below the step
        # just after "Worth reviewing" (Limited stays Limited).
        "tier_steps": min(tier + len(flexible), LABEL_ORDER["preference_conflict"])
        if flexible and tier <= LABEL_ORDER["review"] else tier,
        "flex_conflicts": len(flexible),
        "level_fit": _LEVEL_FIT.get(level["status"], 2),
        "career": career_areas.ALIGNMENT_ORDER[career["status"]] if "career" in components else 0,
        "gaps": len(gaps),
        # Phase 3G.2: a skill a thin profile does not show is unknown, not missing.
        "missing": (0 if thin else req["missing"]) + req["excluded"] + req["review"],
        "covered": req["covered"],
        "verified": req["verified"],
        "preferred_covered": pref["covered"],
        "pref_aligned": summary["aligned"] if "preferences" in components else 0,
        "pref_conflicts": (len(hard_conflicts) + len(soft_conflicts)) if "preferences" in components else 0,
        "hard_conflicts": len(hard_conflicts) if "preferences" in components else 0,
    }
    return result


_LEVEL_FIT = {"aligned": 0, "stretch": 1, "below": 1, "unknown": 2, "above": 3, "well_below": 3}


def _flat(candidate):
    """Every skill as a plain listed skill (comparison input C only)."""
    flat = dict(candidate)
    flat["skills"] = {k: {**v, "strength": "listed" if v["strength"] or v["in_profile"] else None, "excluded": False}
                      for k, v in candidate["skills"].items()}
    flat["_have"] = [(k, v) for k, v in flat["skills"].items() if v["strength"]]
    flat["_memo"] = {}
    return flat


def _matched_names(req_results, pref_results, limit=6):
    names, seen = [], set()
    for result in req_results + pref_results:
        for name in result.get("matched") or []:
            key = skill_key(name)
            if key not in seen:
                seen.add(key)
                names.append(canonical_skill(name))
    return names[:limit]


def _job_skill_names(required, preferred, job, limit=15):
    names, seen = [], set()
    for name in [n for u in required + preferred + job["mentioned"] for n in u["names"]]:
        key = skill_key(name)
        if key not in seen:
            seen.add(key)
            names.append(canonical_skill(name))
    return names[:limit]


def _profile_hints(candidate, experience, req_results, thin):
    """
    Phase 3G.2: what information would improve the comparison - never a
    statement that the person lacks something. Only for a thin profile,
    or a posting that asks for years when no work history is saved.
    """
    hints = []
    low, high = experience.get("min_years"), experience.get("max_years")
    if low is not None and not candidate["timeline"]:
        years = f"{low}-{high} years" if high else f"{low}+ years"
        hints.append(f"If you have work history, add it (job titles and dates): the posting asks for {years}, and no "
                     "saved role can be compared yet.")
    if not thin:
        return hints
    unknown = [r["text"] for r in req_results if r["outcome"] == "none"]
    if len(unknown) == 1:
        hints.append(f"If you have {unknown[0]}, add it to your skills or resume. It is not assumed missing - your "
                     "profile does not show it yet.")
    elif unknown:
        hints.append(f"Add the ones you have to your skills or resume: {_join_names(unknown[:3], 'and')}"
                     f"{' (and others the posting names)' if len(unknown) > 3 else ''}. None is assumed missing - "
                     "your profile does not show them yet.")
    if not candidate["projects"]:
        hints.append("Add a project, course or role that shows this kind of work, so your skills can be checked "
                     "against something you did.")
    if not candidate["areas"]["targets"]:
        hints.append("Choose the career areas you want, so jobs in your direction come first.")
    return hints


def _technical_label(req, career, gaps, insufficient, components, job, experience, education, level, thin=False):
    """The label before preferences (exact conditions in docs/PHASE3E_RANKING_POLICY.md)."""
    if insufficient:
        return "insufficient"
    n, covered, verified = req["total"], req["covered"], req["verified"]
    use_career = "career" in components
    aligned = career == "aligned" or not use_career
    near = career in ("aligned", "related") or not use_career
    if use_career and career == "different":
        return "limited"
    if len(gaps) >= 2:
        return "limited"
    all_covered = n > 0 and covered == n
    half = n > 0 and covered * 2 >= n
    # A posting that contradicts itself (entry level and 5+ years) is
    # never more than Worth reviewing until someone checks it.
    contradictory = bool(job["reading"].get("conflicts"))
    settled = experience.get("status") != "uncertain"
    # Phase 3G.2: Strong also needs the years the posting asks for to be
    # verified (not met only with related work or roles of unclear kind),
    # and a profile with enough to compare.
    # Phase 4D.2.1: likewise a degree-or-experience requirement neither path
    # of which could be verified ("More information is needed").
    confirmed = not experience.get("needs_confirmation") and not any(item["status"] == "alternative" for item in education)
    # Phase 4D.2.3 (T8): nor years the posting requires that this app could not compare (years of a named skill), nor a
    # degree requirement whose outcome is unknown (no readable degree, or a field the employer must confirm).
    confirmed = confirmed and not (experience.get("min_years") is not None and experience.get("status") == "unknown") \
        and not any(item.get("topic") == "degree" and item["status"] == "unknown" for item in education)
    if aligned and n >= 2 and all_covered and verified * 2 >= n and not gaps and settled and confirmed \
            and not contradictory and not thin:
        return "strong"
    other_checks = any(item["status"] == "meets" for item in education) or experience.get("status") == "meets" \
        or level["status"] == "aligned"
    level_fits = level["status"] in ("aligned", "unknown")
    # "Good" also needs: a related (not the same) area only at your level;
    # one named skill only with the same area and level; and no years the
    # posting asks for that you have only in another field.
    good_skills = (n >= 2 and half) or (n == 1 and half and aligned and level_fits) or \
        (n == 0 and aligned and other_checks)
    if near and not gaps and good_skills and (aligned or level_fits) and settled and not contradictory:
        return "good"
    # Phase 3G.1: a job in an area your target work only carries over to
    # needs something to compare ("transferable" with no skills named is
    # not worth reviewing ahead of your own area).
    # Phase 3G.2: with a thin profile, skills it does not show are unknown,
    # so a job in your own area stays worth reviewing however many it names.
    if (covered >= 1 or (n == 0 and career not in ("unknown", "transferable")) or (aligned and (n <= 3 or thin))) \
            and len(gaps) <= 1:
        return "review"
    return "limited"


def _coverage_text(req, basis):
    if basis == "none" or not req["total"]:
        return "The posting names no skills this app recognizes"
    # Phase 3G: "qualifications", like the explanation - an "or" group
    # ("Python or Java") is one qualification, not two skills.
    noun = "required qualifications" if basis == "required" else "skills the posting names"
    if req["total"] == 1:
        noun = "required qualification" if basis == "required" else "skill the posting names"
    return f"{req['covered']} of {req['total']} {noun} matched"


def _reasons(label, technical, req, pref, career, gaps, flexible, filtered_by, preferences, insufficient, basis):
    reasons = []
    if insufficient:
        return [insufficient]
    if filtered_by:
        names = ", ".join(PREFERENCE_NAMES[f].lower() for f in filtered_by)
        reasons.append(f"Filtered out: it breaks your strict {names} preference.")
    elif flexible:
        names = ", ".join(PREFERENCE_NAMES[f].lower() for f in flexible)
        reasons.append(f"Ranked lower: it conflicts with your {names} preference.")
    reasons.append(career["text"])
    if req["total"]:
        line = _coverage_text(req, basis)
        if req["verified"]:
            line += f" ({req['verified']} shown in your work, projects or studies)"
        reasons.append(line + ".")
    reasons.extend(gaps)
    if req["review"]:
        reasons.append(_plural(req["review"], "requirement needs", "requirements need") + " your review.")
    if pref["total"]:
        reasons.append(f"{pref['covered']} of {pref['total']} preferred skills matched.")
    return reasons


# ---------------------------------------------------------------------------
# Caches: derived data only, in this process, keyed by content
# ---------------------------------------------------------------------------

_LOCK = threading.Lock()
_JOB_CACHE = OrderedDict()
# Phase 3G.1: 2048 thrashed at 5,000 saved jobs - a list request reads the
# postings in order, so a least-recently-used cache smaller than the list
# misses every time (warm Discover list 3.3 s, Dashboard 2.5 s). 6144 keeps
# 5,000 jobs cached; measured about 9-10 MB per 1,000 synthetic postings
# (more for long real ones).
_JOB_CACHE_SIZE = 6144
_CANDIDATE = {"key": None, "value": None, "results": OrderedDict()}
_RESULT_CACHE_SIZE = 8192


def clear_caches(candidate_only=False):
    """Forget derived candidate data (called when the profile or resume changes or is removed)."""
    with _LOCK:
        _CANDIDATE.update(key=None, value=None, results=OrderedDict())
        if not candidate_only:
            _JOB_CACHE.clear()


def candidate_for(profile, reference_date=None):
    reference_date = reference_date or date.today().isoformat()
    key = candidate_fingerprint(profile, reference_date[:7])
    with _LOCK:
        if _CANDIDATE["key"] == key:
            return _CANDIDATE["value"], key
    value = build_candidate(profile, reference_date)
    with _LOCK:
        _CANDIDATE.update(key=key, value=value, results=OrderedDict())
    return value, key


def job_for(job):
    key = job_fingerprint(job)
    with _LOCK:
        if key in _JOB_CACHE:
            _JOB_CACHE.move_to_end(key)
            return _JOB_CACHE[key], key
    value = build_job(job)
    with _LOCK:
        _JOB_CACHE[key] = value
        while len(_JOB_CACHE) > _JOB_CACHE_SIZE:
            _JOB_CACHE.popitem(last=False)
    return value, key


def match_saved(candidate, candidate_key, job, detail=False):
    """match() with the job read once per distinct text and compact results kept per candidate."""
    built, job_key = job_for(job)
    if detail:
        return match(candidate, built, detail=True)
    with _LOCK:
        results = _CANDIDATE["results"] if _CANDIDATE["key"] == candidate_key else None
        if results is not None and job_key in results:
            return results[job_key]
    result = match(candidate, built)
    with _LOCK:
        if _CANDIDATE["key"] == candidate_key:
            results = _CANDIDATE["results"]
            results[job_key] = result
            while len(results) > _RESULT_CACHE_SIZE:
                results.popitem(last=False)
    return result


def cache_sizes():
    with _LOCK:
        return {"jobs": len(_JOB_CACHE), "candidate": int(_CANDIDATE["key"] is not None),
                "results": len(_CANDIDATE["results"])}
