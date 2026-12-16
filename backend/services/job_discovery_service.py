import logging
import os

import requests
from dotenv import load_dotenv

from errors import ServiceNotConfiguredError
from services.job_preferences import (
    DEFAULT_SEARCH_KEYWORDS,
    MAX_SEARCHES,
    search_keywords_for,
)


load_dotenv()

logger = logging.getLogger("ai_job_agent")


ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY")

ADZUNA_BASE_URL = (
    "https://api.adzuna.com/v1/api/jobs/us/search"
)


def get_sample_internships():
    jobs = [
        {
            "title": "Software Engineering Intern",
            "company": "Future Tech",
            "description": (
                "Looking for a computer science student with "
                "Python, Git, REST API, Docker, and SQL experience."
            ),
            "location": "Remote",
            "job_url": (
                "https://example.com/jobs/"
                "software-engineering-intern"
            ),
            "source": "Sample Jobs",
        },
        {
            "title": "Machine Learning Intern",
            "company": "AI Labs",
            "description": (
                "Seeking an intern with Python, machine learning, "
                "NumPy, Pandas, Scikit-learn, and Git experience."
            ),
            "location": "New York, NY",
            "job_url": "https://example.com/jobs/ml-intern",
            "source": "Sample Jobs",
        },
        {
            "title": "Frontend Developer Intern",
            "company": "Web Systems",
            "description": (
                "Looking for React, JavaScript, CSS, HTML, "
                "and frontend development experience."
            ),
            "location": "Remote",
            "job_url": "https://example.com/jobs/frontend-intern",
            "source": "Sample Jobs",
        },
    ]

    return jobs


def search_internships(
    keyword="software engineering intern",
    results_per_page=10,
    where=None,
    extra_params=None,
):
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        # The variable names go to the server log only.
        logger.error(
            "ADZUNA_APP_ID / ADZUNA_APP_KEY are not set in backend/.env"
        )

        raise ServiceNotConfiguredError(
            "Live job search is not set up on the server yet.",
            code="job_search_not_configured",
        )

    url = f"{ADZUNA_BASE_URL}/1"

    params = {
        "app_id": ADZUNA_APP_ID,
        "app_key": ADZUNA_APP_KEY,
        "results_per_page": results_per_page,
        "what": keyword,
        "content-type": "application/json",
    }

    # Only filters listed in the Adzuna documentation (see
    # services/job_preferences.py).
    if where:
        params["where"] = where

    for name in ("full_time", "what_exclude"):
        if extra_params and name in extra_params:
            params[name] = extra_params[name]

    response = requests.get(
        url,
        params=params,
        timeout=20,
    )

    response.raise_for_status()

    data = response.json()

    discovered_jobs = []

    for job in data.get("results", []):
        company_data = job.get("company") or {}
        location_data = job.get("location") or {}
        category_data = job.get("category") or {}

        discovered_jobs.append({
            "title": job.get(
                "title",
                "Unknown Position",
            ),
            "company": company_data.get(
                "display_name",
                "Unknown Company",
            ),
            "description": job.get(
                "description",
                "",
            ),
            "location": location_data.get(
                "display_name",
                "",
            ),
            "job_url": job.get(
                "redirect_url",
                "",
            ),
            "source": "Adzuna",
            # How it was found and what Adzuna says about it - used to
            # tell confirmed preference matches from unknowns.
            "search_details": {
                "keyword": keyword,
                "where": where,
                "category": category_data.get("label"),
                "contract_time": job.get("contract_time"),
                "contract_type": job.get("contract_type"),
                # When the ad was posted (ISO time from Adzuna).
                "created": job.get("created"),
                # Only a salary the employer stated: Adzuna also returns
                # its own estimates (salary_is_predicted = 1), which are
                # not kept.
                **stated_salary(job),
            },
        })

    return discovered_jobs

def stated_salary(job):
    """{"salary_min", "salary_max"} from an Adzuna result, or {} when
    there is no salary or it is Adzuna's prediction."""
    if str(job.get("salary_is_predicted", "1")).strip() != "0":
        return {}

    def amount(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None

        return number if number > 0 else None

    low, high = amount(job.get("salary_min")), amount(job.get("salary_max"))

    if low is None and high is None:
        return {}

    return {"salary_min": low, "salary_max": high}


# Kept for callers of the older name.
MAX_SEARCH_KEYWORDS = MAX_SEARCHES


def normalized_job_url(url):
    """The job link without tracking parameters (?se=..., &v=...)."""
    return (url or "").split("?")[0].split("#")[0].rstrip("/").lower()


def job_identity(job):
    """Same title, company and location = the same job."""
    return tuple(
        " ".join(str(job.get(key) or "").lower().split())
        for key in ("title", "company", "location")
    )


def search_multiple_internship_categories(
    results_per_category=3,
    keywords=None,
    plan=None,
):
    """
    Run the searches of a plan (services/job_preferences.py), or one
    search per keyword. A job found by several searches, or listed
    twice with different tracking links, is returned once.
    """
    if plan is not None:
        searches = plan["searches"][:MAX_SEARCHES]
        extra_params = plan.get("params") or {}
    else:
        searches = [
            {"keyword": keyword, "where": None}
            for keyword in list(keywords or DEFAULT_SEARCH_KEYWORDS)[:MAX_SEARCHES]
        ]
        extra_params = {}

    all_jobs = []
    seen_urls = set()
    seen_jobs = set()

    for search in searches:
        jobs = search_internships(
            keyword=search["keyword"],
            results_per_page=results_per_category,
            where=search.get("where"),
            extra_params=extra_params,
        )

        for job in jobs:
            url = normalized_job_url(job.get("job_url"))

            if not url:
                continue

            if url in seen_urls or job_identity(job) in seen_jobs:
                continue

            seen_urls.add(url)
            seen_jobs.add(job_identity(job))

            job["search_keyword"] = search["keyword"]

            all_jobs.append(job)

    return all_jobs
