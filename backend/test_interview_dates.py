from datetime import datetime, timedelta, timezone

import pytest

from database import database
from services.application_lifecycle import review_application
from services.interview_dates import (
    has_passed,
    is_upcoming,
    parse_interview_date,
)
from services.reminder_service import (
    get_hours_until_interview,
    is_within_24_hours,
)


NOW = datetime(2026, 12, 15, 12, 0, 0)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2026-12-18 14:00:00", datetime(2026, 12, 18, 14, 0)),
        ("2026-12-18 14:00", datetime(2026, 12, 18, 14, 0)),
        ("2026-12-18T14:00:00", datetime(2026, 12, 18, 14, 0)),
        ("2026-12-18T14:00", datetime(2026, 12, 18, 14, 0)),
        ("2026-12-18 14:00:00.250000", datetime(2026, 12, 18, 14, 0, 0, 250000)),
        ("  2026-12-18   14:00  ", datetime(2026, 12, 18, 14, 0)),
        ("12/18/2026 2:00 PM", datetime(2026, 12, 18, 14, 0)),
        ("12/18/2026 at 2:00 PM", datetime(2026, 12, 18, 14, 0)),
        ("December 18, 2026 at 2:00 PM", datetime(2026, 12, 18, 14, 0)),
        ("Dec 18, 2026 at 2:00 pm", datetime(2026, 12, 18, 14, 0)),
    ],
)
def test_parses_existing_date_time_formats(text, expected):
    moment = parse_interview_date(text)

    assert moment.when == expected
    assert moment.has_time is True


@pytest.mark.parametrize("text", ["2026-12-18", "12/18/2026", "December 18, 2026"])
def test_date_without_time_is_kept_without_inventing_a_time(text):
    moment = parse_interview_date(text)

    assert moment.when.date() == datetime(2026, 12, 18).date()
    assert moment.has_time is False


def test_timezone_aware_iso_is_converted_to_local_time():
    moment = parse_interview_date("2026-12-18T14:00:00+00:00")
    expected = (
        datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc)
        .astimezone()
        .replace(tzinfo=None)
    )

    assert moment.when == expected
    assert moment.when.tzinfo is None
    assert parse_interview_date("2026-12-18T14:00:00Z").when == expected


@pytest.mark.parametrize(
    "value",
    [None, "", "   ", "tomorrow", "2026-13-01 10:00", "soon-ish", 20261218, []],
)
def test_non_dates_are_none(value):
    assert parse_interview_date(value) is None


def test_upcoming_and_passed_with_a_time():
    later = parse_interview_date("2026-12-15 12:30")
    earlier = parse_interview_date("2026-12-15 11:30")

    assert is_upcoming(later, NOW) and not has_passed(later, NOW)
    assert not is_upcoming(earlier, NOW) and has_passed(earlier, NOW)


def test_date_only_is_upcoming_for_the_whole_day():
    today = parse_interview_date("2026-12-15")
    yesterday = parse_interview_date("2026-12-14")

    assert is_upcoming(today, NOW) and not has_passed(today, NOW)
    assert not is_upcoming(yesterday, NOW) and has_passed(yesterday, NOW)


def test_reminders_accept_other_formats():
    assert is_within_24_hours("2026-12-16T09:00", now=NOW) is True
    assert is_within_24_hours("12/16/2026 2:00 PM", now=NOW) is False
    assert get_hours_until_interview("2026-12-15 14:30", now=NOW) == 2.5


def test_reminders_for_date_only_never_invent_hours():
    assert is_within_24_hours("2026-12-15", now=NOW) is True
    assert is_within_24_hours("2026-12-16", now=NOW) is True
    assert is_within_24_hours("2026-12-17", now=NOW) is False
    assert is_within_24_hours("2026-12-14", now=NOW) is False
    assert get_hours_until_interview("2026-12-16", now=NOW) is None


def test_status_review_understands_other_formats():
    application = {
        "status": "Interview",
        "interview_date": "12/01/2026 at 10:00 AM",
        "date_applied": "2026-11-20",
        "notes": "",
    }
    codes = [issue["code"] for issue in review_application(application, now=NOW)]

    assert "interview_date_passed" in codes

    application["interview_date"] = "2026-12-20T10:00"
    codes = [issue["code"] for issue in review_application(application, now=NOW)]

    assert "interview_date_passed" not in codes


def _add_interview(title, interview_date):
    # Stored exactly as given, the way older versions could have saved it.
    database.save_application_to_db(
        title=title,
        company="Example Co",
        description="Test",
        status="Interview",
        location="Remote",
        job_url=f"https://example.com/{title.replace(' ', '-')}",
        date_applied="2026-11-01",
        interview_date=interview_date,
    )


def test_upcoming_interviews_include_other_formats_sorted_by_real_time(client):
    soon = datetime.now() + timedelta(days=2)
    later = datetime.now() + timedelta(days=5)

    _add_interview("Later ISO", later.strftime("%Y-%m-%dT%H:%M"))
    _add_interview("Soon US", soon.strftime("%m/%d/%Y %I:%M %p"))
    _add_interview("Past", (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"))
    _add_interview("Unreadable", "next Tuesday")

    titles = [item["title"] for item in database.get_upcoming_interviews()]

    assert titles == ["Soon US", "Later ISO"]

    # The stored text is returned unchanged - nothing is rewritten.
    stored = [item["interview_date"] for item in database.get_upcoming_interviews()]
    assert stored[1] == later.strftime("%Y-%m-%dT%H:%M")

    dashboard = client.get("/dashboard").json()
    assert [item["title"] for item in dashboard["upcoming_interviews"]] == titles
