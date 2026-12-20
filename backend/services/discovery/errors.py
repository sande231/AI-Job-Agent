"""
Provider failures (Phase 4A). A provider adapter turns whatever went wrong
into one ProviderFailure kind. The failure never carries the provider's
own error text, a URL or a request parameter: those can contain
credentials (an HTTP error's text includes the full request URL).
"""

NOT_CONFIGURED = "not_configured"
AUTH_FAILED = "auth_failed"
RATE_LIMITED = "rate_limited"
TIMEOUT = "timeout"
INVALID_RESPONSE = "invalid_response"
REQUEST_REJECTED = "request_rejected"
UNAVAILABLE = "unavailable"
CANCELLED = "cancelled"
OUT_OF_TIME = "out_of_time"

FAILURE_KINDS = (NOT_CONFIGURED, AUTH_FAILED, RATE_LIMITED, TIMEOUT, INVALID_RESPONSE,
                 REQUEST_REJECTED, UNAVAILABLE, CANCELLED, OUT_OF_TIME)

# What the person is told, by kind. "{name}" is the provider's display
# name. Nothing here promises that a request was free or not counted.
MESSAGES = {
    NOT_CONFIGURED: "Live job search is not set up on the server yet.",
    AUTH_FAILED: ("{name} did not accept this server's search credentials. "
                  "The server's job search keys need to be checked."),
    RATE_LIMITED: ("{name} is limiting requests right now. The search was not retried automatically. "
                   "Try again later."),
    TIMEOUT: ("{name} did not answer in time. The search was not retried automatically. "
              "Try again later."),
    INVALID_RESPONSE: "{name} sent an answer this app could not read, so that answer was not used.",
    REQUEST_REJECTED: "{name} did not accept this search. Try other search preferences on your Profile.",
    UNAVAILABLE: ("The job search service could not be reached or returned an error. "
                  "Please try again later."),
    CANCELLED: "The search was stopped before {name} was asked.",
    OUT_OF_TIME: "The search reached its time limit before {name} was asked again.",
}


# Phase 4B: the provider said when to ask again (Retry-After). No search
# is sent to it before then; nothing is retried automatically.
WAIT_MESSAGE = ("{name} asked this app to wait before searching again. Nothing was sent. "
                "Try again in about {minutes}.")
MAX_RETRY_AFTER_SECONDS = 24 * 3600


def wait_text(seconds):
    minutes = max(1, -(-int(seconds) // 60))
    if minutes >= 120:
        return f"{-(-minutes // 60)} hours"
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def parse_retry_after(value, now_epoch):
    """Seconds to wait from a Retry-After header (delay seconds or an
    HTTP date), capped at 24 hours; None when absent or unreadable."""
    if not isinstance(value, str) or not value.strip() or len(value) > 64:
        return None
    text = value.strip()
    if text.isdigit():
        seconds = int(text)
    else:
        from email.utils import parsedate_to_datetime

        try:
            when = parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            return None
        if when is None or when.tzinfo is None:
            return None
        seconds = int(when.timestamp() - now_epoch)
    if seconds <= 0:
        return None
    return min(seconds, MAX_RETRY_AFTER_SECONDS)


class ProviderFailure(Exception):
    """One failed provider request, as a kind with a safe message."""

    def __init__(self, kind, provider_name="The job board", http_status=None, retry_after=None):
        if kind not in FAILURE_KINDS:
            raise ValueError(f"unknown provider failure kind: {kind}")
        self.kind = kind
        self.http_status = http_status
        self.retry_after = retry_after          # seconds, only when the provider said so
        self.message = MESSAGES[kind].format(name=provider_name)
        super().__init__(self.message)

    def __str__(self):
        return self.message


def failure_for_http_status(status, provider_name, retry_after=None):
    """The failure kind for an HTTP error status from a provider.
    retry_after (seconds) is kept for 429 and 503 only."""
    if status in (401, 403):
        return ProviderFailure(AUTH_FAILED, provider_name, status)
    if status == 429:
        return ProviderFailure(RATE_LIMITED, provider_name, status, retry_after)
    if status == 503:
        return ProviderFailure(UNAVAILABLE, provider_name, status, retry_after)
    if status in (408, 504):
        return ProviderFailure(TIMEOUT, provider_name, status)
    if status is not None and 400 <= status < 500:
        return ProviderFailure(REQUEST_REJECTED, provider_name, status)
    return ProviderFailure(UNAVAILABLE, provider_name, status)
