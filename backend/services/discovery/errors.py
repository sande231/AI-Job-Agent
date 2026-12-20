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


class ProviderFailure(Exception):
    """One failed provider request, as a kind with a safe message."""

    def __init__(self, kind, provider_name="The job board", http_status=None):
        if kind not in FAILURE_KINDS:
            raise ValueError(f"unknown provider failure kind: {kind}")
        self.kind = kind
        self.http_status = http_status
        self.message = MESSAGES[kind].format(name=provider_name)
        super().__init__(self.message)

    def __str__(self):
        return self.message


def failure_for_http_status(status, provider_name):
    """The failure kind for an HTTP error status from a provider."""
    if status in (401, 403):
        return ProviderFailure(AUTH_FAILED, provider_name, status)
    if status == 429:
        return ProviderFailure(RATE_LIMITED, provider_name, status)
    if status in (408, 504):
        return ProviderFailure(TIMEOUT, provider_name, status)
    if status is not None and 400 <= status < 500:
        return ProviderFailure(REQUEST_REJECTED, provider_name, status)
    return ProviderFailure(UNAVAILABLE, provider_name, status)
