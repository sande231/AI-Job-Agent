"""
The standard job record (Phase 4A).

A JobPosting holds only what a provider states. Nothing is inferred here:
a field the provider does not supply stays None (unknown). The local
engine's own readings (work arrangement from the text, employment type
from the title, requirements, levels) are made later, by job_preferences,
job_understanding and job_matching, and each says where it came from
("title", "description", "job_board").

to_discovered_job() gives the dictionary the rest of the app has always
used (title, company, location, description, job_url, source,
search_details). search_details keeps each provider's own values with
the keys used before Phase 4A, so matching sees exactly what it saw
before, and adds SOURCE_RECORD: the standard fields worth keeping. The
raw provider answer is never stored.
"""

from dataclasses import dataclass, field
from typing import Mapping, Optional

# Key of the standard fields inside search_details. job_matching leaves
# it out of a job's fingerprint, so the same posting from two providers
# is matched identically.
SOURCE_RECORD = "source_record"

# Shown when a provider names no company (the database needs a value;
# the standard record keeps None).
UNKNOWN_COMPANY = "Unknown Company"

KIND_LIVE = "live"
KIND_SAMPLE = "sample"
KIND_TEST = "test"


@dataclass(frozen=True)
class JobPosting:
    provider: str                       # provider id, e.g. "adzuna"
    provider_name: str                  # display name, e.g. "Adzuna"
    kind: str                           # live / sample / test
    retrieved_at: str                   # when this app received it (UTC ISO)
    title: Optional[str]
    provider_job_id: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    description: Optional[str] = None
    posting_url: Optional[str] = None
    application_url: Optional[str] = None
    work_arrangement: Optional[str] = None   # only a provider field, never read from text
    employment_type: Optional[str] = None    # the provider's own value, uninterpreted
    experience_level: Optional[str] = None   # the provider's own value, uninterpreted
    salary_min: Optional[float] = None       # stated by the employer only
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    salary_period: Optional[str] = None
    posted_at: Optional[str] = None          # source posting date (UTC ISO), if valid
    updated_at: Optional[str] = None
    expires_at: Optional[str] = None         # source closing date (UTC ISO), if valid
    # Phase 4C: the dates exactly as the source wrote them (their precision
    # - date only, a time without a zone - is read from this text, never
    # assumed), the source's own open/closed statement, and its salary
    # wording.
    posted_text: Optional[str] = None
    expires_text: Optional[str] = None
    stated_status: Optional[str] = None      # "open" / "closed", only when the source states it
    salary_text: Optional[str] = None
    # Phase 4B: what kind of source this is (aggregator, employer_feed,
    # public_board, sample, test) and the employer's requisition number
    # only when the source states it (never derived from text).
    source_type: Optional[str] = None
    requisition_id: Optional[str] = None
    description_is_partial: bool = False     # the provider sends a snippet, not the full text
    description_clipped: bool = False        # longer than this app keeps
    link_rejected: bool = False              # a link was sent but is not a safe http(s) link
    # The fields as the rest of the app has always stored them for this
    # provider (legacy search_details keys), and the legacy "empty" forms
    # of missing values - see to_discovered_job().
    source_values: Mapping = field(default_factory=dict)
    legacy_fields: Mapping = field(default_factory=dict)

    @property
    def is_sample(self):
        return self.kind == KIND_SAMPLE

    def source_record(self):
        """The standard fields kept with a saved job (no raw payload, no nulls)."""
        record = {
            "provider": self.provider,
            "kind": self.kind,
            "provider_job_id": self.provider_job_id,
            "source_type": self.source_type,
            "requisition_id": self.requisition_id,
            "application_url": self.application_url,
            "country": self.country,
            "work_arrangement": self.work_arrangement,
            "employment_type": self.employment_type,
            "experience_level": self.experience_level,
            # Phase 4C: the stated amounts of every provider (Phase 4A kept
            # only the currency and period here).
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "salary_currency": self.salary_currency,
            "salary_period": self.salary_period,
            "salary_text": self.salary_text,
            "posted_at": self.posted_at,
            "posted_text": self.posted_text,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
            "expires_text": self.expires_text,
            "status": self.stated_status,
            "retrieved_at": self.retrieved_at,
            "description_partial": self.description_is_partial or None,
            "description_clipped": self.description_clipped or None,
            "link_rejected": self.link_rejected or None,
        }
        return {key: value for key, value in record.items() if value is not None}

    def to_discovered_job(self, search=None):
        """
        The app's discovered-job dictionary. "search" is {"keyword",
        "where"} of the search that found it (None for sample jobs).
        """
        legacy = self.legacy_fields
        job = {
            "title": self.title,
            "company": self.company if self.company is not None else legacy.get("company", UNKNOWN_COMPANY),
            "description": self.description if self.description is not None else legacy.get("description", ""),
            "location": self.location if self.location is not None else legacy.get("location", ""),
            "job_url": self.posting_url if self.posting_url is not None else legacy.get("job_url", ""),
            "source": self.provider_name,
        }
        if self.kind == KIND_SAMPLE:
            # Sample jobs are stored as they always were (no search
            # details); "source" says "Sample Jobs".
            return job
        details = dict(self.source_values)
        if search is not None:
            details = {"keyword": search.get("keyword"), "where": search.get("where"), **details}
        job["search_details"] = {**details, SOURCE_RECORD: self.source_record()}
        return job
