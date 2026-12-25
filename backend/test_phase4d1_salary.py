"""
Phase 4D.1: the salary reader (rules 4d1.1, services/pay_reader.py).

Pay for this opening, supplementary compensation kept apart, and amounts
that are not this job's pay; the stated formats; nothing invented (no USD
from "$", no period from the size of an amount, nothing converted).
These sentences are written for these tests; none is an evaluation case.
"""

import json
import os
from pathlib import Path

import pytest

from services import job_requirements, pay_reader, salary
from services.job_understanding import RULES_VERSION, posting_text, understand_posting


def read(text, title="Operations Assistant", location=None, details=None):
    return understand_posting(title, text, details or {}, location=location)


def pay(text, title="Operations Assistant", **kw):
    return [(i["kind"], i["min"], i["max"], i["currency"], i["period"]) for i in read(text, title, **kw)["compensation"]]


def extra(text, title="Operations Assistant"):
    return [(i["kind"], i["min"], i["max"], i["currency"], i["period"])
            for i in read(text, title)["supplementary_compensation"]]


def not_pay(text, title="Operations Assistant"):
    return [i["reason"] for i in read(text, title)["compensation_not_pay"]]


def test_the_rules_version_is_recorded():
    # 4d1.1 was frozen for the held-out run; 4d1.2 is one ownership fix after it.
    # Phase 4D.2 (changed assertion): was RULES_VERSION == "4d1.2" == pay_reader.RULES_VERSION. The
    # posting reader is now 4d2.1 (experience attribution); the pay reader is unchanged and stays 4d1.2.
    assert pay_reader.RULES_VERSION == "4d1.2"
    # Phase 4D.2.1 (changed assertion): was "4d2.1"; the posting reader is 4d21.1 (alternative qualifications);
    # the pay reader is still unchanged (4d1.2).
    # Phase 4D.2.2 (changed assertion): was "4d21.1"; the posting reader is 4d21.2 (qualification
    # generalisation); the pay reader is still unchanged (4d1.2) and pay is read exactly as before.
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    assert RULES_VERSION == "4d21.5"
    # Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
    # Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
    # Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
    assert read("Pay is $20 per hour.")["rules_version"] == "4d21.5"


@pytest.mark.parametrize("text, title, kept", [
    ("Senior engineers on this team earn $150,000 a year. This role pays $34 per hour.",
     "Junior Software Developer", [("salary", 34, 34, None, "hour")]),
    ("Senior analysts with our staff earn $95,000 a year.", "Data Analyst", []),
    ("Managers at our other stores earn $60,000 a year.", "Store Associate", []),
    # The generic word is still the one paid when it is the subject.
    ("Everyone on our team earns $20 per hour.", "Barista", [("salary", 20, 20, None, "hour")]),
    ("Members of the team earn $22 per hour.", "Warehouse Associate", [("salary", 22, 22, None, "hour")]),
    ("Interns on the design team earn $25 per hour.", "Design Intern", [("salary", 25, 25, None, "hour")]),
])
def test_a_team_named_after_another_role_keeps_that_roles_pay_apart(text, title, kept):
    # Rules 4d1.2 (after the held-out run): "on this team" no longer hides whose pay it is.
    assert pay(text, title) == kept


# ---------------------------------------------------------------- formats (section 4 of the brief)

@pytest.mark.parametrize("text, expected", [
    ("The job pays 22 USD per hour.", ("salary", 22, 22, "USD", "hour")),
    ("Wage: 24 USD.", ("salary", 24, 24, "USD", None)),
    ("Salary: INR 25,000.", ("salary", 25000, 25000, "INR", None)),
    ("Salary: AUD 65,000.", ("salary", 65000, 65000, "AUD", None)),
    ("Salary: ₹40,000.", ("salary", 40000, 40000, "INR", None)),
    ("Pay rate: A$30.", ("salary", 30, 30, "AUD", None)),
    ("The rate is 19 to 23 dollars.", ("salary", 19, 23, None, None)),
    ("You earn between 15 and 18 dollars.", ("salary", 15, 18, None, None)),
    ("Participants get a €2,000 one-time payment.", ("one_time", 2000, 2000, "EUR", "total")),
    ("Participants get a $5,000 lump sum.", ("one_time", 5000, 5000, None, "total")),
])
def test_the_stated_formats_are_read(text, expected):
    assert pay(text) == [expected]


@pytest.mark.parametrize("text, expected", [
    ("Salary: 52,000 EUR per year.", ("salary", 52000, 52000, "EUR", "year")),       # code after
    ("Salary: 2,000 € per month.", ("salary", 2000, 2000, "EUR", "month")),          # sign after
    ("Salary: USD $50,000 per year.", ("salary", 50000, 50000, "USD", "year")),      # code and sign
    ("Pay: $25/hour CAD.", ("salary", 25, 25, "CAD", "hour")),                       # code after the period
    ("Pay: 17 to 19 US dollars an hour.", ("salary", 17, 19, "USD", "hour")),        # currency words
    ("Pay: NZ$24.50 an hour.", ("salary", 24.5, 24.5, "NZD", "hour")),               # decimals
    ("CTC: ₹6,00,000 per annum.", ("salary", 600000, 600000, "INR", "year")),        # Indian grouping
    ("CTC of INR 9 lakh per annum.", ("salary", 900000, 900000, "INR", "year")),     # lakh
    ("Salary: €30k–€35k p.a.", ("salary", 30000, 35000, "EUR", "year")),             # k, p.a.
    ("Compensation: $25.00/hr - $30.00/hr.", ("salary", 25, 30, None, "hour")),      # unit on both ends
    ("Pay: $18–20/hr.", ("salary", 18, 20, None, "hour")),
    ("Salary up to $140,000 per year.", ("salary", None, 140000, None, "year")),     # no minimum invented
    ("Earn at least $17 per hour.", ("salary", 17, None, None, "hour")),             # no maximum invented
    ("Pay: $22+/hr.", ("salary", 22, None, None, "hour")),
    ("Day rate: $240.", ("salary", 240, 240, None, "day")),
    ("Weekly pay of $720.", ("salary", 720, 720, None, "week")),
    ("Monthly stipend: INR 35,000.", ("stipend", 35000, 35000, "INR", "month")),
    ("Interns get a $6,000 stipend for the 10-week program.", ("stipend", 6000, 6000, None, "total")),
])
def test_currencies_ranges_and_periods_as_written(text, expected):
    assert pay(text, title="Operations Intern") == [expected]


@pytest.mark.parametrize("text", [
    "Salary: $85,000.",                 # "$" alone: no currency, and a large amount is not "per year"
    "Pay: Rs. 30,000.",                 # rupees of several countries
    "Monthly salary of ¥280,000.",      # yen or yuan
    "Pay: 16 dollars an hour.",         # "dollars" alone
])
def test_no_currency_is_invented(text):
    assert [item[3] for item in pay(text)] == [None]


@pytest.mark.parametrize("text", [
    "Salary: $85,000.", "Pay: $1,600 bi-weekly.", "Paid semi-monthly: $2,000.", "Pay: $1,600 every two weeks.",
    "This summer role includes an $8,000 stipend.",
])
def test_no_period_is_invented(text):
    assert [item[4] for item in pay(text)] == [None]


def test_an_ambiguous_thousands_point_is_not_guessed():
    assert pay("Salary: 60.000 € per year.") == []


# ---------------------------------------------------------------- the four Phase 4D false claims

@pytest.mark.parametrize("text, title, kept", [
    ("This is a commission-only sales internship; top performers earn up to $2,000 a month in commission.",
     "Sales Intern", [("commission", None, 2000, None, "month")]),
    ("Our senior engineers earn $150,000 a year; this internship is a chance to learn from them.",
     "Data Analyst Intern", []),
    ("Full-time analysts here start at $85,000 a year after graduation.", "Data Analyst Intern", []),
    ("Tuition reimbursement up to $5,250 per year.", "Data Analyst Intern",
     [("education_assistance", None, 5250, None, "year")]),
])
def test_the_four_false_claims_are_never_the_jobs_pay(text, title, kept):
    reading = read(text, title)
    assert not [i for i in reading["compensation"] if i["kind"] in pay_reader.PAY_KINDS]
    assert extra(text, title) == kept
    requirements = job_requirements.extract_requirements(title, text)
    assert requirements["salary"] is None


def test_commission_only_is_identified_without_a_base_salary():
    reading = read("This is a 100% commission role; there is no base pay.", "Sales Representative")
    assert [i["kind"] for i in reading["compensation"]] == ["commission_only"]
    job = {"id": 1, "title": "Sales Representative", "description": "Straight commission: ₱500 per closed account."}
    assert salary.commission_only(job)
    assert [(s["kind"], s["max"], s["currency"]) for s in salary.statements(job)] == [("commission", 500, "PHP")]
    assert not salary.commission_only({"id": 2, "title": "Sales Representative",
                                       "description": "Commission-based position: earn 10% of each sale."})


# ---------------------------------------------------------------- supplementary compensation, kept apart

@pytest.mark.parametrize("text, expected", [
    ("Pay is $21/hr, plus a $1,500 sign-on bonus.", ("signing_bonus", 1500, 1500, None, None)),
    ("A hiring bonus of $2,000 is offered.", ("signing_bonus", 2000, 2000, None, None)),
    ("Employees earn a year-end bonus of $800.", ("bonus", 800, 800, None, None)),
    ("Quarterly performance bonus of up to $900.", ("incentive", None, 900, None, None)),
    ("Commission averages $1,200 a month.", ("commission", 1200, 1200, None, "month")),
    ("OTE $90,000.", ("on_target", 90000, 90000, None, None)),
    ("We repay up to $6,000 of student loans.", ("education_assistance", None, 6000, None, None)),
    ("Relocation package of $4,000.", ("relocation", 4000, 4000, None, None)),
    ("A $60 monthly phone stipend.", ("allowance", 60, 60, None, "month")),
    ("Benefits: health insurance and a $2,000 learning budget.", ("allowance", 2000, 2000, None, None)),
    ("Wage $16/hr plus $2/hr shift differential.", ("premium", 2, 2, None, "hour")),
])
def test_supplementary_compensation_is_kept_and_never_pay(text, expected):
    assert expected in extra(text)
    assert all(item[0] in ("salary", "stipend", "one_time") for item in pay(text) if item[1] == expected[1])
    assert not any(item[1:3] == expected[1:3] for item in pay(text))


# ---------------------------------------------------------------- not this job's pay

@pytest.mark.parametrize("text, title, reason", [
    ("Our data scientists make $160,000 a year.", "Data Analyst Intern", "other_role"),
    ("Branch managers earn up to $95,000.", "Bank Teller", "other_role"),
    ("We are hiring a Junior Designer and a Senior Designer. The senior role pays $110,000.", "Junior Designer",
     "other_role"),
    ("Interns who accept a return offer start at $100,000.", "Data Analyst Intern", "future_pay"),
    ("The position offers $28/hr, rising to $31/hr after six months.", "Technician", "future_pay"),
    ("The average salary for this field is $75,000.", "Data Analyst", "comparison"),
    ("Servers make about $12 per hour in tips.", "Server", "tips"),
])
def test_amounts_that_are_not_this_jobs_pay_are_left_out_with_the_reason(text, title, reason):
    assert reason in not_pay(text, title)
    assert not [i for i in read(text, title)["compensation"] if i["kind"] in pay_reader.PAY_KINDS
                and i["max"] in (160000, 95000, 110000, 100000, 31, 75000, 12)]


@pytest.mark.parametrize("text", [
    "We raised $30M last year.", "You will own a $400,000 marketing budget.", "Reps carry a $1M annual quota.",
    "Clients are billed $200 per hour.", "Health coverage valued at $8,000 per year.",
    "Our foundation awards $5,000 scholarships to local students.", "We match 401(k) contributions up to 6%.",
])
def test_unrelated_money_is_neither_pay_nor_listed(text):
    reading = read(text)
    assert [i for i in reading["compensation"] if i["kind"] in pay_reader.PAY_KINDS] == []
    assert reading["supplementary_compensation"] == []
    assert reading["compensation_not_pay"] == []


def test_the_holder_of_this_job_is_recognised():
    assert pay("Apprentices earn $21 per hour in year one.", title="IT Apprenticeship Program") == [
        ("salary", 21, 21, None, "hour")]
    assert pay("Openings: QA Tester ($20/hr) and QA Lead ($35/hr).", title="Game QA Tester") == [
        ("salary", 20, 20, None, "hour")]
    assert pay("Former nurses moving into coding earn $55,000.", title="Medical Coder") == [
        ("salary", 55000, 55000, None, None)]


# ---------------------------------------------------------------- evidence, sources and the older fields

def test_every_amount_quotes_the_posting_exactly():
    text = ("Pay is €16 per hour plus a €50 monthly transport allowance. Our directors earn €120,000. "
            "A one-time payment of €500 follows the trial period.")
    reading = read(text)
    plain = posting_text(text)["text"]
    for item in reading["compensation"] + reading["supplementary_compensation"] + reading["compensation_not_pay"]:
        evidence = item["evidence"]
        assert plain[evidence["start"]:evidence["end"]] == evidence["quote"]
    for item in reading["compensation"] + reading["supplementary_compensation"]:
        start, end = item["span"]
        assert "€" in plain[start:end]


def test_sources_are_compared_on_the_jobs_own_pay_only():
    first = {"id": 1, "title": "Nurse", "description": "A $5,000 sign-on bonus is offered. Pay is $50 per hour."}
    second = {"id": 2, "title": "Nurse", "description": "Pay is $50 per hour."}
    by_source = {1: salary.statements(first), 2: salary.statements(second)}
    assert [s["kind"] for s in by_source[1]] == ["salary", "signing_bonus"]
    assert salary.conflict(by_source) is None
    third = {"id": 3, "title": "Nurse", "description": "Pay is $54 per hour."}
    assert salary.conflict({1: by_source[1], 3: salary.statements(third)}) == salary.AMOUNTS_DIFFER


def test_the_older_pay_fact_shows_only_the_jobs_own_pay():
    facts = job_requirements.extract_requirements(
        "Operations Intern", "Interns receive €1,200 per month. Our managers earn €6,000 per month.")
    assert facts["salary"]["min"] == 1200 and facts["salary"]["currency"] == "EUR"
    assert facts["salary"]["period"] == "month"
    assert facts["supplementary_compensation"] == []
    assert [i["reason"] for i in facts["compensation_not_pay"]] == ["other_role"]


def test_the_job_boards_amounts_are_used_only_when_the_text_states_no_pay():
    details = {"salary_min": 40000, "salary_max": 50000}
    assert pay("Great team.", details=details) == [("salary", 40000, 50000, None, None)]
    assert pay("A $1,000 signing bonus.", details=details) == [("salary", 40000, 50000, None, None)]
    assert pay("Pay is $20 per hour.", details=details) == [("salary", 20, 20, None, "hour")]


# ---------------------------------------------------------------------------
# The frontend fixture: the details response for the review examples
# ---------------------------------------------------------------------------

PAY_FIXTURE_PATH = Path(__file__).resolve().parent.parent / "frontend" / "src" / "testing" / "fixtures" / "phase4d1_pay.json"

# (key, title, description): synthetic postings, one per behaviour shown.
PAY_EXAMPLES = [
    ("commission", "Retail Sales Associate",
     "Join our store team.\nBase pay is $18 per hour, plus commission of up to $2,000 a month.\nPart-time, weekends."),
    ("other_role", "Junior Software Developer",
     "Build internal tools with Python.\nSenior engineers on this team earn $150,000 a year.\nThis role pays $34 per hour."),
    ("future_pay", "Data Analyst Intern",
     "Summer internship in Baltimore.\nInterns earn $25 per hour.\nFull-time analysts earn $85,000 after graduation."),
    ("tuition", "Customer Support Specialist",
     "Help our customers by phone and chat.\nPay: $20 per hour.\nTuition reimbursement of up to $5,250 a year."),
    ("formats", "Operations Assistant",
     "Pay: 22 USD per hour.\nA €2,000 one-time payment when you start.\nTravel allowance: AUD 65 per day."),
    ("indian", "Research Trainee",
     "Six-month traineeship in Pune.\nStipend: INR 25,000 per month."),
    ("dollars_range", "Warehouse Associate",
     "Between 15 and 18 dollars an hour, depending on shift."),
    ("commission_only", "Outside Sales Representative",
     "Sell our software to local businesses.\nThis is a commission-only role.\nYou keep 20% of every sale."),
    ("unknown_currency", "Barista",
     "Pay: $16 per hour plus tips."),
    ("unknown_period", "Contract Translator",
     "Compensation: USD 4,000 for the whole project."),
]


def test_the_frontend_pay_fixture_is_this_backends_real_response(client):
    from datetime import datetime, timezone

    from database import database
    from services import clock

    clock_now = datetime(2026, 12, 21, 17, 0, tzinfo=timezone.utc)
    built = {"note": "Generated by backend/test_phase4d1_salary.py (UPDATE_FIXTURES=1 to regenerate). Synthetic postings.",
             "rules_version": RULES_VERSION, "examples": {}}
    original = clock.utc_now
    clock.utc_now = lambda: clock_now
    try:
        for index, (key, title, description) in enumerate(PAY_EXAMPLES):
            job_id = database.save_discovered_job_to_db(
                title=title, company="Example Employer", description=description, location="Remote",
                job_url=f"https://jobs.example.com/pay-{index}", source="Synthetic",
                search_details={"created": "2026-12-10T09:00:00Z"})
            job = client.get(f"/discovered-jobs/{job_id}").json()["job"]
            built["examples"][key] = {"title": title, "description": description,
                                      "requirements": job.get("requirements"), "salary": job.get("salary")}
    finally:
        clock.utc_now = original
    built = json.loads(json.dumps(built))
    if os.environ.get("UPDATE_FIXTURES") == "1":
        PAY_FIXTURE_PATH.write_text(json.dumps(built, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    saved = json.loads(PAY_FIXTURE_PATH.read_text(encoding="utf-8"))
    assert built == saved, "Output changed: regenerate the frontend fixture with UPDATE_FIXTURES=1"
    assert "@" not in json.dumps(built)
