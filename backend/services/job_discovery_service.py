"""
Live job discovery - the entry points the app has used since Phase 1, now
running on the provider architecture of Phase 4A (services/discovery/).

- get_sample_internships(): the built-in sample jobs (never live).
- search_internships(): one Adzuna search (the live preview).
- search_multiple_internship_categories(): the searches of a plan
  (Find & Save), duplicates within the run removed.

Both live searches send exactly the requests sent before Phase 4A and
return the same job dictionaries; what changed is listed in
docs/PHASE4A_DISCOVERY_ARCHITECTURE.md (malformed answers, unsafe links,
postings without a title, a later search failing). They never fall back
to sample jobs. Pass report={} to receive what each provider did.
"""

import logging
import os

import requests  # noqa: F401 - tests replace requests.get through this module
from dotenv import load_dotenv

from errors import JobSearchError, ServiceNotConfiguredError
from services.discovery import errors as provider_errors
from services.discovery.base import SearchQuery
from services.discovery.orchestrator import job_identity, normalized_job_url, run_discovery  # noqa: F401
from services.discovery.providers import adzuna
from services.discovery.providers.sample import SampleProvider
from services.job_preferences import (
    DEFAULT_SEARCH_KEYWORDS,
    MAX_SEARCHES,
)

# Automated tests (JOB_AGENT_TESTING=1) never read backend/.env: no real
# key is loaded into a test process.
if os.environ.get("JOB_AGENT_TESTING") != "1":
    load_dotenv()

logger = logging.getLogger("ai_job_agent")


ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY")

ADZUNA_BASE_URL = adzuna.BASE_URL

stated_salary = adzuna.stated_salary

# Kept for callers of the older name.
MAX_SEARCH_KEYWORDS = MAX_SEARCHES


def _adzuna_credentials():
    # Read when a request is made (tests and server configuration can
    # change them), and only ever passed to the Adzuna adapter.
    return ADZUNA_APP_ID, ADZUNA_APP_KEY


def adzuna_provider():
    return adzuna.AdzunaProvider(_adzuna_credentials)


def get_sample_internships():
    """The sample jobs as discovered-job dictionaries (source "Sample Jobs")."""
    result = run_discovery([SampleProvider()], [SearchQuery("sample")], page_size=SampleProvider.max_page_size,
                           dedupe=False, keep_unlinked=True, mark_search=False)
    return result.jobs


def raise_for_failure(result):
    """No usable result and a provider failed: the error the API returns."""
    if result.jobs or not result.failed:
        return
    failure = result.failed[0]
    if failure.failure == provider_errors.NOT_CONFIGURED:
        raise ServiceNotConfiguredError(
            "Live job search is not set up on the server yet.",
            code="job_search_not_configured",
        )
    raise JobSearchError(failure.message, details={"reason": failure.failure, "provider": failure.provider})


def _filters(extra_params, provider):
    # Only filters the provider accepts (before Phase 4A others were ignored too).
    return {name: value for name, value in (extra_params or {}).items() if name in provider.supported_filters}


def search_internships(
    keyword="software engineering intern",
    results_per_page=10,
    where=None,
    extra_params=None,
    report=None,
):
    """One Adzuna search (one request), every usable result returned."""
    provider = adzuna_provider()
    result = run_discovery(
        [provider],
        [SearchQuery(keyword, where, _filters(extra_params, provider))],
        page_size=results_per_page,
        dedupe=False,
        keep_unlinked=True,
        mark_search=False,
    )
    if report is not None:
        report.update(result.summary())
    raise_for_failure(result)
    return result.jobs


def search_multiple_internship_categories(
    results_per_category=3,
    keywords=None,
    plan=None,
    report=None,
):
    """
    Run the searches of a plan (services/job_preferences.py), or one
    search per keyword. A job found by several searches, or listed
    twice with different tracking links, is returned once.
    """
    provider = adzuna_provider()

    if plan is not None:
        searches = plan["searches"][:MAX_SEARCHES]
        filters = _filters(plan.get("params"), provider)
    else:
        searches = [
            {"keyword": keyword, "where": None}
            for keyword in list(keywords or DEFAULT_SEARCH_KEYWORDS)[:MAX_SEARCHES]
        ]
        filters = {}

    result = run_discovery(
        [provider],
        [SearchQuery(search["keyword"], search.get("where"), filters) for search in searches],
        page_size=results_per_category,
    )
    if report is not None:
        report.update(result.summary())
    raise_for_failure(result)
    return result.jobs
