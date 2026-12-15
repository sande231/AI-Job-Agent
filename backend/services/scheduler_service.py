from apscheduler.schedulers.background import BackgroundScheduler

from config import (
    get_notification_email,
    is_email_scheduler_enabled,
)

from database.database import (
    get_upcoming_interviews,
    is_interview_reminder_sent,
    mark_interview_reminder_sent,
    get_application_summary,
    get_upcoming_events,
)

from services.email_service import (
    build_interview_reminder,
    build_application_report,
    send_email,
)

from services.reminder_service import (
    is_within_24_hours,
    get_hours_until_interview,
)


scheduler = BackgroundScheduler()


def check_interview_reminders():
    to_email = get_notification_email()

    if to_email is None:
        print(
            "Interview reminder check skipped: "
            "NOTIFICATION_EMAIL is not set in backend/.env"
        )
        return

    interviews = get_upcoming_interviews()

    for interview in interviews:
        interview_date = interview["interview_date"]

        if not is_within_24_hours(interview_date):
            continue

        if is_interview_reminder_sent(
            interview["id"],
            interview_date,
            "24_hour",
        ):
            continue

        hours_remaining = get_hours_until_interview(
            interview_date
        )

        reminder = build_interview_reminder(
            interview
        )

        send_email(
            to_email=to_email,
            subject=(
                f"Interview Reminder - "
                f"{interview['company']} "
                f"{interview['title']}"
            ),
            body=reminder,
        )

        mark_interview_reminder_sent(
            interview["id"],
            interview_date,
            "24_hour",
        )

        print(
            f"Reminder sent for {interview['company']} "
            f"- {hours_remaining} hours remaining"
        )


def send_daily_application_report():
    to_email = get_notification_email()

    if to_email is None:
        print(
            "Daily application report skipped: "
            "NOTIFICATION_EMAIL is not set in backend/.env"
        )
        return

    summary = get_application_summary()
    events = get_upcoming_events()

    report = build_application_report(
        summary,
        events,
    )

    send_email(
        to_email=to_email,
        subject="AI Job Agent - Daily Internship Report",
        body=report,
    )

    print("Daily application report sent.")


def start_scheduler():
    """
    Start the background email jobs, but only when
    ENABLE_EMAIL_SCHEDULER=true in backend/.env.

    Returns True if the scheduler is running afterwards,
    False if it was left off.
    """
    if not is_email_scheduler_enabled():
        print(
            "Email scheduler is OFF (ENABLE_EMAIL_SCHEDULER is not "
            "'true'). No automatic emails will be sent."
        )
        return False

    if get_notification_email() is None:
        print(
            "Warning: email scheduler is ON but NOTIFICATION_EMAIL "
            "is not set - scheduled emails will be skipped."
        )

    if not scheduler.running:
        scheduler.add_job(
            check_interview_reminders,
            "interval",
            hours=1,
            id="interview_reminder_check",
            replace_existing=True,
        )

        scheduler.add_job(
            send_daily_application_report,
            "cron",
            hour=8,
            minute=0,
            id="daily_application_report",
            replace_existing=True,
        )

        scheduler.start()

        print(
            "Email scheduler is ON: hourly interview reminders "
            "and a daily report at 08:00."
        )

    return True


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()