"""
Discovery orchestration (Phase 4A).

run_discovery() runs searches on one or more providers within their
request budgets and returns every usable posting plus one outcome per
provider:

- A provider that is not configured is reported and never asked.
- Each provider runs its searches in order, one request at a time, at
  most limits.max_searches searches and limits.max_pages_per_search pages
  each, never retried. It stops at its first failure: what it already
  returned is kept (status "partial"), so one failing request does not
  throw away usable results, and a failing provider does not affect
  another provider's results.
- The whole run has a time limit; each request's timeout is the
  provider's timeout or the time left, whichever is shorter.
- A cancel signal (anything with is_set()) is checked before every request.
- Within one run, the same posting is kept once: the rules used since
  Phase 1 (same link without tracking parameters, or same title, company
  and location) plus the same provider job id. Cross-source duplicate
  detection is Phase 4B.

Nothing here falls back to sample jobs, calls the AI or reads the
person's profile: the searches are built by services/job_preferences.py
from the preferences the person chose for searching.
"""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from services.discovery import errors
from services.discovery.base import NOT_CONFIGURED as CONFIG_MISSING

logger = logging.getLogger("ai_job_agent")

OK = "ok"
EMPTY = "empty"
PARTIAL = "partial"


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalized_job_url(url):
    """The job link without tracking parameters (?se=..., &v=...)."""
    return (url or "").split("?")[0].split("#")[0].rstrip("/").lower()


def job_identity(job):
    """Same title, company and location = the same job."""
    return tuple(
        " ".join(str(job.get(key) or "").lower().split())
        for key in ("title", "company", "location")
    )


@dataclass(frozen=True)
class DiscoveryBudget:
    """Limits of one whole discovery run (each provider also has its own)."""
    max_seconds: float = 120
    max_concurrent_providers: int = 2

    def __post_init__(self):
        if not 0 < self.max_seconds <= 300:
            raise ValueError("max_seconds must be between 1 and 300")
        if not 1 <= self.max_concurrent_providers <= 4:
            raise ValueError("max_concurrent_providers must be between 1 and 4")


@dataclass
class ProviderOutcome:
    provider: str
    name: str
    kind: str
    status: str = EMPTY
    failure: str = None          # a failure kind (errors.py), also for "partial"
    message: str = None          # safe text for the person
    http_status: int = None      # server log only
    requests: int = 0
    received: int = 0            # results in the answers
    usable: int = 0              # results that became a posting
    unusable: int = 0            # results that were not a usable posting
    searches_run: int = 0
    searches_failed: int = 0     # Phase 4B: a search whose first request failed
    searches_planned: int = 0
    more_available: bool = False  # the provider had more pages than the budget allowed
    retry_after_seconds: int = None  # Phase 4B: the provider asked to wait this long

    def public(self):
        """What the browser may see (no credential, URL or provider error text)."""
        return {
            "provider": self.provider,
            "name": self.name,
            "kind": self.kind,
            "status": self.status,
            "failure": self.failure,
            "message": self.message,
            "requests": self.requests,
            "results": self.usable,
            "unusable_results": self.unusable,
            "received": self.received,
            "searches_failed": self.searches_failed,
            "searches_run": self.searches_run,
            "searches_planned": self.searches_planned,
            "retry_after_seconds": self.retry_after_seconds,
        }


@dataclass
class DiscoveryResult:
    jobs: list = field(default_factory=list)
    outcomes: list = field(default_factory=list)
    duplicates_removed: int = 0
    unlinked_removed: int = 0

    @property
    def failed(self):
        return [o for o in self.outcomes if o.failure is not None]

    @property
    def partial(self):
        """Some results, but at least one provider stopped early or failed."""
        return bool(self.jobs) and bool(self.failed)

    @property
    def unusable(self):
        return sum(o.unusable for o in self.outcomes)

    def summary(self):
        return {
            "providers": [o.public() for o in self.outcomes],
            "partial": self.partial,
            "unusable_postings": self.unusable,
            "duplicates_removed": self.duplicates_removed,
            "unlinked_removed": self.unlinked_removed,
        }


class RetryTimes:
    """
    Phase 4B: when each provider said it may be asked again (from its
    Retry-After answer). Kept in memory for this server process; a search
    before then sends nothing to that provider. Never used to retry.
    """

    def __init__(self):
        self._until = {}
        self._lock = threading.Lock()

    def wait_left(self, provider_id, clock):
        with self._lock:
            until = self._until.get(provider_id)
            if until is None:
                return 0
            left = until - clock()
            if left <= 0:
                del self._until[provider_id]
                return 0
            return left

    def note(self, provider_id, seconds, clock):
        with self._lock:
            self._until[provider_id] = max(self._until.get(provider_id, 0), clock() + seconds)

    def clear(self):
        with self._lock:
            self._until.clear()


RETRY_TIMES = RetryTimes()


def _run_provider(provider, queries, page_size, deadline, cancel, clock, now, retry_times=RETRY_TIMES):
    limits = provider.limits
    outcome = ProviderOutcome(provider=provider.id, name=provider.display_name, kind=provider.kind,
                              searches_planned=min(len(queries), limits.max_searches))
    found = []

    wait = retry_times.wait_left(provider.id, clock) if retry_times is not None else 0
    if wait > 0:
        outcome.status = outcome.failure = errors.RATE_LIMITED
        outcome.message = errors.WAIT_MESSAGE.format(name=provider.display_name, minutes=errors.wait_text(wait))
        outcome.retry_after_seconds = int(-(-wait // 1))
        logger.info("Job search %s skipped: the provider asked to wait (%d s left)", provider.id, wait)
        return found, outcome

    if provider.configuration_status() == CONFIG_MISSING:
        failure = errors.ProviderFailure(errors.NOT_CONFIGURED, provider.display_name)
        outcome.status, outcome.failure, outcome.message = failure.kind, failure.kind, failure.message
        # Which settings are missing (their names only), for the server log.
        logger.error("Job search %s is not configured: %s", provider.id, provider.configuration_log())
        return found, outcome

    size = max(1, min(page_size, limits.max_results_per_search, provider.max_page_size))
    provider_deadline = min(deadline, clock() + limits.max_seconds)
    failure = None

    for query in queries[:limits.max_searches]:
        if failure is not None:
            break
        for page in range(1, limits.max_pages_per_search + 1):
            if cancel is not None and cancel.is_set():
                failure = errors.ProviderFailure(errors.CANCELLED, provider.display_name)
                break
            remaining = provider_deadline - clock()
            if remaining <= 0:
                failure = errors.ProviderFailure(errors.OUT_OF_TIME, provider.display_name)
                break
            if outcome.usable >= limits.max_results_per_run:
                break
            timeout = min(limits.request_timeout_seconds, remaining)
            outcome.requests += 1
            try:
                result = provider.search(query, page, size, timeout, now())
            except errors.ProviderFailure as error:
                failure = error
                if page == 1:
                    outcome.searches_failed += 1
                break
            if page == 1:
                outcome.searches_run += 1
            outcome.received += result.received
            outcome.unusable += result.unusable
            room = limits.max_results_per_run - outcome.usable
            kept = result.postings[:room]
            outcome.usable += len(kept)
            found.extend((posting, query) for posting in kept)
            if not result.has_more or result.received < size:
                break
            if page == limits.max_pages_per_search:
                outcome.more_available = True

    if failure is not None:
        outcome.failure = failure.kind
        outcome.message = failure.message
        outcome.http_status = failure.http_status
        outcome.status = PARTIAL if found else failure.kind
        if failure.retry_after and retry_times is not None:
            retry_times.note(provider.id, failure.retry_after, clock)
            outcome.retry_after_seconds = int(failure.retry_after)
            outcome.message = (f"{failure.message} {provider.display_name} asked to wait about "
                               f"{errors.wait_text(failure.retry_after)} before the next search.")
    else:
        outcome.status = OK if found else EMPTY

    logger.info("Job search %s: %s (%d requests, %d results, %d unusable)",
                provider.id, outcome.status, outcome.requests, outcome.usable, outcome.unusable)
    if outcome.failure and outcome.failure != errors.NOT_CONFIGURED:
        logger.error("Job search %s failed: %s (HTTP %s)", provider.id, outcome.failure, outcome.http_status)
    return found, outcome


def run_discovery(providers, queries, page_size, *, budget=None, cancel=None, clock=time.monotonic,
                  now=utc_now_iso, dedupe=True, keep_unlinked=False, mark_search=True, retry_times=RETRY_TIMES):
    """
    Run "queries" (SearchQuery list) on every provider. Returns a
    DiscoveryResult whose jobs are the app's discovered-job dictionaries,
    in provider order, then search order, then result order.

    dedupe / keep_unlinked / mark_search keep the two shapes used before
    Phase 4A: the live preview (one request, every result shown, links
    optional) and Find & Save (duplicates removed, a job without a usable
    link not saved, "search_keyword" set).
    """
    budget = budget or DiscoveryBudget()
    deadline = clock() + budget.max_seconds
    providers = list(providers)
    ids = [p.id for p in providers]
    if len(set(ids)) != len(ids):
        raise ValueError("each provider can run once per discovery")

    def one(provider):
        return _run_provider(provider, queries, page_size, deadline, cancel, clock, now, retry_times)

    if len(providers) > 1 and budget.max_concurrent_providers > 1:
        with ThreadPoolExecutor(max_workers=min(len(providers), budget.max_concurrent_providers)) as pool:
            runs = list(pool.map(one, providers))
    else:
        runs = [one(provider) for provider in providers]

    result = DiscoveryResult(outcomes=[outcome for _, outcome in runs])
    seen = set()

    for found, _ in runs:
        for posting, query in found:
            job = posting.to_discovered_job(search=query.as_search() if posting.kind != "sample" else None)
            if dedupe:
                url = normalized_job_url(job.get("job_url"))
                if not url and not keep_unlinked:
                    result.unlinked_removed += 1
                    continue
                keys = same_posting_keys(posting, job)
                if keys & seen:
                    result.duplicates_removed += 1
                    continue
                seen |= keys
            if mark_search:
                job["search_keyword"] = query.keyword
            result.jobs.append(job)

    return result


def same_posting_keys(posting, job):
    """
    Phase 4B: what makes two results the same posting of the same
    provider (a repeat, found by two searches or twice in one answer):
    the provider's job id, or a job-specific link, or - only when the
    provider sends no job id - the same title, company and location. Within
    one provider any link that is not a generic careers page or form is
    taken as naming the posting, as before Phase 4B.
    A posting from another provider is never a repeat: it is kept as an
    extra source of the opportunity (grouped later, see
    services/duplicates/).
    """
    from services.duplicates.normalize import link_facts

    keys = set()
    if posting.provider_job_id:
        keys.add(("id", posting.provider, posting.provider_job_id))
    link = link_facts(job.get("job_url"))
    if link and not link.generic:
        keys.add(("link", posting.provider, link.key))
    if not posting.provider_job_id:
        keys.add(("identity", posting.provider) + job_identity(job))
    return keys
