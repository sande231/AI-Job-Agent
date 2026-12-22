"""
Phase 4D: writes the salary evaluation cases (labels version 4d.1), dev and
held-out, from the hand-written lists below. Labels follow
ground_truth/phase4d_salary_label_guide.md and were written before the
reader was run on any case.

    venv/bin/python -m evaluation.make_salary_phase4d

Synthetic postings only: invented companies, example.com links.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
OUT = {"dev": HERE / "dataset" / "salary_phase4d_dev.json",
       "heldout": HERE / "dataset" / "salary_phase4d_heldout.json"}
VERSION = "4d.1"

BEFORE = ("You will help the analytics team clean data, build reports and present findings to the people who "
          "use them. You will work with SQL and Python and learn from experienced mentors.")
AFTER = "Apply with your resume and a short note about a project you enjoyed."

AREAS = (
    "single_amount", "range", "thousands_k", "cents", "usd_code", "cad", "eur", "gbp", "other_currency",
    "ambiguous_dollar", "hourly", "daily", "weekly", "monthly", "annual", "stipend", "stipend_total",
    "lump_sum", "bonus", "commission", "unrelated_numbers", "no_compensation", "unpaid", "competitive_pay",
    "missing_currency", "missing_period", "provider_fields", "provider_and_text", "two_statements",
    "other_job_salary", "benefit_amount", "conflict",
)


def s(origin, kind, low, high, currency, period):
    return {"origin": origin, "kind": kind, "min": low, "max": high, "currency": currency, "period": period}


def d(kind, low, high, currency, period):
    return s("description", kind, low, high, currency, period)


def p(low, high, currency, period):
    return s("provider", "salary", low, high, currency, period)


def case(case_id, areas, pay, labels, provider=None, title="Data Analyst Intern"):
    item = {"id": case_id, "areas": list(areas), "title": title, "location": "Remote",
            "description": f"{BEFORE} {pay} {AFTER}".replace("  ", " ").strip(), "labels": labels}
    if provider:
        item["provider"] = provider
    return item


def member(pay, provider=None):
    item = {"description": f"{BEFORE} {pay} {AFTER}".replace("  ", " ").strip()}
    if provider:
        item["provider"] = provider
    return item


def conflict(case_id, first, second, expected):
    return {"id": case_id, "areas": ["conflict"], "title": "Data Analyst Intern", "location": "Remote",
            "members": [first, second], "expected_conflict": expected}


DEV = [
    case("D01", ["single_amount", "usd_code", "hourly"], "The internship pays 22 USD per hour.",
         [d("salary", 22, 22, "USD", "hour")]),
    case("D02", ["range", "ambiguous_dollar", "hourly", "missing_currency"], "Pay: $20 - $25 per hour.",
         [d("salary", 20, 25, None, "hour")]),
    case("D03", ["range", "thousands_k", "annual", "ambiguous_dollar"], "Salary range: $50k-$60k annually.",
         [d("salary", 50000, 60000, None, "year")]),
    case("D04", ["cad", "hourly", "single_amount"], "Compensation is C$24/hr for this Toronto-based role.",
         [d("salary", 24, 24, "CAD", "hour")]),
    case("D05", ["eur", "monthly"], "Interns receive €1,200 per month.",
         [d("salary", 1200, 1200, "EUR", "month")]),
    case("D06", ["gbp", "annual"], "The salary is £21,000 a year.",
         [d("salary", 21000, 21000, "GBP", "year")]),
    case("D07", ["other_currency", "hourly"], "Pay is A$30 per hour.",
         [d("salary", 30, 30, "AUD", "hour")]),
    case("D08", ["other_currency", "stipend", "monthly"], "Stipend: INR 25,000 per month.",
         [d("stipend", 25000, 25000, "INR", "month")]),
    case("D09", ["ambiguous_dollar", "missing_period", "single_amount"], "The position pays $3,500.",
         [d("salary", 3500, 3500, None, None)]),
    case("D10", ["stipend", "stipend_total", "ambiguous_dollar"], "Interns receive a $4,000 stipend for the summer.",
         [d("stipend", 4000, 4000, None, "total")]),
    case("D11", ["daily", "ambiguous_dollar"], "We pay $150 per day for the duration of the project.",
         [d("salary", 150, 150, None, "day")]),
    case("D12", ["weekly", "ambiguous_dollar"], "Compensation: $800 weekly.",
         [d("salary", 800, 800, None, "week")]),
    case("D13", ["bonus", "hourly"], "Pay is $21/hr, plus a $1,000 signing bonus after the first month.",
         [d("salary", 21, 21, None, "hour")]),
    case("D14", ["commission", "no_compensation"],
         "This is a commission-only sales internship; top performers earn up to $2,000 a month in commission.", []),
    case("D15", ["unrelated_numbers", "no_compensation"],
         "Join a team of 40 engineers at a company with $5M in funding and 100+ clients. Requires 2 years of Python.",
         []),
    case("D16", ["unpaid", "no_compensation"], "This is an unpaid internship offered for academic credit.", []),
    case("D17", ["competitive_pay", "no_compensation"], "We offer competitive pay and a paid internship experience.",
         []),
    case("D18", ["other_job_salary", "no_compensation"],
         "Our senior engineers earn $150,000 a year; this internship is a chance to learn from them.", []),
    case("D19", ["provider_fields", "usd_code", "annual"], "",
         [p(45000, 55000, "USD", "year")],
         provider={"salary_min": 45000, "salary_max": 55000, "salary_currency": "USD", "salary_period": "year"}),
    case("D20", ["provider_fields", "ambiguous_dollar", "missing_period"], "",
         [p(18, 18, None, None)],
         provider={"salary_min": 18, "salary_max": 18, "salary_currency": "$"}),
    case("D21", ["provider_and_text", "hourly", "range"], "Pay: $20 to $24 an hour.",
         [p(20, 24, "USD", "hour"), d("salary", 20, 24, None, "hour")],
         provider={"salary_min": 20, "salary_max": 24, "salary_currency": "USD", "salary_period": "hour"}),
    case("D22", ["two_statements", "hourly"], "Pay is $25/hr in New York and $22/hr in Austin.",
         [d("salary", 25, 25, None, "hour"), d("salary", 22, 22, None, "hour")]),
    case("D23", ["cents", "hourly"], "Starting pay is $18.50 per hour.",
         [d("salary", 18.5, 18.5, None, "hour")]),
    case("D24", ["range", "hourly", "missing_currency"], "Hourly rate from 19 to 23 dollars.",
         [d("salary", 19, 23, None, "hour")]),
    case("D25", ["gbp", "annual"], "Remuneration: GBP 28,000 per annum.",
         [d("salary", 28000, 28000, "GBP", "year")]),
    case("D26", ["unrelated_numbers", "no_compensation"], "Work 20 hours per week; 401(k) match after 90 days.", []),
    case("D27", ["stipend", "monthly", "ambiguous_dollar"], "A monthly stipend of $1,500 is provided.",
         [d("stipend", 1500, 1500, None, "month")]),
    case("D28", ["lump_sum", "eur"], "Interns receive a one-time payment of €2,000.",
         [d("salary", 2000, 2000, "EUR", "total")]),
    case("D29", ["benefit_amount", "no_compensation"], "Relocation assistance of up to $3,000 is available.", []),
    case("D30", ["competitive_pay", "unrelated_numbers", "no_compensation"],
         "Pay is based on experience. A GPA of 3.0 or higher is preferred.", []),
    conflict("DC1", member("Pay is $25 per hour."),
             member("", {"salary_min": 52000, "salary_max": 52000, "salary_currency": "USD", "salary_period": "year"}),
             "periods_differ"),
    conflict("DC2", member("Pay is €30 per hour."), member("Pay is £30 per hour."), "currencies_differ"),
    conflict("DC3", member("Pay is $20/hr."), member("Pay is $22/hr."), "amounts_differ"),
    conflict("DC4", member("Pay is $20 per hour."), member("Pay is $20."), "terms_not_stated_by_every_source"),
    conflict("DC5", member("Pay is $20/hr."), member("We look forward to meeting you."), None),
]

HELDOUT = [
    case("H01", ["usd_code", "hourly", "single_amount"], "Hourly wage: 24 USD.",
         [d("salary", 24, 24, "USD", "hour")]),
    case("H02", ["range", "hourly", "ambiguous_dollar"], "Compensation ranges from $18 to $21 an hour.",
         [d("salary", 18, 21, None, "hour")]),
    case("H03", ["range", "annual", "ambiguous_dollar"], "Base salary of $72,000 - $80,000 per year.",
         [d("salary", 72000, 80000, None, "year")]),
    case("H04", ["cad", "monthly"], "Interns are paid CAD 3,000 monthly.",
         [d("salary", 3000, 3000, "CAD", "month")]),
    case("H05", ["eur", "hourly"], "The role pays EUR 15 hourly.",
         [d("salary", 15, 15, "EUR", "hour")]),
    case("H06", ["gbp", "weekly"], "The placement pays £450 per week.",
         [d("salary", 450, 450, "GBP", "week")]),
    case("H07", ["other_currency", "annual"], "Salary: AUD 65,000 annually.",
         [d("salary", 65000, 65000, "AUD", "year")]),
    case("H08", ["other_currency", "stipend", "monthly"], "Interns get a ₹40,000 per month stipend.",
         [d("stipend", 40000, 40000, "INR", "month")]),
    case("H09", ["thousands_k", "ambiguous_dollar", "annual"], "Expected pay: $45K/yr.",
         [d("salary", 45000, 45000, None, "year")]),
    case("H10", ["stipend", "stipend_total"], "Selected fellows receive a $6,000 stipend for the 10-week program.",
         [d("stipend", 6000, 6000, None, "total")]),
    case("H11", ["daily", "ambiguous_dollar"], "Day rate: $200 per day.",
         [d("salary", 200, 200, None, "day")]),
    case("H12", ["monthly", "ambiguous_dollar"], "The internship pays $2,400 a month.",
         [d("salary", 2400, 2400, None, "month")]),
    case("H13", ["commission", "hourly"], "Base pay of $17 per hour plus commission on every sale.",
         [d("salary", 17, 17, None, "hour")]),
    case("H14", ["bonus", "no_compensation"], "Eligible for a performance bonus of up to $500.", []),
    case("H15", ["unrelated_numbers", "no_compensation"],
         "Our 250-person company serves 3,000 customers in 12 countries. Apply by 2026-01-15 through the careers page.", []),
    case("H16", ["unpaid", "no_compensation"], "No compensation is provided; this is a volunteer position.", []),
    case("H17", ["competitive_pay", "no_compensation"], "Pay commensurate with experience.", []),
    case("H18", ["other_job_salary", "no_compensation"],
         "Full-time analysts here start at $85,000 a year after graduation.", []),
    case("H19", ["provider_fields", "gbp", "monthly"], "",
         [p(1800, 2000, "GBP", "month")],
         provider={"salary_min": 1800, "salary_max": 2000, "salary_currency": "GBP", "salary_period": "month"}),
    case("H20", ["provider_fields", "cad", "missing_period"], "",
         [p(22, 26, "CAD", None)],
         provider={"salary_min": 22, "salary_max": 26, "salary_currency": "CAD"}),
    case("H21", ["provider_and_text", "hourly", "range"], "Pay: $28-$30 per hour.",
         [p(30, 30, "USD", "hour"), d("salary", 28, 30, None, "hour")],
         provider={"salary_min": 30, "salary_max": 30, "salary_currency": "USD", "salary_period": "hour"}),
    case("H22", ["two_statements", "hourly"], "Undergraduate interns earn $20/hr; graduate interns earn $26/hr.",
         [d("salary", 20, 20, None, "hour"), d("salary", 26, 26, None, "hour")]),
    case("H23", ["cents", "eur", "hourly"], "The rate is €12.75 per hour.",
         [d("salary", 12.75, 12.75, "EUR", "hour")]),
    case("H24", ["range", "hourly", "missing_currency"], "You will earn between 15 and 18 dollars an hour.",
         [d("salary", 15, 18, None, "hour")]),
    case("H25", ["usd_code", "monthly"], "Interns are paid US$3,200 per month.",
         [d("salary", 3200, 3200, "USD", "month")]),
    case("H26", ["unrelated_numbers", "no_compensation"], "Requires a 3.2 GPA and 15-20 hours per week.", []),
    case("H27", ["stipend", "gbp", "monthly"], "A stipend of £2,500 per month is provided.",
         [d("stipend", 2500, 2500, "GBP", "month")]),
    case("H28", ["lump_sum", "ambiguous_dollar"], "You will receive a lump sum of $5,000 at the end of the internship.",
         [d("salary", 5000, 5000, None, "total")]),
    case("H29", ["benefit_amount", "no_compensation"], "Tuition reimbursement up to $5,250 per year.", []),
    case("H30", ["competitive_pay", "no_compensation"], "Paid internship. Salary to be discussed.", []),
    conflict("HC1", member("Pay is £2,000 per month."), member("Pay is £24,000 per year."), "periods_differ"),
    conflict("HC2", member("", {"salary_min": 25, "salary_max": 25, "salary_currency": "USD", "salary_period": "hour"}),
             member("Pay is C$25 per hour."), "currencies_differ"),
    conflict("HC3", member("Pay is €1,000 a month."), member("Pay is €1,100 a month."), "amounts_differ"),
    conflict("HC4", member("Pay is $22 an hour."),
             member("", {"salary_min": 22, "salary_max": 22, "salary_currency": "USD"}),
             "terms_not_stated_by_every_source"),
    conflict("HC5", member("Compensation: $22/hr."), member("You will be paid $22 per hour."), None),
]


def build():
    out = {}
    for name, cases in (("dev", DEV), ("heldout", HELDOUT)):
        ids = [c["id"] for c in cases]
        assert len(ids) == len(set(ids)), name
        covered = {area for c in cases for area in c["areas"]}
        missing = set(AREAS) - covered
        assert not missing, f"{name} does not cover {sorted(missing)}"
        out[name] = {"labels_version": VERSION, "set": name,
                     "guide": "ground_truth/phase4d_salary_label_guide.md", "areas": list(AREAS), "cases": cases}
    return out


def main():
    for name, data in build().items():
        OUT[name].write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{OUT[name].name}: {len(data['cases'])} cases")


if __name__ == "__main__":
    main()
