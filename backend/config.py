"""
Settings that come from environment variables (backend/.env).

Values are read every time a function is called, not once at import,
so tests can change them and the server always uses what is in .env
when it starts.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent

# Load backend/.env no matter which folder the server is started from.
# Existing environment variables are NOT overwritten. Automated tests
# (JOB_AGENT_TESTING=1) never read it (Phase 4A): no real key or address
# is loaded into a test process.
if os.environ.get("JOB_AGENT_TESTING") != "1":
    load_dotenv(BACKEND_DIR / ".env")


TRUE_VALUES = {"1", "true", "yes", "on"}


def is_email_scheduler_enabled():
    """
    Return True only when ENABLE_EMAIL_SCHEDULER is explicitly turned on
    (true / 1 / yes / on). Missing or any other value means OFF, so the
    app never sends automatic emails unless the user opts in.
    """
    value = os.getenv("ENABLE_EMAIL_SCHEDULER", "false")

    return value.strip().lower() in TRUE_VALUES


def get_notification_email():
    """
    Return the address that reports and interview reminders are sent to,
    or None if NOTIFICATION_EMAIL is not set.
    """
    value = os.getenv("NOTIFICATION_EMAIL", "").strip()

    return value or None
