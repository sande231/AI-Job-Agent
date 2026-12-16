"""
The job application lifecycle - one place for the rules.

    Saved -> Preparing -> Applied -> Assessment -> Interview -> Offer
                                                             -> Rejected
    (any stage) -> Withdrawn

- "Saved" / "Preparing": the user has NOT applied yet. These never
  count as submitted applications.
- "Applied" is only reached through an explicit user action
  (POST /applications/{id}/mark-applied), which records the date.
  The app never submits anything to an employer.
- Gmail updates may only move an application FORWARD, and never touch
  one the user has not marked as applied.

Reading or reviewing applications never changes them.
"""

from datetime import date, datetime

from services.interview_dates import has_passed, parse_interview_date


SAVED = "Saved"
PREPARING = "Preparing"
APPLIED = "Applied"
ASSESSMENT = "Assessment"
INTERVIEW = "Interview"
OFFER = "Offer"
REJECTED = "Rejected"
WITHDRAWN = "Withdrawn"

# The order shown in the UI.
LIFECYCLE = (
    SAVED,
    PREPARING,
    APPLIED,
    ASSESSMENT,
    INTERVIEW,
    OFFER,
    REJECTED,
    WITHDRAWN,
)

# Not applied yet.
NOT_SUBMITTED_STATUSES = (SAVED, PREPARING)

# The employer has the application (or answered it).
SUBMITTED_STATUSES = (APPLIED, ASSESSMENT, INTERVIEW, OFFER, REJECTED)

# The employer reacted (anything after "Applied").
RESPONSE_STATUSES = (ASSESSMENT, INTERVIEW, OFFER, REJECTED)

# How far along an application is, for Gmail updates (forward only).
# Offer and Rejected are both final. Withdrawn is the user's decision
# and is never changed by an email.
STAGE = {
    APPLIED: 1,
    ASSESSMENT: 2,
    INTERVIEW: 3,
    OFFER: 4,
    REJECTED: 4,
}

DATE_FORMAT = "%Y-%m-%d"


def is_submitted(application):
    """
    True if the user really applied: a submitted status, or Withdrawn
    with an application date (withdrawn after applying).
    """
    status = application.get("status")

    if status in SUBMITTED_STATUSES:
        return True

    return status == WITHDRAWN and bool(application.get("date_applied"))


def can_mark_as_applied(application):
    return application.get("status") in NOT_SUBMITTED_STATUSES


def parse_applied_date(value, today=None):
    """
    A YYYY-MM-DD date that is not in the future, as text. Raises
    ValueError with a user-friendly message otherwise.
    """
    today = today or date.today()

    try:
        parsed = datetime.strptime(value.strip(), DATE_FORMAT).date()
    except (AttributeError, ValueError):
        raise ValueError("Use the date format YYYY-MM-DD, e.g. 2026-12-15.")

    if parsed > today:
        raise ValueError("The application date cannot be in the future.")

    if parsed.year < 2000:
        raise ValueError("Please check the year of the application date.")

    return parsed.strftime(DATE_FORMAT)


def email_status_change(application, detected_status):
    """
    Decide what a Gmail email may do to an application.

    Returns (allowed, reason). reason explains a refusal.
    - Saved / Preparing: never changed - the user has not marked the
      job as applied (an email cannot prove the user applied).
    - Withdrawn: never changed by email.
    - Otherwise only forward moves (e.g. Interview -> Applied is
      refused) and no change to the same status.
    """
    current = application.get("status")

    if current in NOT_SUBMITTED_STATUSES:
        return False, (
            "Matches a job you have not marked as applied - review it "
            "and use 'Mark as Applied' if you did apply"
        )

    if current == WITHDRAWN:
        return False, "Application was withdrawn - not changed by email"

    if detected_status not in STAGE:
        return False, "No clear application status detected"

    if current not in STAGE:
        return False, f"Unknown current status '{current}' - not changed"

    if detected_status == current:
        return False, "Status already up to date"

    if STAGE[detected_status] <= STAGE[current]:
        return False, (
            f"Would move the status backwards ({current} -> "
            f"{detected_status}) - not changed"
        )

    return True, None


def application_statistics(applications):
    """
    Dashboard numbers. Saved and Preparing jobs never count as
    submitted. Counts use each application's CURRENT status (there is
    no status history), e.g. an application now at Offer counts as an
    offer, not also as an interview.
    """
    by_status = {status: 0 for status in LIFECYCLE}
    other = 0

    for application in applications:
        status = application.get("status")

        if status in by_status:
            by_status[status] += 1
        else:
            other += 1

    submitted = sum(1 for application in applications if is_submitted(application))
    responses = sum(by_status[status] for status in RESPONSE_STATUSES)

    return {
        "total_tracked": len(applications),
        "saved_jobs": by_status[SAVED],
        "preparing": by_status[PREPARING],
        "not_yet_applied": by_status[SAVED] + by_status[PREPARING],
        "applications_submitted": submitted,
        "awaiting_response": by_status[APPLIED],
        "assessments": by_status[ASSESSMENT],
        "interviews": by_status[INTERVIEW],
        "offers": by_status[OFFER],
        "rejections": by_status[REJECTED],
        "withdrawn": by_status[WITHDRAWN],
        "other_status": other,
        # Share of submitted applications the employer reacted to.
        # None until something has been submitted.
        "response_rate": (
            round(100 * responses / submitted, 1) if submitted else None
        ),
        "by_status": by_status,
    }


# ---------------------------------------------------------
# Review of historical statuses (read-only)
# ---------------------------------------------------------

SAMPLE_SOURCES = ("Sample Jobs", "Test Source")


def _parse_date(value):
    for pattern in (DATE_FORMAT, "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, pattern)
        except (TypeError, ValueError):
            continue

    return None


def _issue(code, message, suggestion):
    return {"code": code, "message": message, "suggestion": suggestion}


def review_application(application, linked_job=None, now=None):
    """
    Possible problems with one application's saved status/dates.
    Nothing is changed - this only reports.
    """
    now = now or datetime.now()
    status = application.get("status")
    notes = application.get("notes") or ""
    applied_text = application.get("date_applied")
    interview_text = application.get("interview_date")
    issues = []

    # Older versions set "Applied" automatically when a job was moved
    # from Discover Jobs, and wrote this note. Moves since Step 5 save
    # the job as "Saved" (note "Saved from Discover Jobs") and store
    # discovered_job_id, so a job the user marked as applied is not
    # flagged.
    auto_marked_by_old_version = (
        notes.startswith("Moved from discovered jobs")
        or (
            application.get("discovered_job_id") is None
            and linked_job is not None
        )
    )

    if status not in LIFECYCLE:
        issues.append(_issue(
            "unknown_status",
            f"Status '{status}' is not one of the supported statuses.",
            "Choose the correct status on the Applications page.",
        ))

    if auto_marked_by_old_version and status in SUBMITTED_STATUSES:
        issues.append(_issue(
            "auto_marked_applied",
            "Moved from Discover Jobs by an older version, which set "
            "'Applied' (and today's date) automatically when a job was "
            "moved - it may never have been submitted.",
            "If you did not apply, change the status to Saved. If you "
            "did, correct the application date if needed.",
        ))

    if status in SUBMITTED_STATUSES and not applied_text:
        issues.append(_issue(
            "missing_applied_date",
            "Marked as submitted but has no application date.",
            "Add the date you applied (Correct Date).",
        ))

    if applied_text:
        applied = _parse_date(applied_text)

        if applied is None:
            issues.append(_issue(
                "invalid_applied_date",
                f"Application date '{applied_text}' is not a valid date.",
                "Correct the application date.",
            ))
        elif applied.date() > now.date():
            issues.append(_issue(
                "applied_date_in_future",
                "Application date is in the future.",
                "Correct the application date.",
            ))

        if status in NOT_SUBMITTED_STATUSES:
            issues.append(_issue(
                "saved_with_applied_date",
                f"Status is {status} but an application date is set.",
                "If you applied, use Mark as Applied; otherwise ignore.",
            ))

    if status == INTERVIEW:
        interview = parse_interview_date(interview_text)

        if not interview_text:
            issues.append(_issue(
                "interview_without_date",
                "Status is Interview but no interview date is set.",
                "Schedule the interview date, or update the status.",
            ))
        elif interview is not None and has_passed(interview, now):
            issues.append(_issue(
                "interview_date_passed",
                "The interview date has passed and the status is still "
                "Interview.",
                "Update the status (e.g. Offer, Rejected) when you know.",
            ))

    source = (linked_job or {}).get("source") or ""

    if source in SAMPLE_SOURCES or any(
        f"Source: {name}" in notes for name in SAMPLE_SOURCES
    ):
        issues.append(_issue(
            "sample_or_test_data",
            "Created from sample or test data, not a real job posting.",
            "Delete it if you do not need it.",
        ))

    return issues


def review_applications(applications, linked_jobs=None, now=None):
    """
    Read-only report of applications whose saved status may be wrong.
    linked_jobs: {application_id: discovered job or None}.
    """
    linked_jobs = linked_jobs or {}
    items = []

    for application in applications:
        issues = review_application(
            application,
            linked_jobs.get(application["id"]),
            now,
        )

        if issues:
            items.append({
                "application_id": application["id"],
                "title": application.get("title"),
                "company": application.get("company"),
                "status": application.get("status"),
                "date_applied": application.get("date_applied"),
                "interview_date": application.get("interview_date"),
                "issues": issues,
            })

    return {
        "checked": len(applications),
        "flagged": len(items),
        "changes_made": 0,
        "items": items,
    }

