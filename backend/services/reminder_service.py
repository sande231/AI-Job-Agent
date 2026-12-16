from datetime import datetime

from services.interview_dates import parse_interview_date


def is_within_24_hours(interview_date: str, now=None):
    """
    True when the interview is in the next 24 hours. A date without a
    time counts when it is today or tomorrow.
    """
    moment = parse_interview_date(interview_date)

    if moment is None:
        return False

    now = now or datetime.now()

    if not moment.has_time:
        days_away = (moment.when.date() - now.date()).days
        return days_away in (0, 1)

    hours_remaining = (moment.when - now).total_seconds() / 3600

    return 0 < hours_remaining <= 24


def get_hours_until_interview(interview_date: str, now=None):
    """Hours until the interview, or None when no time of day is known."""
    moment = parse_interview_date(interview_date)

    if moment is None or not moment.has_time:
        return None

    now = now or datetime.now()

    return round(
        (moment.when - now).total_seconds() / 3600,
        2,
    )
