"""
Local career trends (Phase 3F): what a chosen set of saved postings asks
for, counted on this server from the posting reader's results. No AI.

Counting rules:
  - distinct postings: a repost (same company, title and description,
    another link) counts once;
  - a skill counts once per posting, after aliases are merged (JS and
    JavaScript are one), however often the posting repeats it;
  - required and preferred are counted separately. Phase 3G: a posting
    that requires a skill outright and one that accepts it as one of
    several options ("Python or Java") are counted apart - "6 postings
    require Python and 2 more accept it as an option";
  - a skill is "not yet shown in your profile" only where it is needed:
    an option is never listed when the profile already meets its group
    another way (Java is no gap for a Python user in "Python or Java");
  - every figure says how many postings it is out of; fewer than
    SMALL_SAMPLE postings get a warning, and the scope is always named.
    It describes these postings, never "the job market".
"""

import hashlib
import re

from services import career_areas, job_matching
from services.skill_catalog import canonical_skill, skill_key

TRENDS_VERSION = "3g.2"  # 3g.2 (Phase 3G.1): your evidence on each skill row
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


def one_per_opportunity(jobs, opportunity_of):
    """
    Phase 4B: keep one posting per confirmed opportunity (several sources
    of one job count once). opportunity_of(job) -> (opportunity id,
    whether this posting represents it). The representative is kept when
    it is among the jobs, otherwise the first of them; the order of the
    jobs is unchanged. Returns (jobs, number of extra sources left out).
    """
    chosen = {}
    for job in jobs:
        opportunity, representative = opportunity_of(job)
        if opportunity not in chosen or representative:
            if opportunity not in chosen or not chosen[opportunity][1]:
                chosen[opportunity] = (job["id"], representative)
    kept = [job for job in jobs if chosen[opportunity_of(job)[0]][0] == job["id"]]
    return kept, len(jobs) - len(kept)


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
                alone = unit["type"] in ("skill", "all", "ambiguous")
                option_only[key] = option_only.get(key, True) and not alone
    for key in required:
        preferred.pop(key, None)  # required wins when a posting names it in both places
    return required, preferred, option_only


def _gaps_of(built, candidate):
    """{required key: ("none" | "listed", True if only as an unmet option)} for one posting.

    A group the profile already meets with evidence ("Python or Java" for a
    Python user) gives no gap for its other options.
    """
    gaps = {}
    for unit in built["units"]:
        if unit["class"] != "required":
            continue
        option = unit["type"] in ("any", "at_least")
        if option and job_matching.unit_outcome(candidate, unit) == "supported":
            continue
        for name in unit["names"]:
            key = skill_key(canonical_skill(name))
            outcome = job_matching.skill_outcome(candidate, name)["outcome"]
            if outcome == "supported":
                continue
            kind = "listed" if outcome == "self_reported" else "none"
            before = gaps.get(key)
            gaps[key] = (kind, option and (before is None or before[1]))
    return gaps


EVIDENCE_OF = {"supported": "verified", "self_reported": "listed"}


def _bucket(min_years):
    for label, low, high in YEARS_BUCKETS:
        if low is None:
            if min_years is None:
                return label
        elif min_years is not None and low <= min_years < high:
            return label
    return YEARS_BUCKETS[0][0]


def _accept(n):
    return "accepts" if n == 1 else "accept"


def _postings(n):
    return f"{n} posting{'s' if n != 1 else ''}"


def _rows(counter, names, total, limit=TOP):
    rows = [{"name": names[key], "count": count, "of": total, "text": f"{count} of {total}"}
            for key, count in counter.items()]
    rows.sort(key=lambda r: (-r["count"], r["name"].lower()))
    return rows[:limit]


def _tally(counter, key):
    counter[key] = counter.get(key, 0) + 1


PLACES = (("recommended", "in Recommended"), ("other", "in Other saved"),
          ("filtered", "filtered out (kept under Other saved > Filtered out)"),
          ("applications", "moved to Applications"))


def scope_text(places, total, reposts):
    """Which saved postings a count covers - why it can differ from the visible lists."""
    counted = {key: places.get(key, 0) for key, _ in PLACES}
    parts = [f"{counted[key]} {words}" for key, words in PLACES if counted[key]]
    text = f"{_postings(total)} counted"
    if parts:
        text += ": " + ", ".join(parts)
    if reposts:
        text += f"; {reposts} repeated {'posting' if reposts == 1 else 'postings'} merged"
    return text + ". Skipped search results are never saved, so they are not counted."


def trends(jobs, candidate=None, scope_label="these postings", place_of=None, opportunity_of=None):
    """Counts over the given saved postings (dicts with title, company, description, location).

    place_of(job) -> "recommended" | "other" | "filtered" | "applications"
    says where each posting is shown, to explain the scope.
    """
    grouped = 0
    if opportunity_of is not None:
        jobs, grouped = one_per_opportunity(jobs, opportunity_of)
    postings, reposts = distinct_postings(jobs)
    reposts += grouped
    total = len(postings)
    names = {}
    required, preferred, options = {}, {}, {}
    missing, missing_option = {}, {}
    places = {}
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
        if place_of is not None:
            _tally(places, place_of(job))
        for key in req:
            _tally(required, key)
            if option_only.get(key):
                _tally(options, key)
        if candidate is not None:
            for key, (kind, as_option) in _gaps_of(built, candidate).items():
                names.setdefault(key, req.get(key) or key)
                _tally(missing_option if as_option else missing, (key, kind))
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

    # Phase 3G: required outright vs accepted as one of several options.
    required_rows = []
    for key, count in required.items():
        as_option = options.get(key, 0)
        mandatory = count - as_option
        row = {"name": names[key], "count": count, "of": total, "text": f"{count} of {total}",
               "mandatory": mandatory, "as_option": as_option}
        if as_option:
            row["note"] = (f"{mandatory} {'requires' if mandatory == 1 else 'require'} it outright; {as_option} more {_accept(as_option)} it as one of several options"
                           if mandatory else (f"All {count} accept it as one of several options, none require it outright" if count > 1 else "It is accepted as one of several options, not required outright"))
        required_rows.append(row)
    required_rows.sort(key=lambda r: (-r["count"], -r["mandatory"], r["name"].lower()))
    required_rows = required_rows[:TOP]
    gaps = []
    if candidate is not None:
        for key in sorted({k for k, _ in missing} | {k for k, _ in missing_option}):
            kinds = [kind for kind in ("none", "listed") if missing.get((key, kind)) or missing_option.get((key, kind))]
            need = sum(missing.get((key, kind), 0) for kind in kinds)
            maybe = sum(missing_option.get((key, kind), 0) for kind in kinds)
            if need and maybe:
                asked = f"{need} of {total} postings {'requires' if need == 1 else 'require'} it and {maybe} more {_accept(maybe)} it as an option"
            elif need:
                asked = f"{need} of {total} postings {'requires' if need == 1 else 'require'} it"
            else:
                asked = f"{maybe} of {total} postings {_accept(maybe)} it as one of several options (you do not meet that choice another way)"
            where = "your profile shows no evidence of it" if "none" in kinds else "it is only in your skills list"
            gaps.append({"name": names[key], "count": need + maybe, "of": total, "required": need, "as_option": maybe,
                         "no_evidence": need + maybe if "none" in kinds else 0,
                         "listed_only": need + maybe if "none" not in kinds else 0,
                         "text": f"{asked}; {where}"})
        gaps.sort(key=lambda r: (-r["required"], -r["count"], r["name"].lower()))

    # Phase 3G.1: your evidence on each skill row, for the compact table -
    # verified (a project, role or study shows it), listed only, or none.
    # A related skill or one left out of matching counts as none.
    preferred_rows = _rows(preferred, names, total)
    if candidate is not None:
        for row in required_rows + preferred_rows:
            outcome = job_matching.skill_outcome(candidate, row["name"])["outcome"]
            row["evidence"] = EVIDENCE_OF.get(outcome, "none")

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
    if example and example["as_option"]:
        headline = (f"In {scope_label}: {_postings(example['mandatory'])} {'requires' if example['mandatory'] == 1 else 'require'} "
                    f"{example['name']} and {example['as_option']} more {_accept(example['as_option'])} it as an option ({total} postings counted).")
    elif example:
        headline = f"{example['count']} of {total} postings in {scope_label} require {example['name']}."
    else:
        headline = ""
    return {
        "version": TRENDS_VERSION,
        "scope": scope_label,
        "postings": total,
        "reposts_merged": reposts,
        "sources_grouped": grouped,   # Phase 4B: of reposts_merged, other sources of a grouped opportunity
        "postings_without_skills": no_skills,
        "small_sample": total < SMALL_SAMPLE,
        "warning": warning,
        "headline": headline,
        "scope_detail": {"places": {key: places.get(key, 0) for key, _ in PLACES}} if place_of is not None else None,
        "scope_text": scope_text(places, total, reposts) if place_of is not None else "",
        "note": f"Counts describe {scope_label} only, not the job market. Each posting counts once; reposts are merged.",
        "required_skills": required_rows,
        "preferred_skills": preferred_rows,
        "skills_to_review": gaps[:TOP],
        "experience": plain(years),
        "education": plain(education),
        "employment_types": plain(employment),
        "work_arrangements": plain(arrangement),
        "career_areas": plain(areas),
        "uses_ai": False,
    }
