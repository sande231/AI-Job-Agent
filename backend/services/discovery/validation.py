"""
Cleaning values from a provider (Phase 4A). Every provider answer is
untrusted data: these helpers never guess a value - something unusable
becomes unknown (None), and nothing is fetched or followed.
"""

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

MAX_TITLE_CHARS = 300
MAX_SHORT_TEXT_CHARS = 300
MAX_DESCRIPTION_CHARS = 50_000
MAX_URL_CHARS = 2048
MAX_ID_CHARS = 200

# Control characters other than tab, line feed and carriage return.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Any whitespace: for str patterns, \s is exactly str.isspace() (checked for
# every code point), at a fraction of the cost of testing each character.
_SPACE = re.compile(r"\s")


def clean_text(value, max_chars=None):
    """
    A provider string without control characters, or None when it is not
    a string. Whitespace is kept as sent (the matching rules see the same
    text as before Phase 4A). Returns (text, clipped).
    """
    if not isinstance(value, str):
        return None, False
    text = _CONTROL.sub("", value)
    if max_chars is not None and len(text) > max_chars:
        return text[:max_chars], True
    return text, False


def is_blank(value):
    return not isinstance(value, str) or not value.strip()


def safe_url(value):
    """
    The link as sent when it is an absolute http(s) link with a host, no
    user name or password, no spaces or control characters, and at most
    MAX_URL_CHARS long; otherwise None. Never visited.
    """
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or len(url) > MAX_URL_CHARS or _CONTROL.search(url) or _SPACE.search(url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        return None
    return value if value == url else url


def iso_datetime(value):
    """An ISO 8601 date-time from a provider as UTC ISO text, or None (never guessed)."""
    if not isinstance(value, str) or not value.strip() or len(value) > 64:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def stated_text(value, max_chars=64):
    """Phase 4C: a short stated value (a date as written) kept as sent, else None."""
    if not isinstance(value, str):
        return None
    text, clipped = clean_text(value.strip(), max_chars)
    return None if clipped or not text else text


# Phase 4C: a source's own statement that a posting is open or closed.
_OPEN_WORDS = {"open", "active", "accepting applications", "published"}
_CLOSED_WORDS = {"closed", "expired", "filled", "inactive", "archived", "no longer accepting applications"}


def stated_status(value):
    """"open" / "closed" when the source says so in its status field, else None (never guessed)."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.lower().split())
    if text in _OPEN_WORDS:
        return "open"
    if text in _CLOSED_WORDS:
        return "closed"
    return None


def positive_number(value):
    """A positive amount, or None (text that is not a number, zero, negative)."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")) or number <= 0:
        return None
    return number


def provider_id_text(value):
    """A provider's own job id as text, or None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str):
        return None
    text, _ = clean_text(value.strip())
    if not text or len(text) > MAX_ID_CHARS:
        return None
    return text
