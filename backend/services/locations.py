"""
Place names for matching (Phase 3E), by fixed rules only: no geocoding,
no maps, no external service.

"Baltimore, Maryland", "Baltimore, MD" and "baltimore md" are the same
place; "Maryland" and "MD" are the same state. Two different cities in
the same state are only "the same state", never "near" (distances are
not known). A place this app cannot read stays unknown.

Nothing here says where a person lives or may work: a preferred location
is a preference, not a residence, and a remote posting limited to a
state is compared with preferred locations only.
"""

import re

from services.job_understanding import _US_STATES

STATES = dict(_US_STATES)  # "MD" -> "Maryland"
_BY_NAME = {name.lower(): code for code, name in STATES.items()}
_REMOTE = re.compile(r"\b(?:remote|anywhere|work from home|wfh|telecommute)\b", re.IGNORECASE)
_COUNTRY_WORDS = re.compile(r"^(?:us|u\.s\.?a?\.?|usa|united states(?: of america)?)$", re.IGNORECASE)


def _state_code(text):
    text = " ".join((text or "").replace(".", "").split())
    if not text:
        return None
    if len(text) == 2 and text.upper() in STATES:
        return text.upper()
    return _BY_NAME.get(text.lower())


def parse_place(text):
    """
    {"city": str|None, "state": "MD"|None, "remote": bool, "country":
    "US"|None, "text": original} or None for empty text. "Remote (US)" is
    remote with country US; "Reston, Virginia" is city Reston, state VA.
    """
    original = " ".join((text or "").split())
    if not original:
        return None
    remote = bool(_REMOTE.search(original))
    inside = re.findall(r"\(([^)]*)\)", original)
    bare = re.sub(r"\([^)]*\)", " ", original)
    bare = _REMOTE.sub(" ", bare)
    parts = [p.strip(" -/") for p in re.split(r"[,;]", bare) if p.strip(" -/")]
    city = state = country = None
    for extra in inside:
        for piece in re.split(r"[,;]|\bonly\b", extra):
            piece = piece.strip()
            if _COUNTRY_WORDS.match(piece):
                country = "US"
            elif _state_code(piece):
                state = _state_code(piece)
    if parts:
        last = parts[-1]
        if _COUNTRY_WORDS.match(last):
            country = "US"
            parts = parts[:-1]
    if parts:
        last = parts[-1]
        code = _state_code(last)
        if code is None:
            # "Baltimore MD"
            match = re.match(r"^(.*\S)\s+([A-Za-z]{2})$", last)
            if match and _state_code(match.group(2)) and len(parts) == 1:
                parts = [match.group(1)]
                code = _state_code(match.group(2))
                state = state or code
                city = parts[0]
            elif len(parts) >= 2:
                city = parts[0]
            elif len(parts) == 1 and not remote:
                city = parts[0]
        else:
            state = state or code
            if len(parts) >= 2:
                city = parts[-2]
    if state and country is None:
        country = "US"
    return {"city": city.title() if city else None, "state": state, "remote": remote,
            "country": country, "text": original}


def place_words(place):
    """'Baltimore, MD' style text for a parsed place."""
    if not place:
        return ""
    if place["city"] and place["state"]:
        return f"{place['city']}, {place['state']}"
    if place["state"]:
        return STATES[place["state"]]
    return place["city"] or place["text"]


def compare(preferred, job_place):
    """
    How one preferred place relates to the job's place:
    "same_city", "same_state", "different", or "unknown".
    """
    if not preferred or not job_place:
        return "unknown"
    if preferred["state"] and job_place["state"]:
        if preferred["state"] != job_place["state"]:
            return "different"
        if preferred["city"] and job_place["city"]:
            return "same_city" if preferred["city"].lower() == job_place["city"].lower() else "same_state"
        if preferred["city"] is None:
            return "same_city" if job_place["city"] is None else "same_state_whole"
        return "same_state"
    if preferred["city"] and job_place["city"]:
        return "same_city" if preferred["city"].lower() == job_place["city"].lower() else "unknown"
    return "unknown"
