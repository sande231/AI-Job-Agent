"""
Local career trends (Phase 3F): what a chosen set of saved postings asks
for, counted on this server from the posting reader's results. No AI.

Counting rules:
  - distinct postings: a repost (same company, title and description,
    another link) counts once;
  - a skill counts once per posting, after aliases are merged (JS and
    JavaScript are one), however often the posting repeats it;
  - required and preferred are counted separately; a skill that is one
    of several accepted options ("Python or Java") is counted as named,
    and the option count is shown next to it;
  - every figure says how many postings it is out of; fewer than
    SMALL_SAMPLE postings get a warning, and the scope is always named.
    It describes these postings, never "the job market".
"""

import hashlib
import re

from services import career_areas, job_matching
from services.skill_catalog import canonical_skill, skill_key

TRENDS_VERSION = "3f.1"
SMALL_SAMPLE = 10
TOP = 12

YEARS_BUCKETS = (("No number of years stated", None, None), ("Under 2 years", 0, 2), ("2 to 4 years", 2, 5),
                 ("5 years or more", 5, 1000))
EDUCATION_LABELS = {
    "high_school": "High school or equivalent", "associate": "Associate degree", "bachelor": "Bachelor's degree",
    "master": "Master's degree", "doctorate": "Doctorate", "certificate": "Certificate", "diploma": "Diploma",
}

_SPACES = re.compile(r"\s+")


def _norm(text):
    return _SPACES.sub(" ", (text or "").strip().lower())


def posting_key(job):
    """Same company, title and description = the same posting (a repost under another link)."""
    data = "\x1f".join((_norm(job.get("company")), _norm(job.get("title")), _norm(job.get("description"))))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def distinct_postings(jobs):
    seen, out, reposts = set(), [], 0
    for job in jobs:
        key = posting_key(job)
        if key in seen:
            reposts += 1
            continue
        seen.add(key)
        out.append(job)
    return out, reposts


def _skills_of(built):
    """({required key: name}, {preferred key: name}, {required key: True if only as one option})."""
    required, preferred, option_only = {}, {}, {}
    for unit in built["units"]:
        target = required if unit["class"] == "required" else preferred
        for name in unit["names"]:
            canonical = canonical_skill(name)
            key = skill_key(canonical)
            target.setdefault(key, canonical)
            if unit["class"] == "required":
                alone = unit["type"] in ("skill", "all")
                option_only[key] = option_only.get(key, True) and not alone
    for key in required:
        preferred.pop(key, None)  # required wins when a posting names it in both places
    return required, preferred, option_only


def _bucket(min_years):
    for label, low, high in YEARS_BUCKETS:
        if low is None:
            if min_years is None:
                return label
        elif min_years is not None and low <= min_years < high:
            return label
    return YEARS_BUCKETS[0][0]


def _rows(counter, names, total, limit=TOP):
    rows = [{"name": names[key], "count": count, "of": total, "text": f"{count} of {total}"}
            for key, count in counter.items()]
    rows.sort(key=lambda r: (-r["count"], r["name"].lower()))
    return rows[:limit]


def _tally(counter, key):
    counter[key] = counter.get(key, 0) + 1


def trends(jobs, candidate=None, scope_label="these postings"):
    """Counts over the given saved postings (dicts with title, company, description, location)."""
    postings, reposts = distinct_postings(jobs)
    total = len(postings)
    names = {}
    required, preferred, options = {}, {}, {}
    missing = {}
    years, education, employment, arrangement, areas = {}, {}, {}, {}, {}
    no_skills = 0
    for job in postings:
        built, _ = job_matching.job_for(job)
        reading = built["reading"]
        req, pref, option_only = _skills_of(built)
        if not req and not pref:
            no_skills += 1
        for key, name in {**req, **pref}.items():
            names.setdefault(key, name)
        for key in req:
            _tally(required, key)
            if option_only.get(key):
                _tally(options, key)
            if candidate is not None:
                outcome = job_matching.skill_outcome(candidate, names[key])["outcome"]
                if outcome not in ("supported",):
                    _tally(missing, (key, "listed" if outcome == "self_reported" else "none"))
        for key in pref:
            _tally(preferred, key)
        _tally(years, _bucket((reading.get("experience") or {}).get("min_years")))
        level = (reading.get("education") or {}).get("level")
        _tally(education, EDUCATION_LABELS.get(level, "No degree level stated") if level else "No degree level stated")
        types = [t.get("value") for t in reading.get("employment_types") or [] if t.get("value")]
        for value in types or ["Not stated"]:
            _tally(employment, value)
        stated = list((reading.get("location") or {}).get("arrangements") or reading.get("work_arrangements") or [])
        for value in stated or ["Not stated"]:
            _tally(arrangement, value)
        for key in (built.get("areas") or {}).get("areas") or []:
            _tally(areas, career_areas.label(key))

    required_rows = _rows(required, names, total)
    for row in required_rows:
        key = skill_key(canonical_skill(row["name"]))
        if options.get(key):
            row["as_option"] = options[key]
            row["note"] = f"{options[key]} of these accept it as one of several options"
    gaps = []
    if candidate is not None:
        for key, count in required.items():
            unshown = missing.get((key, "none"), 0)
            listed = missing.get((key, "listed"), 0)
            if unshown or listed:
                gaps.append({"name": names[key], "count": count, "of": total, "no_evidence": unshown,
                             "listed_only": listed, "text": f"{count} of {total} postings require it; "
                             + ("your profile shows no evidence of it" if unshown else "it is only in your skills list")})
        gaps.sort(key=lambda r: (-r["count"], r["name"].lower()))

    def plain(counter):
        rows = [{"name": k, "count": v, "of": total, "text": f"{v} of {total}"} for k, v in counter.items()]
        rows.sort(key=lambda r: (-r["count"], r["name"]))
        return rows

    warning = None
    if total == 0:
        warning = "No postings in this scope yet."
    elif total < SMALL_SAMPLE:
        warning = (f"Only {total} posting{'s' if total != 1 else ''} - too few to show a pattern. "
                   "Treat these counts as a summary of these postings only.")
    example = required_rows[0] if required_rows else None
    return {
        "version": TRENDS_VERSION,
        "scope": scope_label,
        "postings": total,
        "reposts_merged": reposts,
        "postings_without_skills": no_skills,
        "small_sample": total < SMALL_SAMPLE,
        "warning": warning,
        "headline": (f"{example['count']} of {total} postings in {scope_label} require {example['name']}."
                     if example else ""),
        "note": f"Counts describe {scope_label} only, not the job market. Each posting counts once; reposts are merged.",
        "required_skills": required_rows,
        "preferred_skills": _rows(preferred, names, total),
        "skills_to_review": gaps[:TOP],
        "experience": plain(years),
        "education": plain(education),
        "employment_types": plain(employment),
        "work_arrangements": plain(arrangement),
        "career_areas": plain(areas),
        "uses_ai": False,
    }
