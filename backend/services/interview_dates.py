"""
One parser for interview dates.

New interview dates are stored as YYYY-MM-DD HH:MM:SS, but older rows
(or rows written by earlier versions, email parsing or manual edits) may
use another common format. Every reader uses this module, so an
interview is never silently dropped from the dashboard, the Interviews
page or reminders just because of its format.

Stored values are only read here - nothing is rewritten.
"""

from collections import namedtuple
from datetime import datetime


INTERVIEW_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

DATE_TIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d %I:%M %p",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%Y at %I:%M %p",
    "%B %d, %Y at %I:%M %p",
    "%b %d, %Y at %I:%M %p",
    "%B %d, %Y %I:%M %p",
    "%b %d, %Y %I:%M %p",
)

DATE_ONLY_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%B %d, %Y",
    "%b %d, %Y",
)

# has_time is False for a date without a time of day: it is upcoming
# for the whole of that day, and no hour count is invented for it.
InterviewMoment = namedtuple("InterviewMoment", ["when", "has_time"])


def _local_naive(parsed):
    if parsed.tzinfo is None:
        return parsed

    return parsed.astimezone().replace(tzinfo=None)


def parse_interview_date(value):
    """An InterviewMoment, or None when the value is not a date."""
    if not isinstance(value, str):
        return None

    text = " ".join(value.split())

    if not text:
        return None

    for date_format in DATE_TIME_FORMATS:
        try:
            return InterviewMoment(
                datetime.strptime(text, date_format), True
            )
        except ValueError:
            continue

    for date_format in DATE_ONLY_FORMATS:
        try:
            return InterviewMoment(
                datetime.strptime(text, date_format), False
            )
        except ValueError:
            continue

    # ISO 8601 with a timezone, e.g. 2026-12-18T14:00:00Z or +05:00.
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None

    return InterviewMoment(_local_naive(parsed), True)


def is_upcoming(moment, now=None):
    now = now or datetime.now()

    if moment.has_time:
        return moment.when > now

    return moment.when.date() >= now.date()


def has_passed(moment, now=None):
    now = now or datetime.now()

    if moment.has_time:
        return moment.when < now

    return moment.when.date() < now.date()
