"""
Phase 4C frozen test matrix: freshness, availability, expiration and salary.

    cd backend
    venv/bin/python -m evaluation.make_freshness_phase4c

Writes evaluation/dataset/freshness_phase4c.json (the base matrix) and
evaluation/dataset/freshness_phase4c_variants.json (metamorphic variants,
run once after the base matrix passes). Both were written, with the
policy (ground_truth/phase4c_freshness_policy.md) and the runner
(phase4c_freshness.py), BEFORE any Phase 4C rule was implemented. Their
hashes are pinned in test_phase4c_evaluation.py.

Every scenario is a sequence of steps on a new temporary database with a
deterministic clock:
- find_and_save: a Find & Save run through the API, with scripted fake
  providers. Each search answers with a list of postings (and whether
  more pages exist) or fails with a failure kind.
- preview: a live preview through the API (must record nothing).
- sample: the sample jobs saved through the API.
- legacy_row: a row written as a Phase 4B version would have left it
  (no Phase 4C columns filled); the start-up upgrade then runs.
- group / separate / apply / status / notes: the person's actions.
- check: at a given time, the expected facts of postings (by
  "provider:job id"), opportunities and applications.

The expectations come from the policy, written by hand. The same author
wrote the policy, this matrix and the code: this is a specification test,
not an independent evaluation. All companies are invented and all links
use reserved example domains.
"""

import copy
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "dataset" / "freshness_phase4c.json"
VARIANTS_OUT = HERE / "dataset" / "freshness_phase4c_variants.json"
MATRIX_VERSION = "4c-matrix-1"

LONG = ("You will analyze operational data with SQL and Python, build weekly dashboards in Tableau, "
        "write clear summaries for the planning team, check data quality, document each data source, "
        "and present one improvement project at the end of the term. Comfort with spreadsheets, SQL "
        "joins and basic statistics is expected; experience with Git is a plus.")

PROVIDERS = {
    "board_a": ("Board A", "aggregator"),
    "board_b": ("Board B", "public_board"),
    "feed_e": ("Employer Feed", "employer_feed"),
}


# --------------------------------------------------------------- builders

def job(job_id, title=None, company=None, **fields):
    """A fake posting (services/discovery/providers/fake.py fields)."""
    number = int(re.sub(r"\D", "", job_id) or 0)
    posting = {
        "id": job_id,
        "title": title or f"Data Analyst Intern {job_id.upper()}",
        "company": company or f"Example Analytics {number % 11}",
        "location": "Baltimore, MD",
        "description": LONG + f" Reference {job_id}.",
        "url": f"https://jobs.example.com/postings/{job_id}",
    }
    posting.update(fields)
    return posting


def provider(provider_id, results):
    """results: {search key: list of postings | {"jobs": [...], "has_more": bool} | {"fail": kind}}."""
    name, source_type = PROVIDERS[provider_id]
    return {"id": provider_id, "name": name, "source_type": source_type, "results": results}


def search(keyword, where=None, filters=None):
    return {"keyword": keyword, "where": where, "filters": filters or {}}


def run(at, providers, searches=None, page_size=5):
    return {"kind": "find_and_save", "at": at, "providers": providers,
            "searches": searches or [search("analyst")], "page_size": page_size}


def preview(at, providers, keyword="analyst"):
    return {"kind": "preview", "at": at, "providers": providers, "searches": [search(keyword)], "page_size": 10}


def check(at, jobs=None, opportunities=None, applications=None):
    return {"kind": "check", "at": at, "jobs": jobs or {}, "opportunities": opportunities or [],
            "applications": applications or {}}


def seen(at, state="recently_observed", age="unknown", **more):
    """Expected facts of a posting observed at "at" (and not since)."""
    expected = {"availability": "recently_observed", "state": state, "age": age, "last_seen_at": at}
    expected.update(more)
    return expected


def scenario(sid, area, title, steps, note=None):
    return {"id": sid, "area": area, "title": title, "note": note, "steps": steps}


# --------------------------------------------------------------- the base matrix

def freshness_scenarios():
    s = []

    s.append(scenario("F01", "new_and_old", "A new posting, posted two days before it was found", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j1", posted="2026-11-29T09:00:00Z")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j1": {
            "availability": "recently_observed", "age": "recent", "state": "recently_observed",
            "posted_date": "2026-11-29", "posted_precision": "datetime",
            "first_seen_at": "2026-12-01T15:00:00Z", "last_seen_at": "2026-12-01T15:00:00Z",
            "evidence_kind": "observed"}}),
    ]))

    s.append(scenario("F02", "new_and_old", "An old posting found today is an older posting, not a new one", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j2", posted="2026-10-01T09:00:00Z")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j2": {
            "availability": "recently_observed", "age": "older", "state": "older_posting",
            "posted_date": "2026-10-01", "first_seen_at": "2026-12-01T15:00:00Z"}}),
    ], note="The discovery date is never used as the posting date."))

    s.append(scenario("F03", "missing_dates", "No posting date stated", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j3")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j3": {
            "availability": "recently_observed", "age": "unknown", "state": "recently_observed",
            "posted_date": None, "posted_precision": None, "closes_date": None}}),
        check("2026-12-21T16:00:00Z", {"board_a:j3": {
            "availability": "unknown", "age": "unknown", "state": "unknown",
            "last_seen_at": "2026-12-01T15:00:00Z", "posted_date": None}}),
    ]))

    s.append(scenario("F04", "expiration", "A closing date with a time and offset passes at that moment", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [
            job("j4", posted="2026-11-25T09:00:00Z", closes="2026-12-05T17:00:00-05:00")]})]),
        check("2026-12-05T21:59:00Z", {"board_a:j4": {
            "availability": "recently_observed", "state": "recently_observed",
            "closes_date": "2026-12-05", "closes_precision": "datetime"}}),
        check("2026-12-05T22:00:01Z", {"board_a:j4": {
            "availability": "closed", "state": "closed", "evidence_kind": "closing_date"}}),
    ]))

    s.append(scenario("F05", "expiration", "A closing date in the future is shown, not treated as closed", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j5", closes="2027-01-15")]})]),
        check("2026-12-20T16:00:00Z", {"board_a:j5": {
            "availability": "unknown", "state": "unknown",
            "closes_date": "2027-01-15", "closes_precision": "date"}}),
    ]))

    s.append(scenario("F06", "time_zones", "A date-only closing date passes once that date has ended everywhere", [
        run("2026-12-09T12:00:00Z", [provider("board_a", {"analyst": [job("j6", closes="2026-12-10")]})]),
        check("2026-12-10T23:59:00Z", {"board_a:j6": {"availability": "recently_observed", "state": "recently_observed"}}),
        check("2026-12-11T11:59:00Z", {"board_a:j6": {"availability": "recently_observed", "state": "recently_observed"}}),
        check("2026-12-11T12:00:00Z", {"board_a:j6": {
            "availability": "closed", "state": "closed", "evidence_kind": "closing_date"}}),
    ]))

    s.append(scenario("F07", "expiration", "The source states the posting is closed, while still listing it", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j7", status="open")]})]),
        run("2026-12-03T15:00:00Z", [provider("board_a", {"analyst": [job("j7", status="closed")]})]),
        check("2026-12-03T16:00:00Z", {"board_a:j7": {
            "availability": "closed", "state": "closed", "evidence_kind": "provider_status",
            "last_seen_at": "2026-12-03T15:00:00Z"}}),
    ]))

    s.append(scenario("F08", "reappearing", "Possibly closed, then returned again", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j8")]})]),
        run("2026-11-20T15:00:00Z", [provider("board_a", {"analyst": []})]),
        run("2026-11-21T15:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-22T16:00:00Z", {"board_a:j8": {
            "availability": "possibly_closed", "state": "possibly_closed", "evidence_kind": "absent",
            "last_seen_at": "2026-11-01T15:00:00Z"}}),
        run("2026-11-25T15:00:00Z", [provider("board_a", {"analyst": [job("j8")]})]),
        check("2026-11-25T16:00:00Z", {"board_a:j8": seen("2026-11-25T15:00:00Z", evidence_kind="observed",
                                                         first_seen_at="2026-11-01T15:00:00Z")}),
    ]))

    other = job("k9", title="Operations Analyst Intern", company="Example Logistics")
    s.append(scenario("F09", "limited_results", "Missing from limited results is never evidence", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": {"jobs": [job("j9")], "has_more": True}})],
            page_size=1),
        *[run(f"2026-11-{day}T15:00:00Z", [provider("board_a", {"analyst": {"jobs": [other], "has_more": True}})],
              page_size=1) for day in ("10", "15", "20", "25")],
        check("2026-12-01T16:00:00Z", {"board_a:j9": {
            "availability": "unknown", "state": "unknown", "last_seen_at": "2026-11-01T15:00:00Z"}}),
    ]))

    s.append(scenario("F10", "possibly_closed", "Absent from two exhaustive searches on two days", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j10", posted="2026-10-30T09:00:00Z")]})]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": []})]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-18T16:00:00Z", {"board_a:j10": {
            "availability": "possibly_closed", "state": "possibly_closed", "evidence_kind": "absent",
            "age": "recent"}}),
    ]))

    s.append(scenario("F11", "possibly_closed", "Two exhaustive misses on the same UTC day are not enough", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j11")]})]),
        run("2026-11-16T10:00:00Z", [provider("board_a", {"analyst": []})]),
        run("2026-11-16T18:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-20T16:00:00Z", {"board_a:j11": {"availability": "unknown", "state": "unknown"}}),
    ]))

    s.append(scenario("F12", "possibly_closed", "One exhaustive miss is not enough", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j12")]})]),
        run("2026-11-20T15:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-21T16:00:00Z", {"board_a:j12": {"availability": "unknown", "state": "unknown"}}),
    ]))

    s.append(scenario("F13", "possibly_closed", "Misses count only once 14 days have passed since it was seen", [
        run("2026-11-10T15:00:00Z", [provider("board_a", {"analyst": [job("j13")]})]),
        run("2026-11-15T15:00:00Z", [provider("board_a", {"analyst": []})]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-17T16:00:00Z", {"board_a:j13": {"availability": "recently_observed", "state": "recently_observed"}}),
        check("2026-11-24T15:00:00Z", {"board_a:j13": {"availability": "recently_observed", "state": "recently_observed"}}),
        check("2026-11-24T15:00:01Z", {"board_a:j13": {"availability": "possibly_closed", "state": "possibly_closed"}}),
    ]))

    s.append(scenario("F14", "failed_searches", "Failed, timed-out and rate-limited searches change nothing", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j14")]})]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": {"fail": "unavailable"}})]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst": {"fail": "timeout"}})]),
        run("2026-11-18T15:00:00Z", [provider("board_a", {"analyst": {"fail": "rate_limited", "retry_after": 300}})]),
        run("2026-11-18T15:01:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-11-20T16:00:00Z", {"board_a:j14": {
            "availability": "unknown", "state": "unknown", "last_seen_at": "2026-11-01T15:00:00Z"}}),
    ], note="The run at 15:01 is within the provider's Retry-After wait: nothing is sent, the search is not tried."))

    three = [search("clerk"), search("analyst"), search("engineer")]  # a provider stops at its first failure
    clerk = job("k15", title="Records Clerk Intern", company="Example County Office")
    s.append(scenario("F15", "partial_runs", "In a partial run, only the searches that completed count", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j15a")], "engineer": [job("j15b")],
                                                          "clerk": [clerk]})], searches=three),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": [], "engineer": {"fail": "unavailable"},
                                                          "clerk": [clerk]})], searches=three),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst": [], "engineer": {"fail": "timeout"},
                                                          "clerk": [clerk]})], searches=three),
        check("2026-11-20T16:00:00Z", {
            "board_a:j15a": {"availability": "possibly_closed", "state": "possibly_closed", "evidence_kind": "absent"},
            "board_a:j15b": {"availability": "unknown", "state": "unknown"},
            "board_a:k15": {"availability": "recently_observed"}}),
    ], note="Partial runs (some postings saved): j15a's own search completed (exhaustive) twice; j15b's failed."))

    s.append(scenario("F33", "failed_searches", "A run that ends in an error records nothing", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j33")], "engineer": []})],
            searches=[search("analyst"), search("engineer")]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": [], "engineer": {"fail": "unavailable"}})],
            searches=[search("analyst"), search("engineer")]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst": [], "engineer": {"fail": "timeout"}})],
            searches=[search("analyst"), search("engineer")]),
        check("2026-11-20T16:00:00Z", {"board_a:j33": {"availability": "unknown", "state": "unknown"}}),
    ], note="Both later runs return no posting and a failure: the page shows an error, so nothing is recorded."))

    s.append(scenario("F16", "changed_preferences", "Searches with other words are not evidence", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"data analyst": [job("j16")]})],
            searches=[search("data analyst")]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"software intern": []})], searches=[search("software intern")]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"software intern": []})], searches=[search("software intern")]),
        check("2026-11-20T16:00:00Z", {"board_a:j16": {"availability": "unknown", "state": "unknown"}}),
    ]))

    s.append(scenario("F17", "changed_preferences", "Searches with other filters or another place are not evidence", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst@Baltimore, MD": [job("j17")]})],
            searches=[search("analyst", "Baltimore, MD")]),
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst@Baltimore, MD": []})],
            searches=[search("analyst", "Baltimore, MD", {"full_time": "1"})]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst@Towson, MD": []})],
            searches=[search("analyst", "Towson, MD")]),
        check("2026-11-20T16:00:00Z", {"board_a:j17": {"availability": "unknown", "state": "unknown"}}),
    ]))

    s.append(scenario("F18", "time_zones", "A posting time with an offset is dated in UTC", [
        run("2026-12-31T08:00:00Z", [provider("board_a", {"analyst": [job("j18", posted="2026-11-30T23:30:00-08:00")]})]),
        check("2026-12-31T09:00:00Z", {"board_a:j18": {
            "posted_date": "2026-12-01", "posted_precision": "datetime", "age": "recent", "state": "recently_observed"}}),
        check("2027-01-01T08:00:00Z", {"board_a:j18": {"age": "older", "state": "older_posting"}}),
    ]))

    s.append(scenario("F19", "time_zones", "A posting time without an offset is dated as stated", [
        run("2026-12-20T14:00:00Z", [provider("board_a", {"analyst": [job("j19", posted="2026-11-20T10:00:00")]})]),
        check("2026-12-20T15:00:00Z", {"board_a:j19": {
            "posted_date": "2026-11-20", "posted_precision": "no_time_zone", "age": "recent"}}),
        check("2026-12-21T00:30:00Z", {"board_a:j19": {"age": "older", "state": "older_posting"}}),
    ]))

    s.append(scenario("F20", "time_zones", "A date-only posting date", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j20", posted="2026-11-01")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j20": {
            "posted_date": "2026-11-01", "posted_precision": "date", "age": "recent"}}),
        check("2026-12-02T00:00:01Z", {"board_a:j20": {"age": "older", "state": "older_posting"}}),
    ]))

    s.append(scenario("F21", "missing_dates", "A posting date in the future is not used for age", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j21", posted="2026-12-25T00:00:00Z")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j21": {
            "posted_date": "2026-12-25", "age": "unknown", "state": "recently_observed"}}),
    ]))

    s.append(scenario("F22", "missing_dates", "A posting date that is not a date is unknown", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [job("j22", posted="next week")]})]),
        check("2026-12-01T16:00:00Z", {"board_a:j22": {
            "posted_date": None, "posted_precision": None, "age": "unknown"}}),
    ]))

    # Two sources of one opening: same employer and requisition (Phase 4B C2).
    def pair(prefix, feed_fields=None, board_fields=None):
        title, company = f"Business Analyst Intern {prefix.upper()}", f"Example Freight {prefix.upper()}"
        feed = job(f"{prefix}e", title=title, company=company, requisition=f"R-{prefix.upper()}", **(feed_fields or {}))
        board = job(f"{prefix}b", title=title, company=company, requisition=f"R-{prefix.upper()}",
                    url=f"https://board.example.com/view/{prefix}", **(board_fields or {}))
        return feed, board

    feed23, board23 = pair("j23", {"closes": "2026-11-20T00:00:00Z"})
    s.append(scenario("F23", "conflicting_sources", "One closed source does not close the opportunity", [
        run("2026-11-10T15:00:00Z", [provider("feed_e", {"analyst": [feed23]}), provider("board_b", {"analyst": [board23]})]),
        run("2026-11-25T15:00:00Z", [provider("feed_e", {"analyst": [feed23]}), provider("board_b", {"analyst": [board23]})]),
        check("2026-11-25T16:00:00Z",
              {"feed_e:j23e": {"availability": "closed", "state": "closed", "evidence_kind": "closing_date",
                               "last_seen_at": "2026-11-25T15:00:00Z"},
               "board_b:j23b": {"availability": "recently_observed", "state": "recently_observed"}},
              [{"ref": "feed_e:j23e", "members": ["board_b:j23b", "feed_e:j23e"],
                "availability": "recently_observed", "state": "recently_observed", "supported_by": "board_b:j23b"}]),
    ]))

    feed24, board24 = pair("j24", {"closes": "2026-11-20T00:00:00Z"}, {"closes": "2026-11-22"})
    s.append(scenario("F24", "conflicting_sources", "Every source closed: the opportunity is closed", [
        run("2026-11-10T15:00:00Z", [provider("feed_e", {"analyst": [feed24]}), provider("board_b", {"analyst": [board24]})]),
        check("2026-11-25T16:00:00Z",
              {"feed_e:j24e": {"availability": "closed"}, "board_b:j24b": {"availability": "closed"}},
              [{"ref": "board_b:j24b", "members": ["board_b:j24b", "feed_e:j24e"],
                "availability": "closed", "state": "closed", "supported_by": "board_b:j24b"}]),
    ], note="Supported by the source whose closing date is the latest (Board B, Nov 22)."))

    feed25, board25 = pair("j25")
    other25 = job("k25", title="Marketing Intern", company="Example Media")
    s.append(scenario("F25", "conflicting_sources", "One possibly closed and one unknown: unknown", [
        run("2026-11-01T15:00:00Z", [provider("feed_e", {"analyst": [feed25]}),
                                     provider("board_b", {"analyst": {"jobs": [board25], "has_more": True}})]),
        *[run(f"2026-11-{day}T15:00:00Z", [provider("feed_e", {"analyst": []}),
                                           provider("board_b", {"analyst": {"jobs": [other25], "has_more": True}})])
          for day in ("16", "17")],
        check("2026-11-20T16:00:00Z",
              {"feed_e:j25e": {"availability": "possibly_closed"}, "board_b:j25b": {"availability": "unknown"}},
              [{"ref": "feed_e:j25e", "members": ["board_b:j25b", "feed_e:j25e"],
                "availability": "unknown", "state": "unknown"}]),
    ]))

    feed26, board26 = pair("j26")
    s.append(scenario("F26", "conflicting_sources", "Every source possibly closed: possibly closed", [
        run("2026-11-01T15:00:00Z", [provider("feed_e", {"analyst": [feed26]}), provider("board_b", {"analyst": [board26]})]),
        *[run(f"2026-11-{day}T15:00:00Z", [provider("feed_e", {"analyst": []}), provider("board_b", {"analyst": []})])
          for day in ("16", "17")],
        check("2026-11-20T16:00:00Z",
              {"feed_e:j26e": {"availability": "possibly_closed"}, "board_b:j26b": {"availability": "possibly_closed"}},
              [{"ref": "feed_e:j26e", "members": ["board_b:j26b", "feed_e:j26e"],
                "availability": "possibly_closed", "state": "possibly_closed"}]),
    ]))

    # A possible pair (same title, company and place; different text, no
    # requisition) that the person groups, then separates again.
    title27, company27 = "Research Analyst Intern", "Example Health 27"
    a27 = job("j27a", title=title27, company=company27, posted="2026-09-15T09:00:00Z")
    b27 = job("j27b", title=title27, company=company27, url="https://board.example.com/view/j27b",
              description="Short listing: research analyst internship in Baltimore. Apply on our site.")
    s.append(scenario("F27", "grouping", "The person's grouping decides which sources an opportunity has", [
        run("2026-12-01T15:00:00Z", [provider("board_a", {"analyst": [a27]}), provider("board_b", {"analyst": [b27]})]),
        {"kind": "group", "refs": ["board_a:j27a", "board_b:j27b"]},
        check("2026-12-01T16:00:00Z", {"board_a:j27a": {"age": "older"}, "board_b:j27b": {"age": "unknown"}},
              [{"ref": "board_b:j27b", "members": ["board_a:j27a", "board_b:j27b"],
                "availability": "recently_observed", "age": "older", "state": "older_posting"}]),
        {"kind": "separate", "ref": "board_b:j27b"},
        check("2026-12-01T16:00:00Z", {"board_b:j27b": {"age": "unknown", "state": "recently_observed"}},
              [{"ref": "board_b:j27b", "members": ["board_b:j27b"], "age": "unknown", "state": "recently_observed"}]),
    ], note="The opportunity's age comes from its earliest stated posting date; separating restores each source's own."))

    s.append(scenario("F28", "applications", "Freshness never changes an application", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j28", closes="2026-11-30")]})]),
        {"kind": "apply", "ref": "board_a:j28"},
        {"kind": "status", "ref": "board_a:j28", "status": "Preparing"},
        {"kind": "notes", "ref": "board_a:j28", "notes": "Ask about the start date."},
        run("2026-11-16T15:00:00Z", [provider("board_a", {"analyst": []})]),
        run("2026-11-17T15:00:00Z", [provider("board_a", {"analyst": []})]),
        check("2026-12-05T16:00:00Z", {"board_a:j28": {"availability": "closed", "state": "closed"}},
              applications={"board_a:j28": {"status": "Preparing", "notes": "Ask about the start date."}}),
    ]))

    s.append(scenario("F29", "preview", "A preview search records nothing", [
        run("2026-11-01T15:00:00Z", [provider("board_a", {"analyst": [job("j29")]})]),
        preview("2026-11-25T15:00:00Z", [provider("board_a", {"analyst": [job("j29")]})]),
        check("2026-11-26T16:00:00Z", {"board_a:j29": {
            "availability": "unknown", "state": "unknown", "last_seen_at": "2026-11-01T15:00:00Z"}}),
    ]))

    s.append(scenario("F30", "sample", "Sample jobs are never observed by a live search", [
        {"kind": "sample", "at": "2026-11-01T15:00:00Z"},
        check("2026-11-01T16:00:00Z", {"sample:sample-1": {
            "availability": "unknown", "state": "unknown", "first_seen_at": None, "last_seen_at": None}}),
    ]))

    s.append(scenario("F31", "migration", "A Phase 4B row: first discovered from its own record, last seen unknown", [
        {"kind": "legacy_row", "ref": "board_a:j31", "row": {
            "title": "Data Analyst Intern J31", "company": "Example Analytics 31", "location": "Baltimore, MD",
            "description": LONG, "job_url": "https://jobs.example.com/postings/j31", "source": "Board A",
            "search_details": {"keyword": "analyst", "where": None, "source_record": {
                "provider": "board_a", "kind": "test", "provider_job_id": "j31", "source_type": "aggregator",
                "posted_at": "2026-09-28T00:00:00Z", "retrieved_at": "2026-10-01T12:00:00Z"}}}},
        check("2026-12-01T16:00:00Z", {"board_a:j31": {
            "availability": "unknown", "state": "older_posting", "age": "older", "posted_date": "2026-09-28",
            "first_seen_at": "2026-10-01T12:00:00Z", "last_seen_at": None}}),
        run("2026-12-01T17:00:00Z", [provider("board_a", {"analyst": [job("j31", posted="2026-09-28T00:00:00Z",
                                                                          title="Data Analyst Intern J31",
                                                                          company="Example Analytics 31")]})]),
        check("2026-12-01T18:00:00Z", {"board_a:j31": {
            "availability": "recently_observed", "state": "older_posting", "first_seen_at": "2026-10-01T12:00:00Z",
            "last_seen_at": "2026-12-01T17:00:00Z"}}),
    ]))

    s.append(scenario("F32", "migration", "A row from before Phase 4A: only its own stored values", [
        {"kind": "legacy_row", "ref": "adzuna:j32", "row": {
            "title": "Data Analyst Intern J32", "company": "Example Analytics 32", "location": "Towson, MD",
            "description": LONG, "job_url": "https://jobs.example.com/postings/j32", "source": "Adzuna",
            "search_details": {"keyword": "analyst", "where": None, "created": "2026-11-20T08:00:00Z",
                               "salary_min": 50000, "salary_max": 60000}}},
        check("2026-12-01T16:00:00Z", {"adzuna:j32": {
            "availability": "unknown", "state": "unknown", "age": "recent", "posted_date": "2026-11-20",
            "first_seen_at": None, "last_seen_at": None,
            "salary": [{"origin": "provider", "min": 50000, "max": 60000, "currency": None, "period": None}]}}),
    ]))

    return s


def salary_scenarios():
    s = []
    at = "2026-12-01T15:00:00Z"
    later = "2026-12-01T16:00:00Z"

    def one(sid, title, posting, expected, note=None):
        ref = f"board_a:{posting['id']}"
        return scenario(sid, "salary", title, [
            run(at, [provider("board_a", {"analyst": [posting]})]),
            check(later, {ref: {"salary": expected}}),
        ], note)

    def stated(minimum, maximum, currency=None, period=None, symbol=None):
        return {"origin": "provider", "min": minimum, "max": maximum, "currency": currency, "period": period,
                "symbol": symbol}

    def read(minimum, maximum, currency=None, period=None, symbol=None):
        return {"origin": "description", "min": minimum, "max": maximum, "currency": currency, "period": period,
                "symbol": symbol}

    s.append(one("S01", "Stated annual salary in US dollars (a provider other than Adzuna)",
                 job("s1", salary_min=52000, salary_max=61000, currency="USD", period="year"),
                 [stated(52000, 61000, "USD", "year")], "Fixes the Phase 4A gap: the amounts are stored."))
    s.append(one("S02", "Amounts with no currency or period",
                 job("s2", salary_min=52000, salary_max=61000), [stated(52000, 61000)]))
    s.append(one("S03", "Hourly pay is kept hourly", job("s3", salary_min=25, salary_max=25, currency="USD",
                                                         period="hourly"), [stated(25, 25, "USD", "hour")]))
    s.append(one("S04", "Daily pay", job("s4", salary_min=180, salary_max=220, currency="usd", period="DAY"),
                 [stated(180, 220, "USD", "day")]))
    s.append(one("S05", "Weekly pay", job("s5", salary_min=900, salary_max=900, currency="CAD", period="per week"),
                 [stated(900, 900, "CAD", "week")]))
    s.append(one("S06", "Monthly pay", job("s6", salary_min=4000, salary_max=4500, currency="EUR", period="monthly"),
                 [stated(4000, 4500, "EUR", "month")]))
    s.append(one("S07", "A period the rules do not know stays unknown, with its wording",
                 job("s7", salary_min=2000, salary_max=2000, period="per project", salary_text="2,000 per project"),
                 [{**stated(2000, 2000), "text": "2,000 per project"}]))
    s.append(one("S08", "A symbol is not a currency code", job("s8", salary_min=40000, salary_max=45000, currency="$"),
                 [stated(40000, 45000, None, None, "$")]))
    s.append(one("S09", "Description: a dollar range with no period (no longer read as annual)",
                 job("s9", description=LONG + " Salary: $85,000 - $95,000."),
                 [read(85000, 95000, None, None, "$")]))
    s.append(one("S10", "Description: hourly", job("s10", description=LONG + " Pay: $25 per hour."),
                 [read(25, 25, None, "hour", "$")]))
    s.append(one("S11", "Description: US dollars per year, both stated",
                 job("s11", description=LONG + " Compensation: USD 60,000 per year."),
                 [read(60000, 60000, "USD", "year")]))
    s.append(one("S12", "Description: euros per year", job("s12", description=LONG + " Salary: €45,000 per year."),
                 [read(45000, 45000, "EUR", "year", "€")]))
    s.append(one("S13", "Description: thousands say nothing about the period",
                 job("s13", description=LONG + " Salary range: $50k-$60k."), [read(50000, 60000, None, None, "$")]))
    s.append(one("S14", "Description: a stipend with no period is a total",
                 job("s14", description=LONG + " A stipend of $3,000 is provided."),
                 [{**read(3000, 3000, None, "total", "$"), "kind": "stipend"}]))
    s.append(one("S15", "A stated salary and a salary in the text are both kept",
                 job("s15", salary_min=30, salary_max=30, currency="USD", period="hour",
                     description=LONG + " Pay: $30 per hour."),
                 [stated(30, 30, "USD", "hour"), read(30, 30, None, "hour", "$")]))

    def conflict(sid, title, feed_salary, board_salary, kind, note=None):
        t, c = f"Pricing Analyst Intern {sid}", f"Example Retail {sid}"
        feed = job(f"{sid.lower()}e", title=t, company=c, requisition=f"R-{sid}", **feed_salary)
        board = job(f"{sid.lower()}b", title=t, company=c, requisition=f"R-{sid}",
                    url=f"https://board.example.com/view/{sid.lower()}", **board_salary)
        return scenario(sid, "salary_conflicts", title, [
            run(at, [provider("feed_e", {"analyst": [feed]}), provider("board_b", {"analyst": [board]})]),
            check(later, opportunities=[{"ref": f"feed_e:{feed['id']}",
                                         "members": sorted([f"feed_e:{feed['id']}", f"board_b:{board['id']}"]),
                                         "salary_sources": 2, "salary_conflict": kind}]),
        ], note)

    usd_year = {"salary_min": 52000, "salary_max": 61000, "currency": "USD", "period": "year"}
    s.append(conflict("S16", "Different payment periods are both kept, never converted",
                      usd_year, {"salary_min": 25, "salary_max": 25, "currency": "USD", "period": "hour"},
                      "periods_differ"))
    s.append(conflict("S17", "Different amounts, same terms", usd_year,
                      {"salary_min": 55000, "salary_max": 70000, "currency": "USD", "period": "year"}, "amounts_differ"))
    s.append(conflict("S18", "Different currencies", usd_year,
                      {"salary_min": 52000, "salary_max": 61000, "currency": "CAD", "period": "year"},
                      "currencies_differ"))
    s.append(conflict("S19", "The same salary from both sources is no conflict", usd_year, dict(usd_year), None))
    s.append(conflict("S20", "Terms stated by one source only are a difference, not a guess", usd_year,
                      {"salary_min": 52000, "salary_max": 61000}, "terms_not_stated_by_every_source"))
    return s


# --------------------------------------------------------------- variants

_ISO_Z = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_ISO_OFFSET = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})([+-]\d{2}:\d{2})$")
_ISO_NAIVE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_KEYS = {"at", "posted", "closes", "first_seen_at", "last_seen_at", "posted_date", "closes_date", "created",
             "posted_at", "retrieved_at"}


def _shift(value, days):
    if _ISO_Z.match(value):
        moment = datetime.fromisoformat(value.replace("Z", "+00:00")) + timedelta(days=days)
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    match = _ISO_OFFSET.match(value)
    if match:
        moment = datetime.fromisoformat(value) + timedelta(days=days)
        return moment.isoformat()
    if _ISO_NAIVE.match(value):
        return (datetime.fromisoformat(value) + timedelta(days=days)).isoformat()
    if _ISO_DATE.match(value):
        return (datetime.fromisoformat(value) + timedelta(days=days)).date().isoformat()
    return value


def _reexpress(value):
    """The same instant in another offset (+05:30); Z and other forms unchanged."""
    match = _ISO_OFFSET.match(value)
    if not match:
        return value
    moment = datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=5, minutes=30)))
    return moment.isoformat()


def _walk(node, fn, key=None):
    if isinstance(node, dict):
        return {k: _walk(v, fn, k) for k, v in node.items()}
    if isinstance(node, list):
        return [_walk(v, fn, key) for v in node]
    if isinstance(node, str) and key in DATE_KEYS:
        return fn(node)
    return node


def _rename(node):
    """Job ids j.../s.../k... -> v-j... in postings and references."""
    text = json.dumps(node)
    text = re.sub(r'"id": "([jks]\d+[a-z]?|s\d+[eb]?)"', r'"id": "v-\1"', text)
    text = re.sub(r'((?:board_a|board_b|feed_e|adzuna):)([jks]\d+[a-z]?)"', r'\1v-\2"', text)
    text = re.sub(r"/postings/([jks]\d+[a-z]?)", r"/postings/v-\1", text)
    text = re.sub(r'"provider_job_id": "([jks]\d+[a-z]?)"', r'"provider_job_id": "v-\1"', text)
    return json.loads(text)


def variants(base):
    """
    Metamorphic variants: each must give the same outcome as its base.
    shift: every time and date +137 days; offsets: times with an offset
    re-expressed at +05:30 (same instants); order: providers reversed in
    every run and job ids renamed; all: the three together.
    """
    out = []
    for item in base:
        if item["area"] == "migration":
            # Legacy rows keep stored values as written; shifting is still valid.
            pass
        shifted = _walk(copy.deepcopy(item), lambda v: _shift(v, 137))
        reexpressed = _walk(copy.deepcopy(item), _reexpress)
        ordered = _rename(copy.deepcopy(item))
        for step in ordered["steps"]:
            if step["kind"] in ("find_and_save", "preview"):
                step["providers"] = list(reversed(step["providers"]))
        combined = _rename(_walk(_walk(copy.deepcopy(item), lambda v: _shift(v, 137)), _reexpress))
        for step in combined["steps"]:
            if step["kind"] in ("find_and_save", "preview"):
                step["providers"] = list(reversed(step["providers"]))
        for name, variant in (("shift", shifted), ("offsets", reexpressed), ("order", ordered), ("all", combined)):
            variant = copy.deepcopy(variant)
            variant["id"] = f"{item['id']}-{name}"
            variant["base"] = item["id"]
            variant["transform"] = name
            out.append(variant)
    return out


def build():
    base = freshness_scenarios() + salary_scenarios()
    ids = [item["id"] for item in base]
    assert len(ids) == len(set(ids))
    matrix = {
        "version": MATRIX_VERSION,
        "policy": "evaluation/ground_truth/phase4c_freshness_policy.md",
        "about": "Phase 4C frozen test matrix (synthetic, deterministic clock). Written before any Phase 4C rule; "
                 "the same author wrote the policy, the matrix and the code - a specification test, not an "
                 "independent evaluation.",
        "scenarios": base,
    }
    return matrix, {"version": MATRIX_VERSION, "about": "Metamorphic variants of the base matrix, run once.",
                    "scenarios": variants(base)}


def main():
    matrix, variant_set = build()
    OUT.write_text(json.dumps(matrix, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    VARIANTS_OUT.write_text(json.dumps(variant_set, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    checks = sum(1 for s in matrix["scenarios"] for step in s["steps"] if step["kind"] == "check")
    print(f"written: {OUT.name} ({len(matrix['scenarios'])} scenarios, {checks} checks), "
          f"{VARIANTS_OUT.name} ({len(variant_set['scenarios'])} variants)")


if __name__ == "__main__":
    main()
