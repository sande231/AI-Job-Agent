"""
A deterministic fake provider for tests and benchmarks (Phase 4A).

It can never be a real source: it refuses to be created unless the
process runs with JOB_AGENT_TESTING=1, the registry never lists it, and
no endpoint can select it. It sends nothing anywhere.

Its jobs are plain dictionaries:
    {"id", "title", "company", "location", "description", "url",
     "posted", "salary_min", "salary_max", "currency", "period", "type"}
and, from Phase 4C, "closes" (a closing date), "status" (open/closed) and
"salary_text" (the salary as worded).
Scripted behaviour: failures={request_number: kind} (request_number
counts from 1), delay_seconds per request (with a clock you control),
and answers={request_number: "not_a_list" | "too_many"} to produce
malformed answers.
"""

import os

from services.discovery import errors
from services.discovery.base import ALWAYS_AVAILABLE, JobProvider, ProviderLimits
from services.discovery.models import KIND_TEST, JobPosting
from services.discovery.validation import (
    MAX_DESCRIPTION_CHARS,
    MAX_TITLE_CHARS,
    clean_text,
    is_blank,
    iso_datetime,
    positive_number,
    provider_id_text,
    safe_url,
    stated_status,
    stated_text,
)


def fake_job(number, **fields):
    """A deterministic synthetic job (example.* link, invented company)."""
    job = {
        "id": f"fake-{number}",
        "title": f"Software Engineering Intern {number}",
        "company": f"Example Company {number % 7}",
        "location": "Remote" if number % 3 == 0 else "Baltimore, MD",
        "description": ("Build Python services, write tests and review code with the backend group. "
                        f"Use SQL and Git every day. Posting number {number}."),
        "url": f"https://jobs.example.com/fake/{number}",
        "posted": f"2026-12-{1 + number % 28:02d}T08:00:00Z",
    }
    job.update(fields)
    return job


class FakeProvider(JobProvider):
    kind = KIND_TEST
    supported_filters = frozenset({"full_time"})
    supports_where = True
    supports_pagination = True
    max_page_size = 50

    def __init__(self, provider_id="fake", name="Fake Jobs", jobs=None, failures=None, answers=None,
                 limits=None, delay_seconds=0, sleep=None, configured=True, source_type="aggregator"):
        if os.environ.get("JOB_AGENT_TESTING") != "1":
            raise RuntimeError("the fake provider exists for tests only")
        self.id = provider_id
        self.display_name = name
        self.jobs = list(jobs if jobs is not None else [fake_job(n) for n in range(1, 11)])
        self.failures = dict(failures or {})
        self.answers = dict(answers or {})
        self.limits = limits or ProviderLimits()
        self.delay_seconds = delay_seconds
        self.sleep = sleep
        self.configured = configured
        self.source_type = source_type
        self.requests = []

    def configuration_status(self):
        return ALWAYS_AVAILABLE if self.configured else "not_configured"

    def fetch(self, query, page, page_size, timeout):
        if not self.configured:
            raise errors.ProviderFailure(errors.NOT_CONFIGURED, self.display_name)
        self.requests.append({"keyword": query.keyword, "where": query.where, "filters": dict(query.filters),
                              "page": page, "page_size": page_size, "timeout": timeout})
        number = len(self.requests)
        if self.delay_seconds and self.sleep:
            self.sleep(self.delay_seconds)
        if number in self.failures:
            raise errors.ProviderFailure(self.failures[number], self.display_name)
        special = self.answers.get(number)
        if special == "not_a_list":
            return {"results": "unexpected"}
        if special == "too_many":
            return {"results": [fake_job(n) for n in range(self.limits.max_items_per_response + 1)]}
        start = (page - 1) * page_size
        chosen = [dict(job) for job in self.jobs[start:start + page_size]]
        return {"results": chosen, "total": len(self.jobs), "end": start + len(chosen)}

    def results_of(self, answer):
        results = answer.get("results")
        if not isinstance(results, list):
            raise errors.ProviderFailure(errors.INVALID_RESPONSE, self.display_name)
        total, end = answer.get("total"), answer.get("end")
        return results, isinstance(total, int) and isinstance(end, int) and end < total

    def normalize(self, raw, query, retrieved_at):
        title, clipped = clean_text(raw.get("title"), MAX_TITLE_CHARS)
        if is_blank(title) or clipped:
            return None
        description, description_clipped = clean_text(raw.get("description"), MAX_DESCRIPTION_CHARS)
        link_raw = raw.get("url")
        link = safe_url(link_raw)
        return JobPosting(
            provider=self.id,
            provider_name=self.display_name,
            kind=self.kind,
            retrieved_at=retrieved_at,
            title=title,
            provider_job_id=provider_id_text(raw.get("id")),
            company=clean_text(raw.get("company"), 300)[0],
            location=clean_text(raw.get("location"), 300)[0],
            description=description,
            posting_url=link,
            employment_type=clean_text(raw.get("type"), 64)[0],
            salary_min=positive_number(raw.get("salary_min")),
            salary_max=positive_number(raw.get("salary_max")),
            salary_currency=clean_text(raw.get("currency"), 8)[0],
            salary_period=clean_text(raw.get("period"), 16)[0],
            posted_at=iso_datetime(raw.get("posted")),
            posted_text=stated_text(raw.get("posted")),
            expires_at=iso_datetime(raw.get("closes")),
            expires_text=stated_text(raw.get("closes")),
            stated_status=stated_status(raw.get("status")),
            salary_text=stated_text(raw.get("salary_text"), 200),
            application_url=safe_url(raw.get("apply_url")),
            source_type=self.source_type,
            requisition_id=clean_text(raw.get("requisition"), 100)[0],
            description_is_partial=bool(raw.get("partial")),
            description_clipped=description_clipped,
            link_rejected=link is None and isinstance(link_raw, str) and bool(link_raw.strip()),
        )
