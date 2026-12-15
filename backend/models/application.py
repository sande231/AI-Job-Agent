from pydantic import BaseModel, field_validator
from typing import Optional

from services.application_lifecycle import LIFECYCLE, parse_applied_date


# The only statuses an application can have (see
# services/application_lifecycle.py). Used by POST /applications and
# PUT /applications/{id}/status.
APPLICATION_STATUSES = LIFECYCLE


def validate_application_status(value: str) -> str:
    """Strip spaces and check the status is one of APPLICATION_STATUSES."""
    status = value.strip()

    if status not in APPLICATION_STATUSES:
        raise ValueError(
            "Status must be one of: "
            + ", ".join(APPLICATION_STATUSES)
        )

    return status


class Application(BaseModel):
    title: str
    company: str
    description: str
    status: str = "Saved"

    job_url: Optional[str] = None
    match_score: Optional[int] = None
    location: Optional[str] = None
    date_applied: Optional[str] = None
    interview_date: Optional[str] = None
    deadline: Optional[str] = None
    notes: Optional[str] = None

    # Auto-apply tracking
    applied_via: Optional[str] = "manual"      # "manual" | "auto"
    ats_platform: Optional[str] = None          # "greenhouse", "lever", "unknown", ...
    submission_status: Optional[str] = None     # "prepared", "submitted", "manual_required", ...

    @field_validator("status")
    @classmethod
    def check_status(cls, value):
        return validate_application_status(value)


class MarkApplied(BaseModel):
    """Body of POST /applications/{id}/mark-applied."""

    # The day the user applied (YYYY-MM-DD). Empty = today.
    date_applied: Optional[str] = None

    @field_validator("date_applied")
    @classmethod
    def check_date(cls, value):
        if value is None or not value.strip():
            return None

        return parse_applied_date(value)


class AppliedDateUpdate(BaseModel):
    """Body of PUT /applications/{id}/applied-date (a correction)."""

    date_applied: str

    @field_validator("date_applied")
    @classmethod
    def check_date(cls, value):
        return parse_applied_date(value)
