"""
Job preferences (Profile page) in live discovery.

1. search_plan_for(profile): which Adzuna searches to run. Only filters
   the Adzuna documentation lists are used:
   - preferred job titles -> "what" ("intern" added for Internship only)
   - preferred locations  -> "where" (one search per location)
   - Full-time only       -> full_time=1 and what_exclude=intern
   Adzuna has no remote or industry filter, so Remote adds one search
   without a location ("<title> remote"), and industries are only
   checked on the results. At most MAX_SEARCHES searches - the same
   number (and so the same maximum of AI analyses) as before.

2. preference_fit(job, profile): for each preference, whether the job
   is a confirmed MATCH, a confirmed CONFLICT, or UNKNOWN (the posting
   does not say). Nothing is guessed: "unknown" is never shown as a
   match. Only an unambiguous work-arrangement conflict is used to skip
   a job before its (paid) AI analysis.
"""

import re
from datetime import datetime


MATCH = "match"
CONFLICT = "conflict"
UNKNOWN = "unknown"
NOT_SET = "not_set"

DEFAULT_SEARCH_KEYWORDS = (
    "software engineering intern",
    "AI intern",
    "machine learning intern",
    "generative AI intern",
)

# Each search is one Adzuna request and, for every new job it finds,
# one AI analysis.
MAX_SEARCHES = len(DEFAULT_SEARCH_KEYWORDS)

REMOTE_WORDS = {"remote", "anywhere", "work from home", "wfh"}

ARRANGEMENT_PATTERNS = {
    "Remote": re.compile(
        r"\b(fully remote|remote(?![- ]sensing)|work from home|wfh|telecommute)\b",
        re.IGNORECASE,
    ),
    "Hybrid": re.compile(r"\bhybrid\b", re.IGNORECASE),
    "Onsite": re.compile(
        r"\b(on[- ]?site|in[- ]office|in[- ]person|office[- ]based)\b",
        re.IGNORECASE,
    ),
}

INTERN_PATTERN = re.compile(r"\b(intern|interns|internship|co-?op)\b", re.IGNORECASE)

TITLE_FILLER = {"intern", "internship", "junior", "the", "and", "of", "for", "a"}


def _clean_list(values):
    seen, result = set(), []

    for value in values or []:
        if not isinstance(value, str):
            continue

        text = " ".join(value.split())

        if text and text.lower() not in seen:
            seen.add(text.lower())
            result.append(text)

    return result


def _is_remote_word(text):
    return text.strip().lower() in REMOTE_WORDS


def preferred_locations(profile):
    """Real places only ("Remote" is a work arrangement, not a place)."""
    return [
        place for place in _clean_list((profile or {}).get("preferred_locations"))
        if not _is_remote_word(place)
    ]


def wants_remote(profile):
    profile = profile or {}

    return "Remote" in (profile.get("work_arrangements") or []) or any(
        _is_remote_word(place)
        for place in _clean_list(profile.get("preferred_locations"))
    )


def _employment(profile):
    types = set((profile or {}).get("employment_types") or [])

    if types == {"Internship"}:
        return "Internship"

    if types == {"Full-time"}:
        return "Full-time"

    return None


def search_keywords_for(profile):
    """
    Search terms: preferred job titles, or the default internship
    searches when none are set. With only "Internship" chosen, "intern"
    is added to a title that does not already say so. At most
    MAX_SEARCHES.
    """
    return _all_keywords(profile)[:MAX_SEARCHES]


def _all_keywords(profile):
    internship_only = _employment(profile) == "Internship"
    keywords, seen = [], set()

    for title in _clean_list((profile or {}).get("preferred_job_titles")):
        keyword = title

        if internship_only and not INTERN_PATTERN.search(keyword):
            keyword = f"{keyword} intern"

        if keyword.lower() not in seen:
            seen.add(keyword.lower())
            keywords.append(keyword)

    return keywords or list(DEFAULT_SEARCH_KEYWORDS)


def search_plan_for(profile):
    """
    {"searches": [{"keyword", "where"}...], "params": {...},
     "not_searched": {"titles": [...], "locations": [...]}, "notes": [...]}

    Every title and every location is searched at least once when the
    limit allows (first pairing title i with location i, then the other
    combinations), and identical searches are never repeated.
    """
    keywords = search_keywords_for(profile)
    places = preferred_locations(profile)
    remote = wants_remote(profile)

    arrangements = set((profile or {}).get("work_arrangements") or [])
    remote_only = remote and arrangements <= {"Remote"}

    targets = [(place, False) for place in places]

    if remote and places:
        targets.append((None, True))  # remote jobs anywhere

    if not targets:
        # No places: one nationwide search; it asks for remote jobs
        # only when Remote is the only arrangement chosen.
        targets = [(None, remote_only)]

    pairs = []
    count = max(len(keywords), len(targets))

    for index in range(count):
        pairs.append((keywords[index % len(keywords)], targets[index % len(targets)]))

    for keyword in keywords:
        for target in targets:
            pairs.append((keyword, target))

    searches, seen = [], set()

    for keyword, (place, remote_search) in pairs:
        what = f"{keyword} remote" if remote_search else keyword
        key = (what.lower(), (place or "").lower())

        if key in seen:
            continue

        seen.add(key)
        searches.append({"keyword": what, "where": place})

        if len(searches) == MAX_SEARCHES:
            break

    searched_text = " | ".join(s["keyword"].lower() for s in searches)
    searched_places = {(s["where"] or "").lower() for s in searches}

    params = {}
    notes = []

    if _employment(profile) == "Full-time":
        params = {"full_time": 1, "what_exclude": "intern internship"}

    if remote:
        notes.append(
            "Adzuna has no remote filter: remote jobs are recognized from "
            "the posting text, when it says so."
        )

    if _clean_list((profile or {}).get("preferred_industries")):
        notes.append(
            "Adzuna has no industry filter: industries are checked "
            "against each posting's text and category."
        )

    return {
        "searches": searches,
        "params": params,
        "not_searched": {
            "titles": [
                k for k in _all_keywords(profile)
                if k.lower() not in searched_text
            ],
            "locations": [p for p in places if p.lower() not in searched_places],
        },
        "notes": notes,
    }


# ---------------------------------------------------------
# Does a job fit the preferences?
# ---------------------------------------------------------

def _text_of(job):
    details = job.get("search_details") or {}

    return " ".join(
        str(part or "") for part in (
            job.get("title"), job.get("company"), job.get("location"),
            job.get("description"), details.get("category"),
        )
    )


def detected_arrangements(job):
    """Work arrangements the posting itself mentions (may be empty)."""
    text = " ".join(
        str(job.get(key) or "") for key in ("title", "location", "description")
    )

    return [name for name, pattern in ARRANGEMENT_PATTERNS.items() if pattern.search(text)]


def _result(status, detail):
    return {"status": status, "detail": detail}


def _title_fit(job, profile):
    titles = _clean_list((profile or {}).get("preferred_job_titles"))

    if not titles:
        return _result(NOT_SET, "")

    job_title = (job.get("title") or "").lower()

    for title in titles:
        words = [
            word for word in re.findall(r"[a-z0-9+#]+", title.lower())
            if word not in TITLE_FILLER
        ]

        if words and all(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", job_title) for w in words):
            return _result(MATCH, f"Title matches \"{title}\".")

    return _result(UNKNOWN, "The title is not one of your preferred titles.")


def _location_fit(job, profile, arrangements):
    places = preferred_locations(profile)

    if not places:
        return _result(NOT_SET, "")

    details = job.get("search_details") or {}
    searched = (details.get("where") or "").lower()
    location = job.get("location") or ""

    for place in places:
        if searched and searched == place.lower():
            return _result(MATCH, f"Found by a search in {place}.")

        town = place.split(",")[0].strip().lower()

        if town and town in location.lower():
            return _result(MATCH, f"Located in {location}.")

    if "Remote" in arrangements and wants_remote(profile):
        return _result(MATCH, "Remote job.")

    if not location.strip():
        return _result(UNKNOWN, "The posting gives no location.")

    return _result(UNKNOWN, f"Listed in {location} - not one of your locations.")


def _arrangement_fit(job, profile, arrangements):
    wanted = list((profile or {}).get("work_arrangements") or [])

    if not wanted:
        return _result(NOT_SET, "")

    if not arrangements:
        return _result(UNKNOWN, "The posting does not say remote, hybrid or onsite.")

    matching = [name for name in arrangements if name in wanted]

    if matching:
        return _result(MATCH, f"The posting mentions {', '.join(matching)}.")

    return _result(
        CONFLICT,
        f"The posting says {', '.join(arrangements)}; you chose {', '.join(wanted)}.",
    )


def _employment_fit(job, profile):
    wanted = _employment(profile)

    if wanted is None:
        return _result(NOT_SET, "")

    details = job.get("search_details") or {}
    is_intern = bool(INTERN_PATTERN.search(job.get("title") or ""))

    if wanted == "Internship":
        return (
            _result(MATCH, "The title says internship.") if is_intern
            else _result(UNKNOWN, "The title does not say internship.")
        )

    if is_intern:
        return _result(CONFLICT, "This is an internship; you chose Full-time.")

    if details.get("contract_time") == "full_time" or details.get("contract_type") == "permanent":
        return _result(MATCH, "Adzuna lists it as full-time / permanent.")

    return _result(UNKNOWN, "The posting does not say full-time.")


def _industry_fit(job, profile):
    industries = _clean_list((profile or {}).get("preferred_industries"))

    if not industries:
        return _result(NOT_SET, "")

    text = _text_of(job).lower()

    for industry in industries:
        if re.search(rf"(?<![a-z0-9]){re.escape(industry.lower())}(?![a-z0-9])", text):
            return _result(MATCH, f"Mentions {industry}.")

    return _result(UNKNOWN, "The posting does not mention your industries.")


def preference_fit(job, profile):
    """Per preference: match / conflict / unknown / not_set, with a reason."""
    arrangements = detected_arrangements(job)

    return {
        "job_title": _title_fit(job, profile),
        "location": _location_fit(job, profile, arrangements),
        "work_arrangement": _arrangement_fit(job, profile, arrangements),
        "employment_type": _employment_fit(job, profile),
        "industry": _industry_fit(job, profile),
    }


def _posted_at(value):
    """A valid ISO date/time string from the source, else None."""
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None

    return value.strip()


# Phase 4B: a provider's salary amounts say nothing about currency or
# period unless the provider states them; nothing is assumed (no "USD",
# no "per year" because an amount is large).
_STATED_PERIODS = {"hour": "hour", "hourly": "hour", "year": "year", "yearly": "year", "annual": "year",
                   "annually": "year", "month": "month", "monthly": "month", "week": "week", "weekly": "week",
                   "day": "day", "daily": "day",
                   # Phase 4C: the same periods written "per ..." / "a ..." / "an ...".
                   "hr": "hour", "annum": "year", "yr": "year"}


def shown_posting_facts(job):
    """
    posting_facts() as the page shows them (Phase 4B): the salary carries
    only the currency and period the provider stated (None otherwise).
    Since Phase 4C posting_facts() itself no longer assumes "USD".
    """
    facts = posting_facts(job)
    if facts.get("salary"):
        currency, period = stated_salary_terms(job.get("search_details"))
        facts["salary"] = {**facts["salary"], "currency": currency, "period": period}
    return facts


def stated_salary_terms(details):
    """(currency, period) the provider stated with its salary, else None."""
    record = (details or {}).get("source_record") if isinstance(details, dict) else None
    record = record if isinstance(record, dict) else {}
    currency = record.get("salary_currency")
    currency = currency.strip().upper() if isinstance(currency, str) and currency.strip().isalpha() \
        and len(currency.strip()) == 3 else None
    return currency, stated_period(record.get("salary_period"))


def stated_period(value):
    """A stated payment period as hour / day / week / month / year, else None (never guessed)."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.strip().lower().split())
    for prefix in ("per ", "an ", "a ", "/"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    return _STATED_PERIODS.get(text)


def posting_facts(job):
    """
    What the posting itself says - for display and filtering. Never a
    guess: a fact the posting does not state is None / [].

    - work_arrangements: Remote / Hybrid / Onsite mentioned in the text
    - employment_type: "Internship" (the title says so), "Full-time" or
      "Part-time" (Adzuna's contract details), else None
    - posted_at: when the source says the ad was posted
    - salary: {"min", "max", "currency"} stated by the employer, or None
    - description_is_partial: Adzuna only returns a short snippet
    """
    details = job.get("search_details") or {}

    if INTERN_PATTERN.search(job.get("title") or ""):
        employment = "Internship"
    elif details.get("contract_time") == "full_time" or details.get("contract_type") == "permanent":
        employment = "Full-time"
    elif details.get("contract_time") == "part_time":
        employment = "Part-time"
    else:
        employment = None

    # Phase 4C: the amounts any provider stated (Adzuna's legacy fields, or
    # the standard record of every other provider); the currency only when
    # stated (before Phase 4C: always "USD", the Phase 3 convention).
    record = details.get("source_record") if isinstance(details.get("source_record"), dict) else {}
    low, high = details.get("salary_min"), details.get("salary_max")
    if not (isinstance(low, (int, float)) or isinstance(high, (int, float))):
        low, high = record.get("salary_min"), record.get("salary_max")
    salary = (
        {"min": low, "max": high, "currency": stated_salary_terms(details)[0]}
        if isinstance(low, (int, float)) or isinstance(high, (int, float))
        else None
    )

    return {
        "work_arrangements": detected_arrangements(job),
        "employment_type": employment,
        "posted_at": _posted_at(details.get("created")),
        "salary": salary,
        "description_is_partial": (job.get("source") or "") == "Adzuna"
        or (details.get("source_record") or {}).get("description_partial") is True,
    }


def clear_conflict(job, profile):
    """
    A reason to skip the job before its AI analysis, or None. Only a
    posting that names exactly one work arrangement, not one the
    candidate chose, counts - anything less certain is analyzed.
    """
    arrangements = detected_arrangements(job)
    wanted = (profile or {}).get("work_arrangements") or []

    if wanted and len(arrangements) == 1 and arrangements[0] not in wanted:
        return (
            f"The posting says {arrangements[0]}; you chose "
            f"{', '.join(wanted)} (Profile page)."
        )

    return None
