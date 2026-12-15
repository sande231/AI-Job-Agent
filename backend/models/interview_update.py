from datetime import datetime

from pydantic import BaseModel, field_validator


# Interview dates are stored in this exact format. Reminders and
# GET /interviews/upcoming ignore any date that does not match it.
INTERVIEW_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

ACCEPTED_INTERVIEW_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
)


class InterviewUpdate(BaseModel):
    interview_date: str

    @field_validator("interview_date")
    @classmethod
    def normalize_interview_date(cls, value):
        """
        Accept a few common date/time formats and store them all as
        YYYY-MM-DD HH:MM:SS.
        """
        text = value.strip()

        for date_format in ACCEPTED_INTERVIEW_DATE_FORMATS:
            try:
                parsed = datetime.strptime(text, date_format)
            except ValueError:
                continue

            return parsed.strftime(INTERVIEW_DATE_FORMAT)

        raise ValueError(
            "Interview date must look like 2026-08-20 14:00 "
            "(YYYY-MM-DD HH:MM)"
        )
