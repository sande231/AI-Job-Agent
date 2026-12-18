"""
Dates and durations in resumes (Phase 3D).

Reads date expressions as they are written ("Jan 2024 – Present",
"06/2023 – 08/2023", "2019 – 2022", "Summer 2025", "Expected May 2027",
"Since March 2024", "03.2017 – 12.2020") and keeps their precision:

- a month ("2024-01"), a year ("2024"), a season ("2025-summer"),
  "present", or nothing. A year never gets a month and a season never
  gets months: they stay uncertain.

Durations follow fixed conventions (docs/PHASE3D_RESUME_UNDERSTANDING.md):

- inclusive calendar months (Jan 2024 - Dec 2024 is 12);
- "present" ends in the reference month, which is injectable (today by
  default), so results do not change with the clock in tests;
- exact months only when both ends are months (or present); otherwise a
  [shortest, longest] range or unknown - never a guessed number;
- totals are the union of exact months (overlapping jobs are not counted
  twice); uncertain records are counted, never added in;
- part-time work is not converted to full-time.

Nothing here is sent anywhere; it is plain local text processing.
"""

import re
from datetime import date

MONTH_NAMES = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

# Seasons are 4-month windows used only for bounds (overlap, order and
# future checks); a season never becomes an exact month count.
SEASONS = {"spring": (2, 5), "summer": (5, 8), "fall": (9, 12), "autumn": (9, 12), "winter": (0, 3)}

_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_YEAR = r"(19[5-9]\d|20\d\d)"

_ATOMS = [
    ("month", re.compile(_MONTH + r"\.?,?\s+" + _YEAR + r"\b", re.IGNORECASE)),
    ("season", re.compile(r"\b(spring|summer|fall|autumn|winter)\s+" + _YEAR + r"\b", re.IGNORECASE)),
    ("numeric", re.compile(r"(?<![\d.])(0?[1-9]|1[0-2])[/.]" + _YEAR + r"\b")),
    ("iso", re.compile(r"\b" + _YEAR + r"-(0[1-9]|1[0-2])\b(?!-\d)")),
    ("year", re.compile(r"(?<![\d$.,/-])" + _YEAR + r"\b(?![.,]\d)")),
    ("present", re.compile(r"\b(present|current|now|today|ongoing|to date)\b", re.IGNORECASE)),
]

_RANGE_SEPARATOR = re.compile(r"^\s*(?:–|—|-|to|until|till|through|thru|and|&)\s*(?:expected\s*(?:graduation)?\s*:?\s*)?$", re.IGNORECASE)
_EXPECTED_BEFORE = re.compile(r"\b(?:expected|anticipated|projected)\b[\w\s:]{0,20}$", re.IGNORECASE)
_SINCE_BEFORE = re.compile(r"\b(?:since|from)\s*$", re.IGNORECASE)
_END_ONLY_BEFORE = re.compile(r"\b(?:graduated|graduation|completed|finished|conferred|awarded|earned)\b\s*(?:in|on)?\s*:?\s*$", re.IGNORECASE)


def reference_month(reference_date=None):
    """Month index (year * 12 + month - 1) of the reference date (default: today)."""
    if reference_date is None:
        reference_date = date.today()
    elif isinstance(reference_date, str):
        reference_date = date.fromisoformat(reference_date[:10])
    return reference_date.year * 12 + reference_date.month - 1


def month_text(index):
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _atoms(text):
    """Date atoms in text order, without overlaps: [(start, end, value)]."""
    taken = []
    for kind, pattern in _ATOMS:
        for match in pattern.finditer(text):
            span = (match.start(), match.end())
            if any(span[0] < end and start < span[1] for start, end, _ in taken):
                continue
            if kind == "month":
                value = f"{int(match.group(2)):04d}-{MONTH_NAMES[match.group(1).lower().rstrip('.')]:02d}"
            elif kind == "season":
                season = match.group(1).lower().replace("autumn", "fall")
                value = f"{match.group(2)}-{season}"
            elif kind == "numeric":
                value = f"{match.group(2)}-{int(match.group(1)):02d}"
            elif kind == "iso":
                value = f"{match.group(1)}-{match.group(2)}"
            elif kind == "year":
                value = match.group(1)
            else:
                value = "present"
            taken.append((span[0], span[1], value))
    return sorted(taken)


def precision(value):
    if value is None:
        return "unknown"
    if value == "present":
        return "ongoing"
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return "month"
    if re.fullmatch(r"\d{4}", value):
        return "year"
    return "season"


def bounds(value, reference):
    """(earliest, latest) month index a date value can mean."""
    if value is None:
        return None
    if value == "present":
        return (reference, reference)
    if re.fullmatch(r"\d{4}-\d{2}", value):
        index = int(value[:4]) * 12 + int(value[5:]) - 1
        return (index, index)
    year = int(value[:4])
    if len(value) == 4:
        return (year * 12, year * 12 + 11)
    first, last = SEASONS[value[5:]]
    return (year * 12 + first - 1, year * 12 + last - 1)


def find_date_range(text, reference_date=None):
    """
    The first date expression in text, or None:
    {start, end, start_precision, end_precision, expected, ongoing,
     invalid, future, original, span}.
    """
    reference = reference_date if isinstance(reference_date, int) else reference_month(reference_date)
    atoms = _atoms(text or "")
    if not atoms:
        return None
    stripped = (text or "").strip()

    for i, (start, end, value) in enumerate(atoms):
        if value == "present" and not (_SINCE_BEFORE.search(text[:start]) or stripped.lower() == text[start:end].lower()):
            # A lone "now"/"current" in a sentence is not a date.
            if i == 0 or not _RANGE_SEPARATOR.match(text[atoms[i - 1][1]:start]):
                continue
        following = atoms[i + 1] if i + 1 < len(atoms) else None
        if following and value != "present" and _RANGE_SEPARATOR.match(text[end:following[0]]):
            between = text[end:following[0]]
            expected = bool(re.search(r"expected", between, re.IGNORECASE))
            return _result(text, value, following[2], start, following[1], expected, reference)
        before = text[:start]
        if _SINCE_BEFORE.search(before):
            return _result(text, value, "present", _SINCE_BEFORE.search(before).start(), end, False, reference)
        if _EXPECTED_BEFORE.search(before):
            return _result(text, None, value, _EXPECTED_BEFORE.search(before).start(), end, True, reference)
        if _END_ONLY_BEFORE.search(before):
            return _result(text, None, value, _END_ONLY_BEFORE.search(before).start(), end, False, reference)
        if value == "present":
            return _result(text, None, "present", start, end, False, reference)
        return _result(text, value, value, start, end, False, reference)
    return None


def _result(text, start, end, span_start, span_end, expected, reference):
    start_bounds, end_bounds = bounds(start, reference), bounds(end, reference)
    invalid = bool(start_bounds and end_bounds and start_bounds[0] > end_bounds[1])
    future = bool(end_bounds and end != "present" and not expected and end_bounds[0] > reference)
    return {
        "start": start,
        "end": end,
        "start_precision": precision(start),
        "end_precision": precision(end),
        "expected": expected,
        "ongoing": end == "present",
        "invalid": invalid,
        "future": future,
        "original": text[span_start:span_end].strip(),
        "span": (span_start, span_end),
    }


def record_duration(found, reference_date=None):
    """
    {"months": n} when exact, {"range": [low, high]} when only bounded,
    or None (missing, invalid, expected or in the future).
    """
    reference = reference_date if isinstance(reference_date, int) else reference_month(reference_date)
    if not found or found["start"] is None or found["end"] is None or found["invalid"] or found["future"]:
        return None
    if found["expected"]:
        return None
    start, end = bounds(found["start"], reference), bounds(found["end"], reference)
    if start[0] == start[1] and end[0] == end[1]:
        return {"months": end[0] - start[0] + 1}
    return {"range": [max(1, end[0] - start[1] + 1), end[1] - start[0] + 1]}


def months_of(found, reference_date=None):
    """The set of month indices of an exact record (empty otherwise)."""
    reference = reference_date if isinstance(reference_date, int) else reference_month(reference_date)
    duration = record_duration(found, reference)
    if not duration or "months" not in duration:
        return set()
    first = bounds(found["start"], reference)[0]
    return set(range(first, first + duration["months"]))


def combined_months(ranges, reference_date=None):
    """
    Several date ranges together: the union of their exact months (no
    double counting), the plain sum (to show what double counting would
    give), and how many were uncertain or invalid.
    """
    reference = reference_date if isinstance(reference_date, int) else reference_month(reference_date)
    union, total, uncertain, invalid = set(), 0, 0, 0
    for found in ranges:
        if found and found["invalid"]:
            invalid += 1
            continue
        months = months_of(found, reference)
        if months:
            union |= months
            total += len(months)
        else:
            uncertain += 1
    return {"union_months": len(union), "sum_months": total, "uncertain": uncertain, "invalid": invalid,
            "first": month_text(min(union)) if union else None, "last": month_text(max(union)) if union else None}


def definitely_overlap(a, b, reference_date=None):
    """True only when two records certainly share a month (whatever their precision)."""
    reference = reference_date if isinstance(reference_date, int) else reference_month(reference_date)
    if not a or not b or a["invalid"] or b["invalid"] or None in (a["start"], a["end"], b["start"], b["end"]):
        return False
    a_start, a_end = bounds(a["start"], reference), bounds(a["end"], reference)
    b_start, b_end = bounds(b["start"], reference), bounds(b["end"], reference)
    # Latest possible start of each must be on or before the earliest possible end of the other.
    return a_start[1] <= b_end[0] and b_start[1] <= a_end[0]


def duration_text(duration):
    """Plain words for a duration; never a guessed exact figure."""
    if not duration:
        return "Unknown"
    if "months" in duration:
        return months_words(duration["months"])
    low, high = duration["range"]
    return f"Between {months_words(low)} and {months_words(high)}"


def months_words(months):
    years, rest = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} year{'s' if years != 1 else ''}")
    if rest or not years:
        parts.append(f"{rest} month{'s' if rest != 1 else ''}")
    return " ".join(parts)
