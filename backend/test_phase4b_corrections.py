"""
Phase 4B corrections to Phase 4A's display and provider handling:

A. one summary of a Find & Save run (searches planned / finished /
   failed / not tried; postings received, unusable, repeated, already
   saved, other sources, new jobs);
B. a partial failure says the results found were kept; a provider's
   Retry-After is respected (nothing is sent before then) and nothing is
   retried automatically;
C. no currency or period is shown that the source did not state.

Synthetic answers (frozen Adzuna-shaped fixtures with a replayed
requests.get); sockets blocked; temporary databases.
"""

import copy
import socket

import pytest

from services import job_discovery_service as jds
from services.discovery import errors
from services.discovery.base import SearchQuery
from services.discovery.orchestrator import RetryTimes, run_discovery
from services.discovery.providers.adzuna import AdzunaProvider
from services.job_preferences import posting_facts, shown_posting_facts
from test_candidate_profile import FULL_RESUME
from test_data.discovery.replay import FAKE_APP_ID, FAKE_APP_KEY, Replay, load_scenarios
from test_profile_editing import upload

SCENARIOS = load_scenarios()


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a network connection was attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(jds, "ADZUNA_APP_ID", FAKE_APP_ID)
    monkeypatch.setattr(jds, "ADZUNA_APP_KEY", FAKE_APP_KEY)


@pytest.fixture
def student(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


def replay(monkeypatch, answers):
    fake = Replay(answers)
    monkeypatch.setattr(jds.requests, "get", fake)
    return fake


class Clock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self):
        return self.value


def rate_limited(seconds="120"):
    return {"status": 429, "json": {"error": "slow down"}, "headers": {"Retry-After": seconds}}


# ---------------------------------------------------------------- B: Retry-After

@pytest.mark.parametrize("value, expected", [
    ("120", 120), ("0", None), ("-5", None), ("", None), (None, None), ("soon", None), ("1" * 70, None),
    ("999999", errors.MAX_RETRY_AFTER_SECONDS),
    ("Sun, 20 Dec 2026 12:02:00 GMT", 120), ("Sun, 20 Dec 2026 11:00:00 GMT", None),
])
def test_retry_after_values(value, expected):
    from email.utils import parsedate_to_datetime

    now = parsedate_to_datetime("Sun, 20 Dec 2026 12:00:00 GMT").timestamp()
    assert errors.parse_retry_after(value, now) == expected


def test_a_provider_that_asks_to_wait_is_not_asked_again_before_then(keys, monkeypatch):
    clock, times = Clock(), RetryTimes()
    fake = replay(monkeypatch, [rate_limited("120")])
    provider = AdzunaProvider(lambda: (FAKE_APP_ID, FAKE_APP_KEY))
    queries = [SearchQuery("backend intern"), SearchQuery("data intern")]

    first = run_discovery([provider], queries, 10, clock=clock, retry_times=times)
    outcome = first.outcomes[0]
    assert outcome.failure == errors.RATE_LIMITED and outcome.retry_after_seconds == 120
    assert "asked to wait about 2 minutes" in outcome.message
    assert len(fake.calls) == 1                      # the second search was not sent, nothing retried

    clock.value += 60
    second = run_discovery([provider], queries, 10, clock=clock, retry_times=times)
    assert len(fake.calls) == 1                      # nothing sent while waiting
    assert second.outcomes[0].requests == 0 and second.outcomes[0].retry_after_seconds == 60
    assert "Nothing was sent" in second.outcomes[0].message

    clock.value += 61
    run_discovery([provider], queries, 10, clock=clock, retry_times=times)
    assert len(fake.calls) == 3                      # after the wait: asked again, once per search


def test_without_retry_after_no_wait_is_invented(keys, monkeypatch):
    clock, times = Clock(), RetryTimes()
    fake = replay(monkeypatch, [{"status": 429, "json": {}}, {"status": 200, "json": {"results": []}}])
    provider = AdzunaProvider(lambda: (FAKE_APP_ID, FAKE_APP_KEY))
    result = run_discovery([provider], [SearchQuery("x")], 10, clock=clock, retry_times=times)
    assert result.outcomes[0].retry_after_seconds is None
    run_discovery([provider], [SearchQuery("x")], 10, clock=clock, retry_times=times)
    assert len(fake.calls) == 2


def test_find_and_save_keeps_results_and_respects_the_wait(keys, student, monkeypatch):
    answers = copy.deepcopy(SCENARIOS["normal_four_searches"])
    answers[1] = rate_limited("600")
    fake = replay(monkeypatch, answers)
    result = student.post("/jobs/live-discover-and-save").json()
    summary = result["run_summary"]
    assert result["saved_count"] > 0
    assert summary["searches"] == {"planned": 4, "finished": 1, "failed": 1, "not_tried": 2}
    assert summary["partial_message"].startswith("Some searches did not finish.")
    assert "kept and the new ones saved" in summary["partial_message"]
    assert "Nothing was retried automatically." in summary["partial_message"]
    assert result["providers"][0]["retry_after_seconds"] == 600
    sent = len(fake.calls)
    assert sent == 2

    again = student.post("/jobs/live-discover-and-save")
    assert again.status_code == 502
    assert "asked this app to wait" in again.json()["error"]["message"]
    assert len(fake.calls) == sent                   # nothing was sent
    # The credentials never reach the person.
    for secret in (FAKE_APP_ID, FAKE_APP_KEY):
        assert secret not in again.text and secret not in str(result)


# ---------------------------------------------------------------- A: the run summary

def test_run_summary_counts_a_complete_run_then_a_repeat(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_four_searches"])
    first = student.post("/jobs/live-discover-and-save").json()
    summary = first["run_summary"]
    postings = summary["postings"]
    assert summary["searches"]["failed"] == 0 and summary["partial_message"] is None
    assert postings["saved_postings"] == first["saved_count"]
    assert postings["new_jobs"] + postings["sources_of_saved_jobs"] + postings["sources_found_together"] == \
        postings["saved_postings"]
    assert postings["checked"] == first["jobs_checked"]
    assert postings["received"] >= postings["checked"]

    replay(monkeypatch, SCENARIOS["normal_four_searches"])
    second = student.post("/jobs/live-discover-and-save").json()["run_summary"]["postings"]
    assert second["saved_postings"] == 0 and second["already_saved"] == first["jobs_checked"]
    assert second["new_jobs"] == 0


# ---------------------------------------------------------------- C: salary terms

def test_salary_shows_only_stated_terms(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_one_search"])
    jobs = student.get("/jobs/live-preview").json()["jobs"]
    with_salary = [job for job in jobs if job["posting_facts"]["salary"]]
    assert with_salary
    for job in with_salary:
        assert job["posting_facts"]["salary"]["currency"] is None
        assert job["posting_facts"]["salary"]["period"] is None
        # Phase 4C: the Phase 3 function no longer assumes US dollars
        # either (before: "USD", recorded by the matching baseline, whose
        # current results were regenerated; the old ones are kept).
        assert posting_facts(job)["salary"]["currency"] is None


def test_a_stated_currency_and_period_are_shown():
    job = {"title": "Data Intern", "description": "", "search_details": {
        "salary_min": 20, "salary_max": 25,
        "source_record": {"provider": "board", "salary_currency": "cad", "salary_period": "Hourly"}}}
    assert shown_posting_facts(job)["salary"] == {"min": 20, "max": 25, "currency": "CAD", "period": "hour"}
    job["search_details"]["source_record"] = {"salary_currency": "dollars", "salary_period": "sometimes"}
    assert shown_posting_facts(job)["salary"]["currency"] is None
    assert shown_posting_facts(job)["salary"]["period"] is None


def test_requirements_mark_what_the_job_board_did_not_state():
    from services import job_requirements, job_understanding

    details = {"salary_min": 150000, "salary_max": 175000}
    salary = job_requirements.extract_requirements("Backend Engineer", "Build services in Go.", details)["salary"]
    # Phase 4C: the job board states neither, so neither is given (before:
    # "USD" and "year", marked assumed).
    assert (salary["currency"], salary["period"]) == (None, None)
    assert salary["assumed"] == []
    understood = job_understanding.understand_posting("Backend Engineer", "Build services in Go.", details)
    pay = [item for item in understood["compensation"] if item["source"] == "job_board"]
    assert pay and (pay[0]["currency"], pay[0]["period"], pay[0]["assumed"]) == (None, None, [])
    stated = job_requirements.extract_requirements("Intern", "Pay: $25 per hour.", {})["salary"]
    assert stated["period"] == "hour" and stated["currency"] is None and stated["symbol"] == "$"
    stated = job_requirements.extract_requirements("Intern", "Pay: USD 60,000 per year.", {})["salary"]
    assert stated is None or stated["assumed"] == []
