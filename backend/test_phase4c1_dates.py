"""
Phase 4C.1: the earliest stated posting date of an opportunity carries the
date as its source wrote it (text and precision), so the page can show it
in the same calendar as every other stated date. Additive only: the date,
the source and the age rule are unchanged.
"""
from datetime import datetime, timezone

from services import freshness as f


def at(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def state(posted, age):
    return {"availability": "recently_observed", "last_seen_at": "2026-12-19T00:00:00Z", "source": posted["source"],
            "age": age, "state": "recently_observed", "evidence": None, "posted": posted}


def test_earliest_posted_keeps_the_written_date_and_its_precision():
    now = at("2026-12-20T12:00:00Z")
    feed = {"date": "2026-12-01", "precision": "date", "text": "2026-12-01", "source": "Feed"}
    board = {"date": "2026-10-01", "precision": "datetime", "text": "2026-09-30T22:00:00-05:00", "source": "Board"}
    result = f.opportunity([1, 2], {1: state(feed, "recent"), 2: state(board, "older")}, now)
    assert result["earliest_posted"] == {"date": "2026-10-01", "job_id": 2, "source": "Board",
                                         "precision": "datetime", "text": "2026-09-30T22:00:00-05:00"}
    assert result["age"] == "older"   # the frozen rule: UTC calendar days from the earliest date


def test_a_posting_alone_has_no_separate_earliest_date():
    now = at("2026-12-20T12:00:00Z")
    alone = {"date": "2026-12-01", "precision": "date", "text": "2026-12-01", "source": "Feed"}
    assert "earliest_posted" not in f.opportunity([1], {1: state(alone, "recent")}, now)
