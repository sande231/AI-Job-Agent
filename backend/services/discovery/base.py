"""
The provider interface (Phase 4A).

A provider is one authorized source of job postings. It says who it is,
whether the server has what it needs to use it, which search parameters
it accepts, how far it pages, and its request limits; it runs one request
and turns each result into a JobPosting. Everything else - which
searches run, budgets, time limits, partial results, duplicates within a
run - is the orchestrator's (orchestrator.py), so a new provider needs no
change to the discovery engine. docs/PROVIDER_INTEGRATION_GUIDE.md walks
through adding one.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Mapping, Optional

from services.discovery import errors
from services.discovery.models import KIND_LIVE

CONFIGURED = "configured"
NOT_CONFIGURED = "not_configured"
ALWAYS_AVAILABLE = "always_available"

# Hard ceilings for any provider's limits: a configuration outside them
# is refused when the provider is created, never applied.
CEILINGS = {
    "max_searches": 10,
    "max_results_per_search": 50,
    "max_pages_per_search": 5,
    "request_timeout_seconds": 60,
    "max_seconds": 300,
    "max_response_bytes": 10_000_000,
    "max_items_per_response": 200,
    "max_results_per_run": 1000,
}


@dataclass(frozen=True)
class ProviderLimits:
    """
    Request budget of one provider in one discovery run.

    max_retries is always 0: a retry the person did not ask for can use
    the provider's quota (and, for paid APIs, money). A failed request is
    reported, and trying again is the person's choice.
    """
    max_searches: int = 4
    max_results_per_search: int = 10
    max_pages_per_search: int = 1
    request_timeout_seconds: float = 20
    max_seconds: float = 90
    max_concurrent_requests: int = 1
    max_retries: int = 0
    max_response_bytes: int = 5_000_000
    max_items_per_response: int = 100
    max_results_per_run: int = 200

    def __post_init__(self):
        if self.max_retries != 0:
            raise ValueError("automatic retries are not supported: they can use provider quota "
                             "without the person asking")
        if self.max_concurrent_requests != 1:
            raise ValueError("one provider runs one request at a time")
        for name, ceiling in CEILINGS.items():
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 < value <= ceiling:
                raise ValueError(f"{name} must be between 1 and {ceiling}")

    @property
    def max_requests(self):
        return self.max_searches * self.max_pages_per_search


@dataclass(frozen=True)
class SearchQuery:
    """One search: free-text keywords, an optional place, provider filters."""
    keyword: str
    where: Optional[str] = None
    filters: Mapping = field(default_factory=dict)

    def as_search(self):
        return {"keyword": self.keyword, "where": self.where}


@dataclass
class ProviderPage:
    """What one request produced, after validation."""
    postings: list
    unusable: int = 0          # results that were not a usable posting
    received: int = 0          # results in the answer, usable or not
    has_more: bool = False     # the provider says more pages exist


class JobProvider(ABC):
    """Base class of every provider adapter."""

    id = None                      # unique, lower case, e.g. "adzuna"
    display_name = None            # shown to the person, e.g. "Adzuna"
    kind = KIND_LIVE               # live / sample / test
    # Phase 4B: aggregator (lists other sites' postings), employer_feed
    # (an employer's own applicant system), public_board, sample or test.
    source_type = "aggregator"
    supported_filters = frozenset()  # filter names this provider accepts
    supports_where = False
    supports_pagination = False
    max_page_size = 10
    description_is_partial = False
    limits = ProviderLimits()

    # --- identity and configuration -------------------------------------

    def configuration_status(self):
        """CONFIGURED, NOT_CONFIGURED or ALWAYS_AVAILABLE. Never reveals a credential."""
        return ALWAYS_AVAILABLE

    def configuration_log(self):
        """For the server log when not configured: the setting names, never values."""
        return "no settings needed"

    def describe(self):
        """Public facts about the provider (safe to send to the browser)."""
        return {
            "id": self.id,
            "name": self.display_name,
            "kind": self.kind,
            "configuration": self.configuration_status(),
            "supports_pagination": self.supports_pagination,
            "description_is_partial": self.description_is_partial,
        }

    # --- one request ------------------------------------------------------

    def check_query(self, query):
        """Refuses a parameter this provider does not accept (nothing is sent)."""
        unknown = set(query.filters) - set(self.supported_filters)
        if unknown:
            raise ValueError(f"{self.id} does not accept the filters {sorted(unknown)}")
        if query.where and not self.supports_where:
            raise ValueError(f"{self.id} does not accept a place")

    @abstractmethod
    def fetch(self, query, page, page_size, timeout):
        """
        Run one request and return the provider's decoded answer
        (untrusted). Raises errors.ProviderFailure for every failure.
        """

    @abstractmethod
    def results_of(self, answer):
        """(list of raw results, has_more) from a decoded answer, or ProviderFailure."""

    @abstractmethod
    def normalize(self, raw, query, retrieved_at):
        """A JobPosting from one raw result, or None when it is not usable."""

    def search(self, query, page, page_size, timeout, retrieved_at):
        """One request, validated and normalized into a ProviderPage."""
        self.check_query(query)
        answer = self.fetch(query, page, page_size, timeout)
        raw_results, has_more = self.results_of(answer)
        if len(raw_results) > self.limits.max_items_per_response:
            raise errors.ProviderFailure(errors.INVALID_RESPONSE, self.display_name)
        postings, unusable = [], 0
        for raw in raw_results:
            posting = self.normalize(raw, query, retrieved_at) if isinstance(raw, dict) else None
            if posting is None:
                unusable += 1
            else:
                postings.append(posting)
        return ProviderPage(postings=postings, unusable=unusable, received=len(raw_results), has_more=has_more)


def decode_json(body, provider_name, max_bytes):
    """A JSON object from a response body, or INVALID_RESPONSE (too large, not JSON, not an object)."""
    if not isinstance(body, (bytes, bytearray)) or len(body) > max_bytes:
        raise errors.ProviderFailure(errors.INVALID_RESPONSE, provider_name)
    try:
        answer = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise errors.ProviderFailure(errors.INVALID_RESPONSE, provider_name) from None
    if not isinstance(answer, dict):
        raise errors.ProviderFailure(errors.INVALID_RESPONSE, provider_name)
    return answer
