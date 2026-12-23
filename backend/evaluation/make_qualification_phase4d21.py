"""
Phase 4D.2.1: writes the qualification sets (labels 4d21.1,
ground_truth/phase4d21_qualification_policy.md). Run once, before any reader
or matching rule changes. The files it writes are committed and pinned.

    venv/bin/python -m evaluation.make_qualification_phase4d21

Synthetic postings and candidates only. Every label is written next to the
text it labels. Applicant labels are computed by the policy's section 4 rule
from the candidate's declared facts, which sit next to the candidate.

Dev and held-out use different sentence structures. The held-out set is
written to separate files, and only the runner's --heldout-once and
--heldout-original modes read them.

The regression set holds:
- R-F072, the Phase 4D.2 held-out miss;
- the owner's examples from the Phase 4D.2.1 brief, word for word;
- the exposed Phase 4D.2 held-out cases on preferred years and F072, copied
  with their original text.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"
LABELS_VERSION = "4d21.1"
DEGREES = ("associate", "bachelor", "master", "phd", "any")
RANK = {"high_school": 0, "associate": 1, "bachelor": 2, "master": 3, "phd": 4}
# The field families (the matching engine's own; policy section 4).
FAMILIES = [
    {"computer science", "computer engineering", "software engineering", "information technology", "information systems",
     "computer information systems", "data science", "cybersecurity", "computing"},
    {"data science", "statistics", "mathematics", "applied mathematics", "computer science", "economics", "analytics"},
    {"business administration", "business", "finance", "accounting", "economics", "marketing", "management"},
    {"nursing", "health sciences", "public health"},
    {"biology", "bioinformatics", "computational biology", "chemistry"},
    {"electrical engineering", "computer engineering"},
]


def _option(token):
    if isinstance(token, (int, float)):
        return {"years": token}
    if token in DEGREES:
        return {"degree": token}
    if token in ("equivalent", "combination"):
        return {"experience": token}
    if token == "edu_equivalent":
        return {"education": "equivalent"}
    raise ValueError(token)


def expected(structure, *, paths=None, clear=True, req=None, pref=None, optional=None, targeted=None):
    return {"structure": structure,
            "paths": None if paths is None else [[_option(t) for t in path] for path in paths],
            "clear": bool(clear and structure == "alternative"), "required_years": req, "preferred_years": pref,
            "optional": optional, "targeted": targeted}


def alt(*paths, clear=True, targeted="no_unconditional_years"):
    return expected("alternative", paths=list(paths), clear=clear, targeted=targeted)


def cum(req, targeted="keep_years"):
    return expected("cumulative", req=req, targeted=targeted if req is not None else None)


def unclear():
    return expected("unclear", targeted="no_unconditional_years")


def plain(req=None, pref=None, optional=None, targeted=None):
    return expected("plain", req=req, pref=pref, optional=optional, targeted=targeted)


def posting(cid, area, title, lines, label, kinds):
    return {"id": cid, "area": area, "title": title, "description": "\n".join(lines), "expected": label,
            "kinds": sorted(set(kinds))}


ABOUT = ["About the role: you will join a small, friendly team.", "Benefits include health coverage and paid time off."]
HELD_ABOUT = ["Who we are: a regional organisation with a long record of community service.",
              "What we offer: flexible hours, a pension plan and a yearly training allowance."]


def dev_postings():
    c = []
    n = iter(range(1, 200))

    def add(area, title, sentence, label, kinds, before=(), after=()):
        c.append(posting(f"QD{next(n):03d}", area, title, [*ABOUT[:1], *before, sentence, *after, ABOUT[1]], label, kinds))

    # Alternatives, clearly stated (24).
    add("data", "Systems Analyst", "Bachelor's degree in Information Systems or 4 years of relevant experience.",
        alt(["bachelor"], [4]), ["alternative", "level_degree"])
    add("accounting", "Bookkeeper", "A degree in accounting, or 3 years of bookkeeping experience.",
        alt(["any"], [3]), ["alternative", "generic_degree"])
    add("it", "Help Desk Technician", "Associate degree or 2 years of help desk experience.",
        alt(["associate"], [2]), ["alternative", "level_degree"])
    add("data", "Statistician", "Master's degree in Statistics or 5 years of analytics experience.",
        alt(["master"], [5]), ["alternative", "level_degree"])
    add("marketing", "Marketing Associate", "Degree in Marketing or equivalent experience.",
        alt(["any"], ["equivalent"]), ["alternative", "generic_degree", "equivalent"])
    add("operations", "Operations Coordinator", "A college degree or equivalent work experience.",
        alt(["any"], ["equivalent"]), ["alternative", "generic_degree", "equivalent"])
    add("software", "Software Engineer", "Bachelor's degree or equivalent practical experience.",
        alt(["bachelor"], ["equivalent"]), ["alternative", "equivalent"])
    add("finance", "Financial Analyst", "Four years of related experience or a bachelor's degree.",
        alt([4], ["bachelor"]), ["alternative", "years_first"])
    add("it", "Systems Administrator", "Six years of IT experience, or an associate degree and two years of IT experience.",
        alt([6], ["associate", 2]), ["alternative", "combined_path"])
    add("support", "Customer Support Lead", "In lieu of a degree, three years of customer support experience.",
        alt(["any"], [3]), ["alternative", "substitution"])
    add("finance", "Finance Associate", "In lieu of a bachelor's degree, 4 years of experience in finance.",
        alt(["bachelor"], [4]), ["alternative", "substitution"])
    add("data", "Business Analyst", "Three years of experience may substitute for the degree.",
        alt(["bachelor"], [3]), ["alternative", "substitution", "education_elsewhere"], before=["Bachelor's degree required."])
    add("hr", "HR Generalist", "Two years of relevant experience may substitute for the education requirement.",
        alt(["any"], [2]), ["alternative", "substitution"], before=["A degree is required."])
    add("data", "Research Analyst", "A master's degree and 1 year of experience, or a bachelor's degree and 3 years of experience.",
        alt(["master", 1], ["bachelor", 3]), ["alternative", "combined_path"])
    add("science", "Research Scientist", "PhD, or a master's degree with three years of research experience.",
        alt(["phd"], ["master", 3]), ["alternative", "combined_path"])
    add("it", "Desktop Support Technician", "An associate degree plus one year, or three years of related experience.",
        alt(["associate", 1], [3]), ["alternative", "combined_path"])
    add("engineering", "Mechanical Engineer", "University degree in Engineering or 5 years of hands-on engineering experience.",
        alt(["any"], [5]), ["alternative", "generic_degree"])
    add("software", "Software Developer", "BS in Computer Science or 4+ years of software development experience.",
        alt(["bachelor"], [4]), ["alternative", "level_degree"])
    add("admin", "Office Administrator", "- a bachelor's degree or two years of office experience",
        alt(["bachelor"], [2]), ["alternative", "bullet"], before=["Requirements:"])
    add("health", "Clinical Coordinator", "- Degree in Nursing or 3 years of clinical experience",
        alt(["any"], [3]), ["alternative", "bullet", "generic_degree"], before=["Requirements:"])
    add("operations", "Program Coordinator", "Bachelor's degree or an equivalent combination of education and experience.",
        alt(["bachelor"], ["combination"]), ["alternative", "combination"])
    add("sales", "Sales Coordinator", "A bachelor's degree, or three years of experience in a similar role.",
        alt(["bachelor"], [3]), ["alternative", "level_degree"])
    add("data", "Data Scientist", "Accepted: a degree in Data Science, or 4 years of data analysis experience.",
        alt(["any"], [4]), ["alternative", "generic_degree"])
    add("it", "Network Administrator", "Equivalent experience (4 years) may be accepted in place of a degree.",
        alt(["any"], [4]), ["alternative", "substitution"])
    # Cumulative (10).
    add("accounting", "Staff Accountant", "Bachelor's degree and 3 years of accounting experience.", cum(3), ["cumulative"])
    add("sales", "Account Executive", "Bachelor's degree plus 2 years of experience in sales.", cum(2), ["cumulative"])
    add("science", "Senior Researcher", "Master's degree with 4 years of research experience.", cum(4), ["cumulative"])
    add("finance", "Credit Analyst", "A degree in Finance, along with 3 years of banking experience.", cum(3),
        ["cumulative", "generic_degree"])
    add("operations", "Project Manager", "Requires a bachelor's degree in addition to 5 years of project management experience.",
        cum(5), ["cumulative"])
    add("science", "Lab Technician", "Associate degree as well as 1 year of lab experience.", cum(1), ["cumulative"])
    add("operations", "Operations Analyst", "Bachelor's degree or equivalent, together with 2 years of professional experience.",
        cum(2), ["cumulative", "education_choice"])
    add("operations", "Logistics Coordinator", "Requires a degree and relevant experience.", cum(None), ["cumulative", "no_years"])
    add("science", "Biology Technician", "BS in Biology and 2+ years of laboratory experience required.", cum(2), ["cumulative"])
    add("it", "Network Engineer", "A bachelor's degree in IT and at least 3 years of network administration experience.",
        cum(3), ["cumulative"])
    # Unclear (5).
    add("data", "Data Analyst", "Bachelor's degree and 2 years of experience or 5 years of experience.", unclear(),
        ["unclear", "precedence"])
    add("it", "IT Specialist", "Degree and/or 3 years of relevant experience.", unclear(), ["unclear", "and_or"])
    add("it", "Security Analyst", "Bachelor's degree or 4 years of experience and/or certification.", unclear(),
        ["unclear", "and_or"])
    add("admin", "Office Manager", "Associate degree, bachelor's degree and/or 2 years of experience.", unclear(),
        ["unclear", "and_or"])
    add("it", "Cloud Engineer", "A degree or 3 years of experience and a certification or 5 years of experience.", unclear(),
        ["unclear", "nested"])
    # Preferred (8).
    add("support", "Support Specialist", "Two years of experience would be a plus.",
        plain(pref=2, targeted="no_unconditional_years"), ["preferred"])
    add("retail", "Store Associate", "A year of customer service experience would be nice to have.",
        plain(pref=1, targeted="no_unconditional_years"), ["preferred", "a_year"])
    add("data", "Junior Data Analyst", "One year of SQL experience is preferred.",
        plain(pref=1, targeted="no_unconditional_years"), ["preferred"])
    add("software", "Software Engineering Intern", "Previous internship experience is a plus.",
        plain(targeted="no_unconditional_years"), ["preferred", "internship"])
    add("hospitality", "Front Desk Agent", "Experience is helpful but not required.",
        plain(optional=True, targeted="no_unconditional_years"), ["preferred", "optional"])
    add("marketing", "Marketing Specialist", "Ideally 3 years of marketing experience.",
        plain(pref=3, targeted="no_unconditional_years"), ["preferred"])
    add("data", "BI Analyst", "3+ years of Tableau experience is an advantage.",
        plain(pref=3, targeted="no_unconditional_years"), ["preferred"])
    add("accounting", "Accounts Clerk", "Prior bookkeeping experience (1 year) is desirable.",
        plain(pref=1, targeted="no_unconditional_years"), ["preferred"])
    # Other people's years and the organisation's history (6).
    add("data", "Analytics Associate", "Our analysts average 12 years of experience.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("operations", "Office Coordinator", "Founded 30 years ago, we serve local businesses.",
        plain(targeted="no_unconditional_years"), ["organisation"])
    add("software", "Junior Developer", "You will learn from engineers with 10+ years of experience.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("marketing", "Content Coordinator", "Our team has 40 years of combined experience.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("sales", "Sales Representative", "2 years of experience required.", plain(req=2, targeted="keep_years"),
        ["organisation", "plain"], before=["The company has 15 years of industry experience."])
    add("data", "Reporting Analyst", "Mentors with 8 years of experience will guide you; a bachelor's degree or 2 years of relevant experience is required.",
        alt(["bachelor"], [2]), ["other_people", "alternative"])
    # Ordinary requirements (8).
    add("data", "SQL Analyst", "3+ years of experience with SQL required.", plain(req=3), ["plain"])
    add("it", "IT Support Engineer", "Minimum 5 years of experience in IT support.", plain(req=5), ["plain"])
    add("operations", "Operations Specialist", "At least 2 years of professional experience.", plain(req=2), ["plain"])
    add("operations", "Team Supervisor", "Requires 4 years of experience managing teams.", plain(req=4), ["plain"])
    add("retail", "Retail Supervisor", "1+ year of retail experience.", plain(req=1), ["plain"])
    add("software", "Senior Software Engineer", "Must have 6+ years of software engineering experience.", plain(req=6), ["plain"])
    add("data", "Data Analyst II", "2-4 years of experience in data analysis.", plain(req=2), ["plain", "range"])
    add("accounting", "AP Specialist", "Experience: 3 years in accounts payable.", plain(req=3), ["plain"])
    # No experience (3).
    add("hospitality", "Barista", "No experience required; we train you.", plain(optional=True), ["no_experience"])
    add("retail", "Cashier", "No prior experience necessary.", plain(optional=True), ["no_experience"])
    add("support", "Call Center Associate", "Entry-level role, no experience needed.", plain(optional=True), ["no_experience"])
    return c


def heldout_postings():
    c = []
    n = iter(range(1, 200))

    def add(area, title, sentence, label, kinds, before=(), after=()):
        c.append(posting(f"QH{next(n):03d}", area, title, [HELD_ABOUT[0], *before, sentence, *after, HELD_ABOUT[1]], label, kinds))

    # Alternatives (24): other structures than dev.
    add("accounting", "Accounting Assistant", "Candidates need either a B.S. in Accounting or five years of bookkeeping experience.",
        alt(["bachelor"], [5]), ["alternative", "either"])
    add("it", "IT Technician", "Applicants without a degree may qualify with 4 years of IT experience.",
        alt(["any"], [4]), ["alternative", "substitution"])
    add("operations", "Purchasing Agent", "Hold a bachelor's degree, or bring at least three years of comparable experience.",
        alt(["bachelor"], [3]), ["alternative", "verb_led"])
    add("health", "Medical Office Specialist", "We accept an associate's degree or 18 months of relevant experience.",
        alt(["associate"], [1.5]), ["alternative", "months"])
    add("data", "Economic Analyst", "You have a degree in Economics or equivalent hands-on experience.",
        alt(["any"], ["equivalent"]), ["alternative", "equivalent"])
    add("operations", "Facilities Coordinator", "Equivalent experience will be considered instead of a degree.",
        alt(["any"], ["equivalent"]), ["alternative", "substitution", "equivalent"])
    add("finance", "Payroll Specialist", "5 years of experience will be accepted instead of a bachelor's degree.",
        alt(["bachelor"], [5]), ["alternative", "substitution"])
    add("science", "Research Associate", "Either a master's degree, or a bachelor's degree plus two years of research work.",
        alt(["master"], ["bachelor", 2]), ["alternative", "combined_path", "either"])
    add("science", "Principal Investigator", "A doctorate; alternatively, a master's degree and four years of industry experience.",
        alt(["phd"], ["master", 4]), ["alternative", "combined_path", "alternatively"])
    add("it", "Field Technician", "Three years of hands-on work can replace the degree requirement.",
        alt(["any"], [3]), ["alternative", "substitution"], before=["A degree is expected for this role."])
    add("engineering", "Electrical Technician", "Required: degree in Electrical Engineering OR 6 years of field experience.",
        alt(["any"], [6]), ["alternative", "upper_or"])
    add("health", "Patient Care Coordinator", "Qualifications: Associate degree in Nursing, or two years of patient care experience.",
        alt(["associate"], [2]), ["alternative", "level_degree"])
    add("it", "Technical Support Analyst", "4+ years in a technical support role, or a computer science degree.",
        alt([4], ["any"]), ["alternative", "years_first"])
    add("operations", "Operations Manager", "An MBA or 7 years of progressive management experience.",
        alt(["master"], [7]), ["alternative", "mba"])
    add("marketing", "Copywriter", "A BA in Communications or three years writing for a newsroom.",
        alt(["bachelor"], [3]), ["alternative", "no_experience_word"])
    add("admin", "Executive Coordinator", "Possess a four-year degree; four years of related work may be substituted for it.",
        alt(["bachelor"], [4]), ["alternative", "substitution"])
    add("admin", "Program Assistant", "College degree OR equivalent combination of training and experience.",
        alt(["any"], ["combination"]), ["alternative", "combination", "upper_or"])
    add("data", "Quantitative Analyst",
        "Paths to qualify: master's degree + 1 year of experience; bachelor's degree + 3 years of experience; or 6 years of experience.",
        alt(["master", 1], ["bachelor", 3], [6]), ["alternative", "combined_path", "three_paths"])
    add("software", "Backend Developer", "Applicants lacking a degree need 5 years of software experience.",
        alt(["any"], [5]), ["alternative", "substitution"])
    add("support", "Service Desk Agent", "No degree? Two years of relevant experience also qualifies.",
        alt(["any"], [2]), ["alternative", "question"])
    add("finance", "Treasury Analyst", "A relevant degree (or 3 years' comparable experience) is required.",
        alt(["any"], [3]), ["alternative", "parentheses"])
    add("software", "Application Developer",
        "Graduates with a bachelor's degree or professionals with four years of experience are invited to apply.",
        alt(["bachelor"], [4]), ["alternative", "people_words"])
    add("it", "Systems Support Specialist",
        "We require a degree in IT; however, 3 years of help desk experience may be accepted in place of it.",
        alt(["any"], [3]), ["alternative", "substitution", "however"])
    add("it", "Infrastructure Technician", "Associate degree and 2 years of experience, or 4 years of experience.",
        alt(["associate", 2], [4]), ["alternative", "combined_path"])
    # Cumulative (10).
    add("finance", "Payroll Accountant", "You must have a bachelor's degree and also three years of payroll experience.", cum(3),
        ["cumulative"])
    add("science", "Chemist", "Both a degree in Chemistry and 2 years of lab experience are required.", cum(2),
        ["cumulative", "both"])
    add("education", "Instructional Lead", "A master's degree, plus at least 3 years of teaching experience.", cum(3),
        ["cumulative"])
    add("finance", "Internal Auditor", "On top of a bachelor's degree, you need 4 years of audit experience.", cum(4),
        ["cumulative"])
    add("science", "Field Researcher", "We look for a BS degree combined with 2 years of field work experience.", cum(2),
        ["cumulative"])
    add("operations", "Procurement Specialist", "Degree required, and 5+ years of experience in procurement.", cum(5),
        ["cumulative", "generic_degree"])
    add("operations", "Shift Supervisor",
        "A bachelor's degree or equivalent qualification, as well as 3 years of supervisory experience.", cum(3),
        ["cumulative", "education_choice"])
    add("science", "Lab Assistant", "Requires an associate degree and some relevant experience.", cum(None),
        ["cumulative", "no_years"])
    add("hr", "HR Specialist", "Bachelor's degree with a minimum of 2 years of experience in HR.", cum(2), ["cumulative"])
    add("media", "Staff Reporter", "A degree in Journalism along with 1 year of reporting experience is required.", cum(1),
        ["cumulative", "generic_degree"])
    # Unclear (5).
    add("it", "Systems Engineer", "Degree and 3 years of experience or 6 years of experience.", unclear(), ["unclear", "precedence"])
    add("it", "QA Engineer", "BS and/or 4 years of experience in quality assurance.", unclear(), ["unclear", "and_or"])
    add("admin", "Records Clerk", "Experience may be substituted for education on a year-for-year basis.", unclear(),
        ["unclear", "year_for_year"])
    add("it", "Computer Technician", "Associate's degree or 2 years experience and/or a technical certificate.", unclear(),
        ["unclear", "and_or"])
    add("it", "Security Engineer", "A degree, or relevant certifications and/or 3 years of experience.", unclear(),
        ["unclear", "and_or"])
    # Preferred (8).
    add("data", "Reporting Assistant", "Having one year of Excel experience would be beneficial.",
        plain(pref=1, targeted="no_unconditional_years"), ["preferred"])
    add("marketing", "Growth Marketer", "Bonus points for 2 years of startup experience.",
        plain(pref=2, targeted="no_unconditional_years"), ["preferred"])
    add("nonprofit", "Grant Writer", "It would help to have 3 years of grant writing experience.",
        plain(pref=3, targeted="no_unconditional_years"), ["preferred"])
    add("retail", "Customer Advisor", "A year in a customer-facing role is a plus.",
        plain(pref=1, targeted="no_unconditional_years"), ["preferred", "a_year"])
    add("software", "QA Intern", "Prior internship experience is welcome but not required.",
        plain(targeted="no_unconditional_years"), ["preferred", "internship"])
    add("hospitality", "Host", "Some experience is useful, though not required.",
        plain(optional=True, targeted="no_unconditional_years"), ["preferred", "optional"])
    add("software", "Frontend Developer", "We'd love to see 2+ years of React experience.",
        plain(pref=2, targeted="no_unconditional_years"), ["preferred"])
    add("operations", "Logistics Planner", "Preferred: 4 years of experience in logistics.",
        plain(pref=4, targeted="no_unconditional_years"), ["preferred"])
    # Other people's years and the organisation's history (6).
    add("operations", "Team Assistant", "The average tenure on our team is 9 years.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("sales", "Inside Sales Rep", "With 50 years in business, we know the region.",
        plain(targeted="no_unconditional_years"), ["organisation"])
    add("engineering", "Engineering Assistant", "Work next to specialists who bring 20 years of experience.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("marketing", "Brand Assistant", "Our founders have 30 years of combined industry experience.",
        plain(targeted="no_unconditional_years"), ["other_people"])
    add("sales", "Territory Sales Rep", "You need 3+ years of experience in sales.", plain(req=3, targeted="keep_years"),
        ["organisation", "plain"], before=["We have been in operation for 12 years."])
    add("retail", "Assistant Store Manager",
        "Learn from veterans with 15 years of experience; a degree or 2 years of retail experience is required.",
        alt(["any"], [2]), ["other_people", "alternative"])
    # Ordinary requirements (8).
    add("it", "Cybersecurity Analyst", "You bring 4+ years of experience in cybersecurity.", plain(req=4), ["plain"])
    add("accounting", "Bookkeeping Specialist", "Minimum of three years of bookkeeping experience.", plain(req=3), ["plain"])
    add("operations", "Warehouse Lead", "We need someone with at least 5 years of warehouse experience.", plain(req=5), ["plain"])
    add("admin", "Receptionist", "Required experience: 2 years.", plain(req=2), ["plain"])
    add("engineering", "Construction Manager", "Seven or more years of experience in construction management.", plain(req=7),
        ["plain"])
    add("hospitality", "Hotel Supervisor", "Experience required: 1-2 years in hospitality.", plain(req=1), ["plain", "range"])
    add("legal", "Legal Assistant", "Candidates must have worked at least 3 years as a paralegal.", plain(req=3),
        ["plain", "no_experience_word"])
    add("software", "Engineering Manager", "A minimum of 6 years' experience leading engineering teams.", plain(req=6), ["plain"])
    # No experience (3).
    add("retail", "Stock Associate", "Previous experience is not needed.", plain(optional=True), ["no_experience"])
    add("hospitality", "Kitchen Helper", "Training is provided; no background required.", plain(optional=True), ["no_experience"])
    add("support", "Chat Support Trainee", "Zero experience? No problem.", plain(optional=True), ["no_experience"])
    return c


def regression_postings():
    c = []

    def add(cid, title, text, label, kinds):
        c.append(posting(cid, "regression", title, [text], label, kinds))

    add("R-F072", "IT Support Analyst", "A degree in IT, or 3 years of comparable work experience.", alt(["any"], [3]),
        ["alternative", "f072"])
    # The owner's examples (Phase 4D.2.1 brief, section 3 and 5), word for word.
    add("R-ALT1", "Analyst", "A bachelor's degree or three years of relevant experience.", alt(["bachelor"], [3]), ["alternative"])
    add("R-ALT2", "Analyst", "A degree in IT, or 3 years of comparable work experience.", alt(["any"], [3]), ["alternative"])
    add("R-ALT3", "Analyst", "A degree in computer science or equivalent professional experience.", alt(["any"], ["equivalent"]),
        ["alternative"])
    add("R-ALT4", "Analyst", "In lieu of a degree, four years of experience.", alt(["any"], [4]), ["alternative", "substitution"])
    add("R-ALT5", "Analyst", "Two years of experience may substitute for the education requirement.", alt(["any"], [2]),
        ["alternative", "substitution"])
    add("R-ALT6", "Analyst", "A master's degree with two years of experience, or a bachelor's degree with four years.",
        alt(["master", 2], ["bachelor", 4]), ["alternative", "combined_path"])
    add("R-ALT7", "Analyst", "An associate degree plus two years, or four years of related experience.",
        alt(["associate", 2], [4]), ["alternative", "combined_path"])
    add("R-CUM1", "Analyst", "Bachelor's degree AND three years of experience.", cum(3), ["cumulative"])
    add("R-CUM2", "Analyst", "Bachelor's degree plus two years of experience.", cum(2), ["cumulative"])
    add("R-CUM3", "Analyst", "Requires a degree and relevant experience.", cum(None), ["cumulative", "no_years"])
    add("R-CUM4", "Analyst", "A degree or equivalent education, together with three years of professional experience.", cum(3),
        ["cumulative", "education_choice"])
    add("R-PREF1", "Analyst", "A year of experience would be a plus.", plain(pref=1, targeted="no_unconditional_years"),
        ["preferred", "a_year"])
    add("R-PREF2", "Analyst", "One year of Python experience is preferred.", plain(pref=1, targeted="no_unconditional_years"),
        ["preferred"])
    add("R-PREF3", "Analyst", "Previous internship experience is desirable.", plain(targeted="no_unconditional_years"),
        ["preferred", "internship"])
    add("R-PREF4", "Analyst", "Experience is helpful but not required.", plain(optional=True, targeted="no_unconditional_years"),
        ["preferred", "optional"])
    # Exposed Phase 4D.2 held-out cases (F072 and the preferred-years misses), their original text.
    held = json.loads((DATASET / "experience_phase4d2_heldout.json").read_text(encoding="utf-8"))
    by_id = {case["id"]: case for case in held["cases"]}
    for fid in ("F072", "F045", "F069", "F106"):
        old = by_id[fid]
        e = old["expected"]
        if fid == "F072":
            label = alt(["any"], [3])
        else:
            label = plain(req=(e["required_years"] or {}).get("min"), pref=(e["preferred_years"] or {}).get("min"),
                          targeted="no_unconditional_years" if not e["required_years"] else "keep_years")
        c.append({"id": f"R-4D2-{fid}", "area": "regression", "title": old["title"], "description": old["description"],
                  "expected": label, "kinds": ["phase4d2_heldout_exposed"]})
    return c


# ================================================================ applicants

def _same_family(a, b):
    a, b = a.lower(), b.lower()
    return a == b or a in b or b in a or any(a in fam and b in fam for fam in FAMILIES)


def degree_option(level, fields, edu, intern=False):
    """Policy section 4: met / not_met / unknown for one education option."""
    if not edu:
        return "unknown"
    if edu["level"] == "high_school":
        return "not_met"
    if edu["status"] == "in_progress" and not intern:
        return "not_met"
    need = 1 if level == "any" else RANK[level]
    if RANK[edu["level"]] < need:
        return "not_met"
    if fields:
        if not edu.get("field"):
            return "unknown"
        if not any(_same_family(edu["field"], f) for f in fields):
            return "not_met"
    return "met"


def years_option(years, exp):
    if exp["verified_months"] >= years * 12:
        return "met"
    if exp["thin"] or not exp["complete"]:
        return "unknown"
    return "not_met"


def path_outcome(path, fields, edu, exp):
    results = []
    for option in path:
        if "degree" in option:
            results.append(degree_option(option["degree"], fields, edu))
        elif "years" in option:
            results.append(years_option(option["years"], exp))
        else:
            results.append("unknown")
    if "not_met" in results:
        return "not_met"
    return "met" if all(r == "met" for r in results) else "unknown"


def applicant_label(post, edu, exp):
    if post["structure"] == "cumulative":
        parts = [degree_option(post["degree"], post["fields"], edu), years_option(post["years"], exp)]
        if "not_met" in parts:
            return {"outcome": "not_met", "path": None}
        return {"outcome": "met" if all(p == "met" for p in parts) else "needs_information", "path": None}
    outcomes = [(path, path_outcome(path, post["fields"], edu, exp)) for path in post["paths"]]
    met = [path for path, o in outcomes if o == "met"]
    if met:
        kind = lambda path: ("degree" if all("degree" in o for o in path) else
                             "experience" if all("years" in o or "experience" in o for o in path) else "combined")
        for wanted in ("degree", "experience", "combined"):
            if any(kind(p) == wanted for p in met):
                return {"outcome": "met", "path": wanted}
    if all(o == "not_met" for _, o in outcomes):
        return {"outcome": "not_met", "path": None}
    return {"outcome": "needs_information", "path": None}


def _candidate(cid, kind, post, edu_line, edu, roles, exp, skills, note):
    sections = [{"heading": f"Synthetic Candidate {cid}", "lines": [post["role"]]}]
    if edu_line:
        sections.append({"heading": "Education", "lines": [edu_line]})
    if roles:
        sections.append({"heading": "Experience", "lines": roles})
    sections.append({"heading": "Skills", "lines": [", ".join(skills)]})
    return {
        "id": cid, "kind": kind, "facts": {"education": edu, "experience": exp, "note": note},
        "resume_sections": sections,
        "profile": {"headline": post["role"], "career_goal": "", "education": "", "expected_graduation": "",
                    "skills": list(skills), "experience": [], "projects": [], "certifications": [], "languages": ["English"],
                    "preferred_job_titles": [], "employment_types": ["Full-time"], "experience_level": "",
                    "preferred_locations": [], "work_arrangements": [], "preferred_industries": [],
                    "preferred_technologies": [], "excluded_keywords": [], "career_areas": [], "preference_modes": {}},
    }


def candidates_for(post, prefix, variant):
    """The ten kinds of the brief (section 4), for one posting. variant 0 (dev) and 1 (held-out) use other values."""
    f, role, other, transfer = post["field"], post["role"], post["unrelated_field"], post["transfer_role"]
    deg = post["degree_line"]  # (level, line template with {field}, {dates})
    level = post["candidate_level"]
    done_dates = ("Aug 2018 - May 2022", "Sep 2017 - Jun 2021")[variant]
    going_dates = ("Aug 2024 - May 2027 (expected)", "Sep 2025 - Jun 2028 (expected)")[variant]
    need = post["need_months"]
    long_dates = ("Jan 2020 - Dec 2025", "Mar 2019 - Feb 2025")[variant]          # 72 months
    short_dates = ("Jan 2025 - Dec 2025", "Jul 2025 - Dec 2025")[variant]         # 12 / 6 months
    year_dates = ("2019 - 2024", "2018 - 2025")[variant]
    hs = ("High School Diploma, Example Central High School, 2017", "High School Diploma, Example Valley High School, 2016")[variant]
    skills = post["skills"]
    long_months, short_months = 72, (12, 6)[variant]
    assert long_months >= need > short_months
    complete = {"verified_months": 0, "complete": True, "thin": False}
    out = []

    def c(n, kind, edu_line, edu, roles, exp, note):
        out.append(_candidate(f"{prefix}-{n:02d}", kind, post, edu_line, edu, roles, exp, skills, note))

    deg_line = deg.format(field=f, dates=done_dates)
    c(1, "degree_no_experience", deg_line, {"level": level, "field": f, "status": "completed"}, [], dict(complete),
      "qualifying degree, no work history")
    c(2, "experience_no_degree", hs, {"level": "high_school", "field": None, "status": "completed"},
      [f"{role}, Example Works, {long_dates}", f"- {post['duty']}"], {"verified_months": long_months, "complete": True, "thin": False},
      "comparable experience, high school diploma only")
    c(3, "both", deg_line, {"level": level, "field": f, "status": "completed"},
      [f"{role}, Example Works, {long_dates}", f"- {post['duty']}"], {"verified_months": long_months, "complete": True, "thin": False},
      "degree and experience")
    c(4, "neither_complete", hs, {"level": "high_school", "field": None, "status": "completed"},
      [f"{role}, Example Works, {short_dates}", f"- {post['duty']}"], {"verified_months": short_months, "complete": True, "thin": False},
      "high school diploma and too little experience, all dates exact")
    c(5, "incomplete_education", None, None,
      [f"{role}, Example Works, {short_dates}", f"- {post['duty']}"], {"verified_months": short_months, "complete": True, "thin": False},
      "no education given; too little experience")
    c(6, "incomplete_employment", hs, {"level": "high_school", "field": None, "status": "completed"},
      [f"{role}, Example Works, {year_dates}", f"- {post['duty']}"], {"verified_months": 0, "complete": False, "thin": False},
      "roles with years only (no months)")
    c(7, "degree_in_progress", deg.format(field=f, dates=going_dates), {"level": level, "field": f, "status": "in_progress"}, [],
      dict(complete), "degree in progress, no work history")
    c(8, "different_discipline", deg.format(field=other, dates=done_dates), {"level": level, "field": other, "status": "completed"}, [],
      dict(complete), "degree in an unrelated field, no work history")
    c(9, "transferable", hs, {"level": "high_school", "field": None, "status": "completed"},
      [f"{transfer[0]}, Example Partners, {long_dates}", f"- {transfer[1]}"], {"verified_months": 0, "complete": False, "thin": False},
      "a role in another area that used the posting's skills (transferable; the employer's call)")
    c(10, "insufficient_duration", deg.format(field=other, dates=done_dates), {"level": level, "field": other, "status": "completed"},
      [f"{role}, Example Works, {short_dates}", f"- {post['duty']}"], {"verified_months": short_months, "complete": True, "thin": False},
      "unrelated degree and too little verified experience")
    return out


def applicant_cases(posts, prefix, variant):
    cases = []
    for post in posts:
        job = {"id": post["id"], "title": post["title"], "company": f"Example {post['title']} Co", "location": "Baltimore, MD",
               "source": "Synthetic", "job_url": f"https://jobs.example.com/{post['id'].lower()}",
               "description_lines": post["lines"], "search_details": {"created": "2026-11-20"}}
        for cand in candidates_for(post, f"{prefix}{post['id']}", variant):
            label = applicant_label(post, cand["facts"]["education"], cand["facts"]["experience"])
            cases.append({"id": cand["id"], "job": job, "candidate": cand, "expected": label,
                          "posting_structure": post["structure"]})
    return cases


BS = "B.S. {field}, Example State University, {dates}"
BA = "B.A. {field}, Example State University, {dates}"
AS = "Associate of Science in {field}, Example Community College, {dates}"
MS = "M.S. {field}, Example State University, {dates}"


def dev_applicant_posts():
    return [
        {"id": "AD1", "title": "Data Analyst", "role": "Data Analyst", "structure": "alternative",
         "lines": ["Requirements:", "- A degree in Statistics, or 3 years of comparable data analysis experience.", "- SQL", "- Excel",
                   "- Tableau"],
         "paths": [[{"degree": "any"}], [{"years": 3}]], "fields": ["statistics"], "field": "Statistics", "unrelated_field": "Art History",
         "degree_line": BS, "candidate_level": "bachelor", "need_months": 36, "skills": ["SQL", "Excel", "Tableau"],
         "duty": "Built SQL reports and Tableau dashboards", "transfer_role": ("Accounting Clerk", "Built Excel reports and SQL queries for month-end close")},
        {"id": "AD2", "title": "IT Support Specialist", "role": "IT Support Specialist", "structure": "alternative",
         "lines": ["Requirements:", "- Associate degree in Information Technology or 2 years of IT support experience.", "- Windows",
                   "- Active Directory", "- Networking"],
         "paths": [[{"degree": "associate"}], [{"years": 2}]], "fields": ["information technology"], "field": "Information Technology",
         "unrelated_field": "Music", "degree_line": AS, "candidate_level": "associate", "need_months": 24,
         "skills": ["Windows", "Active Directory", "Networking"], "duty": "Resolved Windows and Active Directory tickets",
         "transfer_role": ("Retail Sales Associate", "Set up Windows laptops and managed Active Directory accounts for the store")},
        {"id": "AD3", "title": "Software Developer", "role": "Software Developer", "structure": "alternative",
         "lines": ["Requirements:",
                   "- A master's degree in Computer Science with 1 year of experience, or a bachelor's degree in Computer Science with 3 years of software development experience.",
                   "- Python", "- JavaScript", "- Git"],
         "paths": [[{"degree": "master"}, {"years": 1}], [{"degree": "bachelor"}, {"years": 3}]], "fields": ["computer science"],
         "field": "Computer Science", "unrelated_field": "History", "degree_line": BS, "candidate_level": "bachelor", "need_months": 36,
         "skills": ["Python", "JavaScript", "Git"], "duty": "Built Python services and JavaScript front ends",
         "transfer_role": ("Lab Technician", "Wrote Python scripts and JavaScript tools to automate lab tests")},
        {"id": "AD4", "title": "Staff Accountant", "role": "Staff Accountant", "structure": "cumulative",
         "lines": ["Requirements:", "- Bachelor's degree in Accounting and 2 years of accounting experience.", "- Excel", "- QuickBooks",
                   "- GAAP"],
         "degree": "bachelor", "years": 2, "fields": ["accounting"], "field": "Accounting", "unrelated_field": "Theatre",
         "degree_line": BS, "candidate_level": "bachelor", "need_months": 24, "skills": ["Excel", "QuickBooks", "GAAP"],
         "duty": "Prepared journal entries under GAAP in QuickBooks",
         "transfer_role": ("Office Assistant", "Kept QuickBooks records and Excel ledgers for the office")},
        {"id": "AD5", "title": "Marketing Coordinator", "role": "Marketing Coordinator", "structure": "alternative",
         "lines": ["Requirements:", "- Bachelor's degree in Marketing or equivalent experience.", "- SEO", "- Google Analytics",
                   "- Copywriting"],
         "paths": [[{"degree": "bachelor"}], [{"experience": "equivalent"}]], "fields": ["marketing"], "field": "Marketing",
         "unrelated_field": "Chemistry", "degree_line": BA, "candidate_level": "bachelor", "need_months": 24,
         "skills": ["SEO", "Google Analytics", "Copywriting"], "duty": "Ran SEO and Google Analytics reporting",
         "transfer_role": ("Sales Associate", "Wrote product copy and tracked Google Analytics for the store website")},
        {"id": "AD6", "title": "Operations Analyst", "role": "Operations Analyst", "structure": "alternative",
         "lines": ["Requirements:", "- In lieu of a degree, four years of operations experience.", "- Excel", "- Process improvement",
                   "- Scheduling"],
         "paths": [[{"degree": "any"}], [{"years": 4}]], "fields": [], "field": "Business Administration", "unrelated_field": "Music",
         "degree_line": BS, "candidate_level": "bachelor", "need_months": 48, "skills": ["Excel", "Process improvement", "Scheduling"],
         "duty": "Improved scheduling processes with Excel models",
         "transfer_role": ("Restaurant Shift Lead", "Built Excel staff schedules and led process improvement for the kitchen")},
    ]


def heldout_applicant_posts():
    return [
        {"id": "AH1", "title": "Bookkeeper", "role": "Bookkeeper", "structure": "alternative",
         "lines": ["Qualifications:", "- Candidates need either an associate degree in Accounting or two years of bookkeeping experience.",
                   "- Excel", "- QuickBooks", "- Payroll"],
         "paths": [[{"degree": "associate"}], [{"years": 2}]], "fields": ["accounting"], "field": "Accounting", "unrelated_field": "Dance",
         "degree_line": AS, "candidate_level": "associate", "need_months": 24, "skills": ["Excel", "QuickBooks", "Payroll"],
         "duty": "Ran payroll and reconciled QuickBooks accounts",
         "transfer_role": ("Front Desk Clerk", "Processed payroll in QuickBooks and kept Excel cash logs")},
        {"id": "AH2", "title": "Network Technician", "role": "Network Technician", "structure": "alternative",
         "lines": ["Qualifications:", "- Applicants without a degree may qualify with 3 years of network support experience.",
                   "- Networking", "- Cisco", "- Windows"],
         "paths": [[{"degree": "any"}], [{"years": 3}]], "fields": [], "field": "Information Technology", "unrelated_field": "Philosophy",
         "degree_line": AS, "candidate_level": "associate", "need_months": 36, "skills": ["Networking", "Cisco", "Windows"],
         "duty": "Configured Cisco switches and Windows networking",
         "transfer_role": ("Warehouse Associate", "Set up Cisco networking and Windows scanners for the warehouse")},
        {"id": "AH3", "title": "Financial Analyst", "role": "Financial Analyst", "structure": "cumulative",
         "lines": ["Qualifications:", "- A bachelor's degree in Finance and 2 years of financial analysis experience are both required.",
                   "- Excel", "- Financial modeling", "- SQL"],
         "degree": "bachelor", "years": 2, "fields": ["finance"], "field": "Finance", "unrelated_field": "Sculpture",
         "degree_line": BS, "candidate_level": "bachelor", "need_months": 24, "skills": ["Excel", "Financial modeling", "SQL"],
         "duty": "Built financial models in Excel",
         "transfer_role": ("Operations Coordinator", "Built Excel financial models and SQL cost reports")},
        {"id": "AH4", "title": "Data Engineer", "role": "Data Engineer", "structure": "alternative",
         "lines": ["Qualifications:",
                   "- Either a master's degree in Data Science, or a bachelor's degree in Data Science plus 2 years of data engineering experience.",
                   "- Python", "- SQL", "- Airflow"],
         "paths": [[{"degree": "master"}], [{"degree": "bachelor"}, {"years": 2}]], "fields": ["data science"], "field": "Data Science",
         "unrelated_field": "Literature", "degree_line": MS, "candidate_level": "master", "need_months": 24,
         "skills": ["Python", "SQL", "Airflow"], "duty": "Built Airflow pipelines in Python and SQL",
         "transfer_role": ("Research Assistant", "Wrote Python and SQL pipelines in Airflow for a lab")},
        {"id": "AH5", "title": "Help Desk Analyst", "role": "Help Desk Analyst", "structure": "alternative",
         "lines": ["Qualifications:", "- Hold a degree in Information Technology, or bring at least two years of comparable help desk experience.",
                   "- Windows", "- Active Directory", "- Ticketing"],
         "paths": [[{"degree": "any"}], [{"years": 2}]], "fields": ["information technology"], "field": "Information Technology",
         "unrelated_field": "Painting", "degree_line": BS, "candidate_level": "bachelor", "need_months": 24,
         "skills": ["Windows", "Active Directory", "Ticketing"], "duty": "Closed help desk tickets for Windows and Active Directory",
         "transfer_role": ("Library Assistant", "Handled Windows and Active Directory tickets for library staff")},
        {"id": "AH6", "title": "Marketing Specialist", "role": "Marketing Specialist", "structure": "alternative",
         "lines": ["Qualifications:", "- College degree OR equivalent combination of training and experience.", "- SEO",
                   "- Google Analytics", "- Email marketing"],
         "paths": [[{"degree": "any"}], [{"experience": "combination"}]], "fields": [], "field": "Marketing", "unrelated_field": "Biology",
         "degree_line": BA, "candidate_level": "bachelor", "need_months": 24, "skills": ["SEO", "Google Analytics", "Email marketing"],
         "duty": "Ran SEO and email marketing campaigns",
         "transfer_role": ("Event Coordinator", "Ran email marketing and Google Analytics for events")},
    ]


def write(name, cases, split):
    data = {"labels_version": LABELS_VERSION, "split": split,
            "policy": "ground_truth/phase4d21_qualification_policy.md", "cases": cases}
    (DATASET / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}: {len(cases)} cases")


def main():
    write("qualification_phase4d21_dev.json", dev_postings(), "dev")
    write("qualification_phase4d21_regression.json", regression_postings(), "regression")
    write("qualification_phase4d21_heldout.json", heldout_postings(), "heldout")
    write("qualification_phase4d21_applicants_dev.json", applicant_cases(dev_applicant_posts(), "", 0), "dev")
    write("qualification_phase4d21_applicants_heldout.json", applicant_cases(heldout_applicant_posts(), "", 1), "heldout")


if __name__ == "__main__":
    main()
