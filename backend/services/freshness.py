"""
Phase 4C: how fresh a saved posting is, and whether it is still open -
only from what its source states and what this app observed itself.
The rules are the frozen Phase 4C policy (written before this code; see
docs/PHASE4C_FRESHNESS_AND_SALARY.md); the thresholds below are its.

Per source (one saved posting):
- availability: closed (a stated closing date has passed, or the source
  states it is closed) > possibly_closed (more than 14 days unseen and
  not returned by at least 2 exhaustive, complete searches that returned
  it before, on at least 2 UTC days, with no stated closing date still
  ahead) > recently_observed (seen in a search within 14 days) > unknown.
- age: recent / older (more than 30 UTC calendar days since the stated
  posting date) / unknown (no usable stated date, or one in the future).
- state (one word for a card): closed > possibly_closed > older_posting >
  recently_observed > unknown.
For an opportunity (Phase 4B group): recently observed if any source is,
else unknown if any source is, else possibly closed if any source is,
else closed (every source); age from the earliest stated posting date.

Nothing here is stored, fetched or visited: availability is worked out
when a page asks, at services.clock.utc_now() unless "now" is given.
"""

from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone

from services import clock

RULES_VERSION = "4c.1"

RECENT_OBSERVATION_DAYS = 14
OLDER_POSTING_DAYS = 30
ABSENT_SEARCHES = 2
ABSENT_DAYS = 2
FUTURE_TOLERANCE_DAYS = 1

RECENTLY_OBSERVED = "recently_observed"
POSSIBLY_CLOSED = "possibly_closed"
CLOSED = "closed"
UNKNOWN = "unknown"
OLDER_POSTING = "older_posting"
RECENT = "recent"
OLDER = "older"

PRECISION_DATETIME = "datetime"
PRECISION_NO_ZONE = "no_time_zone"
PRECISION_DATE = "date"

SAMPLE_SOURCE = "Sample Jobs"


# ------------------------------------------------------------------ times

def parse_moment(text):
    """An ISO time with a zone (Z or an offset) as an aware UTC datetime, else None."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(timezone.utc)


def iso(moment):
    return clock.utc_iso(moment) if moment is not None else None


def stated_date(text):
    """
    A stated date as {"date", "precision", "instant", "text"}, or None.
    "datetime": a time with a zone (dated in UTC); "no_time_zone": a time
    without one (dated as written); "date": a date only.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 64:
        return None
    value = text.strip()
    if len(value) == 10:
        try:
            return {"date": date.fromisoformat(value), "precision": PRECISION_DATE, "instant": None, "text": value}
        except ValueError:
            return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return {"date": moment.date(), "precision": PRECISION_NO_ZONE, "instant": None, "text": value}
    instant = moment.astimezone(timezone.utc)
    return {"date": instant.date(), "precision": PRECISION_DATETIME, "instant": instant, "text": value}


def closing_moment(closes):
    """When a stated closing date has passed: its instant, or - without a
    zone - once that date has ended in every time zone (next day 12:00 UTC)."""
    if closes["instant"] is not None:
        return closes["instant"]
    return datetime.combine(closes["date"] + timedelta(days=1), time(12, 0), tzinfo=timezone.utc)


def has_passed(closes, now):
    if closes["instant"] is not None:
        return now > closes["instant"]
    return now >= closing_moment(closes)


def age_of(posted_date, now):
    if posted_date is None:
        return UNKNOWN
    days = (now.astimezone(timezone.utc).date() - posted_date).days
    if days < -FUTURE_TOLERANCE_DAYS:
        return UNKNOWN
    return OLDER if days > OLDER_POSTING_DAYS else RECENT


def card_state(availability, age):
    if availability in (CLOSED, POSSIBLY_CLOSED):
        return availability
    if age == OLDER:
        return OLDER_POSTING
    return RECENTLY_OBSERVED if availability == RECENTLY_OBSERVED else UNKNOWN


# ------------------------------------------------------------------ facts

def source_facts(job, observed):
    """
    What is known about one saved posting: from its own saved record (the
    provider's values when it was saved) and this app's observations of
    it (the latest observation's statements replace the saved ones).
    """
    details = job.get("search_details") if isinstance(job.get("search_details"), dict) else {}
    record = details.get("source_record") if isinstance(details.get("source_record"), dict) else {}
    latest = (observed or {}).get("latest")

    first_candidates = [m for m in (parse_moment(record.get("retrieved_at")),
                                    parse_moment((observed or {}).get("first_observed_at"))) if m is not None]
    saved_posted = record.get("posted_text") or record.get("posted_at") or details.get("created")
    if latest is not None:
        posted_text = latest.get("posted") or saved_posted
        closes_text, status, status_at = latest.get("closes"), latest.get("status"), latest.get("observed_at")
    else:
        posted_text = saved_posted
        closes_text = record.get("expires_text") or record.get("expires_at")
        status, status_at = record.get("status"), record.get("retrieved_at")
    return {
        "source": job.get("source") or None,
        "sample": job.get("source") == SAMPLE_SOURCE or record.get("kind") == "sample",
        "first_seen": min(first_candidates) if first_candidates else None,
        "last_seen": parse_moment((observed or {}).get("last_observed_at")),
        "posted": stated_date(posted_text),
        "closes": stated_date(closes_text),
        "status": status if status in ("open", "closed") else None,
        "status_at": parse_moment(status_at),
        "signatures": set((observed or {}).get("signatures") or ()),
    }


def absent_searches(facts, searches):
    """Exhaustive, complete searches after the last observation, with a
    signature that returned this posting before (search times)."""
    last_seen = facts["last_seen"]
    if last_seen is None:
        return []
    found = []
    for signature in facts["signatures"]:
        times = searches.get(signature) or []
        start = bisect_right(times, iso(last_seen))
        found.extend(t for t in times[start:] if (parse_moment(t) or last_seen) > last_seen)
    return sorted(found)


def classify(facts, searches, now):
    """The freshness of one source at "now" (the policy, section 3 and 4)."""
    source, last_seen, closes = facts["source"], facts["last_seen"], facts["closes"]
    posted = facts["posted"]
    evidence = None
    availability = None

    if closes is not None and has_passed(closes, now):
        passed = closing_moment(closes)
        availability = CLOSED
        evidence = {"kind": "closing_date", "origin": "source", "source": source, "at": iso(passed),
                    "stated": closes["text"], "still_listed": bool(last_seen and last_seen > passed)}
    elif facts["status"] == "closed":
        availability = CLOSED
        evidence = {"kind": "provider_status", "origin": "source", "source": source,
                    "at": iso(facts["status_at"]), "stated": "closed"}
    elif last_seen is not None and now - last_seen > timedelta(days=RECENT_OBSERVATION_DAYS) and closes is None:
        misses = absent_searches(facts, searches)
        days = sorted({t[:10] for t in misses})
        if len(misses) >= ABSENT_SEARCHES and len(days) >= ABSENT_DAYS:
            availability = POSSIBLY_CLOSED
            evidence = {"kind": "absent", "origin": "this_app", "source": source, "at": misses[-1],
                        "searches": len(misses), "days": days, "link_checked": False}

    if availability is None:
        if last_seen is not None and now - last_seen <= timedelta(days=RECENT_OBSERVATION_DAYS):
            availability = RECENTLY_OBSERVED
        else:
            availability = UNKNOWN
        if last_seen is not None:
            evidence = {"kind": "observed", "origin": "this_app", "source": source, "at": iso(last_seen)}

    age = age_of(posted["date"] if posted else None, now)
    return {
        "availability": availability,
        "age": age,
        "state": card_state(availability, age),
        "posted": _stated(posted, source, now),
        "closes": _stated(closes, source, now, closing=True),
        "status": facts["status"],
        "first_seen_at": iso(facts["first_seen"]),
        "last_seen_at": iso(last_seen),
        "evidence": evidence,
        "source": source,
    }


def _stated(value, source, now, closing=False):
    if value is None:
        return None
    shown = {"date": value["date"].isoformat(), "precision": value["precision"], "text": value["text"],
             "source": source}
    if closing:
        shown["passed"] = has_passed(value, now)
    else:
        shown["in_future"] = (value["date"] - now.astimezone(timezone.utc).date()).days > FUTURE_TOLERANCE_DAYS
    return shown


# ------------------------------------------------------------------ opportunities

def _moment_key(text):
    return parse_moment(text) or datetime.min.replace(tzinfo=timezone.utc)


def opportunity(members, per_job, now):
    """
    One opportunity's freshness from its sources' own (nothing is copied
    between sources): "supported_by" names the saved posting behind the
    statement.
    """
    states = {job_id: per_job[job_id] for job_id in members if job_id in per_job}
    if not states:
        return None
    by = {}
    for job_id, fresh in states.items():
        by.setdefault(fresh["availability"], []).append(job_id)

    supported_by = None
    if RECENTLY_OBSERVED in by:
        availability = RECENTLY_OBSERVED
        supported_by = min(by[RECENTLY_OBSERVED], key=lambda j: (-_moment_key(states[j]["last_seen_at"]).timestamp(), j))
    elif UNKNOWN in by:
        availability = UNKNOWN
    else:
        availability = POSSIBLY_CLOSED if POSSIBLY_CLOSED in by else CLOSED
        supported_by = min(by[availability],
                           key=lambda j: (-_moment_key((states[j]["evidence"] or {}).get("at")).timestamp(), j))

    if len(states) == 1:
        # A posting alone: its own facts (kept short - every list row carries this).
        (job_id, own), = states.items()
        return {"availability": own["availability"], "age": own["age"], "state": own["state"],
                "supported_by": job_id if own["availability"] != UNKNOWN else None,
                "supported_by_source": own["source"] if own["availability"] != UNKNOWN else None, "sources": 1}
    dated = [(date.fromisoformat(f["posted"]["date"]), job_id) for job_id, f in states.items()
             if f["posted"] and f["age"] != UNKNOWN]
    earliest = min(dated) if dated else None
    age = age_of(earliest[0], now) if earliest else UNKNOWN
    return {
        "availability": availability,
        "age": age,
        "state": card_state(availability, age),
        "supported_by": supported_by,
        "supported_by_source": states[supported_by]["source"] if supported_by is not None else None,
        # Phase 4C.1: with the date as the source wrote it (text, precision), so
        # the page shows it in the same calendar as every other stated date.
        "earliest_posted": ({"date": earliest[0].isoformat(), "job_id": earliest[1],
                             "source": states[earliest[1]]["source"],
                             "precision": states[earliest[1]]["posted"].get("precision"),
                             "text": states[earliest[1]]["posted"].get("text")} if earliest else None),
        "sources": len(states),
        "by_availability": {key: len(value) for key, value in sorted(by.items())},
    }


# ------------------------------------------------------------------ for the API

def freshness_for(jobs, members_of=None, now=None):
    """
    ({job id: freshness}, {job id: opportunity freshness}) for saved jobs.
    members_of(job_id) gives the saved postings of its opportunity
    (Phase 4B); without it every posting stands alone.
    """
    from database.freshness import exhaustive_searches, observation_facts

    now = now or clock.utc_now()
    ids = [job["id"] for job in jobs]
    observed = observation_facts(ids if len(ids) <= 500 else None)
    signatures = set().union(*(o["signatures"] for o in observed.values())) if observed else set()
    searches = exhaustive_searches(signatures) if signatures else {}
    per_job = {job["id"]: classify(source_facts(job, observed.get(job["id"])), searches, now) for job in jobs}
    opportunities = {}
    for job_id in ids:
        members = members_of(job_id) if members_of else [job_id]
        opportunities[job_id] = opportunity(list(members), per_job, now)
    return per_job, opportunities
