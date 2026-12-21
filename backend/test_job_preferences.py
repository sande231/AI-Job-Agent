"""
Job preferences in live discovery (Phase 1 final fixes).

- Adzuna is searched with documented filters only: titles ("what"),
  locations ("where"), Full-time (full_time / what_exclude).
- Remote and industries have no Adzuna filter: they are labelled from
  the posting as match / conflict / unknown - never guessed.
- At most 4 searches, no repeated searches, no duplicate jobs, and no
  AI analysis for clear conflicts, empty postings or saved jobs.
"""

import re

import pytest

from database import database
from services import job_discovery_service
from services.job_preferences import (
    CONFLICT,
    DEFAULT_SEARCH_KEYWORDS,
    MATCH,
    MAX_SEARCHES,
    NOT_SET,
    UNKNOWN,
    clear_conflict,
    preference_fit,
    search_plan_for,
)
from test_candidate_profile import FULL_RESUME
from test_job_analysis import adzuna_job, fake_ai
from test_profile_editing import put, upload


PREFS = {
    "preferred_job_titles": ["Backend Engineer"],
    "employment_types": ["Internship"],
    "preferred_locations": ["Baltimore, MD"],
    "work_arrangements": ["Remote", "Hybrid"],
    "preferred_industries": ["Healthcare"],
}


# ---------------------------------------------------------
# The search plan
# ---------------------------------------------------------

def test_no_preferences_gives_the_default_searches():
    plan = search_plan_for({})

    assert [s["keyword"] for s in plan["searches"]] == list(DEFAULT_SEARCH_KEYWORDS)
    assert all(s["where"] is None for s in plan["searches"])
    assert plan["params"] == {}


def test_locations_are_searched_with_where_and_remote_nationwide():
    plan = search_plan_for(PREFS)

    assert plan["searches"] == [
        {"keyword": "Backend Engineer intern", "where": "Baltimore, MD"},
        {"keyword": "Backend Engineer intern remote", "where": None},
    ]
    assert any("no remote filter" in note for note in plan["notes"])
    assert any("no industry filter" in note for note in plan["notes"])


def test_remote_written_as_a_location_is_a_work_arrangement():
    plan = search_plan_for({"preferred_job_titles": ["Data Analyst"], "preferred_locations": ["Remote"]})

    assert plan["searches"] == [{"keyword": "Data Analyst remote", "where": None}]
    assert plan["not_searched"] == {"titles": [], "locations": []}


def test_every_title_and_location_is_covered_before_repeats():
    plan = search_plan_for({
        "preferred_job_titles": ["A Engineer", "B Engineer"],
        "preferred_locations": ["Austin, TX", "Denver, CO"],
    })

    assert plan["searches"] == [
        {"keyword": "A Engineer", "where": "Austin, TX"},
        {"keyword": "B Engineer", "where": "Denver, CO"},
        {"keyword": "A Engineer", "where": "Denver, CO"},
        {"keyword": "B Engineer", "where": "Austin, TX"},
    ]


def test_the_plan_is_capped_and_reports_what_was_left_out():
    plan = search_plan_for({
        "preferred_job_titles": [f"Role {n}" for n in range(6)],
        "preferred_locations": ["Austin, TX", "Denver, CO", "Miami, FL"],
    })

    assert len(plan["searches"]) == MAX_SEARCHES == 4
    assert plan["not_searched"]["titles"] == ["Role 4", "Role 5"]
    assert plan["not_searched"]["locations"] == []


def test_duplicate_preferences_never_repeat_a_search():
    plan = search_plan_for({
        "preferred_job_titles": ["ML Intern", "ml intern", " ML  Intern "],
        "preferred_locations": ["Austin, TX", "austin, tx"],
    })

    assert plan["searches"] == [{"keyword": "ML Intern", "where": "Austin, TX"}]


def test_full_time_only_uses_documented_adzuna_filters():
    plan = search_plan_for({"preferred_job_titles": ["Data Engineer"], "employment_types": ["Full-time"]})

    assert plan["params"] == {"full_time": 1, "what_exclude": "intern internship"}
    assert plan["searches"][0]["keyword"] == "Data Engineer"


def test_both_employment_types_add_no_filter():
    plan = search_plan_for({"preferred_job_titles": ["Data Engineer"], "employment_types": ["Internship", "Full-time"]})

    assert plan["params"] == {}
    assert plan["searches"][0]["keyword"] == "Data Engineer"


# ---------------------------------------------------------
# Match / conflict / unknown
# ---------------------------------------------------------

def job(**changes):
    base = {
        "title": "Backend Engineer Intern",
        "company": "Example Health",
        "location": "Baltimore, Maryland",
        "description": "Build APIs for a healthcare platform. Hybrid, 2 days in office.",
        "search_details": {"where": "Baltimore, MD", "category": "IT Jobs"},
    }
    base.update(changes)
    return base


def statuses(fit):
    return {key: value["status"] for key, value in fit.items()}


def test_confirmed_matches():
    assert statuses(preference_fit(job(), PREFS)) == {
        "job_title": MATCH,
        "location": MATCH,
        "work_arrangement": MATCH,  # hybrid (and "in office", also mentioned)
        "employment_type": MATCH,
        "industry": MATCH,
    }


def test_missing_information_is_unknown_never_a_match():
    silent = job(
        title="Software Developer",
        company="Example Co",
        location="",
        description="Write Python code.",
        search_details={},
    )

    assert statuses(preference_fit(silent, PREFS)) == {
        "job_title": UNKNOWN,
        "location": UNKNOWN,
        "work_arrangement": UNKNOWN,
        "employment_type": UNKNOWN,
        "industry": UNKNOWN,
    }


def test_no_preferences_means_not_set():
    assert set(statuses(preference_fit(job(), {})).values()) == {NOT_SET}


def test_a_clear_arrangement_conflict():
    onsite = job(description="This role is fully on-site in our lab.")
    fit = preference_fit(onsite, PREFS)

    assert fit["work_arrangement"]["status"] == CONFLICT
    assert "Onsite" in fit["work_arrangement"]["detail"]
    assert clear_conflict(onsite, PREFS) is not None


def test_a_mixed_posting_is_not_skipped():
    mixed = job(description="On-site training week, then remote.")

    assert clear_conflict(mixed, PREFS) is None
    assert preference_fit(mixed, PREFS)["work_arrangement"]["status"] == MATCH


@pytest.mark.parametrize("text", ["Remote sensing analyst position.", "Write Python code."])
def test_unclear_wording_is_not_treated_as_remote(text):
    fit = preference_fit(job(description=text), {"work_arrangements": ["Remote"]})

    assert fit["work_arrangement"]["status"] == UNKNOWN


def test_a_remote_job_matches_location_when_remote_is_wanted():
    remote = job(location="New York, NY", description="Fully remote team.", search_details={})

    assert preference_fit(remote, PREFS)["location"]["status"] == MATCH


def test_another_city_is_not_confirmed():
    elsewhere = job(location="Boston, MA", description="Hybrid.", search_details={})
    fit = preference_fit(elsewhere, PREFS)

    assert fit["location"]["status"] == UNKNOWN
    assert "Boston" in fit["location"]["detail"]


def test_full_time_preference_conflicts_with_an_internship():
    fit = preference_fit(job(), {"employment_types": ["Full-time"]})

    assert fit["employment_type"]["status"] == CONFLICT


def test_full_time_confirmed_by_adzuna_contract_details():
    fit = preference_fit(
        job(title="Backend Engineer", search_details={"contract_time": "full_time"}),
        {"employment_types": ["Full-time"]},
    )

    assert fit["employment_type"]["status"] == MATCH


# ---------------------------------------------------------
# Adzuna requests (faked - never real)
# ---------------------------------------------------------

def fake_requests(monkeypatch, pages):
    """Record every Adzuna request; answer each with the next page."""
    calls = []

    class Response:
        def __init__(self, results):
            self.results = results

        def raise_for_status(self):
            pass

        def json(self):
            return {"results": self.results}

    def get(url, params=None, timeout=None):
        calls.append({k: v for k, v in params.items() if k not in ("app_id", "app_key")})
        return Response(pages[len(calls) - 1] if len(calls) <= len(pages) else [])

    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_ID", "test-id")
    monkeypatch.setattr(job_discovery_service, "ADZUNA_APP_KEY", "test-key")
    monkeypatch.setattr(job_discovery_service.requests, "get", get)
    return calls


# Phase 3B: the default posting says enough to be analyzed ("Hybrid role.
# Python." alone is now "not enough information", with no AI call).
def adzuna_result(title, url, location="Baltimore, Maryland",
                  description="Hybrid role. Build Python services, write tests and review code with the backend group."):
    return {
        "title": title,
        "company": {"display_name": "Example Health"},
        "location": {"display_name": location},
        "description": description,
        "redirect_url": url,
        "category": {"label": "IT Jobs", "tag": "it-jobs"},
        "contract_time": "full_time",
    }


def test_requests_use_only_documented_filters(monkeypatch):
    calls = fake_requests(monkeypatch, [[], []])

    job_discovery_service.search_multiple_internship_categories(
        results_per_category=1,
        plan=search_plan_for({**PREFS, "employment_types": ["Full-time"]}),
    )

    assert calls == [
        {"results_per_page": 1, "what": "Backend Engineer", "content-type": "application/json",
         "where": "Baltimore, MD", "full_time": 1, "what_exclude": "intern internship"},
        {"results_per_page": 1, "what": "Backend Engineer remote", "content-type": "application/json",
         "full_time": 1, "what_exclude": "intern internship"},
    ]
    for call in calls:
        assert set(call) <= {"results_per_page", "what", "content-type", "where", "full_time", "what_exclude"}


def test_duplicates_across_searches_are_removed(monkeypatch):
    same = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1?se=a&v=1")
    same_other_link = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1?se=b&v=2")
    fake_requests(monkeypatch, [[same], [same_other_link]])

    jobs = job_discovery_service.search_multiple_internship_categories(
        results_per_category=1, plan=search_plan_for(PREFS),
    )

    assert len(jobs) == 1
    # Phase 4A (changed assertion): search_details also carries the
    # provider record, checked exactly below; every earlier key is still
    # compared exactly.
    details = dict(jobs[0]["search_details"])
    record = details.pop("source_record")
    assert details == {
        "keyword": "Backend Engineer intern",
        "where": "Baltimore, MD",
        "category": "IT Jobs",
        "contract_time": "full_time",
        "contract_type": None,
        "created": None,
    }
    retrieved = record.pop("retrieved_at")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", retrieved)
    # Phase 4B (changed assertion): the record also names the kind of
    # source (Adzuna lists other sites' postings).
    assert record == {"provider": "adzuna", "kind": "live", "employment_type": "full_time",
                      "description_partial": True, "source_type": "aggregator"}


@pytest.fixture
def uploaded(client):
    assert upload(client, FULL_RESUME).status_code == 200
    assert put(client, "preferences", PREFS).status_code == 200
    return client


def test_live_discovery_with_preferences(uploaded, monkeypatch):
    fits = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1?se=a")
    onsite = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/2",
                           location="Towson, Maryland", description="Strictly on-site position.")
    empty = adzuna_result("Backend Intern", "https://www.adzuna.com/land/ad/3", description="  ")
    calls = fake_requests(monkeypatch, [[fits, onsite, empty], []])
    prompts = fake_ai(monkeypatch)

    body = uploaded.post("/jobs/live-discover-and-save").json()

    assert len(calls) == 2  # Baltimore + remote anywhere
    # Phase 3E: discovery makes no AI request, and a job that conflicts
    # with a preference is saved and labelled instead of skipped.
    # Until Phase 3E: one AI analysis for the job that might fit, and
    # "Does not fit your preferences: The posting says Onsite ..." here.
    assert prompts == []
    reasons = {job["job_url"]: job["reason"] for job in body["skipped_jobs"]}
    assert "https://www.adzuna.com/land/ad/2" not in reasons
    onsite_saved = next(job for job in body["saved_jobs"] if job["job_url"] == "https://www.adzuna.com/land/ad/2")
    assert "work_arrangements" in onsite_saved["local_match"]["preference_conflicts"]
    assert onsite_saved["preference_fit"]["work_arrangement"]["status"] == "conflict"
    # Phase 3B: an empty posting is no longer skipped (lost) - it is kept
    # for a manual look, with no score and still no AI call (see prompts).
    # Until Phase 3B: skipped with "The posting has no description to analyze".
    assert "https://www.adzuna.com/land/ad/3" not in reasons
    empty_saved = next(job for job in body["saved_jobs"] if job["job_url"] == "https://www.adzuna.com/land/ad/3")
    assert empty_saved["analysis_state"] == "insufficient_information"
    assert empty_saved["status"] == "Needs review"
    assert empty_saved["match_score"] is None and empty_saved["match_label"] is None
    assert body["search_plan"]["searches"][0]["where"] == "Baltimore, MD"

    saved = body["saved_jobs"][0]
    assert saved["search_details"]["where"] == "Baltimore, MD"
    assert saved["preference_fit"]["location"]["status"] == MATCH
    assert saved["preference_fit"]["work_arrangement"]["status"] == MATCH
    # "Healthcare" is not in the posting: unknown, not guessed from "Example Health".
    assert saved["preference_fit"]["industry"]["status"] == UNKNOWN


def test_a_saved_job_found_again_with_another_link_is_not_analyzed_again(uploaded, monkeypatch):
    first = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1?se=a")
    fake_requests(monkeypatch, [[first], []])
    fake_ai(monkeypatch)
    uploaded.post("/jobs/live-discover-and-save")

    moved = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1?se=zzz",
                          location="Baltimore, MD")
    fake_requests(monkeypatch, [[moved], []])
    prompts = fake_ai(monkeypatch)

    body = uploaded.post("/jobs/live-discover-and-save").json()

    assert prompts == []
    assert body["skipped_jobs"][0]["reason"].startswith("Job already discovered")
    assert len(database.get_discovered_jobs_from_db()) == 1


def test_preference_labels_follow_the_current_profile(uploaded, monkeypatch):
    fake_requests(monkeypatch, [[adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/1")], []])
    fake_ai(monkeypatch)
    uploaded.post("/jobs/live-discover-and-save")

    put(uploaded, "preferences", {**PREFS, "work_arrangements": ["Onsite"]})

    listed = uploaded.get("/discovered-jobs").json()["jobs"][0]
    assert listed["preference_fit"]["work_arrangement"]["status"] == CONFLICT


def test_older_jobs_without_search_details_still_work(uploaded):
    database.save_discovered_job_to_db(
        title="Old Intern", company="Old Co", description="Python", location="Remote",
    )

    listed = uploaded.get("/discovered-jobs").json()["jobs"][0]

    assert listed["search_details"] == {}
    assert listed["preference_fit"]["location"]["status"] in (MATCH, UNKNOWN)


def test_remote_with_other_arrangements_and_no_place_is_not_narrowed():
    plan = search_plan_for({"preferred_job_titles": ["Data Analyst"], "work_arrangements": ["Remote", "Hybrid"]})

    assert plan["searches"] == [{"keyword": "Data Analyst", "where": None}]


def test_live_preview_uses_the_first_planned_search_and_no_ai(uploaded, monkeypatch):
    calls = fake_requests(monkeypatch, [[adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/9")]])
    prompts = fake_ai(monkeypatch)

    body = uploaded.get("/jobs/live-preview").json()

    assert len(calls) == 1 and prompts == []
    assert calls[0]["what"] == "Backend Engineer intern" and calls[0]["where"] == "Baltimore, MD"
    assert body["search"] == {"keyword": "Backend Engineer intern", "where": "Baltimore, MD"}
    assert body["jobs"][0]["preference_fit"]["location"]["status"] == MATCH


def test_live_preview_without_a_profile_uses_the_default_search(client, monkeypatch):
    calls = fake_requests(monkeypatch, [[]])

    client.get("/jobs/live-preview")

    assert calls[0]["what"] == DEFAULT_SEARCH_KEYWORDS[0] and "where" not in calls[0]


def test_only_a_single_clear_arrangement_skips_the_analysis():
    # Hybrid with on-site days is still not certain enough to skip:
    # it is analyzed and labelled as a conflict instead.
    hybrid_onsite = job(description="Hybrid: 3 days on-site each week.")
    wants_remote = {"work_arrangements": ["Remote"]}

    assert clear_conflict(hybrid_onsite, wants_remote) is None
    assert preference_fit(hybrid_onsite, wants_remote)["work_arrangement"]["status"] == CONFLICT


def test_the_same_link_with_other_tracking_is_one_job(monkeypatch):
    a = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/7?se=a", location="Baltimore, Maryland")
    b = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/7?se=b", location="Baltimore, MD")
    fake_requests(monkeypatch, [[a], [b]])

    jobs = job_discovery_service.search_multiple_internship_categories(
        results_per_category=1, plan=search_plan_for(PREFS),
    )

    assert len(jobs) == 1


# ---------------- posting facts (display + filters, never guessed) ----------------

from services.job_discovery_service import stated_salary
from services.job_preferences import posting_facts


def test_posting_facts_only_report_what_the_posting_says():
    facts = posting_facts({
        "title": "Data Engineering Intern",
        "description": "Hybrid role in Baltimore.",
        "source": "Adzuna",
        "search_details": {"contract_time": "full_time", "created": "2026-12-01T10:00:00Z",
                           "salary_min": 50000.0, "salary_max": 60000.0},
    })

    assert facts == {
        "work_arrangements": ["Hybrid"],
        "employment_type": "Internship",
        "posted_at": "2026-12-01T10:00:00Z",
        "salary": {"min": 50000.0, "max": 60000.0, "currency": None},  # Phase 4C: not stated (was "USD")
        "description_is_partial": True,
    }


def test_posting_facts_unknown_stays_unknown():
    facts = posting_facts({"title": "Platform Engineer", "description": "Build things.", "source": "Sample Jobs"})

    assert facts == {
        "work_arrangements": [],
        "employment_type": None,
        "posted_at": None,
        "salary": None,
        "description_is_partial": False,
    }
    assert posting_facts({"title": "Engineer", "search_details": {"contract_type": "permanent"}})["employment_type"] == "Full-time"
    assert posting_facts({"title": "Engineer", "search_details": {"contract_time": "part_time"}})["employment_type"] == "Part-time"
    assert posting_facts({"title": "x", "search_details": {"created": "last week"}})["posted_at"] is None


def test_only_employer_stated_salaries_are_kept():
    assert stated_salary({"salary_min": 50000, "salary_max": 60000, "salary_is_predicted": "0"}) == {
        "salary_min": 50000.0, "salary_max": 60000.0,
    }
    assert stated_salary({"salary_min": 50000, "salary_max": 60000, "salary_is_predicted": "1"}) == {}
    assert stated_salary({"salary_min": 50000}) == {}, "missing flag = treated as an estimate"
    assert stated_salary({"salary_is_predicted": 0, "salary_min": "n/a"}) == {}
    assert stated_salary({"salary_is_predicted": 0, "salary_min": 0, "salary_max": 70000}) == {
        "salary_min": None, "salary_max": 70000.0,
    }


def test_adzuna_posting_date_and_stated_salary_are_kept(monkeypatch):
    result = {**adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/9"),
              "created": "2026-12-10T08:00:00Z", "salary_min": 40000, "salary_max": 45000,
              "salary_is_predicted": "0"}
    fake_requests(monkeypatch, [[result]])

    [job] = job_discovery_service.search_internships(keyword="backend intern", results_per_page=1)

    assert job["search_details"]["created"] == "2026-12-10T08:00:00Z"
    assert job["search_details"]["salary_min"] == 40000.0
    assert job["search_details"]["salary_max"] == 45000.0


def test_api_returns_posting_facts_for_saved_preview_and_skipped_jobs(uploaded, monkeypatch):
    onsite = adzuna_result("Backend Engineer Intern", "https://www.adzuna.com/land/ad/2",
                           location="Towson, Maryland", description="Strictly on-site position.")
    fake_requests(monkeypatch, [[onsite], [], [onsite], [], [onsite]])
    prompts = fake_ai(monkeypatch)

    first = uploaded.post("/jobs/live-discover-and-save").json()
    [saved_now] = first["saved_jobs"]
    assert saved_now["posting_facts"]["work_arrangements"] == ["Onsite"]
    assert saved_now["preference_fit"]["work_arrangement"]["status"] == "conflict"
    # Found again: listed as already saved, with the same facts.
    body = uploaded.post("/jobs/live-discover-and-save").json()
    [skipped] = body["skipped_jobs"]
    assert skipped["posting_facts"]["work_arrangements"] == ["Onsite"]
    assert skipped["posting_facts"]["employment_type"] == "Internship"
    assert skipped["preference_fit"]["work_arrangement"]["status"] == "conflict"
    assert prompts == []

    preview = uploaded.get("/jobs/live-preview").json()
    assert preview["jobs"][0]["posting_facts"]["description_is_partial"] is True

    database.save_discovered_job_to_db("Data Intern", "Example Co", "Remote role.", source="Sample Jobs")
    saved = {job["title"]: job for job in uploaded.get("/discovered-jobs").json()["jobs"]}
    assert saved["Data Intern"]["posting_facts"]["work_arrangements"] == ["Remote"]
    assert saved["Data Intern"]["posting_facts"]["salary"] is None
