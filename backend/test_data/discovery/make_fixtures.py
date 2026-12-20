"""
Phase 4A: frozen synthetic provider fixtures (written once, before the
discovery refactor). Run from backend/:

    JOB_AGENT_TESTING=1 venv/bin/python -m test_data.discovery.make_fixtures

Everything here is invented: example.* domains, made-up companies, no
real posting, person or key. The shapes follow the fields the current
Adzuna code reads (services/job_discovery_service.py), plus "id" and
"location.area", which a provider result also carries.

Each scenario is a list of scripted HTTP answers, used in order, one per
request: {"status": 200, "json": {...}} or {"status": 401}, {"raise":
"timeout"}, {"status": 200, "body": "not json"} ...
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "adzuna_fixtures.json"

PYTHON_TEXT = ("Build Python services, write tests and review code with the backend group. "
               "Use SQL and Git every day. Hybrid role in Baltimore.")
DATA_TEXT = ("Analyze data with SQL and Python, build dashboards in Tableau and present findings "
             "to the product team every week.")
SUPPORT_TEXT = ("Help desk support for 900 staff: reset passwords in Active Directory, image laptops "
                "and document fixes in the ticket system. On-site position.")


def result(n, title, company, location, description, url, **extra):
    item = {
        "id": str(4000000000 + n),
        "title": title,
        "company": {"display_name": company},
        "location": {"display_name": location, "area": ["US", "Maryland"]},
        "description": description,
        "redirect_url": url,
        "category": {"label": "IT Jobs", "tag": "it-jobs"},
        "created": "2026-12-0%dT08:00:00Z" % (1 + n % 9),
    }
    item.update(extra)
    return item


def ok(*results):
    return {"status": 200, "json": {"count": len(results), "results": list(results)}}


def scenarios():
    a = result(1, "Backend Engineer Intern", "Example Health", "Baltimore, Maryland", PYTHON_TEXT,
               "https://www.adzuna.example/land/ad/1?se=a&v=1", contract_time="full_time",
               salary_min=40000, salary_max=45000, salary_is_predicted="0")
    a_other_tracking = {**a, "redirect_url": "https://www.adzuna.example/land/ad/1?se=b&v=2"}
    b = result(2, "Data Analyst Intern", "Example Retail", "Towson, Maryland", DATA_TEXT,
               "https://www.adzuna.example/land/ad/2", contract_type="permanent",
               salary_min=52000, salary_max=61000, salary_is_predicted="1")
    b_same_job_new_link = {**b, "redirect_url": "https://www.adzuna.example/land/ad/2b"}
    c = result(3, "IT Support Technician", "Example Clinic", "Remote", SUPPORT_TEXT,
               "https://www.adzuna.example/land/ad/3", contract_time="part_time")
    d = result(4, "Software Engineering Intern", "Example Labs", "Columbia, Maryland", PYTHON_TEXT,
               "https://www.adzuna.example/land/ad/4")

    missing = [
        {"id": "4000000101", "title": "Platform Intern", "redirect_url": "https://www.adzuna.example/land/ad/101",
         "description": PYTHON_TEXT},                                     # no company, location, created
        {"id": "4000000102", "company": {"display_name": "Example Co"},
         "redirect_url": "https://www.adzuna.example/land/ad/102", "description": DATA_TEXT},  # no title key
        {"id": "4000000103", "title": "QA Intern", "company": {}, "location": {},
         "redirect_url": "https://www.adzuna.example/land/ad/103"},          # empty objects, no description
        {"id": "4000000104", "title": "Data Intern", "company": {"display_name": "Example Data"},
         "location": {"display_name": "Remote"}, "description": DATA_TEXT},  # no link
        result(105, "Analyst Intern", "Example Bank", "Remote", DATA_TEXT,
               "https://www.adzuna.example/land/ad/105", salary_min=50000, salary_is_predicted="0"),  # min only
    ]
    nulls = [
        {"id": "4000000201", "title": None, "company": {"display_name": "Example Null"},
         "location": {"display_name": "Remote"}, "description": PYTHON_TEXT,
         "redirect_url": "https://www.adzuna.example/land/ad/201"},
        {"id": "4000000202", "title": "Null Company Intern", "company": None, "location": None,
         "description": None, "redirect_url": None, "category": None},
    ]
    invalid = [
        result(301, "Bad Date Intern", "Example A", "Remote", PYTHON_TEXT,
               "https://www.adzuna.example/land/ad/301", created="not-a-date"),
        result(302, "Bad Salary Intern", "Example B", "Remote", PYTHON_TEXT,
               "https://www.adzuna.example/land/ad/302", salary_min="abc", salary_max=-5,
               salary_is_predicted="0"),
        result(303, "Script Link Intern", "Example C", "Remote", PYTHON_TEXT, "javascript:alert(1)"),
        result(304, "FTP Link Intern", "Example D", "Remote", PYTHON_TEXT, "ftp://files.example/job"),
        result(305, "Credential Link Intern", "Example E", "Remote", PYTHON_TEXT,
               "https://user:secret@jobs.example/ad/305"),
        result(306, "Markup Intern", "Example F", "Remote",
               "<b>Python</b> &amp; SQL\u0000 work\u0007 with <script>alert(1)</script> tests and Git reviews "
               "for the backend group in Baltimore every week.",
               "https://www.adzuna.example/land/ad/306"),
        result(307, "T" * 600, "Example G", "Remote", PYTHON_TEXT, "https://www.adzuna.example/land/ad/307"),
        result(308, "Relative Link Intern", "Example H", "Remote", PYTHON_TEXT, "/land/ad/308"),
    ]
    duplicate_ids = [
        result(401, "Duplicate Id Intern", "Example Twin", "Remote", PYTHON_TEXT,
               "https://www.adzuna.example/land/ad/401"),
        {**result(401, "Duplicate Id Intern (relisted)", "Example Twin", "Remote", PYTHON_TEXT,
                  "https://www.adzuna.example/land/ad/401-relisted")},
    ]

    return {
        "normal_four_searches": [ok(a, b), ok(a_other_tracking, c), ok(b_same_job_new_link, d), ok()],
        "normal_one_search": [ok(a, b, c, d)],
        "empty": [ok(), ok(), ok(), ok()],
        "missing_fields": [ok(*missing), ok(), ok(), ok()],
        "null_fields": [ok(*nulls), ok(), ok(), ok()],
        "invalid_values": [ok(*invalid), ok(), ok(), ok()],
        "duplicate_ids": [ok(*duplicate_ids), ok(), ok(), ok()],
        "no_results_key": [{"status": 200, "json": {"count": 0}}, ok(), ok(), ok()],
        "results_not_list": [{"status": 200, "json": {"results": "unexpected"}}, ok(), ok(), ok()],
        "non_dict_items": [{"status": 200, "json": {"results": [1, None, "x", a]}}, ok(), ok(), ok()],
        "json_not_object": [{"status": 200, "json": [a]}, ok(), ok(), ok()],
        "invalid_json": [{"status": 200, "body": "<html>gateway</html>"}, ok(), ok(), ok()],
        "http_401": [{"status": 401}],
        "http_403": [{"status": 403}],
        "http_429": [{"status": 429}],
        "http_500": [{"status": 500}],
        "http_503": [{"status": 503}],
        "timeout": [{"raise": "timeout"}],
        "connection_error": [{"raise": "connection"}],
        "second_search_fails": [ok(a, b), {"status": 429}, ok(c), ok(d)],
        "third_search_times_out": [ok(a), ok(c), {"raise": "timeout"}, ok(d)],
    }


def main():
    data = {
        "about": ("Synthetic Adzuna-shaped answers (Phase 4A, frozen before the refactor). "
                  "Invented companies and example.* links only."),
        "scenarios": scenarios(),
    }
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {OUT.name}: {len(data['scenarios'])} scenarios")


if __name__ == "__main__":
    main()
