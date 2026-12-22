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


from services import clock as app_clock
from services.discovery import errors
from services.discovery.base import NOT_CONFIGURED as CONFIG_MISSING

logger = logging.getLogger("ai_job_agent")

OK = "ok"
EMPTY = "empty"
PARTIAL = "partial"


def utc_now_iso():
    # Phase 4C: from the app's clock (services/clock.py), so a fixed time can be set in tests.
    return app_clock.utc_iso()


# Phase 4C: what happened to each search of a run, for availability
# evidence (services/freshness.py). "complete": every request of the
# search succeeded; "failed": a request failed; "not_tried": the provider
# stopped before it, was not set up, or asked to wait.
OBSERVED_IN = "_observed_in"
SEARCH_COMPLETE = "complete"
SEARCH_FAILED = "failed"
SEARCH_NOT_TRIED = "not_tried"


def search_signature(provider_id, query, page_size):
    """
    One search, as text: the provider, the words, the place, the filters
    and the page size, normalized (case, spaces and filter order do not
    matter). A changed preference or filter gives another signature.
    """
    def norm(value):
        return " ".join(str(value or "").lower().split())

    filters = ";".join(f"{norm(k)}={norm(v)}" for k, v in sorted((query.filters or {}).items()))
    return "|".join((provider_id, norm(query.keyword), norm(query.where), filters, str(int(page_size))))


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
    searches: list = field(default_factory=list)  # Phase 4C: one record per planned search (server only)
    started_at: str = None       # Phase 4D: when this provider's part of the run started (server only)
    without_link: int = 0        # Phase 4D: results dropped for a missing or unsafe link (server only)

    def server_record(self):
        """Phase 4D: the outcome kept on the server for the source's search history (never sent)."""
        return {**self.public(), "started_at": self.started_at, "without_link": self.without_link,
                "search_outcomes": [{"status": s["status"], "searched_at": s["searched_at"]} for s in self.searches]}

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

    def search_records(self):
        """Phase 4C: every planned search of the run (server only, never sent to the browser)."""
        return [record for outcome in self.outcomes for record in outcome.searches]

    def summary(self):
        return {
            "search_records": self.search_records(),
            # Phase 4D: each provider's outcome for its search history (server only, never sent).
            "provider_runs": [o.server_record() for o in self.outcomes],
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
    planned = list(queries[:limits.max_searches])
    size = max(1, min(page_size, limits.max_results_per_search, provider.max_page_size))
    started = now()
    outcome.started_at = started

    def record(query, status, exhaustive=False, received=0):
        outcome.searches.append({
            "provider": provider.id, "signature": search_signature(provider.id, query, size),
            "keyword": query.keyword, "where": query.where, "filters": dict(query.filters or {}),
            "page_size": size, "status": status, "exhaustive": bool(exhaustive), "received": received,
            "searched_at": started,
        })

    def not_tried(rest):
        for query in rest:
            record(query, SEARCH_NOT_TRIED)

    wait = retry_times.wait_left(provider.id, clock) if retry_times is not None else 0
    if wait > 0:
        not_tried(planned)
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
        not_tried(planned)
        return found, outcome

    provider_deadline = min(deadline, clock() + limits.max_seconds)
    failure = None

    for position, query in enumerate(planned):
        if failure is not None:
            not_tried(planned[position:])
            break
        received = 0
        exhaustive = False
        tried = False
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
            tried = True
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
            received += result.received
            room = limits.max_results_per_run - outcome.usable
            kept = result.postings[:room]
            outcome.usable += len(kept)
            found.extend((posting, query, search_signature(provider.id, query, size)) for posting in kept)
            if not result.has_more or result.received < size:
                # Phase 4C: every result of this search came back only if the
                # provider said no more pages exist, fewer came back than were
                # asked for, and none was cut by the run's limit.
                exhaustive = not result.has_more and result.received < size and len(kept) == len(result.postings)
                break
            if page == limits.max_pages_per_search:
                outcome.more_available = True
        if failure is not None:
            record(query, SEARCH_FAILED if tried else SEARCH_NOT_TRIED, received=received)
            not_tried(planned[position + 1:])
            break
        record(query, SEARCH_COMPLETE if tried else SEARCH_NOT_TRIED, exhaustive=exhaustive and tried,
               received=received)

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
    outcome_of = {outcome.provider: outcome for outcome in result.outcomes}
    seen = {}

    for found, _ in runs:
        for posting, query, signature in found:
            job = posting.to_discovered_job(search=query.as_search() if posting.kind != "sample" else None)
            if dedupe:
                url = normalized_job_url(job.get("job_url"))
                if not url and not keep_unlinked:
                    result.unlinked_removed += 1
                    if posting.provider in outcome_of:
                        outcome_of[posting.provider].without_link += 1
                    continue
                keys = same_posting_keys(posting, job)
                repeated = keys & seen.keys()
                if repeated:
                    result.duplicates_removed += 1
                    # Phase 4C: the first copy was returned by this search too.
                    first = seen[next(iter(sorted(repeated)))]
                    if mark_search and signature not in first[OBSERVED_IN]:
                        first[OBSERVED_IN].append(signature)
                    continue
                for key in keys:
                    seen[key] = job
            if mark_search:
                job["search_keyword"] = query.keyword
                # Phase 4C: which searches returned it (server only: removed
                # before anything is sent to the browser).
                job[OBSERVED_IN] = [signature]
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
