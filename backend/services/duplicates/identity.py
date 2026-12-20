"""
Phase 4B: the indexed identity columns of a saved posting, and the record
the duplicate engine reads from a saved job.

Every value is derived from what is already stored (title, company,
location, link, and the provider record kept since Phase 4A); nothing is
invented. Older rows without a provider record get only the keys their
own fields support.
"""

import json

from services.duplicates import normalize as n

# How saved jobs from before Phase 4A name their source.
LEGACY_SOURCES = {"adzuna": "adzuna", "sample jobs": "sample"}
SOURCE_TYPES = {"adzuna": "aggregator", "sample": "sample"}


def _details(search_details):
    if isinstance(search_details, str):
        try:
            search_details = json.loads(search_details)
        except ValueError:
            return {}
    return search_details if isinstance(search_details, dict) else {}


def source_record(search_details):
    record = _details(search_details).get("source_record")
    return record if isinstance(record, dict) else {}


def provider_of(source, search_details):
    record = source_record(search_details)
    provider = record.get("provider")
    if isinstance(provider, str) and provider.strip():
        return provider.strip().lower()[:64]
    return LEGACY_SOURCES.get(str(source or "").strip().lower())


def identity_columns(title, company, location, job_url, source, search_details):
    """Column values for discovered_jobs (all text or None)."""
    record = source_record(search_details)
    link = n.link_facts(job_url)
    facts = n.title_facts(title)
    employer = n.employer_key(company)
    return {
        "identity_key": n.legacy_identity_key(title, company, location),
        "legacy_url_key": n.legacy_url_key(job_url),
        "link_key": link.key if link and link.job_specific else None,
        "provider": provider_of(source, search_details),
        "provider_job_id": n.clean_identifier(record.get("provider_job_id")),
        "requisition_id": n.requisition_key(record.get("requisition_id")),
        "employer_key": employer or None,
        "title_key": facts.core or None,
        "identity_version": n.NORMALIZATION_VERSION,
    }


IDENTITY_COLUMNS = ("identity_key", "legacy_url_key", "link_key", "provider", "provider_job_id", "requisition_id",
                    "employer_key", "title_key", "identity_version")


def engine_record(job):
    """The duplicate engine's view of a saved discovered job."""
    details = _details(job.get("search_details"))
    record = source_record(details)
    provider = provider_of(job.get("source"), details) or "manual"
    kind = record.get("kind") or ("sample" if provider == "sample" else "live")
    return {
        "key": job["id"],
        "kind": "sample" if kind == "sample" else "live",
        "provider": provider,
        "source_type": record.get("source_type") or SOURCE_TYPES.get(provider, "manual" if provider == "manual" else ""),
        "provider_job_id": record.get("provider_job_id"),
        "requisition_id": record.get("requisition_id"),
        "title": job.get("title"),
        "company": job.get("company"),
        "location": job.get("location"),
        "description": job.get("description"),
        "description_partial": bool(record.get("description_partial")),
        "posting_url": job.get("job_url"),
        "application_url": record.get("application_url"),
        "posted_at": record.get("posted_at") or details.get("created"),
        "employment_type": record.get("employment_type"),
        "salary_min": details.get("salary_min"),
        "salary_max": details.get("salary_max"),
    }
