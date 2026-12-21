"""
Phase 4C: the salary each source states, kept per source and never
combined, converted or completed by a guess.

A statement is {"origin": "provider" (the source's salary fields) or
"description" (read from the posting's text), "job_id", "source", "min",
"max", "currency" (an ISO code only when stated: a code, or the
unambiguous signs EUR/GBP), "symbol" (the sign as written, e.g. "$",
which several currencies use), "period" (hour/day/week/month/year,
"total" for a one-off stipend, None when not stated), "text" (the
source's own wording), "kind" (salary/stipend)}.

Hourly pay is never turned into annual pay, nor any period into another;
no currency is converted. When the sources of one opportunity state
different terms, conflict() names the difference; the page shows every
source's statement with its source and never picks one.
"""

from services.job_preferences import stated_period
from services.job_understanding import understand_posting

SYMBOL_CURRENCIES = {"€": "EUR", "£": "GBP", "US$": "USD", "C$": "CAD", "CA$": "CAD"}

PERIODS_DIFFER = "periods_differ"
CURRENCIES_DIFFER = "currencies_differ"
AMOUNTS_DIFFER = "amounts_differ"
TERMS_NOT_STATED_BY_EVERY_SOURCE = "terms_not_stated_by_every_source"


def currency_terms(value):
    """(ISO code or None, symbol as written or None) from a provider's currency field."""
    if not isinstance(value, str) or not value.strip():
        return None, None
    text = value.strip()
    if len(text) == 3 and text.isascii() and text.isalpha():
        return text.upper(), None
    if text in SYMBOL_CURRENCIES:
        return SYMBOL_CURRENCIES[text], text
    if text == "$":
        return None, "$"
    return None, None


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def provider_statement(job):
    """The salary the source itself stated in its fields, or None."""
    details = job.get("search_details") if isinstance(job.get("search_details"), dict) else {}
    record = details.get("source_record") if isinstance(details.get("source_record"), dict) else {}
    low, high = _number(record.get("salary_min")), _number(record.get("salary_max"))
    if low is None and high is None:
        # Adzuna's own fields (an employer-stated salary only) and rows saved before Phase 4C.
        low, high = _number(details.get("salary_min")), _number(details.get("salary_max"))
    text = record.get("salary_text") if isinstance(record.get("salary_text"), str) else None
    if low is None and high is None and not text:
        return None
    currency, symbol = currency_terms(record.get("salary_currency"))
    return {
        "origin": "provider", "job_id": job.get("id"), "source": job.get("source"),
        "min": low if low is not None else high, "max": high if high is not None else low,
        "currency": currency, "symbol": symbol, "period": stated_period(record.get("salary_period")),
        "text": text, "kind": "salary",
    }


def description_statements(job):
    """Pay read from the posting's own text (the Phase 3C.1 reader, rules 4c.1)."""
    reading = understand_posting(job.get("title") or "", job.get("description") or "",
                                 job.get("search_details") if isinstance(job.get("search_details"), dict) else {},
                                 location=job.get("location"))
    statements = []
    for item in reading.get("compensation") or []:
        if item.get("source") != "description" or item.get("kind") == "unpaid":
            continue
        evidence = item.get("evidence") or {}
        statements.append({
            "origin": "description", "job_id": job.get("id"), "source": job.get("source"),
            "min": item.get("min"), "max": item.get("max"), "currency": item.get("currency"),
            "symbol": item.get("symbol"), "period": item.get("period"), "text": evidence.get("quote"),
            "kind": item.get("kind"), "place": item.get("location"),
        })
    return statements


def statements(job):
    """Every salary statement of one saved posting: its source's fields first, then its text."""
    stated = provider_statement(job)
    return ([stated] if stated else []) + description_statements(job)


def conflict(by_source):
    """
    How the sources' salaries differ ({job id: [statements]}), comparing
    each source's first statement; only stated terms are compared.
    """
    firsts = [items[0] for items in by_source.values() if items]
    if len(firsts) < 2:
        return None
    periods = {s["period"] for s in firsts if s["period"]}
    currencies = {s["currency"] for s in firsts if s["currency"]}
    if len(periods) > 1:
        return PERIODS_DIFFER
    if len(currencies) > 1:
        return CURRENCIES_DIFFER
    if len({(s["min"], s["max"]) for s in firsts}) > 1:
        return AMOUNTS_DIFFER
    stated_terms = {(s["currency"], s["period"]) for s in firsts}
    if len(stated_terms) > 1:
        return TERMS_NOT_STATED_BY_EVERY_SOURCE
    return None


def salary_view(job, members):
    """
    For the details: this posting's statements and its opportunity's
    (each source's own, with the difference named). "members" are the
    saved rows of the opportunity, this posting included.
    """
    by_source = {member["id"]: statements(member) for member in members}
    own = by_source.get(job["id"]) if job["id"] in by_source else statements(job)
    return {
        "statements": own,
        "opportunity": {
            "statements": [s for items in by_source.values() for s in items],
            "sources": sum(1 for items in by_source.values() if items),
            "conflict": conflict(by_source),
        },
    }
