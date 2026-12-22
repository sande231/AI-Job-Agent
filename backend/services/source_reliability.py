"""
Phase 4D: facts about each job source, from what this app already stored.
Rules version 4d.1 (the written policy defines every fact, its unit, its
denominator and its time window).

- Counts with their units, never a score, a percentage or a ranking.
- Unknown stays unknown: a fact with no record is None, never zero.
- No link is ever visited, so none is called broken.
- What a source sent (excerpts, links, repeats, search outcomes) is kept
  apart from what the postings themselves say (warnings in the text,
  stated dates and closings).
- Nothing is fetched and nothing is changed: every fact is worked out from
  the saved postings, the Phase 4B groups, the Phase 4C observations and
  search records, and the Phase 4D provider run records.
"""

import hashlib
import re
from urllib.parse import urlsplit

from database import source_settings as settings_db
from services import freshness as freshness_rules
from services import posting_checks
from services.discovery.validation import safe_url
from services.duplicates.identity import engine_record, source_record
from services.source_visibility import Visibility, source_key_of

RULES_VERSION = "4d.1"

TYPE_LABELS = {
    "aggregator": "Job board",
    "employer_feed": "Employer's job system",
    "public_board": "Public job board",
    "sample": "Sample data",
    "manual": "Added by you",
    "unknown": "Source type not recorded",
}

POSTING_FACTS = (
    "description.complete", "description.partial", "description.missing",
    "links.valid", "links.missing", "links.invalid", "links.unsafe", "links.not_checked", "links.application_link",
    "duplicates.same_source", "duplicates.other_sources", "duplicates.possible",
    "reposts.confirmed", "reposts.possible",
    "warnings.instructions_to_ai", "warnings.too_little_information", "warnings.postings",
    "age.recent", "age.older", "age.not_stated",
    "availability.recently_observed", "availability.possibly_closed", "availability.closed",
    "availability.unknown", "availability.conflicting",
)

_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.\-]*):")

# Phase 3B checks of a posting's text, kept by a digest of the text so a
# list read again does not run them again (bounded).
_CHECKS = {}
_CHECKS_LIMIT = 60_000


def text_checks(title, description):
    """(first suspicious sentence or None, sufficient, reason) - Phase 3B checks, unchanged."""
    material = f"{title or ''}\x00{description or ''}".encode("utf-8", "surrogatepass")
    key = hashlib.blake2b(material, digest_size=16).digest()
    found = _CHECKS.get(key)
    if found is None:
        suspicious = posting_checks.suspicious_sentences(description or "")
        quality = posting_checks.description_quality(title or "", description or "")
        found = (suspicious[0] if suspicious else None, bool(quality.get("sufficient")), quality.get("reason") or "")
        if len(_CHECKS) >= _CHECKS_LIMIT:
            _CHECKS.clear()
        _CHECKS[key] = found
    return found


def link_kind(value):
    """valid / unsafe / invalid / None (no link). Structure only: a link is never visited."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if safe_url(text):
        return "valid"
    scheme = _SCHEME.match(text)
    if scheme and scheme.group(1).lower() not in ("http", "https"):
        return "unsafe"
    if scheme:
        try:
            parts = urlsplit(text)
            if parts.username is not None or parts.password is not None or "@" in parts.netloc:
                return "unsafe"
        except ValueError:
            pass
    return "invalid"


def link_detail(kind, value):
    """What is wrong with a link, without repeating it (it may hold a password or a script)."""
    if kind == "unsafe":
        scheme = _SCHEME.match((value or "").strip())
        name = scheme.group(1).lower() if scheme else ""
        if name in ("http", "https"):
            return "The link contains a user name or password. It is not offered as a link."
        return f"The link uses “{name}:”, which is not a web address. It is not offered as a link."
    if kind == "invalid":
        return "The link is not a complete web address (http or https)."
    if kind is None:
        return "No link to the posting or an application was saved."
    return "A web address, not checked: this app never visits job links."


def _date(text):
    stated = freshness_rules.stated_date(text)
    return stated["date"] if stated else None


def _empty_postings():
    return {
        "saved": 0, "opportunities": 0, "shared_opportunities": 0,
        "description": {"complete": 0, "partial": 0, "missing": 0},
        "links": {"valid": 0, "missing": 0, "invalid": 0, "unsafe": 0, "confirmed_broken": 0, "not_checked": 0,
                  "application_link": 0},
        "duplicates": {"same_source": 0, "other_sources": 0, "possible": 0},
        "reposts": {"confirmed": 0, "possible": 0},
        "warnings": {"instructions_to_ai": 0, "too_little_information": 0, "postings": 0},
        "age": {"recent": 0, "older": 0, "not_stated": 0},
        "availability": {"recently_observed": 0, "possibly_closed": 0, "closed": 0, "closed_explicitly": 0,
                         "unknown": 0, "conflicting": 0},
    }


class Facts:
    """Every saved posting's facts (one pass), and the evidence behind each count."""

    def __init__(self, saved, opportunities, hidden, now=None):
        self.saved = {job["id"]: job for job in saved}
        self.opportunities = opportunities
        self.hidden = set(hidden)
        self.visibility = Visibility(opportunities, self.hidden)
        self.key = self.visibility.key
        self.fresh, _ = freshness_rules.freshness_for(saved, None, now=now)
        self.history = settings_db.stated_posted_history()
        self.observed = settings_db.observation_times()
        self.posting = {job_id: self._posting(job) for job_id, job in self.saved.items()}

    def _posting(self, job):
        job_id = job["id"]
        record = source_record(job.get("search_details"))
        facts, evidence = set(), {}

        plain = posting_checks.plain_text(job.get("description") or "").strip()
        if not plain:
            facts.add("description.missing")
            evidence["description.missing"] = "The source sent no description."
        elif record.get("description_partial") or record.get("description_clipped"):
            facts.add("description.partial")
            evidence["description.partial"] = ("Marked by the source as a short excerpt." if record.get(
                "description_partial") else "Cut to this app's size limit when it was received.")
        else:
            facts.add("description.complete")

        link = job.get("job_url") if isinstance(job.get("job_url"), str) and job.get("job_url").strip() else None
        application = record.get("application_url")
        if application:
            facts.add("links.application_link")
        kind = link_kind(link) or link_kind(application)
        name = {"valid": "links.valid", "unsafe": "links.unsafe", "invalid": "links.invalid", None: "links.missing"}[kind]
        facts.add(name)
        evidence[name] = link_detail(kind, link or application)
        if kind is not None:
            facts.add("links.not_checked")
            evidence["links.not_checked"] = "Not checked: this app never visits job links."

        o = self.opportunities
        members = o.members(job_id)
        mine = self.key[job_id]
        same = [m for m in members if m != job_id and self.key.get(m) == mine]
        other = [m for m in members if self.key.get(m) != mine]
        if same:
            facts.add("duplicates.same_source")
            evidence["duplicates.same_source"] = f"Grouped with {len(same)} other posting(s) of this source."
        if other:
            facts.add("duplicates.other_sources")
            evidence["duplicates.other_sources"] = f"The same job is also saved from {len(other)} other source(s)."
        if o.possible_ids(job_id):
            facts.add("duplicates.possible")
            evidence["duplicates.possible"] = "May be the same job as another saved posting (not grouped)."

        fresh = self.fresh.get(job_id) or {}
        posted = (fresh.get("posted") or {}).get("date")
        if posted and same:
            dates = (((self.fresh.get(m) or {}).get("posted") or {}).get("date") for m in same)
            earlier = sorted(d for d in dates if d and d < posted)
            if earlier:
                facts.add("reposts.confirmed")
                evidence["reposts.confirmed"] = (f"This posting states {posted}; another posting of this source "
                                                 f"for the same job states {earlier[0]}.")
        if "reposts.confirmed" not in facts and posted:
            stated = [d for d in (_date(text) for text in self.history.get(job_id, [])) if d]
            first_seen = fresh.get("first_seen_at")
            if stated and min(stated).isoformat() < posted:
                facts.add("reposts.possible")
                evidence["reposts.possible"] = (f"The source stated {min(stated).isoformat()} before and now "
                                                f"states {posted}.")
            elif first_seen and first_seen[:10] < posted and job.get("source") != freshness_rules.SAMPLE_SOURCE:
                facts.add("reposts.possible")
                evidence["reposts.possible"] = (f"First found by this app on {first_seen[:10]} (UTC); the source "
                                                f"now states {posted}.")

        suspicious, sufficient, reason = text_checks(job.get("title"), job.get("description"))
        if suspicious:
            facts.add("warnings.instructions_to_ai")
            evidence["warnings.instructions_to_ai"] = f"“{suspicious[:200]}”"
        if not sufficient:
            facts.add("warnings.too_little_information")
            evidence["warnings.too_little_information"] = reason or "Too little about the job to compare."
        if suspicious or not sufficient:
            facts.add("warnings.postings")
            evidence["warnings.postings"] = evidence.get("warnings.instructions_to_ai") or \
                evidence["warnings.too_little_information"]

        age = fresh.get("age") or "unknown"
        facts.add({"recent": "age.recent", "older": "age.older"}.get(age, "age.not_stated"))
        availability = fresh.get("availability") or "unknown"
        facts.add(f"availability.{availability}")
        if availability == "closed":
            facts.add("availability.closed_explicitly")
            evidence["availability.closed"] = evidence["availability.closed_explicitly"] = \
                "Closed on the source's own statement (a passed closing date or a closed status)."
            listing = [m for m in other if ((self.fresh.get(m) or {}).get("availability") or "unknown") != "closed"]
            if listing:
                facts.add("availability.conflicting")
                evidence["availability.conflicting"] = "Closed here, still listed by another source."
        return {"facts": facts, "evidence": evidence}

    # ------------------------------------------------------------ per source

    def postings_of(self, key):
        return [job_id for job_id in self.saved if self.key[job_id] == key]

    def posting_counts(self, key):
        out = _empty_postings()
        ids = self.postings_of(key)
        out["saved"] = len(ids)
        groups, shared = set(), set()
        for job_id in ids:
            group = self.opportunities.group_id(job_id)
            groups.add(group)
            if any(self.key.get(m) != key for m in self.opportunities.members(job_id)):
                shared.add(group)
            for fact in self.posting[job_id]["facts"]:
                section, name = fact.split(".")
                out[section][name] += 1
        out["opportunities"] = len(groups)
        out["shared_opportunities"] = len(shared)
        out["links"]["confirmed_broken"] = 0
        return out

    def evidence(self, key, fact, limit=25):
        ids = sorted((job_id for job_id in self.postings_of(key) if fact in self.posting[job_id]["facts"]),
                     reverse=True)
        items = []
        for job_id in ids[:limit]:
            job = self.saved[job_id]
            items.append({"job_id": job_id, "title": job.get("title") or "", "company": job.get("company") or "",
                          "detail": self.posting[job_id]["evidence"].get(fact, "")})
        return {"fact": fact, "total": len(ids), "items": items}


# ---------------------------------------------------------------- search history

def _empty_searches():
    return {
        "runs": {"recorded": 0, "complete": 0, "partial": 0, "failed": 0, "rate_limited": 0,
                 "outcome_not_recorded": 0},
        "searches": {"planned": 0, "complete": 0, "failed": 0, "not_tried": 0},
        "requests": {"sent": None},
        "results": {"received": None, "unusable": None, "without_link": None},
        "last_successful_search": None,
        "last_failure": None,
        "last_observed_posting": None,
    }


def search_history(runs, records):
    """{source key: search facts} from Phase 4D run records and Phase 4C search records."""
    out = {}
    recorded = {(row["provider"], row["started_at"]) for row in runs}
    failures = {}

    def entry(key):
        return out.setdefault(key, _empty_searches())

    def note_failure(key, at, kind):
        if key not in failures or at >= failures[key]["at"]:
            failures[key] = {"at": at, "kind": kind}

    def note_success(key, at):
        facts = entry(key)
        if facts["last_successful_search"] is None or at > facts["last_successful_search"]:
            facts["last_successful_search"] = at

    for row in runs:
        key = row["provider"]
        facts = entry(key)
        facts["runs"]["recorded"] += 1
        facts["runs"][row["status"]] += 1
        if row["failure"] == "rate_limited":
            facts["runs"]["rate_limited"] += 1
        for name in ("planned", "complete", "failed", "not_tried"):
            facts["searches"][name] += row[f"searches_{name}"]
        facts["requests"]["sent"] = (facts["requests"]["sent"] or 0) + row["requests"]
        for name, column in (("received", "received"), ("unusable", "unusable"), ("without_link", "without_link")):
            facts["results"][name] = (facts["results"][name] or 0) + row[column]
        if row["searches_complete"]:
            note_success(key, row["started_at"])
        if row["status"] != "complete":
            note_failure(key, row["started_at"], row["failure"])

    legacy = {}
    for record in records:
        run = (record["provider"], record["searched_at"])
        if run in recorded:
            continue
        legacy.setdefault(run, []).append(record["status"])
    for (key, at), statuses in sorted(legacy.items()):
        facts = entry(key)
        complete = statuses.count("complete")
        failed = statuses.count("failed")
        not_tried = statuses.count("not_tried")
        facts["runs"]["recorded"] += 1
        facts["runs"]["outcome_not_recorded"] += 1
        status = "partial" if complete and (failed or not_tried) else "complete" if complete else "failed"
        facts["runs"][status] += 1
        facts["searches"]["planned"] += len(statuses)
        facts["searches"]["complete"] += complete
        facts["searches"]["failed"] += failed
        facts["searches"]["not_tried"] += not_tried
        if complete:
            note_success(key, at)
        if status != "complete":
            note_failure(key, at, None)
    for key, failure in failures.items():
        out[key]["last_failure"] = failure
    return out


# ---------------------------------------------------------------- the answer

def sources_view(saved, opportunities, hidden, now=None):
    facts = Facts(saved, opportunities, hidden, now=now)
    runs = settings_db.provider_runs()
    history = search_history(runs, settings_db.search_records())
    run_names = {}
    for row in runs:
        if row.get("provider_name"):
            run_names[row["provider"]] = row["provider_name"]

    keys = set(facts.key.values()) | set(history) | set(hidden)
    applications = opportunities.applications
    sources = []
    for key in keys:
        ids = facts.postings_of(key)
        latest = facts.saved[max(ids)] if ids else None
        source_type = "unknown"
        if latest is not None:
            source_type = engine_record(latest).get("source_type") or ("manual" if key == "manual" else "unknown")
        elif key in history:
            source_type = "unknown"
        sample = key == "sample"
        if sample:
            source_type = "sample"
        name = (latest.get("source") if latest is not None else None) or run_names.get(key) or key
        searches = None
        if not sample:
            searches = history.get(key) or _empty_searches()
            observed = [facts.observed[job_id] for job_id in ids if facts.observed.get(job_id)]
            searches["last_observed_posting"] = max(observed) if observed else None
        sources.append({
            "key": key,
            "name": name,
            "type": source_type,
            "type_label": TYPE_LABELS.get(source_type, TYPE_LABELS["unknown"]),
            "sample": sample,
            "hidden": key in hidden,
            "postings": facts.posting_counts(key),
            "searches": searches,
            "hide_effect": hide_effect(facts, key, applications),
        })
    sources.sort(key=lambda s: (-s["postings"]["saved"], s["name"].lower(), s["key"]))
    hidden_postings = sum(1 for key in facts.key.values() if key in hidden)
    return {
        "rules_version": RULES_VERSION,
        "sources": sources,
        "all_hidden": bool(sources) and all(s["hidden"] for s in sources),
        "hidden_postings": hidden_postings,
        "visible_postings": len(facts.key) - hidden_postings,
    }


def hide_effect(facts, key, applications):
    """What hiding this source would do (or did), worked out before the person decides."""
    ids = facts.postings_of(key)
    after = set(facts.hidden) | {key}
    groups, kept = set(), set()
    for job_id in ids:
        group = facts.opportunities.group_id(job_id)
        groups.add(group)
        if any(facts.key.get(m) not in after for m in facts.opportunities.members(job_id)):
            kept.add(group)
    return {
        "postings": len(ids),
        "jobs_left_out": len(groups - kept),
        "jobs_still_shown_through_another_source": len(kept),
        "applications_kept": sum(1 for job_id in ids if job_id in applications),
    }


def evidence_view(saved, opportunities, hidden, key, fact, limit=25, now=None):
    return Facts(saved, opportunities, hidden, now=now).evidence(key, fact, limit)


def listed_keys(saved, hidden):
    runs = settings_db.provider_runs()
    keys = {source_key_of(job) for job in saved} | {row["provider"] for row in runs} | set(hidden)
    keys |= {record["provider"] for record in settings_db.search_records()}
    return keys

