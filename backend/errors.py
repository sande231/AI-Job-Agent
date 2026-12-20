"""
Standard error responses for the AI Job Agent API.

Every error the API returns has the same JSON shape:

    {
      "error": {
        "status": 404,
        "code": "application_not_found",
        "message": "Application 7 was not found. It may have been deleted.",
        "details": [...]        <- only for validation errors
      }
    }

Status codes used:

    400  bad request         e.g. resume not uploaded yet, file is not a PDF
    404  not found           e.g. application / discovered job id does not exist
    409  conflict            e.g. job already moved to applications, duplicate job
    422  validation error    e.g. missing field, unknown status, bad date format
    500  unexpected error    a bug - details go to the server log only
    502  external error      OpenAI / Adzuna / Gmail returned an error
    503  not available       a service is not configured or temporarily down
    504  timeout             the AI service did not answer in time (never retried)

"message" is always written for the user. Internal details (stack
traces, exception text, URLs that contain API keys, file paths) are
only written to the server log and are NEVER returned.
"""

import logging

import openai
import requests
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError as GmailHttpError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware


logger = logging.getLogger("ai_job_agent")


GENERIC_SERVER_ERROR_MESSAGE = (
    "Something went wrong on the server. Please try again. "
    "If it keeps happening, check the backend terminal for details."
)


# =========================================================
# ERROR CLASSES (raise these from routes and services)
# =========================================================

class ApiError(Exception):
    """An error with a user-friendly message and an HTTP status."""

    status_code = 400
    code = "bad_request"

    def __init__(
        self,
        message,
        *,
        code=None,
        status_code=None,
        details=None,
    ):
        super().__init__(message)
        self.message = message
        self.details = details

        if code is not None:
            self.code = code

        if status_code is not None:
            self.status_code = status_code


class BadRequestError(ApiError):
    status_code = 400
    code = "bad_request"


class NotFoundError(ApiError):
    status_code = 404
    code = "not_found"


class ConflictError(ApiError):
    status_code = 409
    code = "conflict"


class ValidationFailedError(ApiError):
    status_code = 422
    code = "validation_error"


class GoneError(ApiError):
    """410: a retired endpoint (Phase 3G.1). It sends nothing and names its replacement."""
    status_code = 410
    code = "endpoint_retired"
    headers = {"Deprecation": "true"}


class ExternalServiceError(ApiError):
    status_code = 502
    code = "external_service_error"


class JobSearchError(ExternalServiceError):
    """502 from live job search (Phase 4A): details.reason says what kind of failure."""
    code = "job_search_error"


class ServiceTimeoutError(ApiError):
    status_code = 504
    code = "service_timeout"


# Phase 3G: shared wording for a request that ran out of time.
AI_TIMEOUT_MESSAGE = (
    "The AI service did not answer in time. Nothing was saved, and the "
    "request was not retried automatically. The provider may still count "
    "a request that timed out, so whether it was billed is unknown - check "
    "your AI account's usage page. Trying again is a new request."
)


def ai_service_timeout():
    return ServiceTimeoutError(AI_TIMEOUT_MESSAGE, code="ai_service_timeout")


# Phase 3G.2: an answer cut off at the server's output-token limit (or
# stopped early by the provider) is never used and never retried.
AI_OUTPUT_LIMIT_MESSAGE = (
    "The AI's answer reached this feature's output limit and was cut off, so "
    "it was not used and nothing was saved. It was not retried automatically. "
    "The provider may still count it as a used request - check your AI "
    "account's usage page. Trying again is a new request."
)
AI_INCOMPLETE_MESSAGE = (
    "The AI service stopped its answer before it was complete, so it was not "
    "used and nothing was saved. It was not retried automatically. The "
    "provider may still count it as a used request."
)


class AIOutputLimitError(ExternalServiceError):
    code = "ai_output_limit"


class AIResponseIncompleteError(ExternalServiceError):
    code = "ai_response_incomplete"


class ServiceNotConfiguredError(ApiError):
    status_code = 503
    code = "service_not_configured"


# =========================================================
# COMMON ERRORS
# =========================================================

def application_not_found(application_id):
    return NotFoundError(
        f"Application {application_id} was not found. "
        "It may have been deleted.",
        code="application_not_found",
    )


def discovered_job_not_found(job_id):
    return NotFoundError(
        f"Discovered job {job_id} was not found. "
        "It may have been deleted.",
        code="discovered_job_not_found",
    )


def resume_required():
    return BadRequestError(
        "Please upload your resume on the Profile page first.",
        code="resume_required",
    )


def ai_response_unusable():
    return ExternalServiceError(
        "The AI returned a response that could not be used, so nothing "
        "was saved or changed. It was not retried automatically; trying "
        "again is a new request and uses AI credits.",
        code="ai_response_invalid",
    )


def ai_claims_unsupported():
    """Everything the AI wrote was a claim the profile does not support."""
    return ExternalServiceError(
        "The AI's suggestion only contained claims your resume and profile "
        "do not show, so nothing is shown. Nothing was changed. Try again, "
        "or write it yourself.",
        code="ai_claims_unsupported",
    )


# =========================================================
# RESPONSE BUILDER
# =========================================================

def error_response(
    status_code,
    code,
    message,
    details=None,
    headers=None,
):
    error = {
        "status": status_code,
        "code": code,
        "message": message,
    }

    if details:
        error["details"] = details

    return JSONResponse(
        status_code=status_code,
        content={"error": error},
        headers=headers,
    )


# =========================================================
# HANDLERS
# =========================================================

async def handle_api_error(request, exc):
    return error_response(
        exc.status_code,
        exc.code,
        exc.message,
        exc.details,
        headers=getattr(exc, "headers", None),
    )


async def handle_validation_error(request, exc):
    """
    FastAPI/Pydantic request validation -> 422.

    The submitted values are NOT echoed back (they could contain
    personal data) - only the field name and what is wrong with it.
    """
    details = []

    for error in exc.errors():
        location = [
            str(part)
            for part in error.get("loc", ())
            if part not in ("body", "query", "path")
        ]

        message = str(error.get("msg", "Invalid value"))
        message = message.removeprefix("Value error, ")

        details.append({
            "field": ".".join(location) or "request",
            "message": message,
        })

    summary = "; ".join(
        f"{detail['field']}: {detail['message']}"
        for detail in details[:3]
    )

    return error_response(
        422,
        "validation_error",
        f"Some information is missing or invalid ({summary}).",
        details,
    )


HTTP_STATUS_MESSAGES = {
    404: ("route_not_found", "This API route does not exist."),
    405: (
        "method_not_allowed",
        "This request method is not allowed for this API route.",
    ),
}


async def handle_http_exception(request, exc):
    """Starlette/FastAPI HTTP errors (unknown route, wrong method...)."""
    status_code = exc.status_code

    if status_code in HTTP_STATUS_MESSAGES:
        code, message = HTTP_STATUS_MESSAGES[status_code]
    elif status_code >= 500:
        code, message = "internal_error", GENERIC_SERVER_ERROR_MESSAGE
    else:
        code = "http_error"
        message = (
            exc.detail
            if isinstance(exc.detail, str)
            else "The request could not be completed."
        )

    return error_response(
        status_code,
        code,
        message,
        headers=getattr(exc, "headers", None),
    )


async def handle_openai_error(request, exc):
    # Log only the error type - the message can include request details.
    logger.error(
        "OpenAI request failed on %s: %s",
        request.url.path,
        type(exc).__name__,
    )

    if isinstance(
        exc,
        (openai.AuthenticationError, openai.PermissionDeniedError),
    ):
        return error_response(
            503,
            "ai_service_not_configured",
            "The AI service is not set up correctly on the server.",
        )

    if isinstance(exc, openai.APITimeoutError):
        # Phase 3G: checked before APIConnectionError (its parent class).
        # Never retried; the provider may still count the request.
        return error_response(
            504,
            "ai_service_timeout",
            AI_TIMEOUT_MESSAGE,
        )

    if isinstance(exc, openai.RateLimitError) and getattr(exc, "code", None) == "insufficient_quota":
        # Phase 3F: the provider says the account has no credits left.
        return error_response(
            503,
            "ai_credits_exhausted",
            "The AI account has run out of credits or reached its spending "
            "limit. Nothing was saved. Free local results still work.",
        )

    if isinstance(exc, openai.RateLimitError):
        return error_response(
            503,
            "ai_service_busy",
            "The AI service is busy or has reached its usage limit. "
            "Nothing was saved, and it was not retried automatically. "
            "You can try again later; that is a new request.",
        )

    if isinstance(exc, openai.APIConnectionError):
        return error_response(
            503,
            "ai_service_unavailable",
            "The AI service could not be reached. Nothing was saved, and "
            "it was not retried automatically. Check your internet "
            "connection; trying again is a new request.",
        )

    return error_response(
        502,
        "ai_service_error",
        "The AI service could not complete this request. Nothing was "
        "saved, and it was not retried automatically. Trying again is a "
        "new request.",
    )


async def handle_job_search_error(request, exc):
    # NEVER log or return str(exc): for HTTP errors it contains the
    # full Adzuna URL, including app_id and app_key.
    status = getattr(getattr(exc, "response", None), "status_code", None)

    logger.error(
        "Job search request failed on %s: %s (HTTP %s)",
        request.url.path,
        type(exc).__name__,
        status,
    )

    return error_response(
        502,
        "job_search_error",
        "The job search service could not be reached or returned "
        "an error. Please try again later.",
    )


async def handle_gmail_auth_error(request, exc):
    logger.error(
        "Gmail authorization failed on %s: %s",
        request.url.path,
        type(exc).__name__,
    )

    return error_response(
        503,
        "gmail_authorization_expired",
        "Gmail access has expired or was revoked. "
        "Reconnect Gmail on the server and try again.",
    )


async def handle_gmail_api_error(request, exc):
    status = getattr(getattr(exc, "resp", None), "status", None)

    logger.error(
        "Gmail request failed on %s: %s (HTTP %s)",
        request.url.path,
        type(exc).__name__,
        status,
    )

    return error_response(
        502,
        "gmail_error",
        "Gmail could not complete this request. Please try again later.",
    )


class UnexpectedErrorMiddleware(BaseHTTPMiddleware):
    """
    Turn any unhandled exception (a bug) into a generic 500 response.

    The full traceback is written to the server log; the user only
    sees GENERIC_SERVER_ERROR_MESSAGE.
    """

    async def dispatch(self, request, call_next):
        try:
            return await call_next(request)

        except Exception:
            logger.exception(
                "Unexpected error on %s %s",
                request.method,
                request.url.path,
            )

            return error_response(
                500,
                "internal_error",
                GENERIC_SERVER_ERROR_MESSAGE,
            )


def register_error_handlers(app):
    """
    Install all error handling on the FastAPI app.

    Call this BEFORE adding CORSMiddleware. The middleware added last
    runs first, so CORS stays the outermost layer and error responses
    (including 500s) still get CORS headers - otherwise the browser
    would hide the error message from the frontend.
    """
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(
        RequestValidationError,
        handle_validation_error,
    )
    app.add_exception_handler(
        StarletteHTTPException,
        handle_http_exception,
    )
    app.add_exception_handler(openai.OpenAIError, handle_openai_error)
    app.add_exception_handler(
        requests.RequestException,
        handle_job_search_error,
    )
    app.add_exception_handler(RefreshError, handle_gmail_auth_error)
    app.add_exception_handler(GmailHttpError, handle_gmail_api_error)

    app.add_middleware(UnexpectedErrorMiddleware)
