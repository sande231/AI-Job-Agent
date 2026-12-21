"""
Adzuna (Phase 4A adapter): the job search the app has used since Phase 1,
moved behind the provider interface with the same requests.

Requests are exactly the ones sent before Phase 4A:
GET https://api.adzuna.com/v1/api/jobs/us/search/1 with app_id, app_key,
results_per_page, what, content-type=application/json, and only when the
search plan sets them: where, full_time, what_exclude. Timeout 20 s, no
retry, one request at a time. Only the filters the Adzuna documentation
lists are used (services/job_preferences.py).

The credentials come from the server's environment through a callable,
read at request time; they are never logged, returned, stored or put in
an error (an HTTP error's text contains the full URL with them).
"""

import logging

import requests

from services.discovery import errors
from services.discovery.base import CONFIGURED, NOT_CONFIGURED, JobProvider, ProviderLimits, decode_json
from services.discovery.models import KIND_LIVE, JobPosting
from services.discovery.validation import (
    MAX_DESCRIPTION_CHARS,
    MAX_SHORT_TEXT_CHARS,
    MAX_TITLE_CHARS,
    clean_text,
    is_blank,
    iso_datetime,
    positive_number,
    provider_id_text,
    safe_url,
    stated_text,
)

logger = logging.getLogger("ai_job_agent")

BASE_URL = "https://api.adzuna.com/v1/api/jobs/us/search"
_MISSING = object()


def stated_salary(job):
    """{"salary_min", "salary_max"} from an Adzuna result, or {} when
    there is no salary or it is Adzuna's prediction."""
    if str(job.get("salary_is_predicted", "1")).strip() != "0":
        return {}

    low, high = positive_number(job.get("salary_min")), positive_number(job.get("salary_max"))

    if low is None and high is None:
        return {}

    return {"salary_min": low, "salary_max": high}


def _plain(value, max_chars=64):
    """A short provider value kept as sent (text only), else None."""
    text, clipped = clean_text(value, max_chars)
    return None if clipped else text


def _retry_after(response):
    """Phase 4B: the Retry-After header of an error answer, in seconds (or None)."""
    import time

    headers = getattr(response, "headers", None)
    try:
        value = headers.get("Retry-After") if headers is not None else None
    except Exception:
        return None
    return errors.parse_retry_after(value, time.time())


class AdzunaProvider(JobProvider):
    id = "adzuna"
    display_name = "Adzuna"
    kind = KIND_LIVE
    supported_filters = frozenset({"full_time", "what_exclude"})
    supports_where = True
    supports_pagination = True        # Adzuna pages by URL; the budget allows 1 page
    max_page_size = 50
    description_is_partial = True     # Adzuna returns a snippet of the description
    # 4 searches, 20 s per request, no retry; up to 50 results per search
    # (the callers ask for 10 in the preview and 1 per search in Find & Save).
    limits = ProviderLimits(max_results_per_search=50)

    def __init__(self, credentials):
        # credentials: a callable returning (app_id, app_key), read per request.
        self._credentials = credentials

    def _keys(self):
        app_id, app_key = self._credentials()
        return (app_id, app_key) if app_id and app_key else None

    def configuration_status(self):
        return CONFIGURED if self._keys() else NOT_CONFIGURED

    def configuration_log(self):
        return "ADZUNA_APP_ID / ADZUNA_APP_KEY are not set in backend/.env"

    def fetch(self, query, page, page_size, timeout):
        keys = self._keys()
        if keys is None:
            # The variable names go to the server log only.
            logger.error(self.configuration_log())
            raise errors.ProviderFailure(errors.NOT_CONFIGURED, self.display_name)

        params = {
            "app_id": keys[0],
            "app_key": keys[1],
            "results_per_page": page_size,
            "what": query.keyword,
            "content-type": "application/json",
        }
        if query.where:
            params["where"] = query.where
        for name in ("full_time", "what_exclude"):
            if name in query.filters:
                params[name] = query.filters[name]

        try:
            response = requests.get(f"{BASE_URL}/{page}", params=params, timeout=timeout)
        except requests.Timeout:
            raise errors.ProviderFailure(errors.TIMEOUT, self.display_name) from None
        except requests.RequestException:
            raise errors.ProviderFailure(errors.UNAVAILABLE, self.display_name) from None

        status = getattr(response, "status_code", None)
        if isinstance(status, int) and status >= 400:
            raise errors.failure_for_http_status(status, self.display_name, _retry_after(response))
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise errors.failure_for_http_status(status, self.display_name) from None

        if isinstance(response, requests.Response):
            return decode_json(response.content, self.display_name, self.limits.max_response_bytes)
        # A stand-in response object (tests written before Phase 4A).
        try:
            answer = response.json()
        except ValueError:
            raise errors.ProviderFailure(errors.INVALID_RESPONSE, self.display_name) from None
        if not isinstance(answer, dict):
            raise errors.ProviderFailure(errors.INVALID_RESPONSE, self.display_name)
        return answer

    def results_of(self, answer):
        results = answer.get("results", [])
        if not isinstance(results, list):
            raise errors.ProviderFailure(errors.INVALID_RESPONSE, self.display_name)
        count = answer.get("count")
        has_more = isinstance(count, int) and not isinstance(count, bool) and count > len(results)
        return results, has_more

    def normalize(self, raw, query, retrieved_at):
        title, clipped = clean_text(raw.get("title"), MAX_TITLE_CHARS)
        if is_blank(title) or clipped:
            return None  # without a usable title a posting cannot be compared or shown

        legacy = {}

        company_data = raw.get("company") if isinstance(raw.get("company"), dict) else {}
        company_raw = company_data.get("display_name", _MISSING)
        company, company_clipped = clean_text(company_raw if company_raw is not _MISSING else None,
                                              MAX_SHORT_TEXT_CHARS)
        if company_clipped:
            company = None

        location_data = raw.get("location") if isinstance(raw.get("location"), dict) else {}
        location_raw = location_data.get("display_name", _MISSING)
        location, location_clipped = clean_text(location_raw if location_raw is not _MISSING else None,
                                                MAX_SHORT_TEXT_CHARS)
        if location_raw is None and not location_clipped:
            legacy["location"] = None
        if location_clipped:
            location = None
        area = location_data.get("area")
        country = _plain(area[0], 8) if isinstance(area, list) and area else None

        description_raw = raw.get("description", _MISSING)
        description, description_clipped = clean_text(
            description_raw if description_raw is not _MISSING else None, MAX_DESCRIPTION_CHARS)
        if description_raw is None:
            legacy["description"] = None

        link_raw = raw.get("redirect_url", _MISSING)
        link = safe_url(link_raw) if link_raw is not _MISSING else None
        if link_raw is None:
            legacy["job_url"] = None
        link_rejected = link is None and isinstance(link_raw, str) and bool(link_raw.strip())

        category = raw.get("category") if isinstance(raw.get("category"), dict) else {}
        salary = stated_salary(raw)
        source_values = {
            "category": _plain(category.get("label"), MAX_SHORT_TEXT_CHARS),
            "contract_time": _plain(raw.get("contract_time")),
            "contract_type": _plain(raw.get("contract_type")),
            # When the ad was posted (ISO time from Adzuna), as sent.
            "created": _plain(raw.get("created")),
            # Only a salary the employer stated: Adzuna also returns its
            # own estimates (salary_is_predicted = 1), which are not kept.
            **salary,
        }

        return JobPosting(
            provider=self.id,
            provider_name=self.display_name,
            kind=self.kind,
            retrieved_at=retrieved_at,
            title=title,
            provider_job_id=provider_id_text(raw.get("id")),
            company=company,
            location=location,
            country=country,
            description=description,
            posting_url=link,
            employment_type=source_values["contract_time"],
            salary_min=salary.get("salary_min"),
            salary_max=salary.get("salary_max"),
            posted_at=iso_datetime(raw.get("created")),
            posted_text=stated_text(raw.get("created")),
            source_type=self.source_type,
            description_is_partial=True,
            description_clipped=description_clipped,
            link_rejected=link_rejected,
            source_values=source_values,
            legacy_fields=legacy,
        )
