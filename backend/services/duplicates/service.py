"""
Phase 4B: duplicate groups of the saved postings, for the API.

Groups are computed when they are read, from the saved postings and the
person's own decisions; nothing about an automatic group is stored, so a
change of rules, a removed posting or an undone decision can never leave
a stale group behind. Every posting keeps its own row, its own analysis
and its own application link: a group only decides how postings are
shown and counted.

No AI, no network, no link is visited.
"""

import hashlib
import os
import threading
from dataclasses import dataclass, field

from database import database as db
from services.duplicates import grouping
from services.duplicates.identity import engine_record, provider_of, source_record
from services.duplicates.normalize import clean_identifier, legacy_identity_key, link_facts

# The Phase 4B held-out gate (precision >= 0.99, no group across
# conflicting requisitions or sample/live) passed, so automatic grouping
# is on. JOB_AGENT_AUTOMATIC_GROUPING=0 switches it off: only the
# person's own "same job" decisions then join postings, and every
# automatic match is shown as a possible duplicate instead.
def automatic_grouping_enabled():
    return os.environ.get("JOB_AGENT_AUTOMATIC_GROUPING", "1").strip() != "0"


SOURCE_TYPE_LABELS = {
    "aggregator": "Job board",
    "employer_feed": "Employer's job system",
    "public_board": "Public job board",
    "sample": "Sample data",
    "manual": "Added by you",
}


# ---------------------------------------------------------------- saving

def existing_source_posting(job, connection=None):
    """
    The saved row that is this same posting of the same source, or None.

    Same provider and same provider job id; or the same link (the rule
    used before Phase 4B) from the same provider or from a row saved
    before providers were recorded; or, when the saved row has no
    provider job id to tell them apart, the same title, company and
    location from the same provider. "connection": one read connection
    shared by many lookups (database.lookup_connection), or None. A copy of the posting from another
    provider is not this posting: it is saved as another source of the
    opportunity and grouped (that is how its source is kept).
    """
    details = job.get("search_details")
    record = source_record(details)
    provider = provider_of(job.get("source"), details)
    provider_job_id = clean_identifier(record.get("provider_job_id"))

    if provider and provider_job_id:
        rows = db.find_discovered_jobs_by_provider_job(provider, provider_job_id, connection)
        if rows:
            return rows[0]

    link = link_facts(job.get("job_url"))
    if link is not None and not link.generic:
        for row in db.find_discovered_jobs_by_legacy_url(job.get("job_url"), connection):
            if row["_provider"] in (None, provider):
                return row

    identity = legacy_identity_key(job.get("title"), job.get("company"), job.get("location"))
    for row in db.find_discovered_jobs_by_identity(identity, connection):
        if row["_provider"] in (None, provider) and not row["_provider_job_id"]:
            return row

    return None


# ---------------------------------------------------------------- grouping

@dataclass
class Opportunities:
    """Saved postings grouped into opportunities."""
    jobs: dict                                  # id -> saved job
    result: object                              # grouping.GroupingResult
    representative_of: dict                     # group id -> representative job id
    chosen: dict                                # group id -> True when the person chose the representative
    applications: dict = field(default_factory=dict)  # job id -> application summary

    def group_id(self, job_id):
        return self.result.membership[job_id]

    def members(self, job_id):
        return self.result.groups[self.group_id(job_id)]

    def representative(self, job_id):
        return self.representative_of[self.group_id(job_id)]

    def possible_ids(self, job_id):
        """Postings in other groups that may be the same opportunity."""
        out = []
        for other in sorted(self.result.possible_links.get(self.group_id(job_id), {})):
            out.extend(self.result.groups[other])
        return sorted(out)

    def info(self, job_id):
        """The short duplicate facts shown with each saved job."""
        members = self.members(job_id)
        return {
            "opportunity_id": self.representative(job_id),
            "representative": self.representative(job_id) == job_id,
            "sources": len(members),
            "source_ids": list(members),
            "possible_duplicates": len(self.possible_ids(job_id)),
            "grouped_by_you": any(self.result.manual_pairs.get(grouping._pair(a, b)) == "same"
                                  for a in members for b in members if a < b),
        }

    def application_in_group(self, job_id, others_only=False):
        for member in self.members(job_id):
            if others_only and member == job_id:
                continue
            if member in self.applications:
                return member, self.applications[member]
        return None

    def summary(self):
        multi = [g for g in self.result.groups.values() if len(g) > 1]
        possible_groups = {g for g, links in self.result.possible_links.items() if links}
        return {
            "postings": len(self.jobs),
            "opportunities": len(self.result.groups),
            "grouped_opportunities": len(multi),
            "extra_sources": sum(len(g) - 1 for g in multi),
            "opportunities_to_review": len(possible_groups),
            "automatic_grouping": self.result.automatic,
        }


def _application_summaries():
    out = {}
    for application in db.get_applications_from_db():
        job_id = application.get("discovered_job_id")
        if job_id:
            out[job_id] = {"id": application["id"], "status": application.get("status")}
    return out


def _representative_rank(record, posting, applications):
    """Policy section 7 (smaller sorts first), after the person's choice."""
    link = link_facts(record.get("application_url")) or link_facts(record.get("posting_url"))
    return (
        0 if record["key"] in applications else 1,
        0 if record.get("source_type") == "employer_feed" else 1,
        0 if not record.get("description_partial") and (record.get("description") or "").strip() else 1,
        0 if link is not None and link.job_specific else 1,
        -(posting.content.size if posting is not None and posting.content is not None else 0),
        posting.posted if posting is not None and posting.posted is not None else float("inf"),
        record["key"],
    )


# The last grouping, kept under a fingerprint of everything it was computed
# from (the engine's records, the person's decisions and representative
# choices, the application links and the automatic switch). Grouping is a
# pure, order-independent function of those inputs, so an equal
# fingerprint means an equal answer: nothing has to be invalidated, and a
# change anywhere (a new posting, an edit, a decision, an undo, an
# application) changes the fingerprint and computes the groups again.
_CACHE = {"key": None, "value": None}
_CACHE_LOCK = threading.Lock()


def _fingerprint(records, decisions, actions, applications, automatic):
    # Order kept: a later decision on the same pair replaces an earlier one.
    material = repr((records, list(decisions), actions, sorted(applications), automatic))
    return hashlib.blake2b(material.encode("utf-8", "surrogatepass"), digest_size=32).digest()


def clear_cache():
    with _CACHE_LOCK:
        _CACHE.update(key=None, value=None)


def _compute(records, decisions, actions, applications, automatic, jobs):
    result = grouping.group_postings(records, decisions=decisions, automatic=automatic)
    choices = {}
    for action in actions:
        if action["kind"] == "representative" and action["job_ids"] and action["job_ids"][0] in jobs:
            choices[result.membership[action["job_ids"][0]]] = action["job_ids"][0]

    by_key = {record["key"]: record for record in records}
    representative_of, chosen = {}, {}
    for group_id, members in result.groups.items():
        if group_id in choices:
            representative_of[group_id], chosen[group_id] = choices[group_id], True
            continue
        representative_of[group_id] = min(
            members, key=lambda key: _representative_rank(by_key[key], result.postings.get(key), applications))
        chosen[group_id] = False
    return result, representative_of, chosen


def current_opportunities(saved=None):
    """Group every saved posting (or the given list of saved jobs)."""
    saved = db.get_discovered_jobs_from_db() if saved is None else saved
    jobs = {job["id"]: job for job in saved}
    records = [engine_record(job) for job in saved]
    decisions = [(a, b, d) for a, b, d in db.active_duplicate_decisions() if a in jobs and b in jobs]
    applications = _application_summaries()
    actions = [{"kind": action["kind"], "job_ids": list(action["job_ids"] or [])}
               for action in db.duplicate_actions() if action["kind"] == "representative"]
    automatic = automatic_grouping_enabled()

    key = _fingerprint(records, decisions, actions, {job_id: None for job_id in applications}, automatic)
    with _CACHE_LOCK:
        cached = _CACHE["value"] if _CACHE["key"] == key else None
    if cached is None:
        cached = _compute(records, decisions, actions, applications, automatic, jobs)
        with _CACHE_LOCK:
            _CACHE.update(key=key, value=cached)
    result, representative_of, chosen = cached
    return Opportunities(jobs=jobs, result=result, representative_of=dict(representative_of), chosen=dict(chosen),
                         applications=applications)


def one_per_opportunity(opportunities, jobs):
    """The jobs with one posting per opportunity: its representative when
    it is among them, otherwise the first of them (order kept)."""
    chosen = {}
    for job in jobs:
        group = opportunities.group_id(job["id"])
        if group not in chosen or opportunities.representative_of[group] == job["id"]:
            chosen[group] = job["id"]
    return [job for job in jobs if chosen[opportunities.group_id(job["id"])] == job["id"]]


# ---------------------------------------------------------------- detail

def _source_entry(opportunities, job_id):
    job = opportunities.jobs[job_id]
    record = engine_record(job)
    stated = source_record(job.get("search_details"))
    return {
        "id": job_id,
        "title": job.get("title"),
        "company": job.get("company"),
        "location": job.get("location"),
        "source": job.get("source"),
        "source_type": SOURCE_TYPE_LABELS.get(record["source_type"], "Job board" if record["provider"] != "manual"
                                              else "Added by you"),
        "job_url": job.get("job_url") or None,
        "application_url": stated.get("application_url"),
        "posted_at": record.get("posted_at"),
        "description_partial": record["description_partial"],
        "requisition_id": clean_identifier(stated.get("requisition_id")),
        "representative": opportunities.representative(job_id) == job_id,
        "application": opportunities.applications.get(job_id),
        "status": job.get("status"),
    }


def _why(opportunities, a, b):
    explained = opportunities.result.explain(a, b)
    if explained.get("manual") == "same":
        return ["You grouped these postings."]
    if explained.get("manual") == "different":
        return ["You marked these as different jobs."]
    reasons = list(explained["reasons"])
    if explained.get("not_grouped_because"):
        reasons.append(explained["not_grouped_because"])
    return reasons


def duplicate_detail(opportunities, job_id):
    """Sources of this posting's opportunity and possible duplicates."""
    members = opportunities.members(job_id)
    representative = opportunities.representative(job_id)
    sources = []
    for member in members:
        entry = _source_entry(opportunities, member)
        entry["why"] = [] if member == representative else _why(opportunities, representative, member)
        sources.append(entry)
    sources.sort(key=lambda entry: (not entry["representative"], entry["id"]))

    possible = []
    for other in opportunities.possible_ids(job_id):
        entry = _source_entry(opportunities, other)
        best = next((m for m in members if opportunities.result.compared(m, other)), members[0])
        entry["why"] = _why(opportunities, best, other)
        possible.append(entry)

    application = opportunities.application_in_group(job_id)
    return {
        **opportunities.info(job_id),
        "representative_chosen_by_you": opportunities.chosen[opportunities.group_id(job_id)],
        "sources_detail": sources,
        "possible": possible,
        "application_in_opportunity": None if application is None else {
            "job_id": application[0], **application[1]},
    }


def review_queue(opportunities, limit=50):
    """Pairs of opportunities that may be the same job, for the person to
    decide (deterministic order: lowest representative ids first)."""
    seen, items = set(), []
    for group_id in sorted(opportunities.result.possible_links, key=lambda g: opportunities.representative_of[g]):
        for other, reasons in sorted(opportunities.result.possible_links[group_id].items()):
            pair = tuple(sorted((group_id, other), key=lambda g: opportunities.representative_of[g]))
            if pair in seen:
                continue
            seen.add(pair)
            first, second = (opportunities.representative_of[g] for g in pair)
            items.append({
                "jobs": [_source_entry(opportunities, first), _source_entry(opportunities, second)],
                "sources": [len(opportunities.result.groups[pair[0]]), len(opportunities.result.groups[pair[1]])],
                "why": list(reasons)[:4] or _why(opportunities, first, second),
            })
    return {"total": len(items), "items": items[:limit]}


# ---------------------------------------------------------------- the person's decisions

def plan_group(job_ids):
    """Pairs that join these postings (and so their current groups)."""
    ordered = sorted(set(job_ids))
    return [(a, b, "same") for a, b in zip(ordered, ordered[1:])]


def group_conflict(opportunities, job_ids):
    """Why these postings cannot be one opportunity, or None."""
    kinds = {engine_record(opportunities.jobs[j])["kind"] for j in job_ids}
    if len(kinds) > 1:
        return "Sample jobs cannot be grouped with real postings."
    applications = {opportunities.applications[j]["id"] for j in job_ids if j in opportunities.applications}
    for j in job_ids:
        found = opportunities.application_in_group(j)
        if found:
            applications.add(found[1]["id"])
    if len(applications) > 1:
        return ("These postings are linked to different applications. Grouping them would mix their "
                "application history, so they stay separate.")
    return None


def plan_separate(opportunities, job_id):
    """Pairs that take this posting out of its group."""
    return [(job_id, other, "different") for other in opportunities.members(job_id) if other != job_id]


def plan_different(job_ids):
    ordered = sorted(set(job_ids))
    return [(a, b, "different") for i, a in enumerate(ordered) for b in ordered[i + 1:]]
