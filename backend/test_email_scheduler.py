"""
Tests for the ENABLE_EMAIL_SCHEDULER switch and the NOTIFICATION_EMAIL
setting.

No real email is ever sent:
- send_email is replaced with a mock in every test, and
- Gmail itself is blocked, so a test fails loudly if anything
  tries to contact it.
"""

import re
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from apscheduler.schedulers.background import BackgroundScheduler

import config
from services import scheduler_service


TEST_EMAIL = "reminders@example.com"
BACKEND_DIR = Path(__file__).resolve().parent


def _interview_in(hours):
    date = datetime.now() + timedelta(hours=hours)

    return {
        "id": 1,
        "title": "Software Engineering Intern",
        "company": "Example Tech",
        "status": "Interview",
        "interview_date": date.strftime("%Y-%m-%d %H:%M:%S"),
    }


# ---------------------------------------------------------
# Fixtures
# ---------------------------------------------------------

@pytest.fixture(autouse=True)
def block_real_email(monkeypatch):
    """Safety net: fail if any code path reaches Gmail."""

    def blocked(*args, **kwargs):
        raise AssertionError("Test tried to contact Gmail")

    monkeypatch.setattr(
        "services.email_service.get_gmail_service",
        blocked,
    )


@pytest.fixture
def fake_send(monkeypatch):
    mock = MagicMock(
        return_value={
            "message": "mocked",
            "gmail_message_id": "test-id",
        }
    )

    monkeypatch.setattr(scheduler_service, "send_email", mock)

    return mock


@pytest.fixture
def fresh_scheduler(monkeypatch):
    """A brand-new scheduler so tests never touch the real one."""
    test_scheduler = BackgroundScheduler()

    monkeypatch.setattr(scheduler_service, "scheduler", test_scheduler)

    yield test_scheduler

    if test_scheduler.running:
        test_scheduler.shutdown(wait=False)


# ---------------------------------------------------------
# config.py
# ---------------------------------------------------------

def test_scheduler_is_off_when_setting_is_missing(monkeypatch):
    monkeypatch.delenv("ENABLE_EMAIL_SCHEDULER", raising=False)

    assert config.is_email_scheduler_enabled() is False


@pytest.mark.parametrize(
    "value",
    ["false", "False", "0", "no", "off", "", "maybe"],
)
def test_scheduler_is_off_for_non_true_values(monkeypatch, value):
    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", value)

    assert config.is_email_scheduler_enabled() is False


@pytest.mark.parametrize(
    "value",
    ["true", "TRUE", "True", "1", "yes", "on", " true "],
)
def test_scheduler_is_on_for_true_values(monkeypatch, value):
    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", value)

    assert config.is_email_scheduler_enabled() is True


def test_notification_email_read_from_environment(monkeypatch):
    monkeypatch.setenv("NOTIFICATION_EMAIL", f"  {TEST_EMAIL}  ")

    assert config.get_notification_email() == TEST_EMAIL


@pytest.mark.parametrize("value", [None, "", "   "])
def test_notification_email_none_when_missing_or_blank(
    monkeypatch,
    value,
):
    if value is None:
        monkeypatch.delenv("NOTIFICATION_EMAIL", raising=False)
    else:
        monkeypatch.setenv("NOTIFICATION_EMAIL", value)

    assert config.get_notification_email() is None


# ---------------------------------------------------------
# Scheduler: disabled vs enabled
# ---------------------------------------------------------

def test_disabled_scheduler_does_not_start(
    monkeypatch,
    fresh_scheduler,
    fake_send,
):
    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "false")

    started = scheduler_service.start_scheduler()

    assert started is False
    assert fresh_scheduler.running is False
    assert fresh_scheduler.get_jobs() == []
    fake_send.assert_not_called()


def test_enabled_scheduler_starts_both_email_jobs(
    monkeypatch,
    fresh_scheduler,
    fake_send,
):
    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "true")
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    started = scheduler_service.start_scheduler()

    assert started is True
    assert fresh_scheduler.running is True

    job_ids = {job.id for job in fresh_scheduler.get_jobs()}

    assert job_ids == {
        "interview_reminder_check",
        "daily_application_report",
    }

    # Starting only schedules jobs - nothing is sent immediately.
    fake_send.assert_not_called()

    scheduler_service.stop_scheduler()

    assert fresh_scheduler.running is False


def test_starting_enabled_scheduler_twice_does_not_duplicate_jobs(
    monkeypatch,
    fresh_scheduler,
    fake_send,
):
    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "true")
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    scheduler_service.start_scheduler()
    scheduler_service.start_scheduler()

    assert len(fresh_scheduler.get_jobs()) == 2


# ---------------------------------------------------------
# Scheduled jobs use NOTIFICATION_EMAIL
# ---------------------------------------------------------

def test_reminder_job_sends_to_configured_address(
    monkeypatch,
    fake_send,
):
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    mark_sent = MagicMock()

    monkeypatch.setattr(
        scheduler_service,
        "get_upcoming_interviews",
        lambda: [_interview_in(hours=5)],
    )
    monkeypatch.setattr(
        scheduler_service,
        "is_interview_reminder_sent",
        lambda *args: False,
    )
    monkeypatch.setattr(
        scheduler_service,
        "mark_interview_reminder_sent",
        mark_sent,
    )

    scheduler_service.check_interview_reminders()

    fake_send.assert_called_once()
    assert fake_send.call_args.kwargs["to_email"] == TEST_EMAIL
    mark_sent.assert_called_once()


def test_reminder_job_skips_when_address_missing(
    monkeypatch,
    fake_send,
):
    monkeypatch.delenv("NOTIFICATION_EMAIL", raising=False)

    get_interviews = MagicMock(return_value=[_interview_in(hours=5)])
    mark_sent = MagicMock()

    monkeypatch.setattr(
        scheduler_service,
        "get_upcoming_interviews",
        get_interviews,
    )
    monkeypatch.setattr(
        scheduler_service,
        "mark_interview_reminder_sent",
        mark_sent,
    )

    scheduler_service.check_interview_reminders()

    fake_send.assert_not_called()
    mark_sent.assert_not_called()
    get_interviews.assert_not_called()


def test_reminder_job_does_not_resend_existing_reminder(
    monkeypatch,
    fake_send,
):
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    monkeypatch.setattr(
        scheduler_service,
        "get_upcoming_interviews",
        lambda: [_interview_in(hours=5)],
    )
    monkeypatch.setattr(
        scheduler_service,
        "is_interview_reminder_sent",
        lambda *args: True,
    )

    scheduler_service.check_interview_reminders()

    fake_send.assert_not_called()


def test_daily_report_job_sends_to_configured_address(
    monkeypatch,
    fake_send,
):
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    monkeypatch.setattr(
        scheduler_service,
        "get_application_summary",
        lambda: {
            "total": 1,
            "Saved": 0,
            "Applied": 1,
            "Assessment": 0,
            "Interview": 0,
            "Rejected": 0,
            "Offer": 0,
        },
    )
    monkeypatch.setattr(
        scheduler_service,
        "get_upcoming_events",
        lambda: [],
    )

    scheduler_service.send_daily_application_report()

    fake_send.assert_called_once()
    assert fake_send.call_args.kwargs["to_email"] == TEST_EMAIL


def test_daily_report_job_skips_when_address_missing(
    monkeypatch,
    fake_send,
):
    monkeypatch.delenv("NOTIFICATION_EMAIL", raising=False)

    scheduler_service.send_daily_application_report()

    fake_send.assert_not_called()


# ---------------------------------------------------------
# API endpoints and app startup
# ---------------------------------------------------------

def test_startup_with_scheduler_disabled(
    monkeypatch,
    main_module,
    fresh_scheduler,
    fake_send,
):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "false")
    monkeypatch.setattr(main_module, "scheduler", fresh_scheduler)

    # "with" runs FastAPI's startup and shutdown events.
    with TestClient(main_module.app) as client:
        status = client.get("/scheduler/status").json()

    assert status["enabled"] is False
    assert status["running"] is False
    assert status["total_jobs"] == 0
    fake_send.assert_not_called()


def test_startup_with_scheduler_enabled(
    monkeypatch,
    main_module,
    fresh_scheduler,
    fake_send,
):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "true")
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)
    monkeypatch.setattr(main_module, "scheduler", fresh_scheduler)

    with TestClient(main_module.app) as client:
        status = client.get("/scheduler/status").json()

    assert status["enabled"] is True
    assert status["notification_email_configured"] is True
    assert status["running"] is True
    assert status["total_jobs"] == 2

    # Shutdown event stops the scheduler.
    assert fresh_scheduler.running is False
    fake_send.assert_not_called()


def test_send_report_endpoint_uses_configured_address(
    monkeypatch,
    main_module,
):
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    send = MagicMock(return_value={"message": "mocked"})

    monkeypatch.setattr(main_module, "send_email", send)
    monkeypatch.setattr(
        main_module,
        "get_application_summary",
        lambda: {
            "total": 0,
            "Saved": 0,
            "Applied": 0,
            "Assessment": 0,
            "Interview": 0,
            "Rejected": 0,
            "Offer": 0,
        },
    )
    monkeypatch.setattr(main_module, "get_upcoming_events", lambda: [])

    main_module.send_daily_report()

    send.assert_called_once()
    assert send.call_args.kwargs["to_email"] == TEST_EMAIL


def test_send_report_endpoint_without_address_sends_nothing(
    monkeypatch,
    main_module,
):
    from fastapi.testclient import TestClient

    monkeypatch.delenv("NOTIFICATION_EMAIL", raising=False)

    send = MagicMock()
    monkeypatch.setattr(main_module, "send_email", send)

    response = TestClient(main_module.app).post("/reports/send")

    send.assert_not_called()
    assert response.status_code == 503
    assert (
        response.json()["error"]["code"]
        == "notification_email_not_configured"
    )


def test_send_reminders_endpoint_uses_configured_address(
    monkeypatch,
    main_module,
):
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)

    send = MagicMock(return_value={"message": "mocked"})
    mark_sent = MagicMock()

    monkeypatch.setattr(main_module, "send_email", send)
    monkeypatch.setattr(
        main_module,
        "get_upcoming_interviews",
        lambda: [_interview_in(hours=5)],
    )
    monkeypatch.setattr(
        main_module,
        "is_interview_reminder_sent",
        lambda *args: False,
    )
    monkeypatch.setattr(
        main_module,
        "mark_interview_reminder_sent",
        mark_sent,
    )

    result = main_module.send_interview_reminders()

    assert result["total_sent"] == 1
    assert send.call_args.kwargs["to_email"] == TEST_EMAIL
    mark_sent.assert_called_once()


def test_send_reminders_endpoint_without_address_sends_nothing(
    monkeypatch,
    main_module,
):
    monkeypatch.delenv("NOTIFICATION_EMAIL", raising=False)

    send = MagicMock()
    mark_sent = MagicMock()

    monkeypatch.setattr(main_module, "send_email", send)
    monkeypatch.setattr(
        main_module,
        "mark_interview_reminder_sent",
        mark_sent,
    )

    from fastapi.testclient import TestClient

    response = TestClient(main_module.app).post(
        "/interviews/send-reminders"
    )

    send.assert_not_called()
    mark_sent.assert_not_called()
    assert response.status_code == 503
    assert (
        response.json()["error"]["code"]
        == "notification_email_not_configured"
    )


# ---------------------------------------------------------
# Regression: no personal address hardcoded in backend code
# ---------------------------------------------------------

def test_no_email_address_hardcoded_in_backend_code():
    address_pattern = re.compile(
        r"[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail|icloud)\.com",
        re.IGNORECASE,
    )

    files = [BACKEND_DIR / "main.py", BACKEND_DIR / "config.py"]
    files += sorted((BACKEND_DIR / "services").rglob("*.py"))
    files += sorted((BACKEND_DIR / "database").rglob("*.py"))

    offenders = [
        str(path.relative_to(BACKEND_DIR))
        for path in files
        if address_pattern.search(path.read_text())
    ]

    assert offenders == []


def test_lifespan_starts_once_and_stops_once_per_server_run(monkeypatch, main_module):
    """
    Phase 2G.1: FastAPI's lifespan replaced the deprecated on_event hooks.
    Each server run starts the scheduler once and stops it once, in that
    order, and no on_event handler is left to run a second time.
    """
    from fastapi.testclient import TestClient

    calls = []
    monkeypatch.setattr(main_module, "start_scheduler", lambda: calls.append("start"))
    monkeypatch.setattr(main_module, "stop_scheduler", lambda: calls.append("stop"))

    with TestClient(main_module.app):
        assert calls == ["start"]
    assert calls == ["start", "stop"]

    with TestClient(main_module.app):
        pass
    assert calls == ["start", "stop", "start", "stop"]

    assert main_module.app.router.on_startup == []
    assert main_module.app.router.on_shutdown == []


def test_restarting_the_enabled_scheduler_never_duplicates_jobs(monkeypatch, main_module, fresh_scheduler, fake_send):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("ENABLE_EMAIL_SCHEDULER", "true")
    monkeypatch.setenv("NOTIFICATION_EMAIL", TEST_EMAIL)
    monkeypatch.setattr(main_module, "scheduler", fresh_scheduler)

    for _ in range(2):
        with TestClient(main_module.app) as client:
            assert client.get("/scheduler/status").json()["total_jobs"] == 2
        assert fresh_scheduler.running is False

    fake_send.assert_not_called()
