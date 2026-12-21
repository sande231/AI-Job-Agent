"""
Phase 4A: the provider architecture - contract, normalization, budgets,
failures, partial results, privacy, concurrency and matching identity.

Every provider answer here is synthetic: the frozen Adzuna-shaped
fixtures (test_data/discovery), the sample jobs, or the fake provider.
requests.get is replaced, and the sockets are blocked as well, so nothing
can leave the machine.
"""

import dataclasses
import logging
import socket
import threading

import pytest

from database import database
from services import job_discovery_service as jds
from services import job_matching
from services.discovery import errors, registry
from services.discovery.base import (
    ALWAYS_AVAILABLE,
    CONFIGURED,
    NOT_CONFIGURED,
    JobProvider,
    ProviderLimits,
    SearchQuery,
)
from services.discovery.models import SOURCE_RECORD, UNKNOWN_COMPANY, JobPosting
from services.discovery.orchestrator import DiscoveryBudget, run_discovery
from services.discovery.providers.adzuna import AdzunaProvider
from services.discovery.providers.fake import FakeProvider, fake_job
from services.discovery.providers.sample import SampleProvider
from services.discovery.validation import MAX_DESCRIPTION_CHARS, iso_datetime, safe_url
from services.job_preferences import search_plan_for
from test_candidate_profile import EMAIL, FULL_RESUME, NAME
from test_data.discovery.replay import FAKE_APP_ID, FAKE_APP_KEY, Replay, load_scenarios
from test_profile_editing import put, upload

SCENARIOS = load_scenarios()
SECRETS = (FAKE_APP_ID, FAKE_APP_KEY)
NOW = "2026-12-19T12:00:00Z"


# ---------------------------------------------------------------- fixtures

@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    """No connection can be opened in these tests, whatever the code does."""
    def refuse(*args, **kwargs):
        raise AssertionError("a network connection was attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(jds, "ADZUNA_APP_ID", FAKE_APP_ID)
    monkeypatch.setattr(jds, "ADZUNA_APP_KEY", FAKE_APP_KEY)


def replay(monkeypatch, answers):
    fake = Replay(answers)
    monkeypatch.setattr(jds.requests, "get", fake)
    return fake


def adzuna():
    return AdzunaProvider(lambda: (FAKE_APP_ID, FAKE_APP_KEY))


def run(providers, queries=None, page_size=10, **kwargs):
    queries = queries or [SearchQuery("backend intern")]
    return run_discovery(providers, queries, page_size, now=lambda: NOW, **kwargs)


@pytest.fixture
def student(client):
    assert upload(client, FULL_RESUME).status_code == 200
    return client


class ManualClock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self):
        return self.value

    def sleep(self, seconds):
        self.value += seconds


# ------------------------------------------------------- provider contract

def providers_for_contract():
    return [adzuna(), SampleProvider(), FakeProvider()]


@pytest.mark.parametrize("provider", providers_for_contract(), ids=lambda p: p.id)
def test_every_provider_meets_the_contract(provider):
    assert isinstance(provider, JobProvider)
    assert provider.id and provider.id == provider.id.lower() and " " not in provider.id
    assert provider.display_name
    assert provider.kind in ("live", "sample", "test")
    assert provider.configuration_status() in (CONFIGURED, NOT_CONFIGURED, ALWAYS_AVAILABLE)
    assert provider.limits.max_retries == 0
    assert provider.limits.max_concurrent_requests == 1
    assert isinstance(provider.supported_filters, frozenset)
    public = provider.describe()
    assert set(public) == {"id", "name", "kind", "configuration", "supports_pagination", "description_is_partial"}
    for secret in SECRETS:
        assert secret not in repr(public)


def test_provider_ids_are_unique_and_the_fake_is_never_offered():
    providers = registry.build_providers(lambda: (None, None))
    assert set(providers) == {"adzuna", "sample"} == set(registry.provider_ids())
    assert all(not isinstance(p, FakeProvider) for p in providers.values())
    assert registry.LIVE_PROVIDER_IDS == ("adzuna",)


def test_the_fake_provider_refuses_to_exist_outside_tests(monkeypatch):
    monkeypatch.delenv("JOB_AGENT_TESTING")
    with pytest.raises(RuntimeError, match="tests only"):
        FakeProvider()


def test_a_parameter_the_provider_does_not_accept_is_refused_before_sending(keys, monkeypatch):
    fake = replay(monkeypatch, [])
    with pytest.raises(ValueError, match="does not accept"):
        adzuna().search(SearchQuery("x", filters={"salary_min": 1}), 1, 10, 20, NOW)
    with pytest.raises(ValueError, match="place"):
        SampleProvider().search(SearchQuery("x", where="Baltimore"), 1, 3, 20, NOW)
    assert fake.calls == []


# ------------------------------------------------------- Adzuna adapter

def test_adzuna_sends_exactly_the_requests_sent_before_phase_4a(keys, monkeypatch):
    fake = replay(monkeypatch, SCENARIOS["normal_four_searches"])
    plan = search_plan_for({"preferred_job_titles": ["Backend Engineer"], "preferred_locations": ["Baltimore, MD"],
                            "employment_types": ["Full-time"]})
    jds.search_multiple_internship_categories(results_per_category=1, plan=plan)
    assert [call["url"] for call in fake.calls] == ["https://api.adzuna.com/v1/api/jobs/us/search/1"] * 1
    assert fake.calls[0]["params"] == {
        "app_id": "<app_id>", "app_key": "<app_key>", "results_per_page": 1, "what": "Backend Engineer",
        "content-type": "application/json", "where": "Baltimore, MD", "full_time": 1,
        "what_exclude": "intern internship"}
    assert fake.calls[0]["timeout"] == 20
    assert fake.calls[0]["kwargs"] == []


def test_adzuna_postings_keep_only_what_the_provider_states(keys, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_one_search"])
    page = adzuna().search(SearchQuery("backend intern"), 1, 10, 20, NOW)
    first = page.postings[0]
    assert (first.provider, first.provider_name, first.kind) == ("adzuna", "Adzuna", "live")
    assert first.provider_job_id == "4000000001"
    assert first.posting_url == "https://www.adzuna.example/land/ad/1?se=a&v=1"
    assert first.country == "US"
    assert first.posted_at == "2026-12-02T08:00:00Z"
    assert (first.salary_min, first.salary_max) == (40000.0, 45000.0)
    # Not stated by Adzuna per result: unknown, never assumed.
    assert first.salary_currency is None and first.salary_period is None
    assert first.work_arrangement is None and first.experience_level is None
    assert first.application_url is None and first.expires_at is None and first.updated_at is None
    assert first.description_is_partial is True
    assert first.retrieved_at == NOW
    # Adzuna's own salary estimate (salary_is_predicted=1) is not kept.
    second = page.postings[1]
    assert second.salary_min is None and second.salary_max is None


def test_nothing_is_inferred_from_the_posting_text(keys, monkeypatch):
    item = {"id": "1", "title": "Senior Remote Engineer", "description": "Fully remote, full-time, senior role.",
            "redirect_url": "https://jobs.example.com/1", "company": {"display_name": "Example"}}
    replay(monkeypatch, [{"status": 200, "json": {"results": [item]}}])
    [posting] = adzuna().search(SearchQuery("x"), 1, 10, 20, NOW).postings
    assert posting.work_arrangement is None
    assert posting.employment_type is None
    assert posting.experience_level is None
    assert posting.salary_min is None
    assert posting.country is None


def test_missing_fields_stay_unknown(keys, monkeypatch):
    replay(monkeypatch, SCENARIOS["missing_fields"])
    page = adzuna().search(SearchQuery("x"), 1, 10, 20, NOW)
    by_title = {p.title: p for p in page.postings}
    assert page.unusable == 1                      # the result without a title
    platform = by_title["Platform Intern"]
    assert platform.company is None and platform.location is None and platform.posted_at is None
    job = platform.to_discovered_job({"keyword": "x", "where": None})
    assert job["company"] == UNKNOWN_COMPANY       # display placeholder only
    assert job["location"] == ""
    qa = by_title["QA Intern"]
    assert qa.description is None and qa.to_discovered_job()["description"] == ""
    assert by_title["Data Intern"].posting_url is None
    analyst = by_title["Analyst Intern"]
    assert analyst.salary_min == 50000.0 and analyst.salary_max is None


def test_invalid_dates_and_salaries_become_unknown(keys, monkeypatch):
    replay(monkeypatch, SCENARIOS["invalid_values"])
    page = adzuna().search(SearchQuery("x"), 1, 10, 20, NOW)
    by_title = {p.title: p for p in page.postings}
    bad_date = by_title["Bad Date Intern"]
    assert bad_date.posted_at is None
    assert bad_date.source_values["created"] == "not-a-date"   # kept as sent, as before
    bad_salary = by_title["Bad Salary Intern"]
    assert bad_salary.salary_min is None and bad_salary.salary_max is None


@pytest.mark.parametrize("value", ["2026-12-01T08:00:00Z", "2026-12-01T08:00:00+02:00", "2026-12-01"])
def test_valid_dates_are_read(value):
    assert iso_datetime(value).startswith("2026-12-01")


@pytest.mark.parametrize("value", ["", "yesterday", "2026-13-01", None, 20261201, "9" * 100])
def test_invalid_dates_are_unknown(value):
    assert iso_datetime(value) is None


def test_malformed_descriptions_are_cleaned_not_rewritten(keys, monkeypatch):
    replay(monkeypatch, SCENARIOS["invalid_values"])
    page = adzuna().search(SearchQuery("x"), 1, 10, 20, NOW)
    markup = next(p for p in page.postings if p.title == "Markup Intern")
    assert "\x00" not in markup.description and "\x07" not in markup.description
    assert "<b>Python</b>" in markup.description  # text is kept; the browser shows it as text


def test_an_oversized_description_is_clipped_and_flagged(keys, monkeypatch):
    item = {"id": "9", "title": "Long Intern", "description": "word " * 20_000,
            "redirect_url": "https://jobs.example.com/9"}
    replay(monkeypatch, [{"status": 200, "json": {"results": [item]}}])
    [posting] = adzuna().search(SearchQuery("x"), 1, 10, 20, NOW).postings
    assert len(posting.description) == MAX_DESCRIPTION_CHARS
    assert posting.description_clipped is True
    assert posting.source_record()["description_clipped"] is True


@pytest.mark.parametrize("url", [
    "https://jobs.example.com/a", "http://jobs.example.com/a?x=1", "https://jobs.example.com:8443/a#top",
])
def test_safe_links_are_kept(url):
    assert safe_url(url) == url


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "ftp://files.example/job", "https://user:secret@jobs.example/x", "/land/ad/1",
    "data:text/html,hi", "https://", "https://jobs.example.com/a b", "https://jobs.example.com/\x00",
    "https://" + "a" * 2100 + ".example", "", None, 42, "mailto:hr@example.com", "file:///etc/passwd",
])
def test_unsafe_links_are_rejected(url):
    assert safe_url(url) is None


def test_unsafe_links_are_never_shown_or_saved(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["invalid_values"])
    preview = student.get("/jobs/live-preview").json()
    links = {job["title"]: job["job_url"] for job in preview["jobs"]}
    for title in ("Script Link Intern", "FTP Link Intern", "Credential Link Intern", "Relative Link Intern"):
        assert links[title] == ""
    replay(monkeypatch, SCENARIOS["invalid_values"])
    student.post("/jobs/live-discover-and-save")
    saved = database.get_discovered_jobs_from_db()
    assert {job["title"] for job in saved} == {"Bad Date Intern", "Bad Salary Intern", "Markup Intern"}
    assert all(job["job_url"].startswith("https://") for job in saved)


# ----------------------------------------------------- empty and malformed

def test_an_empty_answer_is_not_an_error(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["empty"])
    body = student.get("/jobs/live-preview").json()
    assert body["total_jobs"] == 0 and body["partial"] is False
    assert body["providers"][0]["status"] == "empty"


@pytest.mark.parametrize("scenario", ["json_not_object", "results_not_list", "invalid_json"])
def test_a_malformed_answer_is_invalid_response(keys, student, monkeypatch, scenario):
    replay(monkeypatch, SCENARIOS[scenario])
    response = student.get("/jobs/live-preview")
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "job_search_error"
    assert error["details"] == {"reason": "invalid_response", "provider": "adzuna"}


def test_unusable_results_are_counted_and_the_rest_kept(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["non_dict_items"])
    body = student.get("/jobs/live-preview").json()
    assert body["total_jobs"] == 1 and body["unusable_postings"] == 3


def test_an_oversized_answer_is_refused(keys, monkeypatch):
    monkeypatch.setattr(AdzunaProvider, "limits", ProviderLimits(max_results_per_search=50, max_response_bytes=1000))
    replay(monkeypatch, SCENARIOS["normal_one_search"])
    with pytest.raises(errors.ProviderFailure) as failure:
        adzuna().search(SearchQuery("x"), 1, 10, 20, NOW)
    assert failure.value.kind == errors.INVALID_RESPONSE


def test_too_many_results_in_one_answer_are_refused():
    provider = FakeProvider(answers={1: "too_many"})
    result = run([provider])
    assert result.outcomes[0].status == errors.INVALID_RESPONSE


# ------------------------------------------------------------- duplicates

def test_duplicate_provider_job_ids_are_one_posting(keys, monkeypatch):
    replay(monkeypatch, SCENARIOS["duplicate_ids"])
    jobs = jds.search_multiple_internship_categories(results_per_category=2, plan=search_plan_for({}))
    assert [job["title"] for job in jobs] == ["Duplicate Id Intern"]


def test_the_same_posting_from_two_fake_providers_is_kept_as_two_sources():
    # Phase 4B (intentional change): Phase 4A dropped the second
    # provider's copy, losing its source. Both are kept now; the
    # duplicate engine groups them as one opportunity
    # (test_phase4b_integration.py).
    shared = fake_job(1)
    a = FakeProvider("fake-a", "Fake A", jobs=[shared, fake_job(2)])
    b = FakeProvider("fake-b", "Fake B", jobs=[dict(shared), fake_job(3)])
    result = run([a, b])
    assert [(job["title"], job["source"]) for job in result.jobs] == [
        ("Software Engineering Intern 1", "Fake A"), ("Software Engineering Intern 2", "Fake A"),
        ("Software Engineering Intern 1", "Fake B"), ("Software Engineering Intern 3", "Fake B")]
    assert result.duplicates_removed == 0


def test_a_repeat_within_one_provider_is_still_kept_once():
    a = FakeProvider("fake-a", "Fake A", jobs=[fake_job(1), fake_job(1), fake_job(2)])
    result = run([a])
    assert [job["title"] for job in result.jobs] == ["Software Engineering Intern 1", "Software Engineering Intern 2"]
    assert result.duplicates_removed == 1


def test_similar_postings_with_other_links_are_not_merged_yet():
    # Cross-source duplicate detection (similar text, new links) is Phase 4B.
    a = FakeProvider("fake-a", "Fake A", jobs=[fake_job(1)])
    b = FakeProvider("fake-b", "Fake B", jobs=[fake_job(1, url="https://other.example.com/1",
                                                         title="Software Engineering Intern 1 (Remote)")])
    assert len(run([a, b]).jobs) == 2


# ------------------------------------------------------ failures by kind

@pytest.mark.parametrize("scenario, kind", [
    ("http_401", errors.AUTH_FAILED), ("http_403", errors.AUTH_FAILED), ("http_429", errors.RATE_LIMITED),
    ("http_500", errors.UNAVAILABLE), ("http_503", errors.UNAVAILABLE), ("timeout", errors.TIMEOUT),
    ("connection_error", errors.UNAVAILABLE), ("invalid_json", errors.INVALID_RESPONSE),
])
def test_each_failure_has_its_kind_and_a_safe_message(keys, student, monkeypatch, caplog, scenario, kind):
    replay(monkeypatch, SCENARIOS[scenario])
    with caplog.at_level(logging.INFO, logger="ai_job_agent"):
        response = student.post("/jobs/live-discover-and-save")
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "job_search_error"
    assert error["details"] == {"reason": kind, "provider": "adzuna"}
    assert error["message"] == errors.MESSAGES[kind].format(name="Adzuna")
    for secret in SECRETS:
        assert secret not in response.text and secret not in caplog.text
    assert "adzuna.com" not in response.text and "adzuna.com" not in caplog.text
    assert database.get_discovered_jobs_from_db() == []


def test_a_rate_limit_stops_the_provider_at_once(keys, monkeypatch):
    fake = replay(monkeypatch, [{"status": 429}, {"status": 200, "json": {"results": []}}])
    with pytest.raises(Exception):
        jds.search_multiple_internship_categories(results_per_category=1, plan=search_plan_for({}))
    assert len(fake.calls) == 1


def test_timeout_and_rate_limit_messages_promise_nothing_about_retries():
    for kind in (errors.TIMEOUT, errors.RATE_LIMITED):
        assert "not retried automatically" in errors.MESSAGES[kind]
    assert all("free" not in message.lower() for message in errors.MESSAGES.values())


def test_not_configured_sends_no_request(student, monkeypatch, caplog):
    monkeypatch.setattr(jds, "ADZUNA_APP_ID", None)
    monkeypatch.setattr(jds, "ADZUNA_APP_KEY", "only-a-key")
    fake = replay(monkeypatch, [])
    with caplog.at_level(logging.ERROR, logger="ai_job_agent"):
        response = student.get("/jobs/live-preview")
    assert response.status_code == 503 and response.json()["error"]["code"] == "job_search_not_configured"
    assert fake.calls == []
    assert "only-a-key" not in caplog.text and "only-a-key" not in response.text
    assert "ADZUNA_APP_ID / ADZUNA_APP_KEY" in caplog.text


def test_failure_kinds_never_carry_the_provider_error_text():
    failure = errors.failure_for_http_status(401, "Adzuna")
    assert str(failure) == failure.message
    assert "http" not in repr(failure.args).lower()


# ------------------------------------------------------- partial results

def test_a_later_search_failing_keeps_what_was_found(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["second_search_fails"])
    body = student.post("/jobs/live-discover-and-save").json()
    assert body["partial"] is True
    assert body["saved_count"] == 2
    [outcome] = body["providers"]
    assert outcome["status"] == "partial" and outcome["failure"] == errors.RATE_LIMITED
    assert outcome["searches_run"] == 1 and outcome["requests"] == 2
    assert "limiting requests" in outcome["message"]


def test_one_failing_provider_does_not_affect_another():
    good = FakeProvider("fake-a", "Fake A", jobs=[fake_job(1), fake_job(2)])
    bad = FakeProvider("fake-b", "Fake B", failures={1: errors.AUTH_FAILED})
    result = run([good, bad])
    assert [job["source"] for job in result.jobs] == ["Fake A", "Fake A"]
    statuses = {o.provider: o.status for o in result.outcomes}
    assert statuses == {"fake-a": "ok", "fake-b": errors.AUTH_FAILED}
    assert result.partial is True


def test_providers_can_run_in_parallel_and_keep_a_stable_order():
    providers = [FakeProvider(f"fake-{n}", f"Fake {n}", jobs=[fake_job(n)]) for n in range(1, 4)]
    result = run(providers, budget=DiscoveryBudget(max_concurrent_providers=3))
    assert [job["source"] for job in result.jobs] == ["Fake 1", "Fake 2", "Fake 3"]


def test_all_providers_failing_is_an_error_not_sample_jobs(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["http_500"])
    response = student.post("/jobs/live-discover-and-save")
    assert response.status_code == 502
    assert database.get_discovered_jobs_from_db() == []
    replay(monkeypatch, SCENARIOS["timeout"])
    assert student.get("/jobs/live-preview").status_code == 502


def test_sample_and_live_results_are_labelled(keys, student, monkeypatch):
    assert student.get("/jobs/discover-preview").json()["data_kind"] == "sample"
    sample_save = student.post("/jobs/discover-and-save").json()
    assert sample_save["data_kind"] == "sample"
    assert {job["source"] for job in sample_save["saved_jobs"]} == {"Sample Jobs"}
    replay(monkeypatch, SCENARIOS["normal_one_search"])
    live = student.get("/jobs/live-preview").json()
    assert live["data_kind"] == "live" and {job["source"] for job in live["jobs"]} == {"Adzuna"}


# ---------------------------------------------------------------- budgets

def test_limits_outside_their_ceilings_are_refused():
    with pytest.raises(ValueError, match="retries"):
        ProviderLimits(max_retries=1)
    with pytest.raises(ValueError, match="one request at a time"):
        ProviderLimits(max_concurrent_requests=2)
    for name, value in (("max_searches", 11), ("max_results_per_search", 51), ("max_pages_per_search", 6),
                        ("request_timeout_seconds", 61), ("max_seconds", 301), ("max_searches", 0)):
        with pytest.raises(ValueError, match=name):
            ProviderLimits(**{name: value})
    with pytest.raises(ValueError):
        DiscoveryBudget(max_concurrent_providers=5)


def test_at_most_max_searches_run(keys, monkeypatch):
    fake = replay(monkeypatch, [{"status": 200, "json": {"results": []}}] * 10)
    plan = {"searches": [{"keyword": f"k{n}", "where": None} for n in range(9)], "params": {}}
    jds.search_multiple_internship_categories(results_per_category=1, plan=plan)
    assert len(fake.calls) == 4


def test_pagination_stops_at_the_last_page_and_at_the_budget():
    jobs = [fake_job(n) for n in range(1, 26)]
    three = FakeProvider(jobs=jobs, limits=ProviderLimits(max_pages_per_search=3))
    result = run([three])
    assert [r["page"] for r in three.requests] == [1, 2, 3] and len(result.jobs) == 25
    two = FakeProvider(jobs=jobs, limits=ProviderLimits(max_pages_per_search=2))
    result = run([two])
    assert len(two.requests) == 2 and len(result.jobs) == 20 and result.outcomes[0].more_available
    exact = FakeProvider(jobs=jobs[:20], limits=ProviderLimits(max_pages_per_search=5))
    run([exact])
    assert len(exact.requests) == 2  # no request for a page that cannot exist


def test_results_per_run_are_capped():
    provider = FakeProvider(jobs=[fake_job(n) for n in range(1, 60)],
                            limits=ProviderLimits(max_pages_per_search=5, max_results_per_run=25))
    result = run([provider])
    assert len(result.jobs) == 25


def test_the_run_stops_when_its_time_is_up():
    clock = ManualClock()
    provider = FakeProvider(jobs=[fake_job(1)], delay_seconds=50, sleep=clock.sleep,
                            limits=ProviderLimits(max_seconds=120))
    queries = [SearchQuery(f"k{n}") for n in range(4)]
    result = run_discovery([provider], queries, 10, clock=clock, now=lambda: NOW)
    assert len(provider.requests) == 3            # at 0 s, 50 s, 100 s; none at 150 s
    assert [r["timeout"] for r in provider.requests] == [20, 20, 20]
    assert result.outcomes[0].status == "partial" and result.outcomes[0].failure == errors.OUT_OF_TIME


def test_the_last_request_gets_only_the_time_left():
    clock = ManualClock()
    provider = FakeProvider(jobs=[fake_job(1)], delay_seconds=50, sleep=clock.sleep,
                            limits=ProviderLimits(max_seconds=110))
    run_discovery([provider], [SearchQuery(f"k{n}") for n in range(3)], 10, clock=clock, now=lambda: NOW)
    assert [r["timeout"] for r in provider.requests] == [20, 20, 10]


def test_a_cancelled_search_sends_no_further_request():
    cancel = threading.Event()
    cancel.set()
    provider = FakeProvider()
    result = run([provider], cancel=cancel)
    assert provider.requests == [] and result.outcomes[0].status == errors.CANCELLED

    class CancelAfterFirst:
        calls = 0

        def is_set(self):
            self.calls += 1
            return self.calls > 1

    provider = FakeProvider()
    result = run([provider], [SearchQuery("a"), SearchQuery("b")], cancel=CancelAfterFirst())
    assert len(provider.requests) == 1 and result.outcomes[0].status == "partial"


def test_no_request_is_ever_retried(keys, monkeypatch):
    for scenario in ("timeout", "http_500", "http_429", "connection_error"):
        fake = replay(monkeypatch, SCENARIOS[scenario])
        with pytest.raises(Exception):
            jds.search_internships(keyword="x")
        assert len(fake.calls) == 1


# --------------------------------------------------- clicks and concurrency

def test_a_second_search_while_one_runs_is_refused_and_sends_nothing(keys, student, main_module, monkeypatch):
    fake = replay(monkeypatch, SCENARIOS["normal_one_search"])
    assert main_module._live_search_lock.acquire(blocking=False)
    try:
        for response in (student.get("/jobs/live-preview"), student.post("/jobs/live-discover-and-save")):
            assert response.status_code == 409
            assert response.json()["error"]["code"] == "search_in_progress"
    finally:
        main_module._live_search_lock.release()
    assert fake.calls == []


def test_concurrent_searches_run_once(keys, student, monkeypatch):
    started, release = threading.Event(), threading.Event()
    inner = Replay(SCENARIOS["normal_one_search"] * 4)

    def slow_get(*args, **kwargs):
        started.set()
        release.wait(5)
        return inner(*args, **kwargs)

    monkeypatch.setattr(jds.requests, "get", slow_get)
    results = {}

    def first():
        results["first"] = student.post("/jobs/live-discover-and-save").status_code

    thread = threading.Thread(target=first)
    thread.start()
    assert started.wait(5)
    results["second"] = student.post("/jobs/live-discover-and-save").status_code
    release.set()
    thread.join(10)
    assert results == {"first": 200, "second": 409}
    assert len(inner.calls) == 4  # one run's searches only


def test_repeated_clicks_after_a_search_save_nothing_twice(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_four_searches"])
    first = student.post("/jobs/live-discover-and-save").json()
    replay(monkeypatch, SCENARIOS["normal_four_searches"])
    second = student.post("/jobs/live-discover-and-save").json()
    assert first["saved_count"] == 4 and second["saved_count"] == 0
    assert len(database.get_discovered_jobs_from_db()) == 4


# ------------------------------------------------------ privacy and secrets

def job_preferences(**fields):
    body = {"preferred_job_titles": [], "employment_types": [], "experience_level": None,
            "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
            "preferred_technologies": [], "excluded_keywords": [], "career_areas": []}
    body.update(fields)
    return body


PRIVATE = {
    "name": "Zephyrine Quillfeather", "email": "zephyrine.q@example.org", "phone": "410-555-0187",
    "note": "PRIVATE-NOTE-8317", "excluded": "Cobolscript", "visa": "VISA-STATUS-4471",
}


def test_only_the_search_preferences_reach_the_job_board(keys, student, monkeypatch):
    assert put(student, "job_preferences", job_preferences(
        preferred_job_titles=["Backend Engineer"], preferred_locations=["Baltimore, MD"],
        work_arrangements=["Remote"], employment_types=["Full-time"],
        excluded_keywords=[PRIVATE["excluded"]], preferred_technologies=["Python"])).status_code == 200
    fake = replay(monkeypatch, SCENARIOS["normal_four_searches"])
    student.post("/jobs/live-discover-and-save")
    student_profile = student.get("/profile").json()
    sent = repr([call["params"] for call in fake.calls]) + repr([call["url"] for call in fake.calls])
    forbidden = [NAME, EMAIL, PRIVATE["excluded"], "resume"] + [
        value for value in (student_profile.get("phone"), student_profile.get("linkedin_url")) if value]
    for value in forbidden:
        assert str(value).lower() not in sent.lower()
    for call in fake.calls:
        assert set(call["params"]) <= {"app_id", "app_key", "results_per_page", "what", "content-type", "where",
                                       "full_time", "what_exclude"}
        assert call["params"]["what"].startswith("Backend Engineer")
        assert call["params"].get("where") in (None, "Baltimore, MD")


def test_credentials_never_reach_answers_logs_or_saved_rows(keys, student, monkeypatch, caplog):
    with caplog.at_level(logging.DEBUG):
        for scenario in SCENARIOS:
            replay(monkeypatch, SCENARIOS[scenario])
            texts = [student.get("/jobs/live-preview").text, student.post("/jobs/live-discover-and-save").text]
            for text in texts:
                for secret in SECRETS:
                    assert secret not in text, scenario
    saved = repr(database.get_discovered_jobs_from_db())
    for secret in SECRETS:
        assert secret not in caplog.text and secret not in saved


def test_provider_failures_and_outcomes_hold_no_credentials(keys, monkeypatch):
    for scenario in ("http_401", "timeout", "connection_error", "invalid_json"):
        replay(monkeypatch, SCENARIOS[scenario])
        report = {}
        with pytest.raises(Exception) as raised:
            jds.search_internships(keyword="x", report=report)
        text = repr(report) + str(raised.value) + repr(raised.value.__dict__) + repr(raised.value.__context__)
        for secret in SECRETS:
            assert secret not in text


def test_saved_search_details_hold_only_search_words(keys, student, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_four_searches"])
    student.post("/jobs/live-discover-and-save")
    for job in database.get_discovered_jobs_from_db():
        details = job["search_details"]
        assert set(details) <= {"keyword", "where", "category", "contract_time", "contract_type", "created",
                                "salary_min", "salary_max", SOURCE_RECORD}
        assert set(details[SOURCE_RECORD]) <= {
            "provider", "kind", "provider_job_id", "source_type", "requisition_id",  # Phase 4B
            "application_url", "country", "work_arrangement",
            "employment_type", "experience_level", "salary_currency", "salary_period", "posted_at",
            "updated_at", "expires_at", "retrieved_at", "description_partial", "description_clipped",
            "link_rejected",
            # Phase 4C: the stated amounts, salary wording, dates as written and open/closed status.
            "salary_min", "salary_max", "salary_text", "posted_text", "expires_text", "status"}


# ------------------------------------------- no request without the person

@pytest.mark.parametrize("method, path", [
    ("get", "/discovered-jobs"), ("get", "/dashboard"), ("get", "/profile"), ("get", "/applications"),
    ("post", "/job-trends"), ("get", "/profile/completeness"),
])
def test_reading_pages_never_asks_a_job_board(keys, student, monkeypatch, method, path):
    fake = replay(monkeypatch, [])
    response = getattr(student, method)(path, **({"json": {}} if method == "post" else {}))
    assert response.status_code in (200, 422)
    assert fake.calls == []


def test_opening_a_saved_job_and_editing_the_profile_ask_no_job_board(keys, student, monkeypatch):
    student.post("/jobs/discover-and-save")  # sample jobs, saved locally
    fake = replay(monkeypatch, [])
    job_id = database.get_discovered_jobs_from_db()[0]["id"]
    assert student.get(f"/discovered-jobs/{job_id}").status_code == 200
    assert put(student, "job_preferences", job_preferences(preferred_job_titles=["Data Analyst"])).status_code == 200
    assert student.get("/discovered-jobs").status_code == 200
    assert fake.calls == []


# ------------------------------------------- the same posting, the same match

def test_the_same_posting_from_any_provider_gets_the_same_match(student, main_module):
    a = FakeProvider("fake-a", "Fake A", jobs=[fake_job(5)])
    b = FakeProvider("fake-b", "Fake B", jobs=[fake_job(5, id="other-id")])
    job_a = run([a]).jobs[0]
    job_b = run([b], budget=DiscoveryBudget()).jobs[0]
    assert job_a["source"] != job_b["source"]
    assert job_a["search_details"][SOURCE_RECORD] != job_b["search_details"][SOURCE_RECORD]
    assert job_matching.job_fingerprint(job_a) == job_matching.job_fingerprint(job_b)
    matches = main_module.local_matches([{**job_a, "id": 1}, {**job_b, "id": 2}])
    assert same_match(matches[1], matches[2])


def test_an_adzuna_posting_matches_the_same_under_another_provider_record(keys, student, main_module, monkeypatch):
    replay(monkeypatch, SCENARIOS["normal_one_search"])
    posting = adzuna().search(SearchQuery("backend intern"), 1, 10, 20, NOW).postings[0]
    other = dataclasses.replace(posting, provider="other", provider_name="Other Board", provider_job_id="x-1",
                                retrieved_at="2026-12-20T00:00:00Z")
    search = {"keyword": "backend intern", "where": None}
    job_a, job_b = posting.to_discovered_job(search), other.to_discovered_job(search)
    assert job_matching.job_fingerprint(job_a) == job_matching.job_fingerprint(job_b)
    matches = main_module.local_matches([{**job_a, "id": 1}, {**job_b, "id": 2}])
    assert same_match(matches[1], matches[2])


def same_match(a, b):
    # rank and tied_with_next say where a job sits in the list (two identical
    # jobs tie); everything the match says about the job must be equal.
    position = {"rank", "tied_with_next"}
    return {k: v for k, v in a.items() if k not in position} == {k: v for k, v in b.items() if k not in position}


def test_saved_jobs_from_before_phase_4a_keep_their_fingerprint():
    old = {"title": "T", "location": "L", "description": "D", "search_details": {"keyword": "k", "where": None}}
    new = {**old, "search_details": {**old["search_details"], SOURCE_RECORD: {"provider": "adzuna"}}}
    assert job_matching.job_fingerprint(old) == job_matching.job_fingerprint(new)
    assert job_matching.job_fingerprint({**old, "search_details": None}) == job_matching.job_fingerprint(
        {**old, "search_details": {SOURCE_RECORD: {"provider": "sample"}}})


# ------------------------------------------------------------ sample jobs

def test_sample_jobs_are_unchanged_and_marked_sample():
    jobs = jds.get_sample_internships()
    assert [job["title"] for job in jobs] == [
        "Software Engineering Intern", "Machine Learning Intern", "Frontend Developer Intern"]
    assert all(job["source"] == "Sample Jobs" and "search_details" not in job for job in jobs)
    posting = SampleProvider().search(SearchQuery("x"), 1, 3, 20, NOW).postings[0]
    assert posting.is_sample and posting.kind == "sample"


def test_a_job_posting_is_immutable():
    posting = JobPosting(provider="p", provider_name="P", kind="test", retrieved_at=NOW, title="T")
    with pytest.raises(dataclasses.FrozenInstanceError):
        posting.title = "U"


def test_the_socket_guard_blocks_connections():
    # Only a local address, so even a broken guard could not reach anyone.
    with pytest.raises(AssertionError, match="network connection"):
        socket.create_connection(("127.0.0.1", 9))
    with pytest.raises(AssertionError, match="network connection"):
        socket.getaddrinfo("localhost", 9)


# ------------------------------------------------- test processes and .env

DOTENV_PROBE = """
import os, sys
import dotenv
calls = []
dotenv.load_dotenv = lambda *args, **kwargs: calls.append(1) or False
import config
from services import ai_service, job_discovery_service
print(len(calls))
"""


@pytest.mark.parametrize("testing, loads", [("1", False), (None, True)])
def test_test_processes_never_read_the_env_file(testing, loads, tmp_path):
    # The probe replaces load_dotenv before any import, so this test reads
    # no .env file either way; it only counts the attempts.
    import os
    import subprocess
    import sys
    from pathlib import Path

    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI", "ADZUNA", "JOB_AGENT_TESTING"))}
    if testing:
        env["JOB_AGENT_TESTING"] = testing
    backend = Path(__file__).resolve().parent
    env["PYTHONPATH"] = str(backend)
    out = subprocess.run([sys.executable, "-c", DOTENV_PROBE], cwd=tmp_path, env=env,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert (int(out.stdout.strip()) > 0) is loads


# ------------------------------------------- the frontend's fixture (real)

def build_discovery_fixture(student, monkeypatch):
    """What the Discover page receives for an incomplete run, results left
    out, an empty answer and sample jobs - real responses, trimmed to the
    fields the page reads about the search itself."""
    keep = ("data_kind", "providers", "partial", "unusable_postings", "total_jobs", "jobs_checked",
            "saved_count", "skipped_count")

    def trim(body):
        return {key: body[key] for key in keep if key in body}

    out = {}
    replay(monkeypatch, SCENARIOS["second_search_fails"])
    out["incomplete_find_and_save"] = trim(student.post("/jobs/live-discover-and-save").json())
    replay(monkeypatch, SCENARIOS["non_dict_items"])
    out["preview_with_unusable"] = trim(student.get("/jobs/live-preview").json())
    replay(monkeypatch, SCENARIOS["empty"])
    out["preview_empty"] = trim(student.get("/jobs/live-preview").json())
    replay(monkeypatch, SCENARIOS["http_429"])
    out["rate_limited_error"] = student.get("/jobs/live-preview").json()
    sample = student.post("/jobs/discover-and-save").json()
    out["sample_save"] = {**trim(sample), "sources": sorted({job["source"] for job in sample["saved_jobs"]})}
    return out


def test_frontend_discovery_fixture_is_this_backends_real_response(keys, student, monkeypatch):
    import json
    import os
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "discovery_4a.json"
    built = json.loads(json.dumps(build_discovery_fixture(student, monkeypatch)))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        path.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    assert built == json.loads(path.read_text(encoding="utf-8")), "Regenerate with UPDATE_FIXTURES=1"
    for secret in SECRETS:
        assert secret not in json.dumps(built)
